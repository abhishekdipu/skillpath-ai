"""Quality gates: passed vs quarantined records with every issue and its fallback."""

from fastapi import APIRouter

from skillpath.interfaces import services

router = APIRouter(prefix="/api/quality", tags=["quality"])


@router.get("")
def quality():
    return services.quality_report()
