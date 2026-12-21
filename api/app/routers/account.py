"""Customer account endpoints under /api/v1/account (isolated from admin auth & cookies)."""

from __future__ import annotations

import hmac
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import Response as RawResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.core.customer_auth import (
    ACCESS_TTL_MINUTES,
    CODE_TTL_MINUTES,
    CONSENT_VERSION,
    CUST_ACCESS_COOKIE,
    CUST_CSRF_COOKIE,
    CUST_CSRF_HEADER,
    CUST_REFRESH_COOKIE,
    MAX_CODE_ATTEMPTS,
    REFRESH_TTL_DAYS,
    customer_lockout_minutes,
    decode_customer_token,
    dummy_verify_customer_password,
    generate_customer_csrf,
    generate_login_code,
    generate_magic_token,
    generate_share_token,
    hash_customer_password,
    hash_otp_or_token,
    issue_customer_tokens,
    summarize_user_agent,
    verify_customer_csrf,
    verify_customer_password,
)
from app.core.database import get_db
from app.core.rate_limit import get_rate_limiter
from app.core.urls import site_url
from app.integrations.customer_mail import (
    clear_dev_mail_sink,
    get_dev_mail_sink,
    send_deletion_confirmation_email,
    send_login_code_email,
    send_new_device_email,
    send_orders_linked_email,
)
from app.integrations.turnstile import verify_turnstile_token
from app.models.catalog import Product
from app.models.customer import (
    Address,
    BackInStockRequest,
    Customer,
    CustomerSecurityEvent,
    CustomerSession,
    DataExportRequest,
    LoginCode,
    Shortlist,
    ShortlistItem,
)
from app.models.growth import NewsletterConsentLog, NewsletterSubscriber
from app.models.order import Order, Review
from app.schemas.account import (
    AddressCreateRequest,
    AddressOut,
    AddressUpdateRequest,
    BackInStockCreateRequest,
    CustomerPasswordLoginRequest,
    CustomerProfileOut,
    CustomerSessionOut,
    GenericMessageOut,
    ProfileUpdateRequest,
    RequestCodeRequest,
    SetPasswordRequest,
    ShortlistCreateRequest,
    ShortlistItemAddRequest,
    ShortlistShareToggleRequest,
    VerifyCodeRequest,
    VerifyMagicLinkRequest,
)
from app.services.commerce import to_order_summary
from app.services.invoice import generate_gst_invoice_pdf

router = APIRouter(prefix="/account", tags=["account"])

GENERIC_CODE_MSG = (
    "If that email is valid, we sent a 6 digit sign-in code and magic link. "
    "It expires in 10 minutes."
)


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()[:64]
    return (request.client.host if request.client else "unknown")[:64]


def _ua(request: Request) -> str:
    return (request.headers.get("user-agent") or "")[:255]


def _log_security_event(
    db: Session,
    event_type: str,
    request: Request,
    customer_id: int | None = None,
    detail: dict[str, Any] | None = None,
) -> None:
    db.add(
        CustomerSecurityEvent(
            customer_id=customer_id,
            event_type=event_type,
            ip_address=_client_ip(request),
            user_agent=_ua(request),
            detail_json=detail,
        )
    )


def _rate_limit(request: Request, bucket: str, ident: str, limit: int, window_s: int) -> None:
    decision = get_rate_limiter().check(
        key=f"cust:{bucket}:{ident}",
        limit=limit,
        window_seconds=window_s,
    )
    if not decision.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait a moment and try again.",
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )


def _set_customer_cookies(
    response: Response,
    settings: Settings,
    access_jwt: str,
    refresh_jwt: str,
    csrf_token: str,
) -> None:
    secure = settings.is_production
    response.set_cookie(
        CUST_ACCESS_COOKIE,
        access_jwt,
        max_age=ACCESS_TTL_MINUTES * 60,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        CUST_REFRESH_COOKIE,
        refresh_jwt,
        max_age=REFRESH_TTL_DAYS * 86400,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/api/v1/account",
    )
    response.set_cookie(
        CUST_CSRF_COOKIE,
        csrf_token,
        max_age=REFRESH_TTL_DAYS * 86400,
        httponly=False,
        secure=secure,
        samesite="lax",
        path="/",
    )


def _clear_customer_cookies(response: Response) -> None:
    response.delete_cookie(CUST_ACCESS_COOKIE, path="/")
    response.delete_cookie(CUST_REFRESH_COOKIE, path="/api/v1/account")
    response.delete_cookie(CUST_CSRF_COOKIE, path="/")


def _require_csrf(request: Request) -> None:
    cookie_val = request.cookies.get(CUST_CSRF_COOKIE)
    header_val = request.headers.get(CUST_CSRF_HEADER)
    if not verify_customer_csrf(cookie_val, header_val):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Security token missing or expired. Please refresh and try again.",
        )


