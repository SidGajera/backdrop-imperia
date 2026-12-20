"""Razorpay order creation and HMAC-SHA256 verification helpers.

When RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET are configured (e.g. rzp_test_...),
this calls Razorpay's live REST API. When unset in local dev, it returns an
explicitly labeled `test_simulator` order so the full checkout, signature
verification, webhook, and GST invoice flow can be exercised locally.
"""

import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from app.core.config import Settings


class RazorpayError(RuntimeError):
    """Raised when Razorpay API order creation fails."""


@dataclass(frozen=True)
class RazorpayOrderResult:
    provider_order_id: str
    key_id: str
    amount_paise: int
    currency: str
    mode: str  # "razorpay" or "test_simulator"


def create_razorpay_order(
    settings: Settings,
    amount_paise: int,
    receipt: str,
    notes: dict[str, str] | None = None,
) -> RazorpayOrderResult:
    key_id = settings.razorpay_key_id.strip()
    key_secret = settings.razorpay_key_secret.strip()

    if not key_id or not key_secret or key_id.startswith("rzp_test_mock"):
        return RazorpayOrderResult(
            provider_order_id=f"order_test_{uuid4().hex[:14]}",
            key_id=key_id or "rzp_test_mock_local",
            amount_paise=amount_paise,
            currency="INR",
            mode="test_simulator",
        )

    import base64

    auth_raw = f"{key_id}:{key_secret}".encode()
    auth_header = base64.b64encode(auth_raw).decode("ascii")
    payload = json.dumps(
        {
            "amount": amount_paise,
            "currency": "INR",
            "receipt": receipt,
            "notes": notes or {},
        }
    ).encode("utf-8")

    request = Request(
        "https://api.razorpay.com/v1/orders",
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Basic {auth_header}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=10) as response:
            data: dict[str, Any] = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RazorpayError(f"Razorpay order creation failed ({exc.code}): {detail}") from exc

    order_id = str(data.get("id", ""))
    if not order_id:
        raise RazorpayError("Razorpay response did not contain an order id.")

    return RazorpayOrderResult(
        provider_order_id=order_id,
        key_id=key_id,
        amount_paise=int(data.get("amount", amount_paise)),
        currency=str(data.get("currency", "INR")),
        mode="razorpay",
    )


def compute_payment_signature(
    provider_order_id: str,
    provider_payment_id: str,
    secret: str,
) -> str:
    payload = f"{provider_order_id}|{provider_payment_id}".encode()
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def verify_payment_signature(
    provider_order_id: str,
    provider_payment_id: str,
    provided_signature: str,
    secret: str,
) -> bool:
    if not provided_signature or not secret:
        return False
    expected = compute_payment_signature(provider_order_id, provider_payment_id, secret)
    return hmac.compare_digest(expected, provided_signature)


def compute_webhook_signature(raw_body: bytes, webhook_secret: str) -> str:
    return hmac.new(webhook_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()


def verify_webhook_signature(
    raw_body: bytes,
    provided_signature: str | None,
    webhook_secret: str,
) -> bool:
    if not provided_signature or not webhook_secret:
        return False
    expected = compute_webhook_signature(raw_body, webhook_secret)
    return hmac.compare_digest(expected, provided_signature)


def effective_payment_secret(settings: Settings) -> str:
    return settings.razorpay_key_secret.strip() or settings.jwt_secret


def effective_webhook_secret(settings: Settings) -> str:
    configured = settings.razorpay_webhook_secret.strip()
    if configured:
        return configured
    if settings.is_production:
        return ""
    return settings.jwt_secret
