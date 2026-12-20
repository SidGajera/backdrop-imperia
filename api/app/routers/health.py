from fastapi import APIRouter, Response, status

from app.core.config import get_settings
from app.core.database import get_engine
from app.schemas.health import HealthResponse
from app.services.health import get_health_status

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(response: Response) -> HealthResponse:
    settings = get_settings()
    engine = get_engine()
    result = get_health_status(settings, engine)
    if result.status != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return result
