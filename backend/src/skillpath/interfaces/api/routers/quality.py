"""Quality gates: passed vs quarantined records with every issue and its fallback."""

from fastapi import APIRouter, Depends

from skillpath.domain.models import QualityReport
from skillpath.interfaces import services
from skillpath.interfaces.api.deps import Principal, require

router = APIRouter(prefix="/api/quality", tags=["quality"])


@router.get("", response_model=QualityReport)
def quality(_: Principal = Depends(require("quality.read"))):
    return services.quality_report()
