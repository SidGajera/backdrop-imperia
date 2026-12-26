"""Tests for /api/v1/health/deep and serverless DB pooling."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from app.core.config import get_settings
from app.core.database import build_engine
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy.pool import NullPool


def test_health_deep_requires_auth() -> None:
    client = TestClient(app)
    res = client.get("/api/v1/health/deep")
    assert res.status_code == 403
    body = res.json()
    assert "token" in body.get("detail", "").lower() or "admin" in body.get("detail", "").lower()


def test_health_deep_rejects_wrong_token(monkeypatch) -> None:
    monkeypatch.setenv("HEALTH_DEEP_TOKEN", "expected-secret-token")
    get_settings.cache_clear()
    try:
        client = TestClient(app)
        res = client.get("/api/v1/health/deep", headers={"X-Health-Token": "wrong"})
        assert res.status_code == 403
    finally:
        get_settings.cache_clear()


def test_health_deep_with_valid_token_reports_checks(monkeypatch) -> None:
    monkeypatch.setenv("HEALTH_DEEP_TOKEN", "unit-test-health-token-123")
    get_settings.cache_clear()
    try:
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__.return_value = mock_resp
        mock_resp.__exit__.return_value = False

        with patch("app.routers.health.urllib.request.urlopen", return_value=mock_resp):
            client = TestClient(app)
            res = client.get(
                "/api/v1/health/deep",
                headers={"Authorization": "Bearer unit-test-health-token-123"},
            )

        assert res.status_code in (200, 503)
        data = res.json()
        assert set(data["checks"].keys()) == {"database", "media_row", "media_url_head"}
        assert data["checks"]["database"]["ok"] is True
        assert "unit-test-health-token-123" not in str(data)
    finally:
        get_settings.cache_clear()


def test_build_engine_uses_null_pool_on_vercel(monkeypatch) -> None:
    monkeypatch.setenv("VERCEL", "1")
    get_settings.cache_clear()
    try:
        cfg = get_settings()
        eng = build_engine(cfg.effective_database_url)
        try:
            assert isinstance(eng.pool, NullPool)
        finally:
            eng.dispose()
    finally:
        get_settings.cache_clear()


def test_build_engine_uses_null_pool_when_configured(monkeypatch) -> None:
    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.setenv("DB_USE_NULL_POOL", "true")
    get_settings.cache_clear()
    try:
        cfg = get_settings()
        eng = build_engine(cfg.effective_database_url)
        try:
            assert isinstance(eng.pool, NullPool)
        finally:
            eng.dispose()
    finally:
        get_settings.cache_clear()
