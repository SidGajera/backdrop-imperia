from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.cache import get_cache
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    ACCESS_COOKIE_NAME,
    ACCESS_TTL_MINUTES,
    LOCKOUT_MINUTES,
    MAX_FAILED_LOGINS,
    REFRESH_COOKIE_NAME,
    REFRESH_TTL_DAYS,
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
    verify_password,
    verify_totp_code,
)
from app.integrations.storage import get_storage_adapter
from app.models.catalog import (
    Collection,
    MediaAsset,
    Product,
    ProductCollection,
    ProductVariant,
)
from app.models.enquiry import ContactMessage, CustomEnquiry, Redirect, StudioSetEnquiry
from app.models.order import Order, Review
from app.models.user import AuditLog, User
from app.repositories.media import upsert_media_asset
from app.schemas.admin import (
    AdminCollectionCreate,
    AdminCollectionUpdate,
    AdminEnquiryStatusUpdate,
    AdminLoginRequest,
    AdminMediaRegister,
    AdminMediaUpdate,
    AdminOrderStatusUpdate,
    AdminProductCreate,
    AdminProductUpdate,
    AdminRedirectCreate,
    AdminRedirectUpdate,
    AdminReviewModeration,
    AdminUserOut,
    AdminVariantCreate,
    AdminVariantUpdate,
    AuditLogOut,
)
from app.schemas.media import (
    ALLOWED_IMAGE_MIMES,
    ALLOWED_VIDEO_MIMES,
    MediaAssetRegisterRequest,
    SignedUploadRequest,
    SignedUploadResponse,
)
from app.services.audit import record_audit_log

router = APIRouter(prefix="/admin", tags=["admin"])


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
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


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(REFRESH_COOKIE_NAME, path="/")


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


def require_roles(*allowed_roles: str) -> Callable[..., User]:
    def dependency(user: User = Depends(get_current_admin)) -> User:  # noqa: B008
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role permissions for this action.",
            )
        return user

    return dependency


# ---------------- Auth ----------------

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

    if user is None or user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email, password, or authenticator code.",
        )

    if user.locked_until is not None:
        locked = (
            user.locked_until
            if user.locked_until.tzinfo is not None
            else user.locked_until.replace(tzinfo=UTC)
        )
        if locked > now:
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail="Account temporarily locked due to repeated failed attempts.",
            )

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= MAX_FAILED_LOGINS:
            user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email, password, or authenticator code.",
        )

    if not user.totp_enabled or not user.totp_secret:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="TOTP 2FA is required for admin login.",
        )

    if not verify_totp_code(user.totp_secret, payload.totp_code):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= MAX_FAILED_LOGINS:
            user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email, password, or authenticator code.",
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    db.commit()

    access_token = create_access_token(user.id, user.role, settings)
    refresh_token, jti = create_refresh_token(user.id, settings)
    get_cache().set(f"refresh:active:{jti}", str(user.id), REFRESH_TTL_DAYS * 86400)
    _set_auth_cookies(response, access_token, refresh_token)

    record_audit_log(db, user, "login", "user", user.id, {"email": user.email}, request)
    return AdminUserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        status=user.status,
        totp_enabled=user.totp_enabled,
    )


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
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    cache = get_cache()
    old_jti = str(payload["jti"])
    if cache.get(f"refresh:revoked:{old_jti}") is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has already been rotated.",
        )

    user = db.get(User, int(payload["sub"]))
    if user is None or user.status != "active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid user.")

    # Rotate: revoke old JTI and issue new pair.
    cache.delete(f"refresh:active:{old_jti}")
    cache.set(f"refresh:revoked:{old_jti}", "1", REFRESH_TTL_DAYS * 86400)

    new_access = create_access_token(user.id, user.role, settings)
    new_refresh, new_jti = create_refresh_token(user.id, settings)
    cache.set(f"refresh:active:{new_jti}", str(user.id), REFRESH_TTL_DAYS * 86400)
    _set_auth_cookies(response, new_access, new_refresh)

    return AdminUserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        status=user.status,
        totp_enabled=user.totp_enabled,
    )


