"""Batch mode: run the whole pipeline; read the latest run manifest."""

from fastapi import APIRouter, Depends

from skillpath.domain.models import Manifest
from skillpath.interfaces import services
from skillpath.interfaces.api.deps import Principal, require, write_lock
from skillpath.interfaces.api.schemas import RunRequest

router = APIRouter(prefix="/api/runs", tags=["runs"])


@router.post("", response_model=Manifest)
def run_pipeline(req: RunRequest, _: Principal = Depends(require("pipeline.run"))):
    from skillpath.orchestration.runner import run
    with write_lock:
        return run(fresh=req.fresh, with_events=req.with_events)


@router.get("/latest", response_model=Manifest | None)
def latest_run(_: Principal = Depends(require("quality.read"))):
    return services.latest_manifest()
