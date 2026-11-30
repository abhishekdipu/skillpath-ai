"""Employees: plans (all versions), on-demand regeneration, insights, RBAC view-as, approvals."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from skillpath.domain.models import ApprovalResult, EmployeeSummary, EvaluationResult, Insights, Plan, SkillLift
from skillpath.governance import rbac
from skillpath.governance.rbac import AccessDenied
from skillpath.interfaces import services
from skillpath.interfaces.api.deps import Principal, require, require_for_employee, write_lock
from skillpath.interfaces.api.schemas import ApprovalRequest, EvaluationRequest

router = APIRouter(prefix="/api/employees", tags=["employees"])


@router.get("", response_model=list[EmployeeSummary])
def employees(p: Principal = Depends(require("employees.list"))):
    rows = services.employees()
    if p.role in services.self_scoped_roles():
        rows = [r for r in rows if r["employee_id"] == p.user]
    return rows


@router.get("/{employee_id}/plans", response_model=list[Plan])
def plans(employee_id: str, _: Principal = Depends(require_for_employee("plans.read"))):
    return services.plan_versions(employee_id)


@router.post("/{employee_id}/plan", response_model=Plan)
def on_demand_plan(employee_id: str, _: Principal = Depends(require_for_employee("plans.regenerate"))):
    """On-demand mode: regenerate the plan for one employee now (idempotent if nothing changed)."""
    with write_lock:
        return services.on_demand_plan(employee_id)


@router.get("/{employee_id}/insights", response_model=Insights)
def insights(employee_id: str, _: Principal = Depends(require_for_employee("insights.read"))):
    return services.profile_insights(employee_id)


@router.get("/{employee_id}/view", response_model=dict[str, Any])
def role_view(employee_id: str, role: str, _: Principal = Depends(require("rbac.view_as"))):
    """Governance demo: show the record as `role` would see it."""
    if role not in rbac.roles():
        raise HTTPException(400, f"unknown role {role!r}")
    return services.role_view(employee_id, role)


@router.post("/{employee_id}/approvals", response_model=ApprovalResult)
def approve(employee_id: str, req: ApprovalRequest, p: Principal = Depends(require_for_employee("approvals.submit"))):
    """Human-in-the-loop decision by the caller's role (must be the plan's designated approver)."""
    try:
        with write_lock:
            return services.approve(employee_id, req.version, p.role, req.approver, req.decision, req.comment)
    except AccessDenied as exc:
        raise HTTPException(403, str(exc)) from exc


@router.post("/{employee_id}/evaluations", response_model=EvaluationResult)
def record_evaluation(employee_id: str, req: EvaluationRequest,
                      p: Principal = Depends(require_for_employee("evaluations.submit"))):
    """Post-training feedback: a designated reviewer records rubric scores for one module."""
    from skillpath.pipeline.s8_evaluation_results.results import EvaluationError
    try:
        with write_lock:
            return services.record_evaluation(employee_id, req.module_id, p.role, req.reviewer_id, req.scores,
                                              req.comment, req.version)
    except AccessDenied as exc:
        raise HTTPException(403, str(exc)) from exc
    except EvaluationError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/{employee_id}/evaluations", response_model=SkillLift)
def evaluations(employee_id: str, _: Principal = Depends(require_for_employee("evaluations.read"))):
    return services.evaluations(employee_id)
