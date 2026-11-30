"""Individual validation checks. Each returns a list of Issue dicts.

Severity semantics:
  CRITICAL -> record is quarantined (never reaches features/plans)
  WARN     -> record passes with a flag and a documented fallback
  FIXED    -> issue auto-remediated (e.g. PII masked); recorded for audit
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date

from pydantic import ValidationError

from skillpath.core import settings
from skillpath.common.taxonomy import skill_ids
from skillpath.quality_gates.models import Profile, level_range_errors


def issue(check: str, severity: str, detail: str, fallback: str | None = None) -> dict:
    d = {"check": check, "severity": severity, "detail": detail}
    if fallback:
        d["fallback"] = fallback
    return d


def check_schema(rec: dict) -> list[dict]:
    out = []
    try:
        Profile.model_validate(rec)
    except ValidationError as exc:
        for err in exc.errors():
            loc = ".".join(str(x) for x in err["loc"])
            out.append(issue("schema", "CRITICAL", f"{loc}: {err['msg']}"))
    for where, skills in (("resume.skills", (rec.get("resume") or {}).get("skills")),
                          ("competency_assessment.skills", (rec.get("competency_assessment") or {}).get("skills")),
                          ("current_stack", rec.get("current_stack"))):
        out += [issue("schema", "CRITICAL", e) for e in level_range_errors(skills, where)]
    return out


def check_mandatory(rec: dict) -> list[dict]:
    req = settings.rules()["quality_gates"]["mandatory_fields"]
    fields = req["common"] + req.get(rec.get("track", ""), [])
    return [issue("mandatory_fields", "CRITICAL", f"missing mandatory field '{f}'")
            for f in fields if rec.get(f) in (None, "", [], {})]


def check_jd_version(rec: dict, jds: list[dict]) -> list[dict]:
    role = rec.get("target_role_id")
    ver = rec.get("target_jd_version")
    if not role or not ver:
        return []  # absence is reported by check_mandatory
    versions = [j for j in jds if j["role_id"] == role]
    if not versions:
        return [issue("jd_version", "CRITICAL", f"unknown role {role}")]
    match = [j for j in versions if j["version"] == ver]
    if not match:
        return [issue("jd_version", "CRITICAL", f"{role} has no version {ver}")]
    if match[0]["status"] != "current":
        current = next(j["version"] for j in versions if j["status"] == "current")
        return [issue("jd_version", "WARN", f"{role} {ver} is superseded",
                      fallback=f"re-pinned to current version {current}; manager confirmation required")]
    return []


def check_skills_known(rec: dict) -> list[dict]:
    known = skill_ids()
    found = set()
    for src in ((rec.get("resume") or {}).get("skills"), (rec.get("competency_assessment") or {}).get("skills"),
                rec.get("current_stack"), (rec.get("assignment") or {}).get("target_stack")):
        found |= set((src or {}).keys())
    for fb in (rec.get("interview_feedback") or []) + (rec.get("feedback_360") or []):
        found.add(fb.get("skill"))
    unknown = sorted(s for s in found if s and s not in known)
    return [issue("taxonomy", "WARN", f"unknown skill ids {unknown}", fallback="ignored for scoring; flagged for taxonomy review")] if unknown else []


def check_feedback_conflict(rec: dict) -> list[dict]:
    spread_limit = settings.rules()["quality_gates"]["feedback_conflict_spread"]
    by_skill: dict[str, list[int]] = defaultdict(list)
    for fb in (rec.get("interview_feedback") or []) + (rec.get("feedback_360") or []):
        if isinstance(fb.get("rating"), int):
            by_skill[fb["skill"]].append(fb["rating"])
    out = []
    for skill, ratings in by_skill.items():
        if len(ratings) > 1 and max(ratings) - min(ratings) >= spread_limit:
            out.append(issue("feedback_conflict", "CRITICAL",
                             f"ratings for '{skill}' conflict sharply: {ratings}",
                             fallback="routed to L&D partner for reviewer calibration"))
    return out


def _d(v) -> date | None:
    try:
        return date.fromisoformat(v) if isinstance(v, str) else None
    except ValueError:
        return None


def check_temporal(rec: dict) -> list[dict]:
    out = []
    as_of, join = _d(rec.get("as_of_date")), _d(rec.get("join_date"))
    notes = _d((rec.get("week1_notes") or {}).get("date"))
    if rec.get("track") == "onboarding" and join and as_of and join > as_of:
        out.append(issue("temporal", "CRITICAL", f"join_date {join} is after as_of_date {as_of}"))
    if join and notes and notes < join:
        out.append(issue("temporal", "CRITICAL", f"week1_notes dated {notes} before join_date {join}"))
    asg = rec.get("assignment") or {}
    s, dl = _d(asg.get("start_date")), _d(asg.get("deadline"))
    if s and dl and dl <= s:
        out.append(issue("temporal", "CRITICAL", f"assignment deadline {dl} not after start {s}"))
    return out


def check_schedule_feed(employee_id: str, capacity_by_emp: dict) -> list[dict]:
    if employee_id in capacity_by_emp:
        return []
    hrs = settings.rules()["quality_gates"]["missing_schedule_fallback_hours"]
    return [issue("schedule_feed", "WARN", "no HRMS capacity feed for employee",
                  fallback=f"conservative default of {hrs} h/week; manager asked to confirm")]


def check_catalogue(modules: list[dict], rubrics: list[dict]) -> list[dict]:
    out = []
    ids = {m["module_id"] for m in modules}
    rub = {r["rubric_id"]: r for r in rubrics}
    known = skill_ids()
    for m in modules:
        for p in m["prerequisites"]:
            if p not in ids:
                out.append(issue("catalogue", "CRITICAL", f"{m['module_id']} prerequisite {p} does not exist"))
        if m["rubric_id"] not in rub:
            out.append(issue("catalogue", "CRITICAL", f"{m['module_id']} rubric {m['rubric_id']} missing"))
        for s in m["skills"]:
            if s not in known:
                out.append(issue("catalogue", "CRITICAL", f"{m['module_id']} teaches unknown skill {s}"))
    for r in rubrics:
        total = round(sum(c["weight"] for c in r["criteria"]), 6)
        if total != 1.0:
            out.append(issue("catalogue", "CRITICAL", f"rubric {r['rubric_id']} weights sum to {total}"))
    # cycle detection (DFS)
    graph = {m["module_id"]: m["prerequisites"] for m in modules}
    state: dict[str, int] = {}

    def dfs(n: str) -> bool:
        state[n] = 1
        for p in graph.get(n, []):
            if state.get(p) == 1 or (state.get(p) is None and p in graph and dfs(p)):
                return True
        state[n] = 2
        return False

    for n in graph:
        if state.get(n) is None and dfs(n):
            out.append(issue("catalogue", "CRITICAL", f"prerequisite cycle involving {n}"))
            break
    return out
