"""Shared API dependencies: write lock and (demo-grade) caller identity + authorisation."""

from __future__ import annotations

import threading
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException

from skillpath.governance import rbac

# The pipeline and event processing mutate shared stores; serialise writes within this process.
write_lock = threading.Lock()


@dataclass(frozen=True)
class Principal:
    role: str
    user: str | None = None


def principal(x_role: str | None = Header(default=None, description="Caller role (demo-grade, not authentication)"),
              x_user: str | None = Header(default=None, description="Caller employee id, for self-scoped roles")) -> Principal:
    if not x_role:
        raise HTTPException(401, "missing X-Role header (demo-grade role selection, not authentication)")
    if x_role not in rbac.roles():
        raise HTTPException(401, f"unknown role {x_role!r}")
    return Principal(x_role, x_user)


def check(p: Principal, permission: str, employee_id: str | None = None) -> None:
    try:
        rbac.authorize(p.role, permission, user=p.user, subject_employee_id=employee_id)
    except rbac.AccessDenied as exc:
        raise HTTPException(403, str(exc)) from exc


def require(permission: str):
    """Route dependency: the caller's role must hold `permission`."""
    def dep(p: Principal = Depends(principal)) -> Principal:
        check(p, permission)
        return p
    return dep


def require_for_employee(permission: str):
    """Route dependency for /employees/{employee_id}/...: permission + self-scope for roles like `employee`."""
    def dep(employee_id: str, p: Principal = Depends(principal)) -> Principal:
        check(p, permission, employee_id)
        return p
    return dep
