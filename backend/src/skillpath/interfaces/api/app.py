"""HTTP API for the SkillPath UI.  Run:  uv run skillpath-api   (http://localhost:8000/docs)

Exposes the three run modes over HTTP:
  batch        POST /api/runs
  on-demand    POST /api/employees/{id}/plan
  event-driven POST /api/events   (schedule-change webhook)
"""

from __future__ import annotations

import threading
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from skillpath.interfaces import services
from skillpath.core import settings
from skillpath.interfaces.services import NotFound

app = FastAPI(title="SkillPath AI API", version="0.1.0",
              description="Governed L&D plan pipeline: quality gates, feature store, plan engine, schedule events.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])
_lock = threading.Lock()  # pipeline + events mutate shared stores; serialise writes


def _nf(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except NotFound as exc:
        raise HTTPException(404, str(exc)) from exc


class RunRequest(BaseModel):
    with_events: bool = False
    fresh: bool = True


class EventRequest(BaseModel):
    event_id: str
    employee_id: str
    type: Literal["release_crunch", "approved_leave", "client_travel", "shift_duty", "quarter_end_close", "audit",
                  "poc_deadline_shift"]
    start: str | None = None
    end: str | None = None
    hours_per_week: float | None = None
    new_deadline: str | None = None
    source: str = "ui"
    note: str = ""


class ApprovalRequest(BaseModel):
    version: int
    decision: Literal["approve", "reject"]
    role: str = "reporting_manager"
    approver: str
    comment: str = ""


@app.get("/api/health")
def health():
    return {"ok": True, "pipeline_ran": settings.paths().oltp.exists()}


@app.post("/api/runs")
def run_pipeline(req: RunRequest):
    from skillpath.orchestration.runner import run
    with _lock:
        return run(fresh=req.fresh, with_events=req.with_events)


@app.get("/api/runs/latest")
def latest_run():
    return services.latest_manifest() or {}


@app.get("/api/quality")
def quality():
    return services.quality_report()


@app.get("/api/employees")
def employees():
    return services.employees()


@app.get("/api/employees/{employee_id}/plans")
def plans(employee_id: str):
    return _nf(services.plan_versions, employee_id)


@app.post("/api/employees/{employee_id}/plan")
def on_demand_plan(employee_id: str):
    from skillpath.pipeline.s4_feature_store.store import materialize
    from skillpath.pipeline.s5_planning.generator import generate
    with _lock:
        k = _nf(services.key_for, employee_id)
        materialize()
        return generate(k, trigger="on_demand")


@app.get("/api/employees/{employee_id}/insights")
def insights(employee_id: str):
    return _nf(services.profile_insights, employee_id)


@app.get("/api/employees/{employee_id}/view")
def role_view(employee_id: str, role: str):
    try:
        return _nf(services.role_view, employee_id, role)
    except PermissionError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/employees/{employee_id}/approvals")
def approve(employee_id: str, req: ApprovalRequest):
    from skillpath.stores import oltp
    k = _nf(services.key_for, employee_id)
    try:
        with _lock:
            oltp.record_approval(f"PLAN-{k}", req.version, req.role, req.approver, req.decision, req.comment)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"plan_id": f"PLAN-{k}", "version": req.version, "decision": req.decision}


@app.get("/api/roles")
def roles():
    return services.roles()


@app.get("/api/diffs")
def diffs(employee_id: str | None = None):
    return _nf(services.diffs, employee_id)


@app.post("/api/events")
def submit_event(req: EventRequest):
    from skillpath.pipeline.s7_schedule_events.listener import EventError, process_event
    with _lock:
        try:
            d = process_event(req.model_dump(exclude_none=True))
        except (EventError, ValueError) as exc:
            raise HTTPException(422, str(exc)) from exc
    if d is None:
        raise HTTPException(409, f"event {req.event_id} already processed (idempotent)")
    return d


@app.get("/api/search")
def search(q: str, k: int = 5):
    from skillpath.stores.vector import VectorStore
    try:
        return VectorStore.load().search(q, k=k)
    except FileNotFoundError:
        return []


@app.get("/api/registry")
def registry():
    return settings.feature_registry()


# Serve the built React app (ui/dist) from the same process for the demo.
_DIST = settings.paths().frontend_dist
if _DIST.exists():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        return FileResponse(_DIST / "index.html")


def main() -> None:
    import uvicorn
    uvicorn.run("skillpath.interfaces.api.app:app", host="127.0.0.1", port=8000, reload=False)