def get_current_customer(
    request: Request,
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> Customer:
    token = request.cookies.get(CUST_ACCESS_COOKIE)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Please sign in to access your account.",
        )
    try:
        payload = decode_customer_token(settings, token, expected_typ="cust_access")
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session expired. Please sign in again.",
        ) from exc

    public_id = payload.get("sub")
    if not isinstance(public_id, str):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session.")

    cust = db.scalar(
        select(Customer).where(
            Customer.public_id == public_id,
            Customer.deleted_at.is_(None),
            Customer.status == "active",
        )
    )
    if cust is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account unavailable.")
    return cust


def _to_profile_out(db: Session, cust: Customer) -> CustomerProfileOut:
    count = (
        db.scalar(select(func.count(Order.id)).where(Order.customer_id == cust.id)) or 0
    )
    return CustomerProfileOut(
        public_id=cust.public_id,
        email=cust.email,
        email_verified=cust.email_verified_at is not None,
        full_name=cust.full_name,
        phone=cust.phone,
        has_password=bool(cust.password_hash),
        marketing_consent=cust.marketing_consent,
        marketing_consent_at=cust.marketing_consent_at,
        consent_version=cust.consent_version,
        linked_orders_count=int(count),
        created_at=cust.created_at,
    )


def _complete_sign_in(
    db: Session,
    request: Request,
    response: Response,
    settings: Settings,
    email: str,
    *,
    marketing_consent: bool = False,
    consent_version: str = CONSENT_VERSION,
    method: str = "code",
) -> Customer:
    now = datetime.now(UTC)
    cust = db.scalar(
        select(Customer).where(Customer.email == email, Customer.deleted_at.is_(None))
    )
    is_new_customer = cust is None
    if cust is None:
        default_name = email.split("@", 1)[0].replace(".", " ").title()[:160] or "Customer"
        cust = Customer(
            email=email,
            email_verified_at=now,
            full_name=default_name,
            phone=None,
            marketing_consent=marketing_consent,
            marketing_consent_at=now if marketing_consent else None,
            consent_version=consent_version if marketing_consent else CONSENT_VERSION,
            status="active",
        )
        db.add(cust)
        db.flush()
    else:
        if cust.email_verified_at is None:
            cust.email_verified_at = now
        if marketing_consent and not cust.marketing_consent:
            cust.marketing_consent = True
            cust.marketing_consent_at = now
            cust.consent_version = consent_version
        cust.failed_login_attempts = 0
        cust.locked_until = None

    # Link any guest orders placed with this verified email.
    unlinked_orders = list(
        db.scalars(
            select(Order).where(
                func.lower(Order.customer_email) == email.lower(),
                Order.customer_id.is_(None),
            )
        ).all()
    )
    linked_nums: list[str] = []
    for o in unlinked_orders:
        o.customer_id = cust.id
        linked_nums.append(o.order_number)

    if linked_nums:
        send_orders_linked_email(settings, to_email=email, order_numbers=linked_nums)
        _log_security_event(
            db,
            "guest_orders_linked",
            request,
            cust.id,
            {"order_numbers": linked_nums},
        )

    device_label = summarize_user_agent(_ua(request))
    existing_sessions = (
        db.scalar(
            select(func.count(CustomerSession.id)).where(
                CustomerSession.customer_id == cust.id,
                CustomerSession.device_label == device_label,
                CustomerSession.revoked_at.is_(None),
            )
        )
        or 0
    )

    access_jwt, refresh_jwt, jti, fam, refresh_exp = issue_customer_tokens(settings, cust.public_id)
    csrf_token = generate_customer_csrf()
    db.add(
        CustomerSession(
            customer_id=cust.id,
            jti=jti,
            token_family_id=fam,
            ip_address=_client_ip(request),
            user_agent=_ua(request),
            device_label=device_label,
            expires_at=refresh_exp,
        )
    )
    _log_security_event(
        db,
        f"login_{method}",
        request,
        cust.id,
        {"new_customer": is_new_customer, "device": device_label},
    )
    db.commit()
    db.refresh(cust)

    if not is_new_customer and existing_sessions == 0 and cust.email:
        send_new_device_email(
            settings,
            to_email=cust.email,
            device_label=device_label,
            ip_address=_client_ip(request),
        )

    _set_customer_cookies(response, settings, access_jwt, refresh_jwt, csrf_token)
    return cust


# --- Dev/Test Mail Sink (404 in production) ---


