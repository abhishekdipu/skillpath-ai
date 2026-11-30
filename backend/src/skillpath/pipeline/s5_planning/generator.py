"""Stage 5 - Plan & evaluation generation (batch for all, or on-demand for one employee)."""

from __future__ import annotations

from datetime import date, datetime, timezone

from skillpath.core import log, settings
from skillpath.domain.catalogue import select_modules, topo_order
from skillpath.domain.enums import TRACK_LABELS, PlanStatus, Priority, TimelineStatus, Track
from skillpath.domain.models import Plan, contract
from skillpath.domain.taxonomy import label
from skillpath.pipeline.s4_feature_store.store import online_features, registry_version, schedule_for
from skillpath.pipeline.s5_planning.evaluation import build_evaluation
from skillpath.pipeline.s5_planning.render import plan_markdown
from skillpath.pipeline.s5_planning.scheduler import (hours_needed_for_deadline, next_monday_after, schedule,
                                                      validate_prerequisites)
from skillpath.stores import effective, lake, plans
from skillpath.stores.vector import VectorStore

STAGE = "plan_engine"


def _references(profile: dict, gaps: dict) -> list[dict]:
    try:
        vs = VectorStore.load()
    except FileNotFoundError:
        return []
    query = " ".join(label(s) for s in gaps) + " " + TRACK_LABELS[profile["track"]]
    hits = vs.search(query, k=3, where={"employee_key": profile["employee_key"]})
    hits += [h for h in vs.search(query, k=4) if h["metadata"]["kind"] in ("jd", "rubric")][:2]
    return hits


def timeline_status(plan_items: list[dict], profile: dict) -> dict:
    if profile["track"] != Track.POC_SHIFT:
        return {"status": TimelineStatus.ON_TRACK}
    deadline = profile["assignment"]["deadline"]
    final = plan_items[-1]["evaluation"]["checkpoint_date"] if plan_items else None
    return {"status": TimelineStatus.ON_TRACK if final and final <= deadline else TimelineStatus.AT_RISK,
            "deadline": deadline}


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
    profile = effective.profile(employee_key)
    feats = online_features(employee_key)
    sched = schedule_for(employee_key)
    modules, sme_dir = lake.reference("modules"), lake.reference("sme")
    rubrics = {r["rubric_id"]: r for r in lake.reference("rubrics")}
    by_id = {m["module_id"]: m for m in modules}
    core_gap = settings.rules()["plan"]["core_gap_threshold"]

    sel = select_modules(feats["requirements"], feats["current_levels"], modules)
    uncovered = sel.pop("_uncovered", None)
    order = topo_order(list(sel), modules, {k: v["gap"] for k, v in sel.items()})
    meta = {k: {"reason": v["reason"], "priority": Priority.CORE if v["gap"] >= core_gap else Priority.SUPPLEMENTARY}
            for k, v in sel.items()}
    for mid in reversed(order):  # a prerequisite of a core module is itself core
        if meta[mid]["priority"] == Priority.CORE:
            for p in by_id[mid]["prerequisites"]:
                if p in meta and meta[p]["priority"] != Priority.CORE:
                    meta[p]["priority"] = Priority.CORE
                    meta[p]["reason"] += f"; prerequisite of core {mid}"

    start = next_monday_after(date.fromisoformat(profile["as_of_date"]))
    if profile["track"] == Track.POC_SHIFT:
        start = max(start, date.fromisoformat(profile["assignment"]["start_date"]))
    scheduled = schedule([dict(by_id[m]) for m in order], start, sched["baseline_learning_hours_per_week"],
                         sched["calendar"])
    items = build_items(scheduled, meta, profile, rubrics, sme_dir)
    errors = validate_prerequisites(items, modules)
    if errors:
        raise ValueError(f"prerequisite violation: {errors}")

    prev = plans.active(employee_key)
    version = (prev["version"] + 1) if prev else 1
    plan = {
        "plan_id": f"PLAN-{employee_key}",
        "version": version,
        "parent_version": prev["version"] if prev else None,
        "employee_key": employee_key,
        "record_id": profile["record_id"],
        "track": profile["track"],
        "track_label": TRACK_LABELS[profile["track"]],
        "target": profile.get("target_role_id") or (profile.get("assignment") or {}).get("assignment_id"),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "trigger": trigger,
        "status": PlanStatus.PENDING_APPROVAL,
        "approval_required_from": "poc_manager" if profile["track"] == Track.POC_SHIFT else "reporting_manager",
        "plan_start": start.isoformat(),
        "capacity": {"baseline_hours_per_week": sched["baseline_learning_hours_per_week"],
                     "calendar": sched["calendar"], "fallback_used": sched.get("fallback", False)},
        "gap_summary": {"jd_match_score": feats["jd_match_score"], "skill_gaps": feats["skill_gaps"],
                        "unsaid_skills": feats["unsaid_skills"], "requirement_source": feats["requirement_source"],
                        "uncovered_skills": (uncovered or {}).get("skills", [])},
        "items": items,
        "references": _references(profile, feats["skill_gaps"]),
        "versions": {"rules": settings.rules()["rules_version"], "features": registry_version(),
                     "catalogue": lake.reference("catalogue_version")["version"],
                     "rubrics": {r: v["version"] for r, v in rubrics.items()}},
        "lineage": profile.get("lineage"),
    }
    if profile["track"] == Track.POC_SHIFT:
        plan["deadline"] = profile["assignment"]["deadline"]
    finalise(plan, modules)
    if prev and fingerprint(contract(Plan, plan)) == fingerprint(prev):
        log.event(STAGE, "plan unchanged - no new version", employee_key=employee_key, version=prev["version"],
                  trigger=trigger)
        return prev
    publish(plan)
    log.event(STAGE, "plan generated", employee_key=employee_key, track=profile["track"], version=version,
              modules=len(items), end=plan["summary"]["final_checkpoint"], status=plan["timeline_status"]["status"])
    return plan


