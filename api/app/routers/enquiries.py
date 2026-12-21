from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import get_rate_limiter
from app.integrations.notifications import build_owner_whatsapp_link, send_owner_email
from app.integrations.turnstile import verify_turnstile_token
from app.models.enquiry import ContactMessage, CustomEnquiry, StudioSetEnquiry
from app.schemas.enquiries import (
    ContactMessageRequest,
    CustomEnquiryRequest,
    EnquiryResponse,
    StudioSetEnquiryRequest,
)

router = APIRouter(prefix="/enquiries", tags=["enquiries"])

RATE_LIMIT_MAX = 5
RATE_LIMIT_WINDOW_SECONDS = 60


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _enforce_rate_limit(request: Request, bucket: str) -> None:
    limiter = get_rate_limiter()
    decision = limiter.check(
        key=f"enquiry:{bucket}:{_client_ip(request)}",
        limit=RATE_LIMIT_MAX,
        window_seconds=RATE_LIMIT_WINDOW_SECONDS,
    )
    if not decision.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many submissions. Please wait a minute and try again.",
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )


def _enforce_turnstile(request: Request, token: str | None) -> None:
    settings = get_settings()
    if not verify_turnstile_token(settings, token, _client_ip(request)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Spam check failed. Please refresh and try again.",
        )


@router.post("/studio", response_model=EnquiryResponse, status_code=status.HTTP_201_CREATED)
def submit_studio_enquiry(
    payload: StudioSetEnquiryRequest,
    request: Request,
    db: Session = Depends(get_db),  # noqa: B008
) -> EnquiryResponse:
    settings = get_settings()
    if payload.website.strip():
        return EnquiryResponse(
            status="received",
            reference_id=None,
            whatsapp_url=build_owner_whatsapp_link(settings, "Hello Backdrop Imperia", db=db),
            email_status="dropped_honeypot",
            message="Thank you. We have received your enquiry.",
        )

    _enforce_rate_limit(request, "studio")
    _enforce_turnstile(request, payload.turnstile_token)

    record = StudioSetEnquiry(
        name=payload.name.strip(),
        phone=payload.phone.strip(),
        studio_name=payload.studio_name.strip() if payload.studio_name else None,
        city=payload.city.strip() if payload.city else None,
        set_tier=payload.set_tier.strip(),
        themes_notes=payload.themes_notes.strip() if payload.themes_notes else None,
        floor_sizes=payload.floor_sizes.strip() if payload.floor_sizes else None,
        status="new",
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    summary = (
        f"Studio set enquiry #{record.id}: {record.name} ({record.phone}), "
        f"tier={record.set_tier}, city={record.city or 'N/A'}, "
        f"studio={record.studio_name or 'N/A'}, floor={record.floor_sizes or 'N/A'}, "
        f"themes={record.themes_notes or 'N/A'}."
    )
    email_status = send_owner_email(
        settings,
        subject=f"[Backdrop Imperia] Studio Set Enquiry #{record.id} ({record.set_tier})",
        body=summary,
    )
    return EnquiryResponse(
        status="received",
        reference_id=int(record.id),
        whatsapp_url=build_owner_whatsapp_link(settings, summary, db=db),
        email_status=email_status,
        message="Your studio set enquiry is saved. We will reply with pricing and delivery dates.",
    )


@router.post("/custom", response_model=EnquiryResponse, status_code=status.HTTP_201_CREATED)
def submit_custom_enquiry(
    payload: CustomEnquiryRequest,
    request: Request,
    db: Session = Depends(get_db),  # noqa: B008
) -> EnquiryResponse:
    settings = get_settings()
    if payload.website.strip():
        return EnquiryResponse(
            status="received",
            reference_id=None,
            whatsapp_url=build_owner_whatsapp_link(settings, "Hello Backdrop Imperia", db=db),
            email_status="dropped_honeypot",
            message="Thank you. We have received your brief.",
        )

    _enforce_rate_limit(request, "custom")
    _enforce_turnstile(request, payload.turnstile_token)

    record = CustomEnquiry(
        name=payload.name.strip() if payload.name else None,
        phone=payload.phone.strip(),
        theme_or_design=payload.theme_or_design.strip(),
        width_ft=payload.width_ft.strip(),
        height_ft=payload.height_ft.strip(),
        shoot_date=payload.shoot_date.strip() if payload.shoot_date else None,
        city=payload.city.strip(),
        notes=payload.notes.strip() if payload.notes else None,
        status="new",
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    summary = (
        f"Custom brief #{record.id}: theme={record.theme_or_design}, "
        f"size={record.width_ft}x{record.height_ft} ft, date={record.shoot_date or 'Flexible'}, "
        f"city={record.city}, phone={record.phone}, name={record.name or 'N/A'}."
    )
    email_status = send_owner_email(
        settings,
        subject=f"[Backdrop Imperia] Custom Brief #{record.id} ({record.theme_or_design})",
        body=summary,
    )
    return EnquiryResponse(
        status="received",
        reference_id=int(record.id),
        whatsapp_url=build_owner_whatsapp_link(settings, summary, db=db),
        email_status=email_status,
        message="Your brief is saved. We confirm price and delivery date before you pay.",
    )


@router.post("/contact", response_model=EnquiryResponse, status_code=status.HTTP_201_CREATED)
def submit_contact_message(
    payload: ContactMessageRequest,
    request: Request,
    db: Session = Depends(get_db),  # noqa: B008
) -> EnquiryResponse:
    settings = get_settings()
    if payload.website.strip():
        return EnquiryResponse(
            status="received",
            reference_id=None,
            whatsapp_url=build_owner_whatsapp_link(settings, "Hello Backdrop Imperia", db=db),
            email_status="dropped_honeypot",
            message="Thank you. We have received your message.",
        )

    _enforce_rate_limit(request, "contact")
    _enforce_turnstile(request, payload.turnstile_token)

    record = ContactMessage(
        name=payload.name.strip(),
        phone=payload.phone.strip(),
        email=payload.email.strip() if payload.email else None,
        message=payload.message.strip(),
        status="new",
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    summary = (
        f"Contact message #{record.id}: from {record.name} ({record.phone}). "
        f"Message: {record.message}"
    )
    email_status = send_owner_email(
        settings,
        subject=f"[Backdrop Imperia] Contact Message #{record.id}",
        body=summary,
    )
    return EnquiryResponse(
        status="received",
        reference_id=int(record.id),
        whatsapp_url=build_owner_whatsapp_link(settings, summary, db=db),
        email_status=email_status,
        message="Message received. You can also continue directly on WhatsApp below.",
    )