@router.get("/_test/mail-sink", include_in_schema=False)
def test_mail_sink(
    email: str | None = Query(default=None),
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> dict[str, Any]:
    if settings.is_production:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found.")
    return {"messages": get_dev_mail_sink(email)}


@router.delete("/_test/mail-sink", include_in_schema=False)
def test_clear_mail_sink(
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> dict[str, str]:
    if settings.is_production:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found.")
    clear_dev_mail_sink()
    return {"status": "cleared"}


# --- Auth Flow ---


@router.post("/request-code", response_model=GenericMessageOut)
def request_login_code(
    payload: RequestCodeRequest,
    request: Request,
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> GenericMessageOut:
    # Always return identical response (no account enumeration).
    if payload.website.strip():
        return GenericMessageOut(message=GENERIC_CODE_MSG)

    ip = _client_ip(request)
    _rate_limit(request, "req_code_ip", ip, limit=15, window_s=600)
    _rate_limit(request, "req_code_email", payload.email, limit=5, window_s=600)
    if not verify_turnstile_token(settings, payload.turnstile_token, ip):
        return GenericMessageOut(message=GENERIC_CODE_MSG)

    code = generate_login_code()
    magic_token = generate_magic_token()
    expires = datetime.now(UTC) + timedelta(minutes=CODE_TTL_MINUTES)

    db.add(
        LoginCode(
            email=payload.email,
            code_hash=hash_otp_or_token(settings, code),
            magic_token_hash=hash_otp_or_token(settings, magic_token),
            attempts=0,
            expires_at=expires,
            ip_address=ip,
        )
    )
    _log_security_event(
        db,
        "code_requested",
        request,
        None,
        {"email_hash": hash_otp_or_token(settings, payload.email)[:16]},
    )
    db.commit()

    link = site_url(f"/account/login?token={magic_token}")
    send_login_code_email(settings, to_email=payload.email, code=code, magic_link=link)
    return GenericMessageOut(message=GENERIC_CODE_MSG)


@router.post("/verify-code", response_model=CustomerProfileOut)
def verify_login_code(
    payload: VerifyCodeRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> CustomerProfileOut:
    _rate_limit(request, "verify_ip", _client_ip(request), limit=20, window_s=600)
    _rate_limit(request, "verify_email", payload.email, limit=10, window_s=600)

    record = db.scalar(
        select(LoginCode)
        .where(LoginCode.email == payload.email, LoginCode.used_at.is_(None))
        .order_by(LoginCode.id.desc())
        .limit(1)
    )
    now = datetime.now(UTC)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="That code is invalid or expired. Please request a new code.",
        )

    exp = record.expires_at if record.expires_at.tzinfo else record.expires_at.replace(tzinfo=UTC)
    if exp < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="That code expired. Please request a new 6 digit code.",
        )
    if record.attempts >= MAX_CODE_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many incorrect attempts. Please request a new code.",
            headers={"Retry-After": "60"},
        )

    submitted_hash = hash_otp_or_token(settings, payload.code)
    if not hmac.compare_digest(record.code_hash, submitted_hash):
        record.attempts += 1
        db.commit()
        remaining = max(0, MAX_CODE_ATTEMPTS - record.attempts)
        if remaining == 0:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many incorrect attempts. Please request a new code.",
                headers={"Retry-After": "60"},
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"That code does not match. {remaining} attempts left.",
        )

    record.used_at = now
    cust = _complete_sign_in(
        db,
        request,
        response,
        settings,
        payload.email,
        marketing_consent=payload.marketing_consent,
        consent_version=payload.consent_version,
        method="code",
    )
    return _to_profile_out(db, cust)


@router.post("/verify-magic-link", response_model=CustomerProfileOut)
def verify_magic_link(
    payload: VerifyMagicLinkRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> CustomerProfileOut:
    _rate_limit(request, "magic_ip", _client_ip(request), limit=20, window_s=600)
    token_hash = hash_otp_or_token(settings, payload.token)
    record = db.scalar(
        select(LoginCode).where(
            LoginCode.magic_token_hash == token_hash,
            LoginCode.used_at.is_(None),
        )
    )
    now = datetime.now(UTC)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This sign-in link is invalid or already used. Request a new code.",
        )
    exp = record.expires_at if record.expires_at.tzinfo else record.expires_at.replace(tzinfo=UTC)
    if exp < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This sign-in link expired. Please request a new code.",
        )
    record.used_at = now
    cust = _complete_sign_in(
        db, request, response, settings, record.email, method="magic_link"
    )
    return _to_profile_out(db, cust)


