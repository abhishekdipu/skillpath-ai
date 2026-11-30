"""Shared feature logic. Called by BOTH the offline batch materialiser and the online path.

Fitment features use only skill/evidence data. Capacity features use only schedule data.
Protected attributes (shift pattern, leave) can therefore never influence fitment scores or
module selection - they only move dates (see tests/test_fairness.py).
"""

from __future__ import annotations

from datetime import date, timedelta
from statistics import mean

from skillpath.pipeline.s4_feature_store.guards import assert_no_forbidden, point_in_time
from skillpath.domain.catalogue import prerequisite_depth, select_modules


def current_levels(p: dict) -> dict[str, int]:
    """Self-declared / assessed base levels, overridden by point-in-time evidence (interview, 360)."""
    levels = dict(p["base_levels"])
    by_skill: dict[str, list[int]] = {}
    for e in p["evidence"]:
        by_skill.setdefault(e["skill"], []).append(e["rating"])
    for s, ratings in by_skill.items():
        levels[s] = round(mean(ratings))
    return levels


def formal_baseline(p: dict, jds: list[dict]) -> dict[str, int]:
    if p["track"] == "poc_shift":
        return dict(p["assignment"]["target_stack"])
    jd = next(j for j in jds if j["role_id"] == p["target_role_id"] and j["version"] == p["target_jd_version"])
    return dict(jd["required_skills"])


def requirements(p: dict, jds: list[dict]) -> tuple[dict[str, int], dict[str, str]]:
    """Formal baseline + unsaid requirements + confirmed upgrades. Returns (levels, source per skill)."""
    req = formal_baseline(p, jds)
    src = {s: "formal" for s in req}
    for c in p["unstructured"]["confirmed"]:
        if c["level"] > req.get(c["skill"], 0):
            req[c["skill"]] = c["level"]
            src[c["skill"]] = "formal+raised_by_notes"
    for u in p["unstructured"]["unsaid"]:
        req[u["skill"]] = max(req.get(u["skill"], 0), u["level"])
        src[u["skill"]] = "unsaid"
    return req, src


def compute_fitment(profile: dict, jds: list[dict], modules: list[dict], as_of: str) -> tuple[dict, dict]:
    p, guard = point_in_time(profile, as_of)
    assert_no_forbidden(p)
    levels = current_levels(p)
    baseline = formal_baseline(p, jds)
    req, src = requirements(p, jds)

    def match(target: dict[str, int]) -> float:
        need = sum(target.values())
        return round(sum(min(levels.get(s, 0), n) for s, n in target.items()) / need, 4) if need else 1.0

    gaps = {s: n - levels.get(s, 0) for s, n in sorted(req.items()) if n > levels.get(s, 0)}
    sel = select_modules(req, levels, modules)
    sel_ids = [m for m in sel if not m.startswith("_")]
    hours = sum(m["hours"] for m in modules if m["module_id"] in sel_ids)
    ratings = [e["rating"] for e in p["evidence"]]

    f = {
        "current_levels": dict(sorted(levels.items())),
        "requirements": dict(sorted(req.items())),
        "requirement_source": dict(sorted(src.items())),
        "jd_match_score": match(baseline),
        "skill_gaps": gaps,
        "total_gap_points": sum(gaps.values()),
        "feedback_strength": round(mean(ratings) / 5, 4) if ratings else None,
        "improvement_severity": round(mean(g / req[s] for s, g in gaps.items()), 4) if gaps else 0.0,
        "unsaid_skills": sorted(u["skill"] for u in p["unstructured"]["unsaid"]),
        "unsaid_delta_count": len(p["unstructured"]["unsaid"]),
        "estimated_training_hours": float(hours),
        "prerequisite_depth": prerequisite_depth(sel_ids, modules),
        "uncovered_skills": sel.get("_uncovered", {}).get("skills", []),
    }
    if p["track"] == "promotion":
        f["promotion_readiness_gap"] = round(1 - f["jd_match_score"], 4)
        aps = sorted(p["appraisals"], key=lambda a: a["date"])
        f["appraisal_trend"] = round(aps[-1]["rating"] - aps[0]["rating"], 2) if len(aps) > 1 else 0.0
    if p["track"] == "poc_shift":
        f["stack_delta"] = {s: n - levels.get(s, 0) for s, n in sorted(baseline.items()) if n > levels.get(s, 0)}
    return f, guard


def compute_capacity(schedule: dict, as_of: str, fitment: dict, profile: dict) -> dict:
    start = date.fromisoformat(as_of)
    horizon = start + timedelta(weeks=12)
    windows = [c for c in schedule["calendar"]
               if date.fromisoformat(c["start"]) <= horizon and date.fromisoformat(c["end"]) >= start]
    weekly = float(schedule["baseline_learning_hours_per_week"])
    f = {"weekly_available_hours": weekly, "high_load_windows": windows,
         "capacity_fallback_used": schedule.get("fallback", False)}
    if profile["track"] == "poc_shift":
        deadline = date.fromisoformat(profile["assignment"]["deadline"])
        weeks = max((deadline - start).days / 7, 0.1)
        f["ramp_urgency"] = round(fitment["estimated_training_hours"] / (weekly * weeks), 3)
    return f


def compute_features(profile: dict, schedule: dict, jds: list[dict], modules: list[dict], as_of: str) -> tuple[dict, dict]:
    fit, guard = compute_fitment(profile, jds, modules, as_of)
    cap = compute_capacity(schedule, as_of, fit, profile)
    return {**fit, **cap}, guard
