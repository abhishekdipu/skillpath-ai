"""HTTP API for SkillPath AI.  Run:  make api   (http://localhost:8000, OpenAPI docs at /docs)

Access control is DEMO-GRADE: the caller's role comes from the X-Role header (X-User for self-scoped roles)
and is checked against config/rbac.yaml -> api_access. Public: /api/health, /api/meta, /api/registry, /api/roles.

Exposes the three run modes over HTTP:
  batch        POST /api/runs
  on-demand    POST /api/employees/{id}/plan
  event-driven POST /api/events   (schedule-change webhook)
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from skillpath.core import settings
from skillpath.interfaces.api.routers import employees, events, quality, runs, system
from skillpath.interfaces.services import NotFound


def create_app() -> FastAPI:
    app = FastAPI(title="SkillPath AI API", version="0.2.0",
                  description="Governed L&D plan pipeline: quality gates, feature store, plan engine, schedule events.")
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])
    for r in (system, runs, quality, employees, events):
        app.include_router(r.router)

    @app.exception_handler(NotFound)
    async def not_found(_: Request, exc: NotFound):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(PermissionError)  # rbac.AccessDenied / UnknownRole raised below the routers
    async def forbidden(_: Request, exc: PermissionError):
        return JSONResponse(status_code=403, content={"detail": str(exc)})

    # Serve the built React app (frontend/dist) from the same process for the demo.
    dist = settings.paths().frontend_dist
    if dist.exists():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            return FileResponse(dist / "index.html")

    return app


app = create_app()


def main() -> None:
    import uvicorn
    uvicorn.run("skillpath.interfaces.api.app:app", host="127.0.0.1", port=8000, reload=False)
