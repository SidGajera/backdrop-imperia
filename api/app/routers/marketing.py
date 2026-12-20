from typing import Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.integrations.marketing import send_ga4_mp_event, send_meta_capi_event
from app.models.telemetry import AnalyticsEvent

router = APIRouter(prefix="/marketing", tags=["marketing"])

MarketingEventName = Literal[
    "view_item",
    "view_item_list",
    "search",
    "add_to_cart",
    "begin_checkout",
    "add_payment_info",
    "purchase",
    "generate_lead",
    "whatsapp_click",
]


class MarketingEventRequest(BaseModel):
    event_name: MarketingEventName
    event_id: str = Field(min_length=8, max_length=128)
    consent_granted: bool = False
    client_id: str = Field(default="web.anonymous", max_length=128)
    source_url: str | None = Field(default=None, max_length=512)
    params: dict[str, Any] = Field(default_factory=dict)


class MarketingEventResponse(BaseModel):
    status: str
    event_name: str
    event_id: str
    ga4_status: str
    meta_capi_status: str


@router.post("/events", response_model=MarketingEventResponse)
def track_server_event(
    payload: MarketingEventRequest,
    db: Session = Depends(get_db),  # noqa: B008
) -> MarketingEventResponse:
    if not payload.consent_granted:
        return MarketingEventResponse(
            status="blocked_no_consent",
            event_name=payload.event_name,
            event_id=payload.event_id,
            ga4_status="blocked",
            meta_capi_status="blocked",
        )

    settings = get_settings()
    ga4 = send_ga4_mp_event(
        settings=settings,
        event_name=payload.event_name,
        event_id=payload.event_id,
        client_id=payload.client_id,
        params=payload.params,
    )
    meta = send_meta_capi_event(
        settings=settings,
        event_name=payload.event_name,
        event_id=payload.event_id,
        source_url=payload.source_url,
        params=payload.params,
    )
    db.add(
        AnalyticsEvent(
            event_id=payload.event_id[:64],
            event_name=payload.event_name,
            source_url=payload.source_url,
            consent_granted=True,
            ga4_status=ga4,
            meta_capi_status=meta,
            payload_json=payload.params,
        )
    )
    db.commit()
    return MarketingEventResponse(
        status="dispatched",
        event_name=payload.event_name,
        event_id=payload.event_id,
        ga4_status=ga4,
        meta_capi_status=meta,
    )
