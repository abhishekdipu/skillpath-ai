"""Quality gates: passed vs quarantined records with every issue and its fallback."""

from fastapi import APIRouter

from skillpath.domain.models import QualityReport
from skillpath.interfaces import services

router = APIRouter(prefix="/api/quality", tags=["quality"])


@router.get("", response_model=QualityReport)
def quality():
    return services.quality_report()
