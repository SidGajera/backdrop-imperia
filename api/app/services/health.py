from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.core.config import Settings
from app.schemas.health import HealthResponse


def check_database(engine: Engine) -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def get_health_status(settings: Settings, engine: Engine) -> HealthResponse:
    db_ok = check_database(engine)
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        environment=settings.app_env,
        database="ok" if db_ok else "error",
        storage_driver=settings.media_storage_driver,
        rate_limiter="in_memory_single_process",
        cache="in_memory_single_process",
    )
