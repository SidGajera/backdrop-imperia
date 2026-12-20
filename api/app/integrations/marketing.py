"""Server-side marketing event dispatchers: GA4 Measurement Protocol & Meta CAPI."""

import hashlib
import json
import logging
import time
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from app.core.config import Settings

logger = logging.getLogger(__name__)

META_EVENT_MAP: dict[str, str] = {
    "view_item": "ViewContent",
    "view_item_list": "ViewCategory",
    "search": "Search",
    "add_to_cart": "AddToCart",
    "begin_checkout": "InitiateCheckout",
    "add_payment_info": "AddPaymentInfo",
    "purchase": "Purchase",
    "generate_lead": "Lead",
    "whatsapp_click": "Contact",
}


def sha256_normalized(value: str) -> str:
    return hashlib.sha256(value.strip().lower().encode("utf-8")).hexdigest()


def send_ga4_mp_event(
    settings: Settings,
    event_name: str,
    event_id: str,
    client_id: str,
    params: dict[str, Any],
) -> str:
    measurement_id = settings.ga4_measurement_id.strip()
    api_secret = settings.ga4_api_secret.strip()
    if not measurement_id or not api_secret:
        logger.info("GA4 MP dev log: %s event_id=%s", event_name, event_id)
        return "logged_dev"

    url = (
        f"https://www.google-analytics.com/mp/collect"
        f"?measurement_id={measurement_id}&api_secret={api_secret}"
    )
    payload = json.dumps(
        {
            "client_id": client_id,
            "events": [
                {
                    "name": event_name,
                    "params": {**params, "event_id": event_id},
                }
            ],
        }
    ).encode("utf-8")
    req = Request(url, data=payload, method="POST", headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=5) as resp:
            return "sent" if 200 <= resp.status < 300 else f"http_{resp.status}"
    except (URLError, OSError):
        logger.warning("GA4 MP send failed for %s", event_name)
        return "failed"


def send_meta_capi_event(
    settings: Settings,
    event_name: str,
    event_id: str,
    source_url: str | None,
    params: dict[str, Any],
) -> str:
    pixel_id = settings.meta_pixel_id.strip()
    access_token = settings.meta_capi_token.strip()
    if not pixel_id or not access_token:
        logger.info("Meta CAPI dev log: %s event_id=%s", event_name, event_id)
        return "logged_dev"

    meta_name = META_EVENT_MAP.get(event_name, event_name)
    user_data: dict[str, Any] = {}
    if isinstance(params.get("email"), str):
        user_data["em"] = [sha256_normalized(params["email"])]
    if isinstance(params.get("phone"), str):
        digits = "".join(ch for ch in params["phone"] if ch.isdigit())
        if digits:
            user_data["ph"] = [sha256_normalized(digits)]

    custom_data = {
        k: v
        for k, v in params.items()
        if k not in {"email", "phone"} and isinstance(v, (str, int, float, bool))
    }

    url = (
        f"https://graph.facebook.com/v21.0/{pixel_id}/events"
        f"?access_token={access_token}"
    )
    payload = json.dumps(
        {
            "data": [
                {
                    "event_name": meta_name,
                    "event_time": int(time.time()),
                    "event_id": event_id,
                    "action_source": "website",
                    "event_source_url": source_url or settings.site_url,
                    "user_data": user_data,
                    "custom_data": custom_data,
                }
            ]
        }
    ).encode("utf-8")
    req = Request(url, data=payload, method="POST", headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=5) as resp:
            return "sent" if 200 <= resp.status < 300 else f"http_{resp.status}"
    except (URLError, OSError):
        logger.warning("Meta CAPI send failed for %s", event_name)
        return "failed"
