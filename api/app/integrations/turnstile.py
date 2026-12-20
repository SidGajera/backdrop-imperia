"""Cloudflare Turnstile server-side verification helper."""

import json
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.core.config import Settings

TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def verify_turnstile_token(
    settings: Settings,
    token: str | None,
    remote_ip: str | None = None,
) -> bool:
    secret = settings.turnstile_secret_key.strip()
    if not secret:
        # In production fail closed if Turnstile is unconfigured; allow dev/test without key.
        return not settings.is_production

    if not token or not token.strip():
        return False

    form_fields = {"secret": secret, "response": token.strip()}
    if remote_ip:
        form_fields["remoteip"] = remote_ip

    req = Request(
        TURNSTILE_VERIFY_URL,
        data=urlencode(form_fields).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urlopen(req, timeout=8) as response:
            result = json.loads(response.read().decode("utf-8"))
            return bool(result.get("success"))
    except (URLError, json.JSONDecodeError, OSError):
        return False
