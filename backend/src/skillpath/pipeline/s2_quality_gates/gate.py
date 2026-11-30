"""Stage 2 - Quality gates: Bronze -> Silver (pass) or Quarantine (fail).

Also performs PII scrubbing, pseudonymisation and parsing of unstructured notes (after masking).
"""

from __future__ import annotations

from datetime import datetime, timezone

from skillpath.core import settings
from skillpath.core import log
from skillpath.core.io import read_json, write_json
from skillpath.pipeline.s2_quality_gates.unstructured import merge, parse_text
from skillpath.pipeline.s2_quality_gates import checks
from skillpath.governance.pii import DIRECT_IDENTIFIERS, mask_names, mask_obj, pseudonym

STAGE = "quality_gates"


class StageError(RuntimeError):
    pass


def _bronze(category: str) -> list[dict]:
    return [read_json(p) for p in sorted((settings.paths().bronze / category).glob("*.json"))]


def _payload(category: str, stem: str) -> dict:
    return read_json(settings.paths().bronze / category / f"{stem}.json")["payload"]


def load_reference() -> dict:
    return {
        "modules": _payload("catalogue", "modules")["modules"],
        "catalogue_version": _payload("catalogue", "modules")["catalogue_version"],
        "rubrics": _payload("catalogue", "rubrics")["rubrics"],
        "sme": _payload("catalogue", "sme_directory")["sme_by_skill"],
        "jds": _payload("roles", "jds")["jds"],
        "capacity": {e["employee_id"]: e for env in _bronze("schedules") for e in env["payload"].get("employees", [])},
    }


def current_jd(jds: list[dict], role_id: str) -> dict:
    return next(j for j in jds if j["role_id"] == role_id and j["status"] == "current")


def _baseline(rec: dict, jds: list[dict]) -> dict[str, int]:
    if rec["track"] == "poc_shift":
        return dict(rec["assignment"]["target_stack"])
    return dict(current_jd(jds, rec["target_role_id"])["required_skills"])


def _to_silver(rec: dict, ref: dict, flags: list[dict]) -> tuple[dict, dict]:
    """Build the pseudonymised Silver profile and the PII-vault row."""
    key = pseudonym(rec["employee_id"])
    vault = {"employee_key": key, "employee_id": rec["employee_id"],
             **{f: rec.get(f) for f in DIRECT_IDENTIFIERS}}
    body = {k: v for k, v in rec.items() if k not in DIRECT_IDENTIFIERS and k != "employee_id"}
    masked, hits = mask_obj(body)
    masked = mask_names(masked, rec.get("full_name"))  # regex PII first, then own-name tokens
    if hits:
        flags.append(checks.issue("pii_free_text", "FIXED", f"masked PII in {[h['path'] for h in hits]}"))

    track = rec["track"]
    jd_ver = rec.get("target_jd_version")
    if any(f["check"] == "jd_version" and f["severity"] == "WARN" for f in flags):
        jd_ver = current_jd(ref["jds"], rec["target_role_id"])["version"]

    if track == "onboarding":
        base_levels = masked["resume"]["skills"]
        evidence = [{**f, "source": "interview"} for f in masked["interview_feedback"]]
    elif track == "promotion":
        base_levels = masked["competency_assessment"]["skills"]
        evidence = [{**f, "source": "360"} for f in masked["feedback_360"]]
    else:
        base_levels = masked["current_stack"]
        evidence = []

    silver = {
        "employee_key": key,
        "record_id": rec["record_id"],
        "track": track,
        "as_of_date": rec["as_of_date"],
        "manager_id": rec.get("manager_id"),
        "mentor_id": rec.get("mentor_id"),
        "poc_manager_id": rec.get("poc_manager_id"),
        "current_role_id": rec.get("current_role_id"),
        "target_role_id": rec.get("target_role_id"),
        "target_jd_version": jd_ver,
        "base_levels": base_levels,
        "evidence": evidence,
        "appraisals": masked.get("appraisals", []),
        "assignment": masked.get("assignment"),
        "week1_notes": masked.get("week1_notes"),
        "restricted": {"promotion_committee_notes": masked.get("promotion_committee_notes")},
        "historical_outcomes": masked.get("historical_outcomes", []),
        "quality_flags": flags,
        "processed_at": datetime.now(timezone.utc).isoformat(),
    }
    return silver, vault


