"""Batch mode: run the whole pipeline; read the latest run manifest."""

from fastapi import APIRouter

from skillpath.interfaces import services
from skillpath.interfaces.api.deps import write_lock
from skillpath.interfaces.api.schemas import RunRequest

router = APIRouter(prefix="/api/runs", tags=["runs"])


@router.post("")
def run_pipeline(req: RunRequest):
    from skillpath.orchestration.runner import run
    with write_lock:
        return run(fresh=req.fresh, with_events=req.with_events)


@router.get("/latest")
def latest_run():
    return services.latest_manifest() or {}