@router.post("/auth/logout")
def admin_logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    settings = get_settings()
    raw = request.cookies.get(REFRESH_COOKIE_NAME)
    if raw:
        payload = decode_refresh_token(raw, settings)
        if payload and "jti" in payload:
            jti = str(payload["jti"])
            get_cache().delete(f"refresh:active:{jti}")
            get_cache().set(f"refresh:revoked:{jti}", "1", REFRESH_TTL_DAYS * 86400)

    access = request.cookies.get(ACCESS_COOKIE_NAME)
    actor: User | None = None
    if access:
        ap = decode_access_token(access, settings)
        if ap and "sub" in ap:
            actor = db.get(User, int(ap["sub"]))

    _clear_auth_cookies(response)
    record_audit_log(db, actor, "logout", "user", actor.id if actor else "unknown", None, request)
    return {"status": "logged_out"}


@router.get("/auth/me", response_model=AdminUserOut)
def admin_me(user: User = Depends(get_current_admin)) -> AdminUserOut:  # noqa: B008
    return AdminUserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        status=user.status,
        totp_enabled=user.totp_enabled,
    )


# ---------------- Products & Variants ----------------

@router.get("/products")
def admin_list_products(
    _: User = Depends(require_roles("owner", "admin", "staff")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    products = list(
        db.scalars(
            select(Product)
            .options(selectinload(Product.variants), selectinload(Product.media_assets))
            .order_by(Product.id.desc())
        ).all()
    )
    storage = get_storage_adapter()
    return [
        {
            "id": p.id,
            "slug": p.slug,
            "name": p.name,
            "occasion": p.occasion,
            "style": p.style,
            "badge": p.badge,
            "short_description": p.short_description,
            "starting_price_paise": p.starting_price_paise,
            "is_featured": p.is_featured,
            "status": p.status,
            "variants": [
                {
                    "id": v.id,
                    "sku": v.sku,
                    "size_label": v.size_label,
                    "price_paise": v.price_paise,
                    "status": v.status,
                }
                for v in sorted(p.variants, key=lambda x: (x.sort_order, x.id))
            ],
            "media": [
                {
                    "id": m.id,
                    "object_key": m.object_key,
                    "public_url": storage.get_public_url(m.object_key),
                    "alt_text": m.alt_text,
                }
                for m in sorted(p.media_assets, key=lambda x: (x.sort_order, x.id))
            ],
        }
        for p in products
    ]


@router.post("/products", status_code=status.HTTP_201_CREATED)
def admin_create_product(
    payload: AdminProductCreate,
    request: Request,
    actor: User = Depends(require_roles("owner", "admin")),  # noqa: B008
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
        starting_price_paise=payload.starting_price_paise,
        is_featured=payload.is_featured,
        status=payload.status,
    )
    db.add(product)
    db.flush()

    for idx, v in enumerate(payload.variants):
        db.add(
            ProductVariant(
                product_id=product.id,
                sku=v.sku.strip().upper(),
                size_label=v.size_label.strip(),
                width_ft=v.width_ft,
                height_ft=v.height_ft,
                price_paise=v.price_paise,
                sort_order=v.sort_order or idx,
                status=v.status,
            )
        )

    if payload.collection_slugs:
        cols = db.scalars(
            select(Collection).where(Collection.slug.in_(payload.collection_slugs))
        ).all()
        for idx, col in enumerate(cols):
            db.add(
                ProductCollection(product_id=product.id, collection_id=col.id, sort_order=idx)
            )

    db.commit()
    db.refresh(product)
    record_audit_log(
        db,
        actor,
        "create",
        "product",
        product.id,
        {"slug": product.slug, "status": product.status},
        request,
    )
    return {"id": product.id, "slug": product.slug, "name": product.name, "status": product.status}


@router.patch("/products/{product_id}")
def admin_update_product(
    product_id: int,
    payload: AdminProductUpdate,
    request: Request,
    actor: User = Depends(require_roles("owner", "admin")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(product, field, value)
    db.commit()
    record_audit_log(db, actor, "update", "product", product.id, changes, request)
    return {"id": product.id, "slug": product.slug, "status": product.status}


@router.post("/products/{product_id}/variants", status_code=status.HTTP_201_CREATED)
def admin_create_variant(
    product_id: int,
    payload: AdminVariantCreate,
    request: Request,
    actor: User = Depends(require_roles("owner", "admin")),  # noqa: B008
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
        sort_order=payload.sort_order,
        status=payload.status,
    )
    db.add(variant)
    db.commit()
    db.refresh(variant)
    record_audit_log(
        db, actor, "create", "product_variant", variant.id, {"sku": variant.sku}, request
    )
    return {"id": variant.id, "sku": variant.sku, "price_paise": variant.price_paise}


@router.patch("/variants/{variant_id}")
def admin_update_variant(
    variant_id: int,
    payload: AdminVariantUpdate,
    request: Request,
    actor: User = Depends(require_roles("owner", "admin")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    variant = db.get(ProductVariant, variant_id)
    if variant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Variant not found.")
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(variant, field, value)
    db.commit()
    record_audit_log(db, actor, "update", "product_variant", variant.id, changes, request)
    return {"id": variant.id, "sku": variant.sku, "price_paise": variant.price_paise}


# ---------------- Collections ----------------

@router.get("/collections")
def admin_list_collections(
    _: User = Depends(require_roles("owner", "admin", "staff")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    cols = db.scalars(select(Collection).order_by(Collection.sort_order.asc(), Collection.id.asc()))
    return [
        {
            "id": c.id,
            "slug": c.slug,
            "name": c.name,
            "intro_copy": c.intro_copy,
            "sort_order": c.sort_order,
            "status": c.status,
        }
        for c in cols
    ]


@router.post("/collections", status_code=status.HTTP_201_CREATED)
def admin_create_collection(
    payload: AdminCollectionCreate,
    request: Request,
    actor: User = Depends(require_roles("owner", "admin")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    col = Collection(**payload.model_dump())
    db.add(col)
    db.commit()
    db.refresh(col)
    record_audit_log(db, actor, "create", "collection", col.id, {"slug": col.slug}, request)
    return {"id": col.id, "slug": col.slug, "name": col.name}


@router.patch("/collections/{collection_id}")
def admin_update_collection(
    collection_id: int,
    payload: AdminCollectionUpdate,
    request: Request,
    actor: User = Depends(require_roles("owner", "admin")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    col = db.get(Collection, collection_id)
    if col is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found.")
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(col, field, value)
    db.commit()
    record_audit_log(db, actor, "update", "collection", col.id, changes, request)
    return {"id": col.id, "slug": col.slug, "status": col.status}


# ---------------- Media ----------------

@router.get("/media")
def admin_list_media(
    _: User = Depends(require_roles("owner", "admin", "staff")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    storage = get_storage_adapter()
    rows = db.scalars(select(MediaAsset).order_by(MediaAsset.id.desc()).limit(100))
    return [
        {
            "id": m.id,
            "object_key": m.object_key,
            "public_url": storage.get_public_url(m.object_key),
            "alt_text": m.alt_text,
            "product_id": m.product_id,
            "sort_order": m.sort_order,
            "status": m.status,
        }
        for m in rows
    ]


@router.post("/media/upload-url", response_model=SignedUploadResponse)
def admin_media_upload_url(
    payload: SignedUploadRequest,
    _: User = Depends(require_roles("owner", "admin")),  # noqa: B008
) -> SignedUploadResponse:
    settings = get_settings()
    allowed = ALLOWED_IMAGE_MIMES if payload.asset_type == "images" else ALLOWED_VIDEO_MIMES
    if payload.content_type not in allowed:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported media content type.",
        )
    if payload.max_bytes > settings.media_max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="File exceeds max upload size.",
        )
    now = datetime.now(UTC)
    asset_id = payload.asset_id or uuid4().hex[:16]
    ext = payload.ext.lower().lstrip(".")
    object_key = f"media/{payload.asset_type}/{now:%Y}/{now:%m}/{asset_id}/{payload.variant}.{ext}"
    spec = get_storage_adapter().create_signed_upload(
        object_key=object_key,
        content_type=payload.content_type,
        max_bytes=payload.max_bytes,
    )
    return SignedUploadResponse(
        driver=spec.driver,
        object_key=spec.object_key,
        upload_url=spec.upload_url,
        method=spec.method,
        headers=spec.headers,
        expires_at=spec.expires_at,
        public_url=spec.public_url,
    )


@router.post("/media/register", status_code=status.HTTP_201_CREATED)
def admin_register_media(
    payload: AdminMediaRegister,
    request: Request,
    actor: User = Depends(require_roles("owner", "admin")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    asset = upsert_media_asset(
        db,
        MediaAssetRegisterRequest(
            object_key=payload.object_key,
            asset_type=payload.asset_type,
            mime_type=payload.mime_type,
            width=payload.width,
            height=payload.height,
            alt_text=payload.alt_text.strip(),
            product_id=payload.product_id,
            sort_order=payload.sort_order,
            status=payload.status,
        ),
    )
    record_audit_log(
        db,
        actor,
        "register",
        "media_asset",
        asset.id,
        {"object_key": asset.object_key, "product_id": asset.product_id},
        request,
    )
    return {
        "id": asset.id,
        "object_key": asset.object_key,
        "public_url": get_storage_adapter().get_public_url(asset.object_key),
        "alt_text": asset.alt_text,
        "product_id": asset.product_id,
    }


@router.patch("/media/{media_id}")
def admin_update_media(
    media_id: int,
    payload: AdminMediaUpdate,
    request: Request,
    actor: User = Depends(require_roles("owner", "admin")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    asset = db.get(MediaAsset, media_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media asset not found.")
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(asset, field, value)
    db.commit()
    record_audit_log(db, actor, "update", "media_asset", asset.id, changes, request)
    return {"id": asset.id, "product_id": asset.product_id, "alt_text": asset.alt_text}


# ---------------- Orders ----------------

@router.get("/orders")
def admin_list_orders(
    before_id: int | None = None,
    limit: int = 50,
    _: User = Depends(require_roles("owner", "admin", "staff")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    capped = max(1, min(limit, 100))
    stmt = select(Order).where(Order.deleted_at.is_(None))
    if before_id is not None:
        stmt = stmt.where(Order.id < before_id)
    orders = db.scalars(stmt.order_by(Order.id.desc()).limit(capped))
    return [
        {
            "id": o.id,
            "public_id": o.public_id,
            "order_number": o.order_number,
            "customer_name": o.customer_name,
            "customer_phone": o.customer_phone,
            "status": o.status,
            "payment_method": o.payment_method,
            "total_paise": o.total_paise,
            "invoice_number": o.invoice_number,
            "created_at": o.created_at.isoformat() if o.created_at else None,
        }
        for o in orders
    ]


@router.patch("/orders/{order_id}/status")
def admin_update_order_status(
    order_id: int,
    payload: AdminOrderStatusUpdate,
    request: Request,
    actor: User = Depends(require_roles("owner", "admin", "staff")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    previous = order.status
    order.status = payload.status
    if payload.status == "delivered" and order.delivered_at is None:
        order.delivered_at = datetime.now(UTC)
    db.commit()
    record_audit_log(
        db,
        actor,
        "status_change",
        "order",
        order.id,
        {"order_number": order.order_number, "from": previous, "to": payload.status},
        request,
    )
    return {"id": order.id, "order_number": order.order_number, "status": order.status}


# ---------------- Enquiries ----------------

@router.get("/enquiries")
def admin_list_enquiries(
    _: User = Depends(require_roles("owner", "admin", "staff")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, list[dict[str, Any]]]:
    studio = db.scalars(select(StudioSetEnquiry).order_by(StudioSetEnquiry.id.desc()).limit(50))
    custom = db.scalars(select(CustomEnquiry).order_by(CustomEnquiry.id.desc()).limit(50))
    contact = db.scalars(select(ContactMessage).order_by(ContactMessage.id.desc()).limit(50))
    return {
        "studio": [
            {
                "id": e.id,
                "name": e.name,
                "phone": e.phone,
                "city": e.city,
                "set_tier": e.set_tier,
                "status": e.status,
            }
            for e in studio
        ],
        "custom": [
            {
                "id": e.id,
                "name": e.name,
                "phone": e.phone,
                "theme_or_design": e.theme_or_design,
                "size": f"{e.width_ft}x{e.height_ft} ft",
                "city": e.city,
                "status": e.status,
            }
            for e in custom
        ],
        "contact": [
            {
                "id": e.id,
                "name": e.name,
                "phone": e.phone,
                "message": e.message,
                "status": e.status,
            }
            for e in contact
        ],
    }


@router.patch("/enquiries/{kind}/{enquiry_id}")
def admin_update_enquiry(
    kind: str,
    enquiry_id: int,
    payload: AdminEnquiryStatusUpdate,
    request: Request,
    actor: User = Depends(require_roles("owner", "admin", "staff")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    record: StudioSetEnquiry | CustomEnquiry | ContactMessage | None
    if kind == "studio":
        record = db.get(StudioSetEnquiry, enquiry_id)
    elif kind == "custom":
        record = db.get(CustomEnquiry, enquiry_id)
    elif kind == "contact":
        record = db.get(ContactMessage, enquiry_id)
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid enquiry kind.")
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enquiry not found.")
    previous = record.status
    record.status = payload.status
    if isinstance(record, StudioSetEnquiry) and payload.admin_notes is not None:
        record.admin_notes = payload.admin_notes
    db.commit()
    record_audit_log(
        db,
        actor,
        "status_change",
        f"enquiry_{kind}",
        record.id,
        {"from": previous, "to": payload.status},
        request,
    )
    return {"id": record.id, "kind": kind, "status": record.status}


# ---------------- Reviews ----------------

@router.get("/reviews")
def admin_list_reviews(
    _: User = Depends(require_roles("owner", "admin", "staff")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    rows = db.scalars(select(Review).order_by(Review.id.desc()).limit(100))
    return [
        {
            "id": r.id,
            "product_id": r.product_id,
            "reviewer_name": r.reviewer_name,
            "rating": r.rating,
            "body": r.body,
            "status": r.status,
            "is_verified_purchase": r.is_verified_purchase,
        }
        for r in rows
    ]


@router.patch("/reviews/{review_id}")
def admin_moderate_review(
    review_id: int,
    payload: AdminReviewModeration,
    request: Request,
    actor: User = Depends(require_roles("owner", "admin", "staff")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    review = db.get(Review, review_id)
    if review is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found.")
    previous = review.status
    review.status = payload.status
    db.commit()
    record_audit_log(
        db,
        actor,
        "moderate",
        "review",
        review.id,
        {"from": previous, "to": payload.status},
        request,
    )
    return {"id": review.id, "status": review.status}


# ---------------- Redirects ----------------

@router.get("/redirects")
def admin_list_redirects(
    _: User = Depends(require_roles("owner", "admin")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    rows = db.scalars(select(Redirect).order_by(Redirect.id.desc()))
    return [
        {
            "id": r.id,
            "from_path": r.from_path,
            "to_path": r.to_path,
            "status_code": r.status_code,
            "is_active": r.is_active,
            "hit_count": r.hit_count,
        }
        for r in rows
    ]


@router.post("/redirects", status_code=status.HTTP_201_CREATED)
def admin_create_redirect(
    payload: AdminRedirectCreate,
    request: Request,
    actor: User = Depends(require_roles("owner", "admin")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    redir = Redirect(**payload.model_dump())
    db.add(redir)
    db.commit()
    db.refresh(redir)
    record_audit_log(
        db,
        actor,
        "create",
        "redirect",
        redir.id,
        {"from_path": redir.from_path, "to_path": redir.to_path},
        request,
    )
    return {"id": redir.id, "from_path": redir.from_path, "to_path": redir.to_path}


@router.patch("/redirects/{redirect_id}")
def admin_update_redirect(
    redirect_id: int,
    payload: AdminRedirectUpdate,
    request: Request,
    actor: User = Depends(require_roles("owner", "admin")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    redir = db.get(Redirect, redirect_id)
    if redir is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Redirect not found.")
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(redir, field, value)
    db.commit()
    record_audit_log(db, actor, "update", "redirect", redir.id, changes, request)
    return {"id": redir.id, "from_path": redir.from_path, "to_path": redir.to_path}


@router.delete("/redirects/{redirect_id}")
def admin_delete_redirect(
    redirect_id: int,
    request: Request,
    actor: User = Depends(require_roles("owner", "admin")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    redir = db.get(Redirect, redirect_id)
    if redir is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Redirect not found.")
    from_path = redir.from_path
    db.delete(redir)
    db.commit()
    record_audit_log(
        db, actor, "delete", "redirect", redirect_id, {"from_path": from_path}, request
    )
    return {"status": "deleted"}


# ---------------- Audit log ----------------

@router.get("/audit-log", response_model=list[AuditLogOut])
def admin_audit_log(
    before_id: int | None = None,
    limit: int = 50,
    _: User = Depends(require_roles("owner", "admin")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[AuditLogOut]:
    capped = max(1, min(limit, 100))
    stmt = select(AuditLog)
    if before_id is not None:
        stmt = stmt.where(AuditLog.id < before_id)
    rows = db.scalars(stmt.order_by(AuditLog.id.desc()).limit(capped))
    return [
        AuditLogOut(
            id=row.id,
            actor_user_id=row.actor_user_id,
            action=row.action,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            changes_json=row.changes_json,
            ip_address=row.ip_address,
            created_at=row.created_at,
        )
        for row in rows
    ]
