"""Stage 2 - Quality gates: validate every Bronze record and route it to Silver (pass) or Quarantine (fail).

    checks.py        individual validation checks (pure)
    gate.py          THIS FILE: run the checks, decide pass / quarantine, persist via the lake layer
    silver.py        build the masked, pseudonymised Silver record (or the masked quarantine record)
    unstructured.py  parse + reconcile free text (runs on already-masked text)
"""

from __future__ import annotations

from skillpath.core import log
from skillpath.domain.enums import Severity
from skillpath.domain.models import Schedule, SilverProfile, contract
from skillpath.pipeline.s2_quality_gates import checks, silver
from skillpath.stores import lake, oltp

STAGE = "quality_gates"


class StageError(RuntimeError):
    pass


def load_reference() -> dict:
    modules = lake.bronze_payload("catalogue", "modules")
    return {
        "modules": modules["modules"],
        "catalogue_version": modules["catalogue_version"],
        "rubrics": lake.bronze_payload("catalogue", "rubrics")["rubrics"],
        "sme": lake.bronze_payload("catalogue", "sme_directory")["sme_by_skill"],
        "jds": lake.bronze_payload("roles", "jds")["jds"],
        # every schedule feed in Bronze (hand-written + generated) merged by employee
        "capacity": {e["employee_id"]: e for env in lake.bronze_records("schedules")
                     for e in env["payload"].get("employees", [])},
        # everyone who may be NAMED in free text: HR staff directory + every employee in this batch
        "people": [p["name"] for p in lake.bronze_payload("catalogue", "people_directory")["people"]]
                  + [env["payload"].get("full_name") for env in lake.bronze_records("profiles")
                     if env["payload"].get("full_name")],
    }


def validate(rec: dict, ref: dict) -> list[dict]:
    issues = (checks.check_schema(rec) + checks.check_mandatory(rec) + checks.check_jd_version(rec, ref["jds"])
              + checks.check_skills_known(rec) + checks.check_feedback_conflict(rec) + checks.check_temporal(rec))
    if rec.get("employee_id"):
        issues += checks.check_schedule_feed(rec["employee_id"], ref["capacity"])
    return issues


def run() -> dict:
    ref = load_reference()

    cat_issues = checks.check_catalogue(ref["modules"], ref["rubrics"])
    if any(i["severity"] == Severity.CRITICAL for i in cat_issues):
        log.event(STAGE, "catalogue failed validation", level="ERROR", issues=cat_issues)
        raise StageError("catalogue invalid - all plans depend on it, stopping pipeline")
    for name in ("modules", "rubrics", "sme", "jds"):
        lake.write_reference(name, ref[name])
    lake.write_reference("catalogue_version", {"version": ref["catalogue_version"]})

    passed, quarantined, vault_rows = [], [], []
    for env in lake.bronze_records("profiles"):
        rec = env["payload"]
        rid = rec.get("record_id", env["ingest_id"])
        lineage = {"ingest_id": env["ingest_id"], "source_sha256": env["source_sha256"]}
        issues = validate(rec, ref)
        critical = [i for i in issues if i["severity"] == Severity.CRITICAL]

        if critical:
            lake.write_quarantine(rid, silver.build_quarantine_record(rec, rid, issues, lineage, ref["people"]))
            quarantined.append({"record_id": rid, "critical": [i["detail"] for i in critical]})
            log.event(STAGE, "QUARANTINE", level="WARN", record_id=rid, critical_issues=len(critical))
            log.audit("quarantine", actor="quality_gate", subject=rid, reasons=[i["check"] for i in critical])
            continue

        profile, vault = silver.build_profile(rec, ref["jds"], list(issues), lineage, ref["people"])
        vault_rows.append(vault)
        passed.append(profile)
        log.event(STAGE, "PASS", record_id=rid, employee_key=profile["employee_key"],
                  warnings=sum(1 for i in issues if i["severity"] == Severity.WARN))
        log.audit("pass", actor="quality_gate", subject=rid, employee_key=profile["employee_key"])

    # ad-hoc documents: masked, linked to the employee's pseudonym
    key_by_emp = {v["employee_id"]: v["employee_key"] for v in vault_rows}
    name_by_emp = {v["employee_id"]: v.get("full_name") for v in vault_rows}
    docs_by_key: dict[str, list[dict]] = {}
    for env in lake.bronze_records("adhoc"):
        meta, body = env["payload"]["meta"], env["payload"]["body"]
        emp = meta.get("employee_id")
        doc = silver.build_adhoc_doc(meta, body, key_by_emp.get(emp), name_by_emp.get(emp),
                                     {"ingest_id": env["ingest_id"], "source_sha256": env["source_sha256"]},
                                     ref["people"])
        lake.write_adhoc(doc)
        if doc["employee_key"]:
            docs_by_key.setdefault(doc["employee_key"], []).append(doc)

    for profile in passed:
        silver.attach_unstructured(profile, docs_by_key.get(profile["employee_key"], []), ref["jds"])
        lake.write_profile(contract(SilverProfile, profile))
    for emp_id, key in key_by_emp.items():
        lake.write_schedule(contract(Schedule, silver.build_schedule(key, ref["capacity"].get(emp_id))))

    report = {"passed": [p["record_id"] for p in passed], "quarantined": quarantined, "catalogue_issues": cat_issues}
    lake.write_gate_report(report)
    oltp.upsert_vault(vault_rows)  # direct identifiers go ONLY to the restricted vault
    log.event(STAGE, "gate complete", passed=len(passed), quarantined=len(quarantined))
    return report
