"""Owner notification helpers: SMTP email plus prefilled WhatsApp link."""

import logging
import smtplib
from email.message import EmailMessage
from urllib.parse import quote

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.user import SiteSetting

logger = logging.getLogger(__name__)


def resolve_owner_whatsapp_digits(settings: Settings, db: Session | None = None) -> str:
    raw = settings.owner_whatsapp_number
    if db is not None:
        db_val = db.scalar(
            select(SiteSetting.value_text).where(SiteSetting.setting_key == "whatsapp_number")
        )
        if db_val and db_val.strip():
            raw = db_val.strip()
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) == 10:
        digits = f"91{digits}"
    return digits


def build_owner_whatsapp_link(
    settings: Settings,
    message: str,
    db: Session | None = None,
) -> str:
    digits = resolve_owner_whatsapp_digits(settings, db)
    root = settings.whatsapp_share_base_url.rstrip("/")
    base = f"{root}/{digits}" if digits else f"{root}/"
    return f"{base}?text={quote(message)}"


def send_owner_email(settings: Settings, subject: str, body: str) -> str:
    """Send email via SMTP when configured; log cleanly in dev/test when unset."""
    host = settings.smtp_host.strip()
    recipient = settings.owner_email.strip()
    if not host or not recipient:
        logger.info("Owner notification email (dev log only): %s", subject)
        return "logged_dev"

    msg = EmailMessage()
    msg["Subject"] = subject
    default_from = f"no-reply@{settings.seller_legal_name.lower().replace(' ', '')}.com"
    msg["From"] = settings.smtp_user.strip() or default_from
    msg["To"] = recipient
    msg.set_content(body)

    try:
        with smtplib.SMTP(host, settings.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            if settings.smtp_user.strip() and settings.smtp_password:
                smtp.login(settings.smtp_user.strip(), settings.smtp_password)
            smtp.send_message(msg)
        return "sent"
    except Exception:
        logger.exception("Failed to send owner notification email: %s", subject)
        return "failed"
