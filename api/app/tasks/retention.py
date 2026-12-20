"""Retention job pruning append-only high-volume tables past configured age.

Usage:
    api/.venv/bin/python -m app.tasks.retention
"""

from datetime import UTC, datetime, timedelta
from typing import Any, cast

from sqlalchemy import CursorResult, delete
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.models.telemetry import AnalyticsEvent, Notification
from app.models.user import AuditLog


def prune_append_only_tables(session: Session) -> dict[str, int]:
    settings = get_settings()
    now = datetime.now(UTC)

    audit_cutoff = now - timedelta(days=settings.retention_days_audit_log)
    events_cutoff = now - timedelta(days=settings.retention_days_analytics_events)
    notif_cutoff = now - timedelta(days=settings.retention_days_notifications)

    deleted_audit = (
        cast(
            CursorResult[Any],
            session.execute(delete(AuditLog).where(AuditLog.created_at < audit_cutoff)),
        ).rowcount
        or 0
    )
    deleted_events = (
        cast(
            CursorResult[Any],
            session.execute(
                delete(AnalyticsEvent).where(AnalyticsEvent.created_at < events_cutoff)
            ),
        ).rowcount
        or 0
    )
    deleted_notif = (
        cast(
            CursorResult[Any],
            session.execute(delete(Notification).where(Notification.created_at < notif_cutoff)),
        ).rowcount
        or 0
    )
    session.commit()
    return {
        "audit_log": int(deleted_audit),
        "analytics_events": int(deleted_events),
        "notifications": int(deleted_notif),
    }


def main() -> int:
    with get_session_factory()() as db:
        stats = prune_append_only_tables(db)
    print(f"Retention pruned rows: {stats}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
