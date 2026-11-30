"""Health, metadata (single source of truth for the UI), feature registry, document search."""

from typing import Any

from fastapi import APIRouter, Depends

from skillpath.core import settings
from skillpath.domain.models import Meta, SearchHit
from skillpath.interfaces import services
from skillpath.interfaces.api.deps import Principal, require

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health():
    return {"ok": True, "pipeline_ran": settings.paths().oltp.exists()}


@router.get("/meta", response_model=Meta)
def meta():
    return services.meta()


@router.get("/registry", response_model=dict[str, Any])
def registry():
    return services.registry()


@router.get("/search", response_model=list[SearchHit])
def search(q: str, k: int = 5, _: Principal = Depends(require("search.read"))):
    return services.search(q, k)


@router.get("/roles", response_model=list[str])
def roles():
    return services.roles()
