"""Event-driven mode: the schedule-change webhook and the timeline diffs it produces."""

from fastapi import APIRouter, HTTPException

from skillpath.interfaces import services
from skillpath.interfaces.api.deps import write_lock
from skillpath.interfaces.api.schemas import EventRequest

router = APIRouter(prefix="/api", tags=["events"])


@router.post("/events")
def submit_event(req: EventRequest):
    from skillpath.pipeline.s7_schedule_events.listener import EventError
    try:
        with write_lock:
            diff = services.submit_event(req.model_dump(mode="json", exclude_none=True))
    except EventError as exc:
        raise HTTPException(422, str(exc)) from exc
    if diff is None:
        raise HTTPException(409, f"event {req.event_id} already processed (idempotent)")
    return diff


@router.get("/diffs")
def diffs(employee_id: str | None = None):
    return services.diffs(employee_id)
