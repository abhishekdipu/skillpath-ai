"""Event-driven mode: the schedule-change webhook and the timeline diffs it produces."""

from fastapi import APIRouter, Depends, HTTPException

from skillpath.interfaces import services
from skillpath.interfaces.api.deps import Principal, check, principal, require, write_lock
from skillpath.domain.models import Diff, ScheduleEvent

router = APIRouter(prefix="/api", tags=["events"])


@router.post("/events", response_model=Diff)
def submit_event(req: ScheduleEvent, _: Principal = Depends(require("events.submit"))):
    from skillpath.pipeline.s7_schedule_events.listener import EventError
    try:
        with write_lock:
            diff = services.submit_event(req.model_dump(mode="json", exclude_none=True))
    except EventError as exc:
        raise HTTPException(422, str(exc)) from exc
    if diff is None:
        raise HTTPException(409, f"event {req.event_id} already processed (idempotent)")
    return diff


@router.get("/diffs", response_model=list[Diff])
def diffs(employee_id: str | None = None, p: Principal = Depends(principal)):
    if employee_id is None and p.role in services.self_scoped_roles():
        employee_id = p.user or "-"
    check(p, "diffs.read", employee_id)
    return services.diffs(employee_id)
