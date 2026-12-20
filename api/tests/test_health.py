from unittest.mock import patch

from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine


def test_health_returns_ok_when_database_up(sqlite_engine: Engine) -> None:
    app = create_app()
    client = TestClient(app)

    with patch("app.routers.health.get_engine", return_value=sqlite_engine):
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["storage_driver"] in {"local", "s3"}
    assert body["rate_limiter"] == "in_memory_single_process"
    assert body["cache"] == "in_memory_single_process"


def test_health_returns_503_when_database_down() -> None:
    app = create_app()
    client = TestClient(app)

    with patch("app.services.health.check_database", return_value=False):
        response = client.get("/api/v1/health")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"] == "error"


def test_docs_disabled_in_production() -> None:
    prod_settings = Settings(
        app_env="production",
        site_url="https://backdropimperia.com",
        admin_url="https://backdropimperia.com/admin",
        api_public_url="https://backdropimperia.com",
        media_base_url="https://media.backdropimperia.com",
        cors_origins="",
    )
    with patch("app.main.get_settings", return_value=prod_settings):
        app = create_app()

    assert app.docs_url is None
    assert app.redoc_url is None
    assert app.openapi_url is None
