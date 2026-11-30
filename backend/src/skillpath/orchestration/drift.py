"""Drift monitoring & continual-learning triggers."""

from __future__ import annotations

from statistics import mean

from skillpath.core import settings
from skillpath.common.io import read_json
from skillpath.common.taxonomy import unknown_term_ratio
from skillpath.storage import olap


def snapshot() -> dict:
    feats = [read_json(p) for p in sorted((settings.paths().silver / "features").glob("*.json"))]
    profiles = [read_json(p) for p in sorted((settings.paths().silver / "profiles").glob("*.json"))]
    docs = [read_json(p) for p in sorted((settings.paths().silver / "adhoc").glob("*.json"))]
    texts = [d["text"] for d in docs] + [p["week1_notes"]["text"] for p in profiles if p.get("week1_notes")]
    jds = read_json(settings.paths().silver / "reference" / "jds.json")
    ev = olap.query("SELECT count(*), coalesce(avg(slip_days), 0) FROM schedule_events")[0]
    n_plans = olap.query("SELECT count(DISTINCT plan_id) FROM plan_history")[0][0] or 1
    return {
        "current_jd_versions": {j["role_id"]: j["version"] for j in jds if j["status"] == "current"},
        "mean_jd_match": round(mean(f["features"]["jd_match_score"] for f in feats), 4) if feats else None,
        "unknown_term_ratio": round(mean(unknown_term_ratio(t) for t in texts), 3) if texts else 0.0,
        "events_per_plan": round(ev[0] / n_plans, 3),
        "avg_plan_slip_days": round(float(ev[1]), 2),
    }


def evaluate(current: dict, previous: dict | None) -> list[dict]:
    th = settings.rules()["drift"]
    triggers = []
    if previous:
        changed = {r: (previous["current_jd_versions"].get(r), v) for r, v in current["current_jd_versions"].items()
                   if previous["current_jd_versions"].get(r) != v}
        if changed:
            triggers.append({"type": "jd_evolution", "detail": changed,
                             "action": "re-run gap features for affected roles; L&D partner reviews plans"})
        if previous.get("mean_jd_match") is not None and current["mean_jd_match"] is not None and \
                abs(current["mean_jd_match"] - previous["mean_jd_match"]) > th["mean_jd_match_shift"]:
            triggers.append({"type": "feature_distribution_shift", "detail": [previous["mean_jd_match"], current["mean_jd_match"]],
                             "action": "inspect upstream data; recalibrate scoring rules"})
    if current["unknown_term_ratio"] > th["unknown_term_ratio"]:
        triggers.append({"type": "new_tech_terms", "detail": current["unknown_term_ratio"],
                         "action": "extend skill taxonomy / catalogue (new stacks or PoCs appearing)"})
    if current["avg_plan_slip_days"] > th["avg_plan_slip_days"] or current["events_per_plan"] > th["events_per_plan"]:
        triggers.append({"type": "recurring_schedule_slippage",
                         "detail": {"avg_slip_days": current["avg_plan_slip_days"], "events_per_plan": current["events_per_plan"]},
                         "action": "lower default capacity assumptions; flag teams with chronic overload to L&D"})
    return triggers
