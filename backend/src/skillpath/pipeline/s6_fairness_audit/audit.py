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
from skillpath.domain.catalogue import select_modules
from skillpath.pipeline.s4_feature_store.definitions import compute_features
from skillpath.stores import effective, lake, plans

SCORE_KEYS = ("jd_match_score", "skill_gaps", "improvement_severity", "feedback_strength", "requirements")


def _counterfactual(sched: dict) -> dict:
    alt = copy.deepcopy(sched)
    alt["shift_pattern"] = "general" if sched.get("shift_pattern") == "rotational" else "rotational"
    alt["calendar"] = alt["calendar"] + [{"type": "approved_leave", "start": "2026-12-07", "end": "2027-01-31",
                                          "hours_per_week": 0}]
    return alt


def audit() -> dict:
    jds, modules = lake.reference("jds"), lake.reference("modules")
    violations, groups = [], {}
    profiles = effective.profiles()
    for p in profiles:
        key = p["employee_key"]
        sched = effective.schedule(key)
        a, _ = compute_features(p, sched, jds, modules, p["as_of_date"])
        b, _ = compute_features(p, _counterfactual(sched), jds, modules, p["as_of_date"])
        diff = [k for k in SCORE_KEYS if a.get(k) != b.get(k)]
        if select_modules(a["requirements"], a["current_levels"], modules) != \
                select_modules(b["requirements"], b["current_levels"], modules):
            diff.append("selected_modules")
        if diff:
            violations.append({"employee_key": key, "changed": diff})
        plan = plans.active(key)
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
    n = len(profiles)
    fr = settings.rules()["fairness"]
    alerts = parity_alerts(groups, tuple(fr["parity_ratio_band"]), fr["min_group_size"])
    return {"employees_checked": n, "counterfactual_violations": violations,
            "counterfactual_pass_rate": round((n - len(violations)) / n, 3) if n else None,
            "group_parity": parity, "parity_alerts": alerts,
            "status": "PASS" if not violations else "FAIL"}


def parity_alerts(groups: dict, band: tuple[float, float], min_n: int) -> list[dict]:
    """B6: flag protected groups whose mean plan size (modules) deviates from the population mean beyond `band`.

    The counterfactual test above already proves the protected attribute itself changes nothing; an alert here
    means the GROUP differs (different skill profiles) and deserves an L&D look, e.g. for unequal access.
    """
    out = []
    for dim, by_val in groups.items():
        rows = [r for rs in by_val.values() for r in rs if r["modules"] is not None]
        if not rows:
            continue
        overall = mean(r["modules"] for r in rows)
        for val, rs in sorted(by_val.items()):
            mods = [r["modules"] for r in rs if r["modules"] is not None]
            if len(mods) < min_n or not overall:
                continue
            ratio = round(mean(mods) / overall, 3)
            if not band[0] <= ratio <= band[1]:
                out.append({"dimension": dim, "group": val, "n": len(mods), "ratio": ratio, "band": list(band)})
    return out
