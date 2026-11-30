"""Read/query services shared by the CLI and the HTTP API (no business logic duplicated in the UI)."""

from __future__ import annotations

import json

from skillpath.core import settings
from skillpath.core.io import read_json
from skillpath.governance.rbac import view
from skillpath.stores import oltp


class NotFound(LookupError):
    pass


def key_for(employee_id: str) -> str:
    k = oltp.key_for_employee(employee_id)
    if not k:
        raise NotFound(f"{employee_id}: not found (quarantined or pipeline not run)")
    return k


def latest_manifest() -> dict | None:
    runs = sorted(settings.paths().runs_out.glob("*/manifest.json"), key=lambda p: p.parent.name)
    return read_json(runs[-1]) if runs else None


def quality_report() -> dict:
    path = settings.paths().silver / "_gate_report.json"
    if not path.exists():
        return {"passed": [], "quarantined": []}
    report = read_json(path)
    passed = []
    for p in sorted((settings.paths().silver / "profiles").glob("*.json")):
        prof = read_json(p)
        passed.append({"record_id": prof["record_id"], "employee_key": prof["employee_key"], "track": prof["track"],
                       "status": "PASS", "issues": prof["quality_flags"], "lineage": prof.get("lineage")})
    quarantined = [{**read_json(p), "status": "QUARANTINED"} for p in sorted(settings.paths().quarantine.glob("*.json"))]
    return {"passed": passed, "quarantined": quarantined, "catalogue_issues": report.get("catalogue_issues", [])}


def employees() -> list[dict]:
    out = []
    with oltp.connect() as con:
        rows = con.execute("SELECT employee_key, employee_id FROM pii_vault ORDER BY employee_id").fetchall()
    for r in rows:
        prof_path = settings.paths().silver / "profiles" / f"{r['employee_key']}.json"
        if not prof_path.exists():
            continue
        prof = read_json(prof_path)
        plan = oltp.active_plan(r["employee_key"])
        out.append({
            "employee_id": r["employee_id"], "employee_key": r["employee_key"], "track": prof["track"],
            "target": prof.get("target_role_id") or (prof.get("assignment") or {}).get("assignment_id"),
            "active_version": plan["version"] if plan else None, "status": plan["status"] if plan else None,
            "timeline_status": plan["timeline_status"]["status"] if plan else None,
            "final_checkpoint": plan["summary"]["final_checkpoint"] if plan else None,
        })
    return out


def plan_versions(employee_id: str) -> list[dict]:
    k = key_for(employee_id)
    with oltp.connect() as con:
        rows = con.execute("SELECT plan_json FROM plans WHERE employee_key=? ORDER BY version", (k,)).fetchall()
        active = con.execute("SELECT version FROM active_plan WHERE employee_key=?", (k,)).fetchone()
    plans = [json.loads(r["plan_json"]) for r in rows]
    for p in plans:
        p["is_active"] = bool(active and active["version"] == p["version"])
    return plans


def profile_insights(employee_id: str) -> dict:
    k = key_for(employee_id)
    prof = read_json(settings.paths().silver / "profiles" / f"{k}.json")
    feats = read_json(settings.paths().silver / "features" / f"{k}.json")
    from skillpath.pipeline.s4_feature_store.store import skew_check
    return {"employee_key": k, "track": prof["track"], "unstructured": prof["unstructured"],
            "quality_flags": prof["quality_flags"], "features": feats["features"],
            "guard_report": feats["guard_report"], "feature_version": feats["feature_version"],
            "skew_mismatches": skew_check(k, feats["as_of"])}


def diffs(employee_id: str | None = None) -> list[dict]:
    k = key_for(employee_id) if employee_id else None
    out = []
    for p in sorted(settings.paths().diffs_out.glob("*.json")):
        if k and not p.name.startswith(k):
            continue
        out.append(read_json(p))
    return out


def role_view(employee_id: str, role: str) -> dict:
    k = key_for(employee_id)
    prof = read_json(settings.paths().silver / "profiles" / f"{k}.json")
    sched = read_json(settings.paths().silver / "schedules" / f"{k}.json")
    with oltp.connect() as con:
        pii = dict(con.execute("SELECT full_name, email, phone FROM pii_vault WHERE employee_key=?", (k,)).fetchone())
    rec = {**pii, "employee_key": k, "track": prof["track"],
           "interview_feedback": prof["evidence"] if prof["track"] == "onboarding" else None,
           "feedback_360": prof["evidence"] if prof["track"] == "promotion" else None,
           "appraisals": prof["appraisals"] or None,
           "promotion_committee_notes": prof["restricted"].get("promotion_committee_notes"),
           "calendar": sched["calendar"], "plan": oltp.active_plan(k) and f"PLAN-{k} (active)"}
    return view({a: b for a, b in rec.items() if b is not None}, role)


def roles() -> list[str]:
    return list(settings.rbac_policy()["roles"])
