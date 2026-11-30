"""Leakage, skew and fairness safeguards."""

from __future__ import annotations

from copy import deepcopy
from datetime import date

from skillpath.core import settings


class LeakageError(RuntimeError):
    pass


def _d(v) -> date:
    return v if isinstance(v, date) else date.fromisoformat(str(v))


def point_in_time(profile: dict, as_of: str) -> tuple[dict, dict]:
    """Return a copy of the profile containing only information known at `as_of`.

    - evidence / appraisals dated after as_of are dropped
    - outcome labels (historical_outcomes) and committee inputs are removed entirely
    """
    cutoff = _d(as_of)
    p = deepcopy(profile)
    report = {"as_of": as_of, "dropped_future_evidence": 0, "dropped_future_appraisals": 0,
              "blocked_fields": []}
    ev = p.get("evidence", [])
    p["evidence"] = [e for e in ev if _d(e["date"]) <= cutoff]
    report["dropped_future_evidence"] = len(ev) - len(p["evidence"])
    ap = p.get("appraisals", [])
    p["appraisals"] = [a for a in ap if _d(a["date"]) <= cutoff]
    report["dropped_future_appraisals"] = len(ap) - len(p["appraisals"])
    for field in ("historical_outcomes", "restricted"):
        if p.pop(field, None):
            report["blocked_fields"].append(field)
    return p, report


def assert_no_forbidden(obj, path: str = "") -> None:
    """Raise if any forbidden (label / outcome) key or value-type survives into feature inputs."""
    forbidden = set(settings.feature_registry()["forbidden_inputs"])
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in forbidden or (k == "type" and v in forbidden):
                raise LeakageError(f"forbidden input '{k if k in forbidden else v}' at {path or '<root>'}")
            assert_no_forbidden(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            assert_no_forbidden(v, f"{path}[{i}]")


def skew_diff(offline: dict, online: dict) -> list[str]:
    keys = set(offline) | set(online)
    return sorted(k for k in keys if offline.get(k) != online.get(k))
