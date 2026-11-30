"""Stage 4 - Unified feature store.

Offline store: DuckDB `feature_values_offline` (point-in-time, versioned, used for backtests/analytics).
Online store:  SQLite `online_features` (latest values for low-latency plan generation).
Both are written from ONE call to compute_features(); `skew_check` proves they agree.
"""

from __future__ import annotations

from skillpath.core import log, settings
from skillpath.pipeline.s4_feature_store.definitions import compute_features
from skillpath.pipeline.s4_feature_store.guards import skew_diff
from skillpath.stores import effective, lake, olap, oltp

STAGE = "feature_store"


def schedule_for(employee_key: str) -> dict:
    return effective.schedule(employee_key)


def registry_version() -> str:
    return settings.feature_registry()["registry_version"]


def materialize() -> dict:
    jds, modules = lake.reference("jds"), lake.reference("modules")
    version = registry_version()
    out = {"entities": 0, "skew_mismatches": {}, "guard_reports": {}}
    for p in effective.profiles():
        feats, guard = compute_features(p, schedule_for(p["employee_key"]), jds, modules, p["as_of_date"])
        olap.write_offline_features(p["employee_key"], feats, p["as_of_date"], version, log.run_id())
        oltp.write_online_features(p["employee_key"], feats, p["as_of_date"], version)
        lake.write_features({"employee_key": p["employee_key"], "as_of": p["as_of_date"], "feature_version": version,
                             "features": feats, "guard_report": guard})
        mism = skew_check(p["employee_key"], p["as_of_date"])
        out["entities"] += 1
        out["guard_reports"][p["employee_key"]] = guard
        if mism:
            out["skew_mismatches"][p["employee_key"]] = mism
        log.event(STAGE, "features materialised", employee_key=p["employee_key"], track=p["track"],
                  jd_match=feats["jd_match_score"], gap_points=feats["total_gap_points"],
                  blocked=",".join(guard["blocked_fields"]) or "-", skew="none" if not mism else mism)
    return out


def skew_check(employee_key: str, as_of: str) -> list[str]:
    return skew_diff(olap.read_offline_features(employee_key, as_of, registry_version()),
                     oltp.read_online_features(employee_key))


def online_features(employee_key: str) -> dict:
    """On-demand retrieval for plan generation (falls back to recompute with the same code)."""
    feats = oltp.read_online_features(employee_key)
    if feats:
        return feats
    p = effective.profile(employee_key)
    feats, _ = compute_features(p, schedule_for(employee_key), lake.reference("jds"), lake.reference("modules"), p["as_of_date"])
    oltp.write_online_features(employee_key, feats, p["as_of_date"], registry_version())
    return feats
