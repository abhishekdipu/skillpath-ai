"""Employees: plans (all versions), on-demand regeneration, insights, RBAC view, approvals."""

from typing import Any

from fastapi import APIRouter

from skillpath.domain.models import ApprovalResult, EmployeeSummary, Insights, Plan
from skillpath.interfaces import services
from skillpath.interfaces.api.deps import write_lock
from skillpath.interfaces.api.schemas import ApprovalRequest

router = APIRouter(prefix="/api/employees", tags=["employees"])


@router.get("", response_model=list[EmployeeSummary])
def employees():
    return services.employees()


@router.get("/{employee_id}/plans", response_model=list[Plan])
def plans(employee_id: str):
    return services.plan_versions(employee_id)


@router.post("/{employee_id}/plan", response_model=Plan)
def on_demand_plan(employee_id: str):
    """On-demand mode: regenerate the plan for one employee now."""
    with write_lock:
        return services.on_demand_plan(employee_id)


@router.get("/{employee_id}/insights", response_model=Insights)
def insights(employee_id: str):
    return services.profile_insights(employee_id)


@router.get("/{employee_id}/view", response_model=dict[str, Any])
def role_view(employee_id: str, role: str):
    return services.role_view(employee_id, role)


@router.post("/{employee_id}/approvals", response_model=ApprovalResult)
def approve(employee_id: str, req: ApprovalRequest):
    with write_lock:
        return services.approve(employee_id, req.version, req.role, req.approver, req.decision, req.comment)