def run() -> dict:
    ref = load_reference()

    cat_issues = checks.check_catalogue(ref["modules"], ref["rubrics"])
    if any(i["severity"] == "CRITICAL" for i in cat_issues):
        log.event(STAGE, "catalogue failed validation", level="ERROR", issues=cat_issues)
        raise StageError("catalogue invalid - all plans depend on it, stopping pipeline")
    for name in ("modules", "rubrics", "sme", "jds"):
        write_json(settings.paths().silver / "reference" / f"{name}.json", ref[name])
    write_json(settings.paths().silver / "reference" / "catalogue_version.json", {"version": ref["catalogue_version"]})

    passed, quarantined, vault_rows = [], [], []
    for env in _bronze("profiles"):
        rec = env["payload"]
        rid = rec.get("record_id", env["ingest_id"])
        issues = (checks.check_schema(rec) + checks.check_mandatory(rec) + checks.check_jd_version(rec, ref["jds"])
                  + checks.check_skills_known(rec) + checks.check_feedback_conflict(rec) + checks.check_temporal(rec))
        if rec.get("employee_id"):
            issues += checks.check_schedule_feed(rec["employee_id"], ref["capacity"])
        critical = [i for i in issues if i["severity"] == "CRITICAL"]

        if critical:
            masked, hits = mask_obj(rec)  # never store raw PII, even in quarantine
            masked = mask_names(masked, rec.get("full_name"))
            for f in DIRECT_IDENTIFIERS:
                if f in masked:
                    masked[f] = f"[{f.upper()}_REDACTED]"
            if hits:
                issues.append(checks.issue("pii_free_text", "FIXED", f"masked PII in {[h['path'] for h in hits]}"))
            write_json(settings.paths().quarantine / f"{rid}.json", {
                "record_id": rid, "lineage": {"ingest_id": env["ingest_id"], "source_sha256": env["source_sha256"]},
                "status": "QUARANTINED", "routed_to": "ld_partner_review_queue",
                "issues": issues, "record_masked": masked,
                "quarantined_at": datetime.now(timezone.utc).isoformat()})
            quarantined.append({"record_id": rid, "critical": [i["detail"] for i in critical]})
            log.event(STAGE, "QUARANTINE", level="WARN", record_id=rid, critical_issues=len(critical))
            log.audit("quarantine", actor="quality_gate", subject=rid, reasons=[i["check"] for i in critical])
            continue

        silver, vault = _to_silver(rec, ref, [i for i in issues])
        silver["lineage"] = {"ingest_id": env["ingest_id"], "source_sha256": env["source_sha256"]}
        vault_rows.append(vault)
        passed.append(silver)
        log.event(STAGE, "PASS", record_id=rid, employee_key=silver["employee_key"],
                  warnings=sum(1 for i in issues if i["severity"] == "WARN"))
        log.audit("pass", actor="quality_gate", subject=rid, employee_key=silver["employee_key"])

    # ---- unstructured: Week-1 notes + adhoc documents (parsed AFTER masking) ----
    key_by_emp = {v["employee_id"]: v["employee_key"] for v in vault_rows}
    name_by_emp = {v["employee_id"]: v.get("full_name") for v in vault_rows}
    adhoc_by_key: dict[str, list[dict]] = {}
    for env in _bronze("adhoc"):
        meta, body = env["payload"]["meta"], env["payload"]["body"]
        masked_body, hits = mask_obj(body)
        masked_body = mask_names(masked_body, name_by_emp.get(meta.get("employee_id")))
        key = key_by_emp.get(meta.get("employee_id"))
        doc = {"doc_id": meta["doc_id"], "doc_type": meta["doc_type"], "date": str(meta.get("date")),
               "employee_key": key, "author_role": meta.get("author_role"), "text": masked_body,
               "pii_masked": [h["types"] for h in hits],
               "lineage": {"ingest_id": env["ingest_id"], "source_sha256": env["source_sha256"]}}
        write_json(settings.paths().silver / "adhoc" / f"{meta['doc_id']}.json", doc)
        if key:
            adhoc_by_key.setdefault(key, []).append(doc)

    for s in passed:
        baseline = _baseline({"track": s["track"], "assignment": s["assignment"],
                              "target_role_id": s["target_role_id"]}, ref["jds"])
        parts = []
        if s.get("week1_notes"):
            parts.append(parse_text(s["week1_notes"]["text"], "profile.week1_notes", s["record_id"], baseline))
        if s.get("assignment", {}) and s["assignment"].get("brief_text"):
            parts.append(parse_text(s["assignment"]["brief_text"], "assignment.brief_text", s["record_id"], baseline))
        for doc in adhoc_by_key.get(s["employee_key"], []):
            parts.append(parse_text(doc["text"], f"adhoc:{doc['doc_id']}", doc["doc_id"], baseline))
        s["unstructured"] = merge(*parts) if parts else {"confirmed": [], "unsaid": []}
        write_json(settings.paths().silver / "profiles" / f"{s['employee_key']}.json", s)

    # ---- schedules -> silver (keyed by pseudonym, with fallback) ----
    fallback = settings.rules()["quality_gates"]["missing_schedule_fallback_hours"]
    for emp_id, key in key_by_emp.items():
        cap = ref["capacity"].get(emp_id)
        sched = ({"employee_key": key, "baseline_learning_hours_per_week": cap["baseline_learning_hours_per_week"],
                  "shift_pattern": cap["shift_pattern"], "calendar": cap["calendar"], "fallback": False}
                 if cap else
                 {"employee_key": key, "baseline_learning_hours_per_week": fallback, "shift_pattern": "unknown",
                  "calendar": [], "fallback": True})
        write_json(settings.paths().silver / "schedules" / f"{key}.json", sched)

    report = {"passed": [p["record_id"] for p in passed], "quarantined": quarantined,
              "catalogue_issues": cat_issues}
    write_json(settings.paths().silver / "_gate_report.json", report)
    from skillpath.stores import oltp
    oltp.upsert_vault(vault_rows)  # direct identifiers go ONLY to the restricted vault
    log.event(STAGE, "gate complete", passed=len(passed), quarantined=len(quarantined))
    return report
