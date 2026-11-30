"""Application services shared by the CLI and the HTTP API.

Interfaces call ONLY these functions (never stores or stages directly), so there is one implementation of
every query and command, and the UI never re-implements business rules.
"""

from __future__ import annotations

from skillpath.core import settings
from skillpath.core.io import read_json
from skillpath.domain.enums import CAPACITY_EVENTS, EVENT_LABELS, TRACK_LABELS, Severity
from skillpath.domain.taxonomy import taxonomy
from skillpath.governance.rbac import AccessDenied, view
from skillpath.stores import effective, lake, oltp, plans


class NotFound(LookupError):
    pass


# ---------------- identity ----------------
def key_for(employee_id: str) -> str:
    k = oltp.key_for_employee(employee_id)
    if not k:
        raise NotFound(f"{employee_id}: not found (quarantined or pipeline not run)")
    return k


# ---------------- metadata (single source of truth for the UI) ----------------
def meta() -> dict:
    tax = taxonomy()
    return {
        "tracks": [{"value": k, "label": v} for k, v in TRACK_LABELS.items()],
        "event_types": [{"value": k, "label": v, "kind": "capacity" if k in CAPACITY_EVENTS else "deadline"}
                        for k, v in EVENT_LABELS.items()],
        "skills": {sid: s["label"] for sid, s in tax["skills"].items()},
        "severities": [s.value for s in Severity],
        "roles": list(settings.rbac_policy()["roles"]),
        "showcase_employee_ids": settings.rules().get("demo", {}).get("showcase_employee_ids", []),
        "versions": {"rules": settings.rules()["rules_version"],
                     "features": settings.feature_registry()["registry_version"],
                     "rbac": settings.rbac_policy()["rbac_version"], "taxonomy": tax["taxonomy_version"]},
    }


# ---------------- runs ----------------
def latest_manifest() -> dict | None:
    runs = sorted(settings.paths().runs_out.glob("*/manifest.json"), key=lambda p: p.parent.name)
    return read_json(runs[-1]) if runs else None


# ---------------- quality ----------------
def quality_report() -> dict:
    report = lake.gate_report()
    if report is None:
        return {"passed": [], "quarantined": [], "catalogue_issues": []}
    passed = [{"record_id": p["record_id"], "employee_key": p["employee_key"], "track": p["track"], "status": "PASS",
               "issues": p["quality_flags"], "lineage": p.get("lineage")} for p in lake.profiles()]
    quarantined = [{**q, "status": "QUARANTINED"} for q in lake.quarantined()]
    return {"passed": passed, "quarantined": quarantined, "catalogue_issues": report.get("catalogue_issues", [])}


# ---------------- employees & plans ----------------
def employees() -> list[dict]:
    out = []
    for emp_id, key in oltp.vault_index():
        try:
            prof = lake.profile(key)
        except FileNotFoundError:
            continue
        plan = plans.active(key)
        out.append({
            "employee_id": emp_id, "employee_key": key, "track": prof["track"],
            "target": prof.get("target_role_id") or (prof.get("assignment") or {}).get("assignment_id"),
            "active_version": plan["version"] if plan else None, "status": plan["status"] if plan else None,
            "timeline_status": plan["timeline_status"]["status"] if plan else None,
            "final_checkpoint": plan["summary"]["final_checkpoint"] if plan else None,
        })
    return out


def plan_versions(employee_id: str) -> list[dict]:
    return plans.versions(key_for(employee_id))


def plan_markdown(employee_id: str, version: int) -> str:
    return plans.plan_markdown(key_for(employee_id), version)


def on_demand_plan(employee_id: str) -> dict:
    from skillpath.pipeline.s4_feature_store.store import materialize
    from skillpath.pipeline.s5_planning.generator import generate
    key = key_for(employee_id)
    materialize()
    return generate(key, trigger="on_demand")


def approve(employee_id: str, version: int, role: str, approver: str, decision: str, comment: str = "") -> dict:
    """Human-in-the-loop decision. Only the plan's designated approver role may approve or reject it."""
    key = key_for(employee_id)
    plan = next((p for p in plans.versions(key) if p["version"] == version), None)
    if plan is None:
        raise NotFound(f"PLAN-{key} has no version {version}")
    if role != plan["approval_required_from"]:
        raise AccessDenied(f"PLAN-{key} v{version} must be decided by {plan['approval_required_from']}, not {role}")
    oltp.record_approval(f"PLAN-{key}", version, role, approver, decision, comment)
    return {"plan_id": f"PLAN-{key}", "version": version, "decision": decision}


# ---------------- evaluation results (post-training feedback) ----------------
def record_evaluation(employee_id: str, module_id: str, role: str, reviewer_id: str, scores: dict[str, float],
                      comment: str = "", version: int | None = None) -> dict:
    from skillpath.pipeline.s8_evaluation_results.results import record
    return record(key_for(employee_id), module_id, role, reviewer_id, scores, comment, version)


def evaluations(employee_id: str) -> dict:
    from skillpath.pipeline.s8_evaluation_results.results import skill_lift
    return skill_lift(key_for(employee_id))


# ---------------- insights / features ----------------
def profile_insights(employee_id: str) -> dict:
    from skillpath.pipeline.s4_feature_store.store import skew_check
    k = key_for(employee_id)
    prof, snap = lake.profile(k), lake.features(k)
    return {"employee_key": k, "track": prof["track"], "unstructured": prof["unstructured"],
            "quality_flags": prof["quality_flags"], "features": snap["features"],
            "guard_report": snap["guard_report"], "feature_version": snap["feature_version"],
            "skew_mismatches": skew_check(k, snap["as_of"])}


def registry() -> dict:
    return settings.feature_registry()


def search(query: str, k: int = 5) -> list[dict]:
    from skillpath.stores.vector import VectorStore
    try:
        return VectorStore.load().search(query, k=k)
    except FileNotFoundError:
        return []


# ---------------- schedule events ----------------
def diffs(employee_id: str | None = None) -> list[dict]:
    return plans.diffs(key_for(employee_id) if employee_id else None)


def diff_markdown(diff: dict) -> str:
    return plans.diff_markdown(diff["plan_id"].removeprefix("PLAN-"), diff["from_version"], diff["to_version"])


def submit_event(event: dict) -> dict | None:
    """Process one schedule-change event. Returns the timeline diff, or None if already processed."""
    from skillpath.pipeline.s7_schedule_events.listener import process_event
    return process_event(event)


# ---------------- governance ----------------
def role_view(employee_id: str, role: str) -> dict:
    k = key_for(employee_id)
    prof, sched = lake.profile(k), effective.schedule(k)
    rec = {**oltp.pii_row(k), "employee_key": k, "track": prof["track"],
           "interview_feedback": prof["evidence"] if prof["track"] == "onboarding" else None,
           "feedback_360": prof["evidence"] if prof["track"] == "promotion" else None,
           "appraisals": prof["appraisals"] or None,
           "promotion_committee_notes": prof["restricted"].get("promotion_committee_notes"),
           "calendar": sched["calendar"], "plan": plans.active(k) and f"PLAN-{k} (active)"}
    return view({a: b for a, b in rec.items() if b is not None}, role)


def roles() -> list[str]:
    return list(settings.rbac_policy()["roles"])


def self_scoped_roles() -> list[str]:
    return settings.rbac_policy().get("self_scoped_roles", [])