@router.post("/login-password", response_model=CustomerProfileOut)
def login_with_password(
    payload: CustomerPasswordLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> CustomerProfileOut:
    _rate_limit(request, "pw_ip", _client_ip(request), limit=15, window_s=600)
    _rate_limit(request, "pw_email", payload.email, limit=8, window_s=600)
    cust = db.scalar(
        select(Customer).where(Customer.email == payload.email, Customer.deleted_at.is_(None))
    )
    now = datetime.now(UTC)
    if cust is None or not cust.password_hash:
        dummy_verify_customer_password(payload.password)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password. You can also sign in with an email code.",
        )
    if cust.locked_until is not None:
        lu = (
            cust.locked_until
            if cust.locked_until.tzinfo
            else cust.locked_until.replace(tzinfo=UTC)
        )
        if lu > now:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed attempts. Please wait a few minutes or use an email code.",
                headers={"Retry-After": "60"},
            )
    if not verify_customer_password(payload.password, cust.password_hash):
        cust.failed_login_attempts += 1
        lock_mins = customer_lockout_minutes(cust.failed_login_attempts)
        if lock_mins:
            cust.locked_until = now + timedelta(minutes=lock_mins)
        _log_security_event(db, "password_login_failed", request, cust.id)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password. You can also sign in with an email code.",
        )

    signed_in = _complete_sign_in(db, request, response, settings, payload.email, method="password")
    return _to_profile_out(db, signed_in)


@router.post("/refresh", response_model=GenericMessageOut)
def refresh_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> GenericMessageOut:
    raw = request.cookies.get(CUST_REFRESH_COOKIE)
    if not raw:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not signed in.")
    try:
        payload = decode_customer_token(settings, raw, expected_typ="cust_refresh")
    except jwt.PyJWTError as exc:
        _clear_customer_cookies(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired."
        ) from exc

    jti = payload.get("jti")
    fam = payload.get("fam")
    sub = payload.get("sub")
    sess = db.scalar(select(CustomerSession).where(CustomerSession.jti == jti))
    if sess is None or sess.revoked_at is not None:
        # Family reuse detection: revoke every active session in this family.
        if isinstance(fam, str):
            active_fam = db.scalars(
                select(CustomerSession).where(
                    CustomerSession.token_family_id == fam,
                    CustomerSession.revoked_at.is_(None),
                )
            ).all()
            now = datetime.now(UTC)
            for s in active_fam:
                s.revoked_at = now
            db.commit()
        _clear_customer_cookies(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Session invalidated."
        )

    if not isinstance(sub, str):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session.")
    access_jwt, refresh_jwt, new_jti, new_fam, new_exp = issue_customer_tokens(
        settings, sub, family_id=sess.token_family_id
    )
    now = datetime.now(UTC)
    sess.revoked_at = now
    sess.replaced_by_jti = new_jti
    db.add(
        CustomerSession(
            customer_id=sess.customer_id,
            jti=new_jti,
            token_family_id=new_fam,
            ip_address=_client_ip(request),
            user_agent=_ua(request),
            device_label=summarize_user_agent(_ua(request)),
            expires_at=new_exp,
        )
    )
    db.commit()
    csrf = generate_customer_csrf()
    _set_customer_cookies(response, settings, access_jwt, refresh_jwt, csrf)
    return GenericMessageOut(message="Session refreshed.")


@router.post("/logout", response_model=GenericMessageOut)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> GenericMessageOut:
    _require_csrf(request)
    raw = request.cookies.get(CUST_REFRESH_COOKIE)
    if raw:
        try:
            payload = decode_customer_token(settings, raw, expected_typ="cust_refresh")
            sess = db.scalar(
                select(CustomerSession).where(CustomerSession.jti == payload.get("jti"))
            )
            if sess and sess.revoked_at is None:
                sess.revoked_at = datetime.now(UTC)
                db.commit()
        except jwt.PyJWTError:
            pass
    _clear_customer_cookies(response)
    return GenericMessageOut(message="Signed out.")


