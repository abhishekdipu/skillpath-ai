"""Drift monitoring & continual-learning triggers."""

from __future__ import annotations

from statistics import mean

from skillpath.core import settings
from skillpath.core.io import read_json
from skillpath.domain.taxonomy import unknown_term_ratio
from skillpath.stores import lake, olap, plans


def snapshot() -> dict:
    feats, profiles, docs = lake.all_features(), lake.profiles(), lake.adhoc_docs()
    texts = [d["text"] for d in docs] + [p["week1_notes"]["text"] for p in profiles if p.get("week1_notes")]
    jds = lake.reference("jds")
    ev = olap.query("SELECT count(*), coalesce(avg(slip_days), 0) FROM schedule_events")[0]
    n_plans = olap.query("SELECT count(DISTINCT plan_id) FROM plan_history")[0][0] or 1
    return {
        "current_jd_versions": {j["role_id"]: j["version"] for j in jds if j["status"] == "current"},
        "mean_jd_match": round(mean(f["features"]["jd_match_score"] for f in feats), 4) if feats else None,
        "unknown_term_ratio": round(mean(unknown_term_ratio(t) for t in texts), 3) if texts else 0.0,
        "events_per_plan": round(ev[0] / n_plans, 3),
        "avg_plan_slip_days": round(float(ev[1]), 2),
        "team_slippage": team_slippage(profiles),
        "fairness_parity_alerts": _fairness_alerts(),
    }


def _fairness_alerts() -> list[dict]:
    p = settings.paths().governance_out / "fairness_report.json"
    return read_json(p).get("parity_alerts", []) if p.exists() else []


def team_slippage(profiles: list[dict]) -> dict:
    """D3: schedule-event load per reporting team (team = reporting manager)."""
    team_of = {p["employee_key"]: p.get("manager_id") or "unassigned" for p in profiles}
    stats: dict[str, dict] = {}
    for key, team in team_of.items():
        t = stats.setdefault(team, {"plans": 0, "events": 0, "slip_days": 0})
        if plans.active(key):
            t["plans"] += 1
    for key, slip in olap.query("SELECT employee_key, slip_days FROM schedule_events"):
        t = stats.setdefault(team_of.get(key, "unassigned"), {"plans": 0, "events": 0, "slip_days": 0})
        t["events"] += 1
        t["slip_days"] += slip or 0
    return {team: {"plans": t["plans"], "events": t["events"],
                   "events_per_plan": round(t["events"] / t["plans"], 3) if t["plans"] else None,
                   "avg_slip_days": round(t["slip_days"] / t["events"], 2) if t["events"] else 0.0}
            for team, t in sorted(stats.items())}


def overloaded_teams(team_stats: dict, th: dict) -> list[str]:
    return [team for team, t in team_stats.items()
            if t["plans"] >= th["team_min_plans"] and t["events_per_plan"] is not None
            and (t["events_per_plan"] > th["team_events_per_plan"] or t["avg_slip_days"] > th["team_avg_slip_days"])]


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
    teams = overloaded_teams(current.get("team_slippage", {}), th)
    if teams:
        triggers.append({"type": "chronic_team_overload", "detail": {t: current["team_slippage"][t] for t in teams},
                         "action": "flag to L&D: re-baseline learning capacity for these teams; review delivery load"})
    if current.get("fairness_parity_alerts"):
        triggers.append({"type": "fairness_parity", "detail": current["fairness_parity_alerts"],
                         "action": "L&D partner reviews group differences (counterfactual invariance still holds)"})
    return triggers
