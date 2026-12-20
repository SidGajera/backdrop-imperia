"""Tests for RFC 9457 problem details, request IDs, media 404 caching, and Sentry PII scrubbing."""

from __future__ import annotations

from app.core.errors import PROBLEM_CONTENT_TYPE, REQUEST_ID_HEADER
from app.core.monitoring import scrub_sentry_event
from app.main import app
from fastapi import APIRouter
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError


def _assert_problem_shape(body: dict[str, object], expected_status: int) -> None:
    assert body["type"] == f"urn:backdrop:error:{body['code']}"
    assert isinstance(body["title"], str) and body["title"]
    assert body["status"] == expected_status
    assert isinstance(body["detail"], str) and body["detail"]
    assert isinstance(body["code"], str) and body["code"]
    assert isinstance(body["request_id"], str) and len(body["request_id"]) >= 8
    lower_detail = body["detail"].lower()
    assert "traceback" not in lower_detail
    assert "sqlalchemy" not in lower_detail


def test_health_propagates_request_id_header() -> None:
    client = TestClient(app)
    res = client.get("/api/v1/health", headers={REQUEST_ID_HEADER: "req_test_123456"})
    assert res.status_code == 200
    assert res.headers[REQUEST_ID_HEADER] == "req_test_123456"


def test_product_404_returns_rfc9457() -> None:
    client = TestClient(app)
    res = client.get("/api/v1/products/definitely-missing-slug-xyz")
    assert res.status_code == 404
    assert res.headers["content-type"].startswith(PROBLEM_CONTENT_TYPE)
    body = res.json()
    _assert_problem_shape(body, 404)
    assert body["code"] == "not_found"
    assert res.headers[REQUEST_ID_HEADER] == body["request_id"]


def test_media_404_returns_short_cache_and_code() -> None:
    client = TestClient(app)
    res = client.get("/api/v1/media/files/products/00/missing/derived/nope-320w.avif")
    assert res.status_code == 404
    assert res.headers["content-type"].startswith(PROBLEM_CONTENT_TYPE)
    assert "max-age=60" in res.headers.get("cache-control", "")
    body = res.json()
    _assert_problem_shape(body, 404)
    assert body["code"] == "media_not_found"


def test_validation_422_lists_fields_without_leaking_input() -> None:
    client = TestClient(app)
    res = client.post(
        "/api/v1/enquiries/contact",
        json={"name": "A", "phone": "not-a-phone", "message": "x"},
    )
    assert res.status_code == 422
    assert res.headers["content-type"].startswith(PROBLEM_CONTENT_TYPE)
    body = res.json()
    _assert_problem_shape(body, 422)
    assert body["code"] == "validation_error"
    assert isinstance(body.get("errors"), list) and len(body["errors"]) >= 1
    assert all("input" not in err for err in body["errors"])


def test_admin_unauthorized_401_returns_rfc9457() -> None:
    client = TestClient(app)
    res = client.get("/api/v1/admin/media/quarantine")
    assert res.status_code == 401
    assert res.headers["content-type"].startswith(PROBLEM_CONTENT_TYPE)
    body = res.json()
    _assert_problem_shape(body, 401)
    assert body["code"] == "unauthorized"


def test_unhandled_500_and_503_do_not_leak_internals() -> None:
    test_router = APIRouter()

    @test_router.get("/__test_err_500")
    def boom_500() -> None:
        raise RuntimeError("SELECT * FROM users WHERE secret_password='leak'")

    @test_router.get("/__test_err_503")
    def boom_503() -> None:
        raise OperationalError("SELECT 1", {}, Exception("db down"))

    app.include_router(test_router)
    try:
        client = TestClient(app, raise_server_exceptions=False)
        r500 = client.get("/__test_err_500")
        assert r500.status_code == 500
        assert r500.headers["content-type"].startswith(PROBLEM_CONTENT_TYPE)
        b500 = r500.json()
        _assert_problem_shape(b500, 500)
        assert "secret_password" not in r500.text
        assert "SELECT *" not in r500.text

        r503 = client.get("/__test_err_503")
        assert r503.status_code == 503
        assert r503.headers["content-type"].startswith(PROBLEM_CONTENT_TYPE)
        assert r503.headers.get("retry-after") == "10"
        b503 = r503.json()
        _assert_problem_shape(b503, 503)
        assert b503["code"] == "service_unavailable"
        assert "db down" not in r503.text
    finally:
        app.router.routes = [
            r for r in app.router.routes if getattr(r, "path", "") not in {
                "/__test_err_500",
                "/__test_err_503",
            }
        ]


def test_sentry_event_scrubs_pii() -> None:
    event = {
        "user": {"email": "customer@example.com", "ip_address": "1.2.3.4"},
        "request": {
            "cookies": {"session": "secret"},
            "data": {"phone": "+919999999999"},
            "headers": {"Authorization": "Bearer abc", "X-CSRF-Token": "tok", "Accept": "*/*"},
        },
        "extra": {"email": "a@b.com", "gstin": "24AAAAA0000A1Z5", "order_no": "BI-1"},
    }
    cleaned = scrub_sentry_event(event, {})
    assert "user" not in cleaned
    assert "cookies" not in cleaned["request"]
    assert "data" not in cleaned["request"]
    assert cleaned["request"]["headers"]["Authorization"] == "[REDACTED]"
    assert cleaned["request"]["headers"]["X-CSRF-Token"] == "[REDACTED]"
    assert cleaned["request"]["headers"]["Accept"] == "*/*"
    assert cleaned["extra"]["email"] == "[REDACTED]"
    assert cleaned["extra"]["gstin"] == "[REDACTED]"
    assert cleaned["extra"]["order_no"] == "BI-1"
