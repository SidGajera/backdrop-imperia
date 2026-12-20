"""Admin auth, 2FA, sessions, dashboard, products, variants, and lookup endpoints."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.rbac import has_permission, permissions_for_role
from app.core.security import (
    ACCESS_COOKIE_NAME,
    ACCESS_TTL_MINUTES,
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    REFRESH_TTL_DAYS,
    build_totp_qr_data_url,
    build_totp_uri,
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
    dummy_verify_password,
    generate_csrf_token,
    generate_recovery_codes,
    generate_totp_secret,
    hash_recovery_code,
    lockout_duration_minutes,
    verify_password,
    verify_recovery_code,
    verify_totp_code,
)
from app.core.urls import media_url
from app.models.catalog import (
    Collection,
    MediaAsset,
    Occasion,
    Product,
    ProductCollection,
    ProductMedia,
    ProductOccasion,
    ProductStyle,
    ProductVariant,
    Style,
)
from app.models.enquiry import ContactMessage, CustomEnquiry, Redirect, StudioSetEnquiry
from app.models.order import Order
from app.models.user import AdminRecoveryCode, AdminSession, User
from app.schemas.admin import (
    AdminBulkStatusRequest,
    AdminLoginRequest,
    AdminProductCreate,
    AdminProductUpdate,
    AdminSessionOut,
    AdminTwoFactorConfirmRequest,
    AdminUserOut,
    AdminVariantCreate,
    AdminVariantUpdate,
)
from app.services.audit import client_ip_from_request, record_audit_log

router = APIRouter(prefix="/admin", tags=["admin"])


def _set_auth_cookies(
    response: Response,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
) -> None:
    settings = get_settings()
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=settings.is_production,
        samesite="strict",
        max_age=ACCESS_TTL_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.is_production,
        samesite="strict",
        max_age=REFRESH_TTL_DAYS * 86400,
        path="/",
    )
    # Readable by JS for double-submit X-CSRF-Token header.
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=settings.is_production,
        samesite="strict",
        max_age=REFRESH_TTL_DAYS * 86400,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(REFRESH_COOKIE_NAME, path="/")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")


def _to_user_out(user: User, csrf_token: str | None = None) -> AdminUserOut:
    return AdminUserOut(
        id=user.id,
        public_id=user.public_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        status=user.status,
        totp_enabled=user.totp_enabled,
        permissions=permissions_for_role(user.role),
        csrf_token=csrf_token,
        last_login_at=user.last_login_at,
    )


def _consume_recovery_code(db: Session, user_id: int, raw_code: str) -> bool:
    unused = list(
        db.scalars(
            select(AdminRecoveryCode).where(
                AdminRecoveryCode.user_id == user_id,
                AdminRecoveryCode.used_at.is_(None),
            )
        ).all()
    )
    for row in unused:
        if verify_recovery_code(raw_code, row.code_hash):
            row.used_at = datetime.now(UTC)
            return True
    return False


def get_current_admin(
    request: Request,
    db: Session = Depends(get_db),  # noqa: B008
) -> User:
    token = request.cookies.get(ACCESS_COOKIE_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    payload = decode_access_token(token, get_settings())
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
        )
    user = db.get(User, int(payload["sub"]))
    if user is None or user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is inactive or not found.",
        )
    return user


def require_permission(permission: str) -> Callable[..., User]:
    def dependency(user: User = Depends(get_current_admin)) -> User:  # noqa: B008
        if not has_permission(user.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role permissions for this action.",
            )
        return user

    return dependency


def _sync_product_lookups(db: Session, product: Product) -> None:
    # Sync occasion lookup join table
    occ = db.scalar(
        select(Occasion).where(func.lower(Occasion.name) == product.occasion.strip().lower())
    )
    existing_occ = list(
        db.scalars(select(ProductOccasion).where(ProductOccasion.product_id == product.id)).all()
    )
    for row in existing_occ:
        db.delete(row)
    if occ is not None:
        db.add(ProductOccasion(product_id=product.id, occasion_id=occ.id))

    existing_style = list(
        db.scalars(select(ProductStyle).where(ProductStyle.product_id == product.id)).all()
    )
    for st_row in existing_style:
        db.delete(st_row)
    if product.style:
        st = db.scalar(
            select(Style).where(func.lower(Style.name) == product.style.strip().lower())
        )
        if st is not None:
            db.add(ProductStyle(product_id=product.id, style_id=st.id))


# ---------------- Auth & Sessions ----------------


@router.post("/auth/login", response_model=AdminUserOut)
def admin_login(
    payload: AdminLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
) -> AdminUserOut:
    settings = get_settings()
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    now = datetime.now(UTC)
    generic_err = "Invalid email, password, or verification code."

    if user is None or user.status != "active":
        dummy_verify_password(payload.password)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=generic_err)

    if user.locked_until is not None:
        locked = (
            user.locked_until
            if user.locked_until.tzinfo is not None
            else user.locked_until.replace(tzinfo=UTC)
        )
        if locked > now:
            wait_sec = max(1, int((locked - now).total_seconds()))
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail=f"Account temporarily locked. Please wait {wait_sec} seconds and try again.",
            )

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        lock_mins = lockout_duration_minutes(user.failed_login_attempts)
        if lock_mins is not None:
            user.locked_until = now + timedelta(minutes=lock_mins)
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=generic_err)

    if not user.totp_enabled or not user.totp_secret:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=generic_err)

    used_recovery = False
    code_ok = verify_totp_code(user.totp_secret, payload.totp_code)
    if not code_ok:
        used_recovery = _consume_recovery_code(db, user.id, payload.totp_code)
        code_ok = used_recovery

    if not code_ok:
        user.failed_login_attempts += 1
        lock_mins = lockout_duration_minutes(user.failed_login_attempts)
        if lock_mins is not None:
            user.locked_until = now + timedelta(minutes=lock_mins)
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=generic_err)

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now

    access_token = create_access_token(user.id, user.role, settings)
    refresh_token, jti, family_id = create_refresh_token(user.id, settings)
    csrf_token = generate_csrf_token()
    db.add(
        AdminSession(
            user_id=user.id,
            jti=jti,
            token_family_id=family_id,
            ip_address=client_ip_from_request(request),
            user_agent=request.headers.get("user-agent", "")[:255],
            expires_at=now + timedelta(days=REFRESH_TTL_DAYS),
        )
    )
    db.commit()
    _set_auth_cookies(response, access_token, refresh_token, csrf_token)

    record_audit_log(
        db,
        user,
        "login_recovery" if used_recovery else "login",
        "user",
        user.id,
        after={"email": user.email, "used_recovery_code": used_recovery},
        request=request,
    )
    return _to_user_out(user, csrf_token=csrf_token)


@router.post("/auth/refresh", response_model=AdminUserOut)
def admin_refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
) -> AdminUserOut:
    settings = get_settings()
    raw = request.cookies.get(REFRESH_COOKIE_NAME)
    payload = decode_refresh_token(raw, settings) if raw else None
    if not payload or "sub" not in payload or "jti" not in payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token.")

    old_jti = str(payload["jti"])
    now = datetime.now(UTC)
    session_row = db.scalar(select(AdminSession).where(AdminSession.jti == old_jti))
    if session_row is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session not found.")

    # Reuse detection: revoked token presented again -> revoke ENTIRE family!
    if session_row.revoked_at is not None:
        family_rows = list(
            db.scalars(
                select(AdminSession).where(
                    AdminSession.token_family_id == session_row.token_family_id,
                    AdminSession.revoked_at.is_(None),
                )
            ).all()
        )
        for row in family_rows:
            row.revoked_at = now
        db.commit()
        _clear_auth_cookies(response)
        actor = db.get(User, session_row.user_id)
        record_audit_log(
            db,
            actor,
            "refresh_reuse_detected",
            "admin_session",
            session_row.token_family_id,
            after={"revoked_sessions": len(family_rows)},
            request=request,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session revoked due to token reuse.",
        )

    exp = (
        session_row.expires_at
        if session_row.expires_at.tzinfo is not None
        else session_row.expires_at.replace(tzinfo=UTC)
    )
    if exp <= now:
        session_row.revoked_at = now
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired.")

    user = db.get(User, int(payload["sub"]))
    if user is None or user.status != "active":
        session_row.revoked_at = now
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account inactive.")

    new_access = create_access_token(user.id, user.role, settings)
    new_refresh, new_jti, fam_id = create_refresh_token(
        user.id, settings, family_id=session_row.token_family_id
    )
    csrf_token = request.cookies.get(CSRF_COOKIE_NAME) or generate_csrf_token()

    session_row.revoked_at = now
    session_row.replaced_by_jti = new_jti
    db.add(
        AdminSession(
            user_id=user.id,
            jti=new_jti,
            token_family_id=fam_id,
            ip_address=client_ip_from_request(request),
            user_agent=request.headers.get("user-agent", "")[:255],
            expires_at=now + timedelta(days=REFRESH_TTL_DAYS),
        )
    )
    db.commit()
    _set_auth_cookies(response, new_access, new_refresh, csrf_token)
    return _to_user_out(user, csrf_token=csrf_token)


@router.post("/auth/logout")
def admin_logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    settings = get_settings()
    raw = request.cookies.get(REFRESH_COOKIE_NAME)
    now = datetime.now(UTC)
    if raw:
        payload = decode_refresh_token(raw, settings)
        if payload and "jti" in payload:
            row = db.scalar(select(AdminSession).where(AdminSession.jti == str(payload["jti"])))
            if row is not None and row.revoked_at is None:
                row.revoked_at = now
                db.commit()

    access = request.cookies.get(ACCESS_COOKIE_NAME)
    actor: User | None = None
    if access:
        ap = decode_access_token(access, settings)
        if ap and "sub" in ap:
            actor = db.get(User, int(ap["sub"]))

    _clear_auth_cookies(response)
    record_audit_log(db, actor, "logout", "user", actor.id if actor else "unknown", request=request)
    return {"status": "logged_out"}


@router.post("/auth/logout-all")
def admin_logout_all(
    request: Request,
    response: Response,
    actor: User = Depends(get_current_admin),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    now = datetime.now(UTC)
    rows = list(
        db.scalars(
            select(AdminSession).where(
                AdminSession.user_id == actor.id,
                AdminSession.revoked_at.is_(None),
            )
        ).all()
    )
    for row in rows:
        row.revoked_at = now
    db.commit()
    _clear_auth_cookies(response)
    record_audit_log(
        db,
        actor,
        "logout_all",
        "user",
        actor.id,
        after={"revoked_sessions": len(rows)},
        request=request,
    )
    return {"status": "logged_out_all", "revoked_sessions": len(rows)}


@router.get("/auth/me", response_model=AdminUserOut)
def admin_me(
    request: Request,
    user: User = Depends(get_current_admin),  # noqa: B008
) -> AdminUserOut:
    return _to_user_out(user, csrf_token=request.cookies.get(CSRF_COOKIE_NAME))


@router.get("/auth/sessions", response_model=list[AdminSessionOut])
def admin_list_sessions(
    request: Request,
    actor: User = Depends(get_current_admin),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[AdminSessionOut]:
    current_jti: str | None = None
    raw = request.cookies.get(REFRESH_COOKIE_NAME)
    if raw:
        p = decode_refresh_token(raw, get_settings())
        if p and "jti" in p:
            current_jti = str(p["jti"])
    now = datetime.now(UTC)
    rows = list(
        db.scalars(
            select(AdminSession)
            .where(
                AdminSession.user_id == actor.id,
                AdminSession.revoked_at.is_(None),
                AdminSession.expires_at > now,
            )
            .order_by(AdminSession.created_at.desc())
        ).all()
    )
    return [
        AdminSessionOut(
            public_id=r.public_id,
            ip_address=r.ip_address,
            user_agent=r.user_agent,
            created_at=r.created_at,
            expires_at=r.expires_at,
            is_current=bool(current_jti and r.jti == current_jti),
        )
        for r in rows
    ]


@router.delete("/auth/sessions/{public_id}")
def admin_revoke_session(
    public_id: str,
    request: Request,
    actor: User = Depends(get_current_admin),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    row = db.scalar(
        select(AdminSession).where(
            AdminSession.public_id == public_id,
            AdminSession.user_id == actor.id,
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    row.revoked_at = datetime.now(UTC)
    db.commit()
    record_audit_log(db, actor, "revoke_session", "admin_session", public_id, request=request)
    return {"status": "revoked"}


@router.post("/auth/2fa/setup")
def admin_2fa_setup(
    request: Request,
    actor: User = Depends(get_current_admin),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    settings = get_settings()
    secret = generate_totp_secret()
    uri = build_totp_uri(secret, actor.email, settings.admin_totp_issuer)
    qr_data_url = build_totp_qr_data_url(uri)
    actor.totp_secret = secret
    db.commit()
    record_audit_log(db, actor, "2fa_setup_initiated", "user", actor.id, request=request)
    return {"secret": secret, "otpauth_uri": uri, "qr_data_url": qr_data_url}


@router.post("/auth/2fa/confirm")
def admin_2fa_confirm(
    payload: AdminTwoFactorConfirmRequest,
    request: Request,
    actor: User = Depends(get_current_admin),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    if not actor.totp_secret or not verify_totp_code(actor.totp_secret, payload.code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid 6-digit authenticator code.",
        )
    actor.totp_enabled = True
    # Replace old recovery codes with 10 fresh Argon2id-hashed codes.
    old_codes = list(
        db.scalars(select(AdminRecoveryCode).where(AdminRecoveryCode.user_id == actor.id)).all()
    )
    for row in old_codes:
        db.delete(row)
    plain_codes = generate_recovery_codes()
    for code in plain_codes:
        db.add(AdminRecoveryCode(user_id=actor.id, code_hash=hash_recovery_code(code)))
    db.commit()
    record_audit_log(
        db,
        actor,
        "2fa_confirmed",
        "user",
        actor.id,
        after={"totp_enabled": True, "recovery_codes_issued": len(plain_codes)},
        request=request,
    )
    return {"totp_enabled": True, "recovery_codes": plain_codes}


# ---------------- Dashboard & Lookups ----------------


@router.get("/dashboard")
def admin_dashboard(
    _: User = Depends(require_permission("dashboard:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    now = datetime.now(UTC)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=6)

    today_orders = int(
        db.scalar(
            select(func.count(Order.id)).where(
                Order.deleted_at.is_(None), Order.created_at >= today_start
            )
        )
        or 0
    )
    today_revenue_paise = int(
        db.scalar(
            select(func.coalesce(func.sum(Order.total_paise), 0)).where(
                Order.deleted_at.is_(None),
                Order.created_at >= today_start,
                Order.status.in_(("paid", "printing", "shipped", "delivered")),
            )
        )
        or 0
    )
    week_orders = int(
        db.scalar(
            select(func.count(Order.id)).where(
                Order.deleted_at.is_(None), Order.created_at >= week_start
            )
        )
        or 0
    )
    week_revenue_paise = int(
        db.scalar(
            select(func.coalesce(func.sum(Order.total_paise), 0)).where(
                Order.deleted_at.is_(None),
                Order.created_at >= week_start,
                Order.status.in_(("paid", "printing", "shipped", "delivered")),
            )
        )
        or 0
    )
    pending_orders = int(
        db.scalar(
            select(func.count(Order.id)).where(
                Order.deleted_at.is_(None),
                Order.status.in_(("pending_payment", "whatsapp_enquiry", "paid", "printing")),
            )
        )
        or 0
    )
    new_enquiries = (
        int(
            db.scalar(
                select(func.count(StudioSetEnquiry.id)).where(StudioSetEnquiry.status == "new")
            )
            or 0
        )
        + int(
            db.scalar(select(func.count(CustomEnquiry.id)).where(CustomEnquiry.status == "new"))
            or 0
        )
        + int(
            db.scalar(select(func.count(ContactMessage.id)).where(ContactMessage.status == "new"))
            or 0
        )
    )

    total_products = int(
        db.scalar(select(func.count(Product.id)).where(Product.deleted_at.is_(None))) or 0
    )
    products_with_media = select(ProductMedia.product_id).distinct()
    missing_photos = int(
        db.scalar(
            select(func.count(Product.id)).where(
                Product.deleted_at.is_(None),
                Product.status == "published",
                Product.id.not_in(products_with_media),
            )
        )
        or 0
    )
    missing_alt = int(
        db.scalar(
            select(func.count(MediaAsset.id)).where(
                MediaAsset.deleted_at.is_(None),
                or_(MediaAsset.alt_text.is_(None), func.length(func.trim(MediaAsset.alt_text)) < 3),
            )
        )
        or 0
    )
    missing_seo = int(
        db.scalar(
            select(func.count(Product.id)).where(
                Product.deleted_at.is_(None),
                Product.status == "published",
                or_(
                    Product.seo_title.is_(None),
                    Product.seo_description.is_(None),
                    func.trim(Product.seo_title) == "",
                    func.trim(Product.seo_description) == "",
                ),
            )
        )
        or 0
    )

    return {
        "today_orders": today_orders,
        "today_revenue_paise": today_revenue_paise,
        "week_orders": week_orders,
        "week_revenue_paise": week_revenue_paise,
        "pending_orders": pending_orders,
        "new_enquiries": new_enquiries,
        "total_products": total_products,
        "warnings": {
            "products_missing_photos": missing_photos,
            "media_missing_alt_text": missing_alt,
            "products_missing_seo": missing_seo,
        },
    }


@router.get("/lookups")
def admin_lookups(
    _: User = Depends(require_permission("products:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    occasions = db.scalars(
        select(Occasion).order_by(Occasion.sort_order.asc(), Occasion.name.asc())
    )
    styles = db.scalars(select(Style).order_by(Style.sort_order.asc(), Style.name.asc()))
    collections = db.scalars(
        select(Collection).order_by(Collection.sort_order.asc(), Collection.name.asc())
    )
    return {
        "occasions": [{"id": o.id, "slug": o.slug, "name": o.name} for o in occasions],
        "styles": [{"id": s.id, "slug": s.slug, "name": s.name} for s in styles],
        "collections": [{"id": c.id, "slug": c.slug, "name": c.name} for c in collections],
    }


# ---------------- Products & Variants ----------------


def _serialize_product(p: Product) -> dict[str, Any]:
    return {
        "id": p.id,
        "public_id": p.public_id,
        "slug": p.slug,
        "name": p.name,
        "occasion": p.occasion,
        "style": p.style,
        "badge": p.badge,
        "short_description": p.short_description,
        "description": p.description,
        "seo_title": p.seo_title,
        "seo_description": p.seo_description,
        "starting_price_paise": p.starting_price_paise,
        "is_featured": p.is_featured,
        "status": p.status,
        "variants": [
            {
                "id": v.id,
                "sku": v.sku,
                "size_label": v.size_label,
                "width_ft": v.width_ft,
                "height_ft": v.height_ft,
                "price_paise": v.price_paise,
                "stock_qty": v.stock_qty,
                "sort_order": v.sort_order,
                "status": v.status,
            }
            for v in sorted(p.variants, key=lambda x: (x.sort_order, x.id))
        ],
        "media": [
            {
                "id": m.id,
                "storage_key": m.storage_key or m.object_key,
                "object_key": m.object_key,
                "public_url": media_url(m.storage_key or m.object_key),
                "alt_text": m.alt_text,
                "sort_order": m.sort_order,
            }
            for m in sorted(p.media_assets, key=lambda x: (x.sort_order, x.id))
            if m.deleted_at is None
        ],
    }


@router.get("/products")
def admin_list_products(
    q: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    occasion: str | None = None,
    before_id: int | None = None,
    limit: int = Query(default=30, ge=1, le=100),
    _: User = Depends(require_permission("products:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    stmt = (
        select(Product)
        .where(Product.deleted_at.is_(None))
        .options(selectinload(Product.variants), selectinload(Product.media_assets))
    )
    if before_id is not None:
        stmt = stmt.where(Product.id < before_id)
    if status_filter:
        stmt = stmt.where(Product.status == status_filter)
    if occasion:
        stmt = stmt.where(func.lower(Product.occasion) == occasion.strip().lower())
    if q and q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Product.name.ilike(like), Product.slug.ilike(like)))

    rows = list(db.scalars(stmt.order_by(Product.id.desc()).limit(limit + 1)).all())
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    return {
        "items": [_serialize_product(p) for p in page_rows],
        "next_cursor": page_rows[-1].id if has_more and page_rows else None,
        "has_more": has_more,
    }


@router.get("/products/{product_id}")
def admin_get_product(
    product_id: int,
    _: User = Depends(require_permission("products:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    product = db.scalar(
        select(Product)
        .where(Product.id == product_id, Product.deleted_at.is_(None))
        .options(selectinload(Product.variants), selectinload(Product.media_assets))
    )
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    data = _serialize_product(product)
    col_slugs = list(
        db.scalars(
            select(Collection.slug)
            .join(ProductCollection, ProductCollection.collection_id == Collection.id)
            .where(ProductCollection.product_id == product.id)
        ).all()
    )
    data["collection_slugs"] = col_slugs
    return data


@router.post("/products", status_code=status.HTTP_201_CREATED)
def admin_create_product(
    payload: AdminProductCreate,
    request: Request,
    actor: User = Depends(require_permission("products:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    existing = db.scalar(select(Product).where(Product.slug == payload.slug))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Product slug '{payload.slug}' already exists.",
        )

    product = Product(
        slug=payload.slug,
        name=payload.name.strip(),
        occasion=payload.occasion.strip(),
        style=payload.style.strip() if payload.style else None,
        badge=payload.badge.strip() if payload.badge else None,
        short_description=payload.short_description.strip(),
        description=payload.description.strip() if payload.description else None,
        hsn_code=payload.hsn_code.strip(),
        seo_title=payload.seo_title.strip() if payload.seo_title else None,
        seo_description=payload.seo_description.strip() if payload.seo_description else None,
        starting_price_paise=payload.starting_price_paise,
        is_featured=payload.is_featured,
        status=payload.status,
    )
    db.add(product)
    db.flush()
    _sync_product_lookups(db, product)

    for idx, v in enumerate(payload.variants):
        db.add(
            ProductVariant(
                product_id=product.id,
                sku=v.sku.strip().upper(),
                size_label=v.size_label.strip(),
                width_ft=v.width_ft,
                height_ft=v.height_ft,
                price_paise=v.price_paise,
                stock_qty=v.stock_qty,
                sort_order=v.sort_order or idx,
                status=v.status,
            )
        )

    if payload.collection_slugs:
        cols = db.scalars(
            select(Collection).where(Collection.slug.in_(payload.collection_slugs))
        ).all()
        for idx, col in enumerate(cols):
            db.add(ProductCollection(product_id=product.id, collection_id=col.id, sort_order=idx))

    db.commit()
    db.refresh(product)
    record_audit_log(
        db,
        actor,
        "create",
        "product",
        product.id,
        after={"slug": product.slug, "name": product.name, "status": product.status},
        request=request,
    )
    return {
        "id": product.id,
        "public_id": product.public_id,
        "slug": product.slug,
        "name": product.name,
        "status": product.status,
    }


@router.patch("/products/{product_id}")
def admin_update_product(
    product_id: int,
    payload: AdminProductUpdate,
    request: Request,
    actor: User = Depends(require_permission("products:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    product = db.get(Product, product_id)
    if product is None or product.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    changes = payload.model_dump(exclude_unset=True)
    collection_slugs = changes.pop("collection_slugs", None)
    before = {k: getattr(product, k) for k in changes}
    old_slug = product.slug

    if "slug" in changes and changes["slug"] != old_slug:
        conflict = db.scalar(
            select(Product).where(Product.slug == changes["slug"], Product.id != product.id)
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Product slug '{changes['slug']}' already exists.",
            )
        from_path = f"/product/{old_slug}"
        to_path = f"/product/{changes['slug']}"
        existing_redir = db.scalar(select(Redirect).where(Redirect.from_path == from_path))
        if existing_redir is None:
            db.add(Redirect(from_path=from_path, to_path=to_path, status_code=301, is_active=True))
        else:
            existing_redir.to_path = to_path
            existing_redir.is_active = True

    for field, value in changes.items():
        setattr(product, field, value)

    if "occasion" in changes or "style" in changes:
        _sync_product_lookups(db, product)

    if collection_slugs is not None:
        old_links = list(
            db.scalars(
                select(ProductCollection).where(ProductCollection.product_id == product.id)
            ).all()
        )
        for lnk in old_links:
            db.delete(lnk)
        if collection_slugs:
            cols = db.scalars(select(Collection).where(Collection.slug.in_(collection_slugs))).all()
            for idx, col in enumerate(cols):
                db.add(
                    ProductCollection(product_id=product.id, collection_id=col.id, sort_order=idx)
                )

    db.commit()
    after = {k: getattr(product, k) for k in changes}
    record_audit_log(
        db, actor, "update", "product", product.id, before=before, after=after, request=request
    )
    return {"id": product.id, "slug": product.slug, "status": product.status}


@router.post("/products/bulk-status")
def admin_bulk_product_status(
    payload: AdminBulkStatusRequest,
    request: Request,
    actor: User = Depends(require_permission("products:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    rows = list(db.scalars(select(Product).where(Product.id.in_(payload.product_ids))).all())
    for p in rows:
        p.status = payload.status
    db.commit()
    record_audit_log(
        db,
        actor,
        "bulk_status",
        "product",
        f"{len(rows)}_items",
        after={"product_ids": [p.id for p in rows], "status": payload.status},
        request=request,
    )
    return {"updated": len(rows), "status": payload.status}


@router.post("/products/{product_id}/variants", status_code=status.HTTP_201_CREATED)
def admin_create_variant(
    product_id: int,
    payload: AdminVariantCreate,
    request: Request,
    actor: User = Depends(require_permission("products:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    variant = ProductVariant(
        product_id=product.id,
        sku=payload.sku.strip().upper(),
        size_label=payload.size_label.strip(),
        width_ft=payload.width_ft,
        height_ft=payload.height_ft,
        price_paise=payload.price_paise,
        stock_qty=payload.stock_qty,
        sort_order=payload.sort_order,
        status=payload.status,
    )
    db.add(variant)
    db.commit()
    db.refresh(variant)
    record_audit_log(
        db,
        actor,
        "create",
        "product_variant",
        variant.id,
        after={"sku": variant.sku, "price_paise": variant.price_paise},
        request=request,
    )
    return {
        "id": variant.id,
        "sku": variant.sku,
        "price_paise": variant.price_paise,
        "stock_qty": variant.stock_qty,
    }


@router.patch("/variants/{variant_id}")
def admin_update_variant(
    variant_id: int,
    payload: AdminVariantUpdate,
    request: Request,
    actor: User = Depends(require_permission("products:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    variant = db.get(ProductVariant, variant_id)
    if variant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Variant not found.")
    changes = payload.model_dump(exclude_unset=True)
    before = {k: getattr(variant, k) for k in changes}
    for field, value in changes.items():
        setattr(variant, field, value)
    db.commit()
    after = {k: getattr(variant, k) for k in changes}
    record_audit_log(
        db,
        actor,
        "update",
        "product_variant",
        variant.id,
        before=before,
        after=after,
        request=request,
    )
    return {
        "id": variant.id,
        "sku": variant.sku,
        "price_paise": variant.price_paise,
        "stock_qty": variant.stock_qty,
    }


@router.delete("/variants/{variant_id}")
def admin_delete_variant(
    variant_id: int,
    request: Request,
    actor: User = Depends(require_permission("products:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    variant = db.get(ProductVariant, variant_id)
    if variant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Variant not found.")
    sku = variant.sku
    db.delete(variant)
    db.commit()
    record_audit_log(
        db, actor, "delete", "product_variant", variant_id, before={"sku": sku}, request=request
    )
    return {"status": "deleted"}