@router.post("/logout-all", response_model=GenericMessageOut)
def logout_all(
    request: Request,
    response: Response,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> GenericMessageOut:
    _require_csrf(request)
    now = datetime.now(UTC)
    active = db.scalars(
        select(CustomerSession).where(
            CustomerSession.customer_id == cust.id,
            CustomerSession.revoked_at.is_(None),
        )
    ).all()
    for s in active:
        s.revoked_at = now
    _log_security_event(db, "logout_all", request, cust.id)
    db.commit()
    _clear_customer_cookies(response)
    return GenericMessageOut(message="Signed out of all devices.")


@router.get("/sessions", response_model=list[CustomerSessionOut])
def list_sessions(
    request: Request,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> list[CustomerSessionOut]:
    current_jti: str | None = None
    raw = request.cookies.get(CUST_REFRESH_COOKIE)
    if raw:
        try:
            current_jti = str(decode_customer_token(settings, raw, "cust_refresh").get("jti"))
        except jwt.PyJWTError:
            current_jti = None
    rows = db.scalars(
        select(CustomerSession)
        .where(
            CustomerSession.customer_id == cust.id,
            CustomerSession.revoked_at.is_(None),
        )
        .order_by(CustomerSession.created_at.desc())
    ).all()
    return [
        CustomerSessionOut(
            public_id=s.public_id,
            device_label=s.device_label,
            ip_address=s.ip_address,
            is_current=s.jti == current_jti,
            created_at=s.created_at,
            expires_at=s.expires_at,
        )
        for s in rows
    ]


@router.delete("/sessions/{public_id}", response_model=GenericMessageOut)
def revoke_session(
    public_id: str,
    request: Request,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> GenericMessageOut:
    _require_csrf(request)
    sess = db.scalar(
        select(CustomerSession).where(
            CustomerSession.public_id == public_id,
            CustomerSession.customer_id == cust.id,
        )
    )
    if sess is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    sess.revoked_at = datetime.now(UTC)
    db.commit()
    return GenericMessageOut(message="Device signed out.")


# --- Profile, Optional Password, Consent, Export & Delete ---


@router.get("/me", response_model=CustomerProfileOut)
def get_profile(
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> CustomerProfileOut:
    return _to_profile_out(db, cust)


@router.patch("/me", response_model=CustomerProfileOut)
def update_profile(
    payload: ProfileUpdateRequest,
    request: Request,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> CustomerProfileOut:
    _require_csrf(request)
    if payload.full_name is not None:
        cust.full_name = payload.full_name.strip()
    if "phone" in payload.model_fields_set:
        cust.phone = payload.phone
    if payload.marketing_consent is not None:
        cust.marketing_consent = payload.marketing_consent
        cust.marketing_consent_at = datetime.now(UTC) if payload.marketing_consent else None
        cust.consent_version = payload.consent_version
        _log_security_event(
            db,
            "marketing_consent_updated",
            request,
            cust.id,
            {"granted": payload.marketing_consent, "version": payload.consent_version},
        )
    db.commit()
    db.refresh(cust)
    return _to_profile_out(db, cust)


@router.post("/password", response_model=GenericMessageOut)
def set_optional_password(
    payload: SetPasswordRequest,
    request: Request,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> GenericMessageOut:
    _require_csrf(request)
    cust.password_hash = hash_customer_password(payload.new_password)
    _log_security_event(db, "password_set", request, cust.id)
    db.commit()
    return GenericMessageOut(message="Password saved.")


@router.post("/export-data")
def request_data_export(
    request: Request,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    _require_csrf(request)
    addresses = db.scalars(select(Address).where(Address.customer_id == cust.id)).all()
    orders = db.scalars(select(Order).where(Order.customer_id == cust.id)).all()
    shortlists = db.scalars(
        select(Shortlist)
        .options(selectinload(Shortlist.items))
        .where(Shortlist.customer_id == cust.id)
    ).all()
    bis_rows = db.scalars(
        select(BackInStockRequest).where(
            (BackInStockRequest.customer_id == cust.id)
            | (BackInStockRequest.email == (cust.email or ""))
        )
    ).all()
    nl_rows = (
        db.scalars(
            select(NewsletterSubscriber).where(NewsletterSubscriber.email == cust.email)
        ).all()
        if cust.email
        else []
    )
    review_rows = db.scalars(select(Review).where(Review.customer_id == cust.id)).all()
    sec_rows = db.scalars(
        select(CustomerSecurityEvent)
        .where(CustomerSecurityEvent.customer_id == cust.id)
        .order_by(CustomerSecurityEvent.created_at.desc())
        .limit(100)
    ).all()
    snapshot: dict[str, Any] = {
        "exported_at": datetime.now(UTC).isoformat(),
        "profile": {
            "public_id": cust.public_id,
            "email": cust.email,
            "full_name": cust.full_name,
            "phone": cust.phone,
            "marketing_consent": cust.marketing_consent,
            "consent_version": cust.consent_version,
        },
        "addresses": [
            {
                "recipient_name": a.recipient_name,
                "phone": a.phone,
                "line1": a.line1,
                "city": a.city,
                "state": a.state,
                "pin_code": a.pin_code,
            }
            for a in addresses
        ],
        "orders": [
            {
                "order_number": o.order_number,
                "status": o.status,
                "total_paise": o.total_paise,
                "legal_retention": o.legal_retention,
                "created_at": o.created_at.isoformat(),
            }
            for o in orders
        ],
        "shortlists": [
            {"name": sl.name, "product_ids": [i.product_id for i in sl.items]}
            for sl in shortlists
        ],
        "back_in_stock_requests": [
            {"product_id": r.product_id, "status": r.status, "created_at": r.created_at.isoformat()}
            for r in bis_rows
        ],
        "newsletter_subscriptions": [
            {
                "status": n.status,
                "consent_version": n.consent_version,
                "confirmed_at": n.confirmed_at.isoformat() if n.confirmed_at else None,
            }
            for n in nl_rows
        ],
        "reviews": [
            {"product_id": r.product_id, "rating": r.rating, "body": r.body, "status": r.status}
            for r in review_rows
        ],
        "security_events": [
            {"event_type": e.event_type, "created_at": e.created_at.isoformat()}
            for e in sec_rows
        ],
    }
    req = DataExportRequest(customer_id=cust.id, status="ready", payload_json=snapshot)
    db.add(req)
    _log_security_event(db, "data_exported", request, cust.id)
    db.commit()
    return {"public_id": req.public_id, "status": req.status, "data": snapshot}


@router.get("/export-data")
def list_data_exports(
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(DataExportRequest)
        .where(DataExportRequest.customer_id == cust.id)
        .order_by(DataExportRequest.created_at.desc())
        .limit(10)
    ).all()
    return [
        {"public_id": r.public_id, "status": r.status, "created_at": r.created_at.isoformat()}
        for r in rows
    ]


@router.delete("/me", response_model=GenericMessageOut)
def delete_account(
    request: Request,
    response: Response,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> GenericMessageOut:
    _require_csrf(request)
    orig_email = cust.email
    now = datetime.now(UTC)

    # Anonymize PII while preserving invoice audit linkage under GST law.
    cust.email = f"deleted-{cust.public_id.lower()}@removed.invalid"
    cust.full_name = "Deleted Customer"
    cust.phone = None
    cust.password_hash = None
    cust.marketing_consent = False
    cust.marketing_consent_at = None
    cust.status = "deleted"
    cust.deleted_at = now

    for addr in db.scalars(select(Address).where(Address.customer_id == cust.id)).all():
        db.delete(addr)
    for sl in db.scalars(select(Shortlist).where(Shortlist.customer_id == cust.id)).all():
        db.delete(sl)
    for s in db.scalars(
        select(CustomerSession).where(
            CustomerSession.customer_id == cust.id, CustomerSession.revoked_at.is_(None)
        )
    ).all():
        s.revoked_at = now

    # Anonymize linked orders while keeping GST accounting records (legal_retention=True).
    for o in db.scalars(select(Order).where(Order.customer_id == cust.id)).all():
        addr_json = dict(o.shipping_address_json or {})
        o.customer_name = "Deleted Customer"
        o.customer_phone = ""
        o.customer_email = None
        o.shipping_address_json = {
            "city": addr_json.get("city", ""),
            "state": addr_json.get("state", ""),
            "country": addr_json.get("country", "India"),
            "anonymized": True,
        }
        o.notes = None
        o.legal_retention = True
        o.anonymized_at = now

    for bis in db.scalars(
        select(BackInStockRequest).where(
            (BackInStockRequest.customer_id == cust.id)
            | (BackInStockRequest.email == (orig_email or ""))
        )
    ).all():
        db.delete(bis)

    if orig_email:
        for nl in db.scalars(
            select(NewsletterSubscriber).where(NewsletterSubscriber.email == orig_email)
        ).all():
            nl.status = "unsubscribed"
            nl.unsubscribed_at = now
            nl.email = f"deleted-{cust.public_id.lower()}@removed.invalid"
        db.add(
            NewsletterConsentLog(
                email=f"deleted-{cust.public_id.lower()}@removed.invalid",
                action="unsubscribe",
                consent_version="2026-12-v1",
                consent_text_snapshot="Account deleted and anonymized by customer.",
                source="account_delete",
            )
        )

    _log_security_event(db, "account_deleted", request, cust.id)
    db.commit()

    if orig_email:
        send_deletion_confirmation_email(settings, to_email=orig_email)
    _clear_customer_cookies(response)
    return GenericMessageOut(message="Your account has been deleted.")


# --- Addresses CRUD (strict ownership) ---


def _to_addr_out(a: Address) -> AddressOut:
    return AddressOut(
        id=a.id,
        recipient_name=a.recipient_name,
        phone=a.phone,
        line1=a.line1,
        line2=a.line2,
        city=a.city,
        state=a.state,
        pin_code=a.pin_code,
        country=a.country,
        is_default=a.is_default,
    )


@router.get("/addresses", response_model=list[AddressOut])
def list_addresses(
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[AddressOut]:
    rows = db.scalars(
        select(Address)
        .where(Address.customer_id == cust.id)
        .order_by(Address.is_default.desc(), Address.id.desc())
    ).all()
    return [_to_addr_out(a) for a in rows]


@router.post("/addresses", response_model=AddressOut, status_code=status.HTTP_201_CREATED)
def create_address(
    payload: AddressCreateRequest,
    request: Request,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> AddressOut:
    _require_csrf(request)
    if payload.is_default:
        for old in db.scalars(
            select(Address).where(Address.customer_id == cust.id, Address.is_default.is_(True))
        ).all():
            old.is_default = False
    addr = Address(
        customer_id=cust.id,
        recipient_name=payload.recipient_name.strip(),
        phone=payload.phone,
        line1=payload.line1.strip(),
        line2=payload.line2.strip() if payload.line2 else None,
        city=payload.city.strip(),
        state=payload.state.strip(),
        pin_code=payload.pin_code,
        is_default=payload.is_default,
    )
    db.add(addr)
    db.commit()
    db.refresh(addr)
    return _to_addr_out(addr)


@router.patch("/addresses/{address_id}", response_model=AddressOut)
def update_address(
    address_id: int,
    payload: AddressUpdateRequest,
    request: Request,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> AddressOut:
    _require_csrf(request)
    addr = db.scalar(
        select(Address).where(Address.id == address_id, Address.customer_id == cust.id)
    )
    if addr is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found.")
    if payload.is_default:
        for old in db.scalars(
            select(Address).where(Address.customer_id == cust.id, Address.is_default.is_(True))
        ).all():
            old.is_default = False
    for field in (
        "recipient_name",
        "phone",
        "line1",
        "line2",
        "city",
        "state",
        "pin_code",
        "is_default",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(addr, field, val)
    db.commit()
    db.refresh(addr)
    return _to_addr_out(addr)


@router.delete("/addresses/{address_id}", response_model=GenericMessageOut)
def delete_address(
    address_id: int,
    request: Request,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> GenericMessageOut:
    _require_csrf(request)
    addr = db.scalar(
        select(Address).where(Address.id == address_id, Address.customer_id == cust.id)
    )
    if addr is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found.")
    db.delete(addr)
    db.commit()
    return GenericMessageOut(message="Address removed.")


# --- Orders (strict ownership) ---


@router.get("/orders")
def list_my_orders(
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> list[Any]:
    rows = db.scalars(
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.customer_id == cust.id)
        .order_by(Order.created_at.desc())
        .limit(50)
    ).all()
    return [to_order_summary(o, settings) for o in rows]


@router.get("/orders/{order_number}")
def get_my_order(
    order_number: str,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> Any:
    order = db.scalar(
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.order_number == order_number, Order.customer_id == cust.id)
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    return to_order_summary(order, settings)


@router.get("/orders/{order_number}/invoice.pdf")
def download_my_invoice(
    order_number: str,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> RawResponse:
    order = db.scalar(
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.order_number == order_number, Order.customer_id == cust.id)
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    pdf_bytes = generate_gst_invoice_pdf(order, settings)
    return RawResponse(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{order.order_number}-invoice.pdf"'},
    )


# --- Shortlists (CRUD + Public Read-Only Share) ---


def _serialize_shortlist(db: Session, sl: Shortlist) -> dict[str, Any]:
    product_ids = [i.product_id for i in sl.items]
    prods = (
        {
            p.id: p
            for p in db.scalars(
                select(Product)
                .options(selectinload(Product.media_assets))
                .where(Product.id.in_(product_ids))
            ).all()
        }
        if product_ids
        else {}
    )
    items_out = []
    for item in sl.items:
        prod = prods.get(item.product_id)
        if not prod:
            continue
        first_media = prod.media_assets[0] if prod.media_assets else None
        items_out.append(
            {
                "product_id": prod.id,
                "slug": prod.slug,
                "name": prod.name,
                "starting_price_paise": prod.starting_price_paise,
                "thumb_key": first_media.thumb_storage_key if first_media else None,
            }
        )
    return {
        "id": sl.id,
        "public_id": sl.public_id,
        "name": sl.name,
        "is_public": sl.is_public,
        "share_token": sl.share_token if sl.is_public else None,
        "items": items_out,
    }


@router.get("/shortlists")
def list_shortlists(
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(Shortlist)
        .options(selectinload(Shortlist.items))
        .where(Shortlist.customer_id == cust.id)
        .order_by(Shortlist.id.asc())
    ).all()
    if not rows:
        default_sl = Shortlist(customer_id=cust.id, name="My Shortlist")
        db.add(default_sl)
        db.commit()
        db.refresh(default_sl)
        rows = [default_sl]
    return [_serialize_shortlist(db, sl) for sl in rows]


@router.post("/shortlists", status_code=status.HTTP_201_CREATED)
def create_shortlist(
    payload: ShortlistCreateRequest,
    request: Request,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    _require_csrf(request)
    sl = Shortlist(customer_id=cust.id, name=payload.name.strip())
    db.add(sl)
    db.commit()
    db.refresh(sl)
    return _serialize_shortlist(db, sl)


@router.delete("/shortlists/{shortlist_id}", response_model=GenericMessageOut)
def delete_shortlist(
    shortlist_id: int,
    request: Request,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> GenericMessageOut:
    _require_csrf(request)
    sl = db.scalar(
        select(Shortlist).where(Shortlist.id == shortlist_id, Shortlist.customer_id == cust.id)
    )
    if sl is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shortlist not found.")
    db.delete(sl)
    db.commit()
    return GenericMessageOut(message="Shortlist deleted.")


@router.post("/shortlists/{shortlist_id}/items")
def add_shortlist_item(
    shortlist_id: int,
    payload: ShortlistItemAddRequest,
    request: Request,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    _require_csrf(request)
    sl = db.scalar(
        select(Shortlist)
        .options(selectinload(Shortlist.items))
        .where(Shortlist.id == shortlist_id, Shortlist.customer_id == cust.id)
    )
    if sl is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shortlist not found.")
    if db.get(Product, payload.product_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    exists = db.scalar(
        select(ShortlistItem).where(
            ShortlistItem.shortlist_id == sl.id,
            ShortlistItem.product_id == payload.product_id,
        )
    )
    if exists is None:
        db.add(
            ShortlistItem(
                shortlist_id=sl.id,
                product_id=payload.product_id,
                variant_id=payload.variant_id,
            )
        )
        db.commit()
        db.refresh(sl)
    return _serialize_shortlist(db, sl)


@router.delete("/shortlists/{shortlist_id}/items/{product_id}")
def remove_shortlist_item(
    shortlist_id: int,
    product_id: int,
    request: Request,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    _require_csrf(request)
    sl = db.scalar(
        select(Shortlist)
        .options(selectinload(Shortlist.items))
        .where(Shortlist.id == shortlist_id, Shortlist.customer_id == cust.id)
    )
    if sl is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shortlist not found.")
    item = db.scalar(
        select(ShortlistItem).where(
            ShortlistItem.shortlist_id == sl.id,
            ShortlistItem.product_id == product_id,
        )
    )
    if item:
        db.delete(item)
        db.commit()
        db.refresh(sl)
    return _serialize_shortlist(db, sl)


@router.post("/shortlists/{shortlist_id}/share")
def toggle_shortlist_share(
    shortlist_id: int,
    payload: ShortlistShareToggleRequest,
    request: Request,
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    _require_csrf(request)
    sl = db.scalar(
        select(Shortlist)
        .options(selectinload(Shortlist.items))
        .where(Shortlist.id == shortlist_id, Shortlist.customer_id == cust.id)
    )
    if sl is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shortlist not found.")
    sl.is_public = payload.is_public
    if payload.is_public and not sl.share_token:
        sl.share_token = generate_share_token()
    db.commit()
    db.refresh(sl)
    return _serialize_shortlist(db, sl)


@router.get("/shortlists/public/{share_token}")
def get_public_shortlist(
    share_token: str,
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    sl = db.scalar(
        select(Shortlist)
        .options(selectinload(Shortlist.items))
        .where(Shortlist.share_token == share_token, Shortlist.is_public.is_(True))
    )
    if sl is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shortlist not found.")
    data = _serialize_shortlist(db, sl)
    data.pop("id", None)
    return data


# --- Back-in-stock requests ---


@router.post("/back-in-stock", status_code=status.HTTP_201_CREATED)
def create_back_in_stock_request(
    payload: BackInStockCreateRequest,
    request: Request,
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> dict[str, Any]:
    _rate_limit(request, "bis_ip", _client_ip(request), limit=10, window_s=600)
    cust_id: int | None = None
    target_email = payload.email
    raw_access = request.cookies.get(CUST_ACCESS_COOKIE)
    if raw_access:
        try:
            tok = decode_customer_token(settings, raw_access, "cust_access")
            cust = db.scalar(
                select(Customer).where(
                    Customer.public_id == tok.get("sub"), Customer.deleted_at.is_(None)
                )
            )
            if cust:
                cust_id = cust.id
                if not target_email:
                    target_email = cust.email
        except jwt.PyJWTError:
            pass
    if not target_email:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Enter a valid email address for the restock alert.",
        )
    if db.get(Product, payload.product_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    row = BackInStockRequest(
        customer_id=cust_id,
        email=target_email,
        product_id=payload.product_id,
        variant_id=payload.variant_id,
        status="pending",
    )
    db.add(row)
    db.commit()
    return {"public_id": row.public_id, "status": row.status}


@router.get("/back-in-stock")
def list_my_back_in_stock(
    cust: Customer = Depends(get_current_customer),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(BackInStockRequest)
        .where(BackInStockRequest.customer_id == cust.id)
        .order_by(BackInStockRequest.created_at.desc())
    ).all()
    return [
        {
            "public_id": r.public_id,
            "product_id": r.product_id,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