# Fields that describe a version rather than its content.
_VERSION_FIELDS = {"version", "parent_version", "created_at", "trigger", "status", "approval", "is_active"}


def fingerprint(plan: dict) -> dict:
    """Plan content without version bookkeeping. Equal fingerprints => regenerating adds no new version, so
    re-runs and on-demand requests are idempotent and approvals on the active version are preserved."""
    return {k: v for k, v in plan.items() if k not in _VERSION_FIELDS}


def finalise(plan: dict, modules: list[dict]) -> None:
    """Compute summary + deadline risk (and options for the human when AT_RISK). Pure - no persistence."""
    items = plan["items"]
    plan["summary"] = {"modules": len(items), "total_hours": sum(i["hours"] for i in items),
                       "first_start": items[0]["start_date"] if items else None,
                       "final_checkpoint": items[-1]["evaluation"]["checkpoint_date"] if items else None}
    prof = {"track": plan["track"], "assignment": {"deadline": plan.get("deadline")}}
    plan["timeline_status"] = timeline_status(items, prof)
    if plan["timeline_status"]["status"] == TimelineStatus.AT_RISK:
        by_id = {m["module_id"]: m for m in modules}
        ordered = [dict(by_id[i["module_id"]]) for i in items]
        need = hours_needed_for_deadline(ordered, date.fromisoformat(plan["plan_start"]),
                                         plan["capacity"]["calendar"], date.fromisoformat(plan["deadline"]),
                                         plan["capacity"]["baseline_hours_per_week"])
        plan["timeline_status"]["options_for_human"] = {
            "weekly_hours_needed_to_meet_deadline": need,
            "deferrable_supplementary_modules": [i["module_id"] for i in items if i["priority"] == Priority.SUPPLEMENTARY],
            "note": "System does not drop modules or change allocations automatically; PoC manager decides.",
        }


def publish(plan: dict) -> None:
    """Validate a finalised plan against the Plan contract (in place, canonical JSON form), then persist it
    (OLTP + OLAP + JSON/Markdown export) via the plan repository."""
    validated = contract(Plan, plan)
    plan.clear()
    plan.update(validated)
    plans.save(plan, plan_markdown(plan))


def export_all() -> int:
    """Re-export every stored plan version to runtime/outputs/plans (B5). DVC clears a stage's outputs before
    re-running it; with idempotent generation an unchanged plan is not re-published, so the export must come
    from the OLTP system of record."""
    versions = plans.all_versions()
    for p in versions:
        plans.export(p, plan_markdown(p))
    return len(versions)


def run_batch() -> list[dict]:
    return [generate(key, trigger="batch") for key in lake.profile_keys()]
