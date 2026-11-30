"""Stage 5 - Plan & evaluation generation (batch for all, or on-demand for one employee)."""

from __future__ import annotations

from datetime import date, datetime, timezone

from skillpath.core import settings
from skillpath.core import log
from skillpath.core.io import read_json, write_json
from skillpath.domain.taxonomy import label
from skillpath.pipeline.s4_feature_store.store import online_features, registry_version, schedule_for
from skillpath.pipeline.s5_planning.evaluation import build_evaluation
from skillpath.pipeline.s5_planning.scheduler import (hours_needed_for_deadline, next_monday_after, schedule,
                                             validate_prerequisites)
from skillpath.domain.catalogue import select_modules, topo_order
from skillpath.stores import oltp
from skillpath.stores import olap
from skillpath.pipeline.s3_storage.loader import reference
from skillpath.stores.vector import VectorStore

STAGE = "plan_engine"
TRACK_LABEL = {"onboarding": "New-Hire Onboarding", "promotion": "Internal Promotion", "poc_shift": "Work-Stack / PoC Shift"}


def _profile(employee_key: str) -> dict:
    return read_json(settings.paths().silver / "profiles" / f"{employee_key}.json")


def _references(profile: dict, gaps: dict) -> list[dict]:
    try:
        vs = VectorStore.load()
    except FileNotFoundError:
        return []
    query = " ".join(label(s) for s in gaps) + " " + TRACK_LABEL[profile["track"]]
    hits = vs.search(query, k=3, where={"employee_key": profile["employee_key"]})
    hits += [h for h in vs.search(query, k=4) if h["metadata"]["kind"] in ("jd", "rubric")][:2]
    return hits


def timeline_status(plan_items: list[dict], profile: dict) -> dict:
    if profile["track"] != "poc_shift":
        return {"status": "ON_TRACK"}
    deadline = profile["assignment"]["deadline"]
    final = plan_items[-1]["evaluation"]["checkpoint_date"] if plan_items else None
    return {"status": "ON_TRACK" if final and final <= deadline else "AT_RISK", "deadline": deadline}


def build_items(scheduled: list[dict], meta: dict, profile: dict, rubrics: dict, sme_dir: dict) -> list[dict]:
    items = []
    for seq, m in enumerate(scheduled, start=1):
        items.append({
            "seq": seq, "module_id": m["module_id"], "title": m["title"], "hours": m["hours"],
            "skills": m["skills"], "prerequisites": m["prerequisites"],
            "priority": meta[m["module_id"]]["priority"], "reason": meta[m["module_id"]]["reason"],
            "start_date": m["start_date"], "end_date": m["end_date"],
            "evaluation": build_evaluation(m, rubrics[m["rubric_id"]], profile, sme_dir, m["checkpoint_date"]),
        })
    return items


def generate(employee_key: str, trigger: str = "initial") -> dict:
    profile = _profile(employee_key)
    feats = online_features(employee_key)
    sched = schedule_for(employee_key)
    modules, sme_dir = reference("modules"), reference("sme")
    rubrics = {r["rubric_id"]: r for r in reference("rubrics")}
    by_id = {m["module_id"]: m for m in modules}
    core_gap = settings.rules()["plan"]["core_gap_threshold"]

    sel = select_modules(feats["requirements"], feats["current_levels"], modules)
    uncovered = sel.pop("_uncovered", None)
    order = topo_order(list(sel), modules, {k: v["gap"] for k, v in sel.items()})
    meta = {k: {"reason": v["reason"], "priority": "core" if v["gap"] >= core_gap else "supplementary"}
            for k, v in sel.items()}
    for mid in reversed(order):  # a prerequisite of a core module is itself core
        if meta[mid]["priority"] == "core":
            for p in by_id[mid]["prerequisites"]:
                if p in meta and meta[p]["priority"] != "core":
                    meta[p]["priority"] = "core"
                    meta[p]["reason"] += f"; prerequisite of core {mid}"

    start = next_monday_after(date.fromisoformat(profile["as_of_date"]))
    if profile["track"] == "poc_shift":
        start = max(start, date.fromisoformat(profile["assignment"]["start_date"]))
    scheduled = schedule([dict(by_id[m]) for m in order], start, sched["baseline_learning_hours_per_week"],
                         sched["calendar"])
    items = build_items(scheduled, meta, profile, rubrics, sme_dir)
    errors = validate_prerequisites(items, modules)
    if errors:
        raise ValueError(f"prerequisite violation: {errors}")

    prev = oltp.active_plan(employee_key)
    version = (prev["version"] + 1) if prev else 1
    plan = {
        "plan_id": f"PLAN-{employee_key}",
        "version": version,
        "parent_version": prev["version"] if prev else None,
        "employee_key": employee_key,
        "record_id": profile["record_id"],
        "track": profile["track"],
        "track_label": TRACK_LABEL[profile["track"]],
        "target": profile.get("target_role_id") or (profile.get("assignment") or {}).get("assignment_id"),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "trigger": trigger,
        "status": "PENDING_APPROVAL",
        "approval_required_from": "reporting_manager" if profile["track"] != "poc_shift" else "poc_manager",
        "plan_start": start.isoformat(),
        "capacity": {"baseline_hours_per_week": sched["baseline_learning_hours_per_week"],
                     "calendar": sched["calendar"], "fallback_used": sched.get("fallback", False)},
        "gap_summary": {"jd_match_score": feats["jd_match_score"], "skill_gaps": feats["skill_gaps"],
                        "unsaid_skills": feats["unsaid_skills"], "requirement_source": feats["requirement_source"],
                        "uncovered_skills": (uncovered or {}).get("skills", [])},
        "items": items,
        "references": _references(profile, feats["skill_gaps"]),
        "versions": {"rules": settings.rules()["rules_version"], "features": registry_version(),
                     "catalogue": reference("catalogue_version")["version"],
                     "rubrics": {r: v["version"] for r, v in rubrics.items()}},
        "lineage": profile.get("lineage"),
    }
    if profile["track"] == "poc_shift":
        plan["deadline"] = profile["assignment"]["deadline"]
    finalise(plan, modules)
    log.event(STAGE, "plan generated", employee_key=employee_key, track=profile["track"], version=version,
              modules=len(items), end=plan["summary"]["final_checkpoint"], status=plan["timeline_status"]["status"])
    return plan


