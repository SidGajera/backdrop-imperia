"""Step 25 API validation tests (shared rules with web Zod schemas)."""

from __future__ import annotations

import pytest
from app.core.validation import (
    normalize_indian_phone,
    validate_dimension_ft,
    validate_optional_email,
    validate_pin_code,
    validate_shoot_date,
)
from app.main import app
from fastapi.testclient import TestClient


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("9876543210", "+919876543210"),
        ("98765 43210", "+919876543210"),
        ("+91 98765-43210", "+919876543210"),
        ("919876543210", "+919876543210"),
        ("09876543210", "+919876543210"),
    ],
)
def test_normalize_indian_phone_valid(raw: str, expected: str) -> None:
    assert normalize_indian_phone(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["", "+", "+91", "91", "0", "12345", "+91 12345", "5123456789", "+91 98765432101"],
)
def test_normalize_indian_phone_invalid(raw: str) -> None:
    with pytest.raises(ValueError):
        normalize_indian_phone(raw)


def test_dimension_email_pin_shoot_date_validators() -> None:
    assert validate_dimension_ft("8", "Width") == "8"
    assert validate_dimension_ft("8.5 ft", "Width") == "8.5"
    with pytest.raises(ValueError):
        validate_dimension_ft("0", "Width")
    with pytest.raises(ValueError):
        validate_dimension_ft("60", "Width")

    assert validate_optional_email("  User@Example.COM ") == "user@example.com"
    assert validate_optional_email("") is None
    with pytest.raises(ValueError):
        validate_optional_email("not-an-email")

    assert validate_pin_code("395 004") == "395004"
    with pytest.raises(ValueError):
        validate_pin_code("3950")

    assert validate_shoot_date("2099-12-31") == "2099-12-31"
    with pytest.raises(ValueError, match="past"):
        validate_shoot_date("2020-01-01")


def test_custom_enquiry_bare_prefix_returns_clean_422() -> None:
    client = TestClient(app)
    res = client.post(
        "/api/v1/enquiries/custom",
        json={
            "phone": "+91",
            "theme_or_design": "Jungle Safari",
            "width_ft": "8",
            "height_ft": "8",
            "city": "Surat",
        },
    )
    assert res.status_code == 422
    body = res.json()
    assert body["code"] == "validation_error"
    assert body["errors"]
    assert any(
        "phone" in e["field"] and "10 digit" in e["message"].lower() for e in body["errors"]
    )


def test_contact_and_studio_enquiry_reject_invalid_phone() -> None:
    client = TestClient(app)
    res1 = client.post(
        "/api/v1/enquiries/contact",
        json={"name": "Test User", "phone": "+91", "message": "Hello there"},
    )
    assert res1.status_code == 422
    assert any("phone" in e["field"] for e in res1.json()["errors"])

    res2 = client.post(
        "/api/v1/enquiries/studio",
        json={"name": "Studio Owner", "phone": "1234", "set_tier": "6 themes"},
    )
    assert res2.status_code == 422
    assert any("phone" in e["field"] for e in res2.json()["errors"])
