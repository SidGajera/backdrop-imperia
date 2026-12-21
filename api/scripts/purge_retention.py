#!/usr/bin/env python3
"""Daily data retention purge job (PROMPT.md / docs/DATA_RETENTION.md).

Retention rules:
- login_codes older than 30 days: DELETE
- customer_sessions / admin_sessions expired or revoked > 90 days ago: DELETE
- customer_security_events / audit_log ip_address & user_agent > 90 days: NULL (keep event row)
- abandoned carts (status='active') updated > 60 days ago: DELETE (cascades cart_items)
- contact_messages older than 365 days: anonymize PII on closed rows

Run daily via cron/systemd timer:
    python api/scripts/purge_retention.py
    python api/scripts/purge_retention.py --dry-run
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import get_session_factory  # noqa: E402


def run_purge(*, dry_run: bool = False) -> dict[str, int]:
    now = datetime.now(UTC)
    cut_30 = now - timedelta(days=30)
    cut_60 = now - timedelta(days=60)
    cut_90 = now - timedelta(days=90)
    cut_365 = now - timedelta(days=365)

    counts: dict[str, int] = {}
    sf = get_session_factory()
    with sf() as db:
        ops: list[tuple[str, str, str, dict[str, Any]]] = [
            (
                "login_codes_deleted",
                "SELECT COUNT(*) FROM login_codes WHERE created_at < :c",
                "DELETE FROM login_codes WHERE created_at < :c",
                {"c": cut_30},
            ),
            (
                "customer_sessions_deleted",
                "SELECT COUNT(*) FROM customer_sessions "
                "WHERE expires_at < :c OR (revoked_at IS NOT NULL AND revoked_at < :c)",
                "DELETE FROM customer_sessions "
                "WHERE expires_at < :c OR (revoked_at IS NOT NULL AND revoked_at < :c)",
                {"c": cut_90},
            ),
            (
                "admin_sessions_deleted",
                "SELECT COUNT(*) FROM admin_sessions "
                "WHERE expires_at < :c OR (revoked_at IS NOT NULL AND revoked_at < :c)",
                "DELETE FROM admin_sessions "
                "WHERE expires_at < :c OR (revoked_at IS NOT NULL AND revoked_at < :c)",
                {"c": cut_90},
            ),
            (
                "security_events_ip_cleared",
                "SELECT COUNT(*) FROM customer_security_events "
                "WHERE created_at < :c AND (ip_address IS NOT NULL OR user_agent IS NOT NULL)",
                "UPDATE customer_security_events SET ip_address = NULL, user_agent = NULL "
                "WHERE created_at < :c AND (ip_address IS NOT NULL OR user_agent IS NOT NULL)",
                {"c": cut_90},
            ),
            (
                "audit_log_ip_cleared",
                "SELECT COUNT(*) FROM audit_log "
                "WHERE created_at < :c AND (ip_address IS NOT NULL OR user_agent IS NOT NULL)",
                "UPDATE audit_log SET ip_address = NULL, user_agent = NULL "
                "WHERE created_at < :c AND (ip_address IS NOT NULL OR user_agent IS NOT NULL)",
                {"c": cut_90},
            ),
            (
                "abandoned_carts_deleted",
                "SELECT COUNT(*) FROM carts WHERE status = 'active' AND updated_at < :c",
                "DELETE FROM carts WHERE status = 'active' AND updated_at < :c",
                {"c": cut_60},
            ),
            (
                "contact_messages_anonymized",
                "SELECT COUNT(*) FROM contact_messages WHERE created_at < :c AND phone != ''",
                "UPDATE contact_messages SET name = 'Anonymized', phone = '', email = NULL, "
                "message = '[purged per retention policy]' "
                "WHERE created_at < :c AND phone != ''",
                {"c": cut_365},
            ),
        ]

        for label, count_sql, exec_sql, params in ops:
            cnt = int(db.execute(text(count_sql), params).scalar() or 0)
            counts[label] = cnt
            if not dry_run and cnt > 0:
                db.execute(text(exec_sql), params)

        if not dry_run:
            db.commit()

    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Backdrop Imperia daily retention purge.")
    parser.add_argument("--dry-run", action="store_true", help="Report counts without mutating DB")
    args = parser.parse_args()
    result = run_purge(dry_run=args.dry_run)
    mode = "DRY-RUN" if args.dry_run else "APPLIED"
    print(f"RETENTION_PURGE mode={mode}")
    for k, v in result.items():
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
