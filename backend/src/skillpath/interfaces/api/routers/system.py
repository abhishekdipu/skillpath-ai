"""Health, metadata (single source of truth for the UI), feature registry, document search."""

from fastapi import APIRouter

from skillpath.core import settings
from skillpath.interfaces import services

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health():
    return {"ok": True, "pipeline_ran": settings.paths().oltp.exists()}


@router.get("/meta")
def meta():
    return services.meta()


@router.get("/registry")
def registry():
    return services.registry()


@router.get("/search")
def search(q: str, k: int = 5):
    return services.search(q, k)


@router.get("/roles")
def roles():
    return services.roles()
