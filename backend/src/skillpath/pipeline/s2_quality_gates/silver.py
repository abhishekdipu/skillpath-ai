"""Bronze -> Silver refinement: PII masking, pseudonymisation, normalisation, unstructured reconciliation.

Pure builders (no I/O). The gate decides WHETHER a record is promoted; this module decides WHAT the promoted
(or quarantined) record looks like. Raw PII never leaves this module except into the vault row.
"""

from __future__ import annotations

from skillpath.core import settings
from skillpath.domain import catalogue
from skillpath.domain.enums import Severity, Track
from skillpath.governance.pii import DIRECT_IDENTIFIERS, mask_names, mask_obj, mask_people, pseudonym
from skillpath.pipeline.s2_quality_gates.checks import issue
from skillpath.pipeline.s2_quality_gates.unstructured import merge, parse_text


def _mask(obj, full_name: str | None, people: list[str] | None = None):
    """Regex PII first (emails, phones, Aadhaar, PAN), then the data principal's own name ([NAME_MASKED]),
    then any other known person ([PERSON_MASKED]: staff directory + every employee in the batch)."""
    masked, hits = mask_obj(obj)
    masked = mask_names(masked, full_name)
    others = [n for n in (people or []) if n and n != full_name]
    return mask_people(masked, others), hits


def build_profile(rec: dict, jds: list[dict], flags: list[dict], lineage: dict,
                  people: list[str] | None = None) -> tuple[dict, dict]:
    """Return (silver_profile, vault_row). Direct identifiers go ONLY to the vault row."""
    key = pseudonym(rec["employee_id"])
    vault = {"employee_key": key, "employee_id": rec["employee_id"], **{f: rec.get(f) for f in DIRECT_IDENTIFIERS}}
    body = {k: v for k, v in rec.items() if k not in DIRECT_IDENTIFIERS and k != "employee_id"}
    masked, hits = _mask(body, rec.get("full_name"), people)
    if hits:
        flags.append(issue("pii_free_text", Severity.FIXED, f"masked PII in {[h['path'] for h in hits]}"))

    jd_ver = rec.get("target_jd_version")
    if any(f["check"] == "jd_version" and f["severity"] == Severity.WARN for f in flags):
        jd_ver = catalogue.current_jd(jds, rec["target_role_id"])["version"]   # documented fallback: re-pin

    track = rec["track"]
    if track == Track.ONBOARDING:
        base_levels = masked["resume"]["skills"]
        evidence = [{**f, "source": "interview"} for f in masked["interview_feedback"]]
    elif track == Track.PROMOTION:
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
        "lineage": lineage,
    }
    return silver, vault


def build_quarantine_record(rec: dict, record_id: str, issues: list[dict], lineage: dict,
                            people: list[str] | None = None) -> dict:
    """Masked copy of a failed record + reasons. Raw PII is never stored, even in quarantine."""
    masked, hits = _mask(rec, rec.get("full_name"), people)
    for f in DIRECT_IDENTIFIERS:
        if f in masked:
            masked[f] = f"[{f.upper()}_REDACTED]"
    if hits:
        issues = issues + [issue("pii_free_text", Severity.FIXED, f"masked PII in {[h['path'] for h in hits]}")]
    return {"record_id": record_id, "lineage": lineage, "status": "QUARANTINED",
            "routed_to": "ld_partner_review_queue", "issues": issues, "record_masked": masked}


def build_adhoc_doc(meta: dict, body: str, employee_key: str | None, full_name: str | None, lineage: dict,
                    people: list[str] | None = None) -> dict:
    masked_body, hits = _mask(body, full_name, people)
    return {"doc_id": meta["doc_id"], "doc_type": meta["doc_type"], "date": str(meta.get("date")),
            "employee_key": employee_key, "author_role": meta.get("author_role"), "text": masked_body,
            "pii_masked": [h["types"] for h in hits], "lineage": lineage}


def attach_unstructured(profile: dict, docs: list[dict], jds: list[dict]) -> None:
    """Parse Week-1 notes, the assignment brief and linked ad-hoc docs (all already masked) and reconcile
    them against the formal baseline (JD or assignment target stack)."""
    baseline = catalogue.formal_baseline(profile["track"], jds, profile.get("target_role_id"),
                                         profile.get("target_jd_version"), profile.get("assignment"))
    parts = []
    if profile.get("week1_notes"):
        parts.append(parse_text(profile["week1_notes"]["text"], "profile.week1_notes", profile["record_id"], baseline))
    if (profile.get("assignment") or {}).get("brief_text"):
        parts.append(parse_text(profile["assignment"]["brief_text"], "assignment.brief_text", profile["record_id"], baseline))
    for doc in docs:
        parts.append(parse_text(doc["text"], f"adhoc:{doc['doc_id']}", doc["doc_id"], baseline))
    profile["unstructured"] = merge(*parts) if parts else {"confirmed": [], "unsaid": []}


def build_schedule(employee_key: str, feed_row: dict | None) -> dict:
    """Capacity calendar keyed by pseudonym; conservative fallback when the HRMS feed is missing."""
    if feed_row:
        return {"employee_key": employee_key, "baseline_learning_hours_per_week": feed_row["baseline_learning_hours_per_week"],
                "shift_pattern": feed_row["shift_pattern"], "calendar": feed_row["calendar"], "fallback": False}
    return {"employee_key": employee_key,
            "baseline_learning_hours_per_week": settings.rules()["quality_gates"]["missing_schedule_fallback_hours"],
            "shift_pattern": "unknown", "calendar": [], "fallback": True}
