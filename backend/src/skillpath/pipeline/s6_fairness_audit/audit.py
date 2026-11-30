"""Fairness audit across ALL employees.

1. Counterfactual invariance (hard guarantee): flip shift pattern and add a long approved leave for every
   employee; fitment scores and selected modules must not change. Any violation fails the audit.
2. Group parity report (monitoring): mean scores / plan size per protected group (shift pattern, has leave).
   Differences here come from different skill profiles, not from the protected attribute (proved by 1),
   and are reported for the L&D partner to review.
"""

from __future__ import annotations

import copy
from statistics import mean

from skillpath.core import settings
from skillpath.core.io import read_json
from skillpath.pipeline.s4_feature_store.definitions import compute_features
from skillpath.domain.catalogue import select_modules
from skillpath.stores import oltp
from skillpath.pipeline.s3_storage.loader import reference, silver_profiles

SCORE_KEYS = ("jd_match_score", "skill_gaps", "improvement_severity", "feedback_strength", "requirements")


def _counterfactual(sched: dict) -> dict:
    alt = copy.deepcopy(sched)
    alt["shift_pattern"] = "general" if sched.get("shift_pattern") == "rotational" else "rotational"
    alt["calendar"] = alt["calendar"] + [{"type": "approved_leave", "start": "2026-12-07", "end": "2027-01-31",
                                          "hours_per_week": 0}]
    return alt


def audit() -> dict:
    jds, modules = reference("jds"), reference("modules")
    violations, groups = [], {}
    for p in silver_profiles():
        key = p["employee_key"]
        sched = read_json(settings.paths().silver / "schedules" / f"{key}.json")
        a, _ = compute_features(p, sched, jds, modules, p["as_of_date"])
        b, _ = compute_features(p, _counterfactual(sched), jds, modules, p["as_of_date"])
        diff = [k for k in SCORE_KEYS if a.get(k) != b.get(k)]
        if select_modules(a["requirements"], a["current_levels"], modules) != \
                select_modules(b["requirements"], b["current_levels"], modules):
            diff.append("selected_modules")
        if diff:
            violations.append({"employee_key": key, "changed": diff})
        plan = oltp.active_plan(key)
        has_leave = any(c["type"] == "approved_leave" for c in sched["calendar"])
        row = {"jd_match": a["jd_match_score"], "gap_points": a["total_gap_points"],
               "modules": len(plan["items"]) if plan else None}
        for dim, val in (("shift_pattern", sched.get("shift_pattern", "unknown")), ("has_leave", has_leave)):
            groups.setdefault(dim, {}).setdefault(str(val), []).append(row)

    parity = {}
    for dim, by_val in groups.items():
        parity[dim] = {v: {"n": len(rows),
                           "mean_jd_match": round(mean(r["jd_match"] for r in rows), 3),
                           "mean_gap_points": round(mean(r["gap_points"] for r in rows), 2),
                           "mean_modules": round(mean(r["modules"] for r in rows if r["modules"] is not None), 2)
                           if any(r["modules"] is not None for r in rows) else None}
                       for v, rows in sorted(by_val.items())}
    n = len(silver_profiles())
    return {"employees_checked": n, "counterfactual_violations": violations,
            "counterfactual_pass_rate": round((n - len(violations)) / n, 3) if n else None,
            "group_parity": parity, "status": "PASS" if not violations else "FAIL"}