def finalise(plan: dict, modules: list[dict]) -> None:
    """Summary, deadline risk, persistence (OLTP + OLAP + outputs/)."""
    items = plan["items"]
    plan["summary"] = {"modules": len(items), "total_hours": sum(i["hours"] for i in items),
                       "first_start": items[0]["start_date"] if items else None,
                       "final_checkpoint": items[-1]["evaluation"]["checkpoint_date"] if items else None}
    prof = {"track": plan["track"], "assignment": {"deadline": plan.get("deadline")}}
    plan["timeline_status"] = timeline_status(items, prof)
    if plan["timeline_status"]["status"] == "AT_RISK":
        by_id = {m["module_id"]: m for m in modules}
        ordered = [dict(by_id[i["module_id"]]) for i in items]
        need = hours_needed_for_deadline(ordered, date.fromisoformat(plan["plan_start"]),
                                         plan["capacity"]["calendar"], date.fromisoformat(plan["deadline"]),
                                         plan["capacity"]["baseline_hours_per_week"])
        plan["timeline_status"]["options_for_human"] = {
            "weekly_hours_needed_to_meet_deadline": need,
            "deferrable_supplementary_modules": [i["module_id"] for i in items if i["priority"] == "supplementary"],
            "note": "System does not drop modules or change allocations automatically; PoC manager decides.",
        }
    oltp.save_plan(plan)
    olap.record_plan(plan)
    write_json(settings.paths().plans_out / f"{plan['employee_key']}_v{plan['version']}.json", plan)
    (settings.paths().plans_out / f"{plan['employee_key']}_v{plan['version']}.md").write_text(render_md(plan), encoding="utf-8")


def render_md(plan: dict) -> str:
    g = plan["gap_summary"]
    lines = [f"# Learning plan {plan['plan_id']} v{plan['version']} - {plan['track_label']}",
             "",
             f"- **Employee key:** `{plan['employee_key']}` (pseudonymised)  ",
             f"- **Target:** {plan['target']}  |  **Status:** {plan['status']} (approval by {plan['approval_required_from']})  ",
             f"- **Trigger:** {plan['trigger']}  |  **Plan start:** {plan['plan_start']}  |  "
             f"**Capacity:** {plan['capacity']['baseline_hours_per_week']} h/week  ",
             f"- **JD match:** {g['jd_match_score']}  |  **Gaps:** " + ", ".join(f"{label(s)} +{v}" for s, v in g["skill_gaps"].items()) + "  ",
             f"- **Unsaid (not in JD):** {', '.join(label(s) for s in g['unsaid_skills']) or '-'}  ",
             f"- **Not coverable by catalogue (flag to L&D):** {', '.join(label(s) for s in g['uncovered_skills']) or '-'}  ",
             f"- **Timeline:** {plan['timeline_status']['status']}"
             + (f" (deadline {plan['deadline']})" if plan.get("deadline") else ""),
             "",
             "| # | Module | Priority | Hours | Start | End | Evaluation | Pass ≥ | Reviewers | Checkpoint |",
             "|---|--------|----------|------:|-------|-----|------------|-------:|-----------|------------|"]
    for i in plan["items"]:
        e = i["evaluation"]
        rev = ", ".join(f"{r['role']}:{r['id']}" for r in e["reviewers"])
        lines.append(f"| {i['seq']} | {i['module_id']} {i['title']} | {i['priority']} | {i['hours']} | {i['start_date']} | "
                     f"{i['end_date']} | {e['evaluation_type']} ({e['rubric_id']} v{e['rubric_version']}) | "
                     f"{e['pass_threshold']} | {rev} | {e['checkpoint_date']} |")
    opts = plan["timeline_status"].get("options_for_human")
    if opts:
        lines += ["", "**⚠ At risk - options for the PoC manager:**",
                  f"- Increase learning allocation to {opts['weekly_hours_needed_to_meet_deadline']} h/week",
                  f"- Defer supplementary modules: {', '.join(opts['deferrable_supplementary_modules']) or 'none'}",
                  f"- {opts['note']}"]
    lines += ["", "**Evaluation tasks**", ""]
    lines += [f"- **{i['module_id']}**: {i['evaluation']['task']}" for i in plan["items"]]
    return "\n".join(lines) + "\n"


def run_batch() -> list[dict]:
    plans = []
    for p in sorted((settings.paths().silver / "profiles").glob("*.json")):
        plans.append(generate(p.stem, trigger="batch"))
    return plans
