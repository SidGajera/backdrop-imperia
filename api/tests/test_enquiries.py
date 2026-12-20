from collections.abc import Generator
from unittest.mock import patch

from alembic import command
from alembic.config import Config
from app.core.database import get_db
from app.core.rate_limit import get_rate_limiter
from app.main import create_app
from app.models.enquiry import ContactMessage, CustomEnquiry, StudioSetEnquiry
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def _make_client(alembic_config: Config, sqlite_engine: Engine) -> TestClient:
    command.upgrade(alembic_config, "head")
    get_rate_limiter().reset()
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        with Session(sqlite_engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def test_all_three_forms_save_and_notify(alembic_config: Config, sqlite_engine: Engine) -> None:
    client = _make_client(alembic_config, sqlite_engine)

    with patch("app.routers.enquiries.send_owner_email", return_value="sent") as mock_email:
        studio = client.post(
            "/api/v1/enquiries/studio",
            json={
                "name": "Ravi Studio",
                "phone": "+919800001111",
                "studio_name": "Frame House",
                "city": "Surat",
                "set_tier": "6 themes",
                "floor_sizes": "8x8 and 8x10",
            },
        )
        assert studio.status_code == 201
        assert studio.json()["email_status"] == "sent"
        assert "wa.me" in studio.json()["whatsapp_url"]

        custom = client.post(
            "/api/v1/enquiries/custom",
            json={
                "name": "Priya",
                "phone": "+919800002222",
                "theme_or_design": "Jungle Safari",
                "width_ft": "8",
                "height_ft": "10",
                "shoot_date": "20 December",
                "city": "Pune",
            },
        )
        assert custom.status_code == 201
        assert custom.json()["email_status"] == "sent"
        assert "wa.me" in custom.json()["whatsapp_url"]

        contact = client.post(
            "/api/v1/enquiries/contact",
            json={
                "name": "Devika",
                "phone": "+919800003333",
                "email": "devika@example.com",
                "message": "Need help choosing a newborn backdrop.",
            },
        )
        assert contact.status_code == 201
        assert contact.json()["email_status"] == "sent"
        assert "wa.me" in contact.json()["whatsapp_url"]
        assert mock_email.call_count == 3

    with Session(sqlite_engine) as session:
        assert len(session.scalars(select(StudioSetEnquiry)).all()) == 1
        assert len(session.scalars(select(CustomEnquiry)).all()) == 1
        assert len(session.scalars(select(ContactMessage)).all()) == 1


def test_honeypot_drops_bot_silently(alembic_config: Config, sqlite_engine: Engine) -> None:
    client = _make_client(alembic_config, sqlite_engine)
    res = client.post(
        "/api/v1/enquiries/contact",
        json={
            "name": "Bot",
            "phone": "+919800009999",
            "message": "Spam message here",
            "website": "http://spam.example",
        },
    )
    assert res.status_code == 201
    assert res.json()["email_status"] == "dropped_honeypot"
    assert res.json()["reference_id"] is None

    with Session(sqlite_engine) as session:
        assert session.scalars(select(ContactMessage)).all() == []


def test_rate_limit_blocks_excess_submissions(
    alembic_config: Config,
    sqlite_engine: Engine,
) -> None:
    client = _make_client(alembic_config, sqlite_engine)
    payload = {
        "name": "Tester",
        "phone": "+919800004444",
        "message": "Checking rate limit.",
    }
    for _ in range(5):
        r = client.post("/api/v1/enquiries/contact", json=payload)
        assert r.status_code == 201

    blocked = client.post("/api/v1/enquiries/contact", json=payload)
    assert blocked.status_code == 429
    assert "retry-after" in blocked.headers


def test_turnstile_rejection_and_validation(
    alembic_config: Config,
    sqlite_engine: Engine,
) -> None:
    client = _make_client(alembic_config, sqlite_engine)

    bad_payload = client.post(
        "/api/v1/enquiries/contact",
        json={"name": "A", "phone": "123", "message": "Hi"},
    )
    assert bad_payload.status_code == 422

    with patch("app.routers.enquiries.verify_turnstile_token", return_value=False):
        blocked = client.post(
            "/api/v1/enquiries/contact",
            json={
                "name": "Valid Name",
                "phone": "+919800005555",
                "message": "Valid enquiry message.",
            },
        )
    assert blocked.status_code == 400
