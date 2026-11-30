"""Role-based field visibility (DPDP purpose limitation)."""

from __future__ import annotations

from copy import deepcopy

from skillpath.core import settings


def view(record: dict, role: str) -> dict:
    """Return a copy of `record` containing only what `role` may see."""
    policy = settings.rbac_policy()
    if role not in policy["roles"]:
        raise PermissionError(f"unknown role {role!r}")
    allowed_classes = set(policy["roles"][role]["can_view"])
    restricted: dict[str, str] = {}
    for cls, fields in policy["data_classes"].items():
        for f in fields:
            restricted[f] = cls
    out = {}
    for k, v in record.items():
        cls = restricted.get(k)
        if cls is None or cls in allowed_classes:
            out[k] = deepcopy(v)
        else:
            out[k] = f"<redacted:{cls}>"
    cal_rule = policy["roles"][role]["calendar"]
    if "calendar" in record and cal_rule == "own_only":  # the data principal sees their own calendar
        out["calendar"] = deepcopy(record["calendar"])
    elif "calendar" in record and cal_rule == "busy_free_only":
        out["calendar"] = [{"start": c["start"], "end": c["end"], "status": "busy"} for c in record["calendar"]]
    elif "calendar" in record and cal_rule == "none":
        out["calendar"] = "<redacted:calendar_details>"
    return out
