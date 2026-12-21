"""Single email service for customer account messages + dev/test in-memory mail sink."""

from __future__ import annotations

import logging
import smtplib
from collections import deque
from datetime import UTC, datetime
from email.message import EmailMessage
from typing import Any

from app.core.config import Settings

logger = logging.getLogger(__name__)

# Dev/test ring buffer (never exposed in production).
_DEV_MAIL_SINK: deque[dict[str, Any]] = deque(maxlen=100)


def get_dev_mail_sink(email_filter: str | None = None) -> list[dict[str, Any]]:
    items = list(_DEV_MAIL_SINK)
    if email_filter:
        low = email_filter.strip().lower()
        items = [m for m in items if m["to"].lower() == low]
    return list(reversed(items))


def clear_dev_mail_sink() -> None:
    _DEV_MAIL_SINK.clear()


def _send_customer_email(
    settings: Settings,
    *,
    to_email: str,
    subject: str,
    text_body: str,
    meta: dict[str, Any] | None = None,
) -> str:
    if not settings.is_production:
        _DEV_MAIL_SINK.append(
            {
                "to": to_email,
                "subject": subject,
                "body": text_body,
                "meta": meta or {},
                "sent_at": datetime.now(UTC).isoformat(),
            }
        )

    host = settings.smtp_host.strip()
    if not host:
        logger.info("Customer email (dev sink): to=%s subject=%s", to_email, subject)
        return "logged_dev"

    msg = EmailMessage()
    msg["Subject"] = subject
    default_from = f"no-reply@{settings.seller_legal_name.lower().replace(' ', '')}.com"
    msg["From"] = settings.smtp_user.strip() or default_from
    msg["To"] = to_email
    msg.set_content(text_body)

    try:
        with smtplib.SMTP(host, settings.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            if settings.smtp_user.strip() and settings.smtp_password:
                smtp.login(settings.smtp_user.strip(), settings.smtp_password)
            smtp.send_message(msg)
        return "sent"
    except Exception:
        logger.exception("Failed to send customer email to %s: %s", to_email, subject)
        return "failed"


def send_login_code_email(
    settings: Settings,
    *,
    to_email: str,
    code: str,
    magic_link: str,
) -> str:
    body = (
        f"Hello,\n\n"
        f"Your Backdrop Imperia sign-in code is: {code}\n\n"
        f"This code expires in 10 minutes and can be used once.\n\n"
        f"You can also sign in directly using this link:\n{magic_link}\n\n"
        f"If you did not request this code, you can ignore this email.\n\n"
        f"Backdrop Imperia, Surat"
    )
    return _send_customer_email(
        settings,
        to_email=to_email,
        subject="Your Backdrop Imperia sign-in code",
        text_body=body,
        meta={"kind": "login_code", "code": code, "magic_link": magic_link},
    )


def send_new_device_email(
    settings: Settings,
    *,
    to_email: str,
    device_label: str,
    ip_address: str,
) -> str:
    body = (
        f"Hello,\n\n"
        f"A new device just signed in to your Backdrop Imperia account:\n"
        f"Device: {device_label}\n"
        f"IP address: {ip_address}\n"
        f"Time (UTC): {datetime.now(UTC).strftime('%Y-%m-%d %H:%M')}\n\n"
        f"If this was not you, open your account settings and choose Sign out everywhere.\n\n"
        f"Backdrop Imperia, Surat"
    )
    return _send_customer_email(
        settings,
        to_email=to_email,
        subject="New device signed in to your Backdrop Imperia account",
        text_body=body,
        meta={"kind": "new_device", "device": device_label},
    )


def send_orders_linked_email(
    settings: Settings,
    *,
    to_email: str,
    order_numbers: list[str],
) -> str:
    listed = ", ".join(order_numbers)
    body = (
        f"Hello,\n\n"
        f"We linked your earlier guest order(s) to your verified Backdrop Imperia account:\n"
        f"{listed}\n\n"
        f"You can now view status and download GST invoices in your account area.\n\n"
        f"Backdrop Imperia, Surat"
    )
    return _send_customer_email(
        settings,
        to_email=to_email,
        subject="Your Backdrop Imperia order history is linked",
        text_body=body,
        meta={"kind": "orders_linked", "orders": order_numbers},
    )


def send_deletion_confirmation_email(settings: Settings, *, to_email: str) -> str:
    body = (
        "Hello,\n\n"
        "Your Backdrop Imperia account has been deleted and your personal profile "
        "details have been removed. Past tax invoices are retained strictly as "
        "required by Indian GST law.\n\n"
        "Thank you for shopping with Backdrop Imperia, Surat."
    )
    return _send_customer_email(
        settings,
        to_email=to_email,
        subject="Your Backdrop Imperia account has been deleted",
        text_body=body,
        meta={"kind": "account_deleted"},
    )
