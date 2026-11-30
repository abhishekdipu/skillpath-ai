"""Role-based access control (DPDP purpose limitation & data minimisation).

* `view(record, role)`      field-level visibility: redact the data classes a role may not see
* `authorize(role, perm)`   action-level access for the API (policy in config/rbac.yaml -> api_access)
"""

from __future__ import annotations

from copy import deepcopy

from skillpath.core import settings


class UnknownRole(PermissionError):
    pass


class AccessDenied(PermissionError):
    pass


def roles() -> list[str]:
    return list(settings.rbac_policy()["roles"])


def allowed(role: str, permission: str) -> bool:
    return role in settings.rbac_policy()["api_access"].get(permission, [])


def authorize(role: str, permission: str, *, user: str | None = None, subject_employee_id: str | None = None) -> None:
    """Raise unless `role` may perform `permission` (on `subject_employee_id`, for self-scoped roles)."""
    policy = settings.rbac_policy()
    if role not in policy["roles"]:
        raise UnknownRole(f"unknown role {role!r}")
    if permission not in policy["api_access"]:
        raise AccessDenied(f"unknown permission {permission!r}")
    if not allowed(role, permission):
        raise AccessDenied(f"role {role!r} may not {permission}")
    if role in policy.get("self_scoped_roles", []) and subject_employee_id is not None and user != subject_employee_id:
        raise AccessDenied(f"role {role!r} may only access its own records")


def view(record: dict, role: str) -> dict:
    """Return a copy of `record` containing only what `role` may see."""
    policy = settings.rbac_policy()
    if role not in policy["roles"]:
        raise UnknownRole(f"unknown role {role!r}")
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
