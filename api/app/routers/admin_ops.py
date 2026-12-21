"""Admin operations: collections, orders, enquiries, reviews, redirects, coupons,
customers (masked), site settings, users, and audit log."""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import HTMLResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.rbac import allowed_next_order_statuses, is_valid_order_transition
from app.core.security import hash_password
from app.models.catalog import Collection
from app.models.customer import Customer
from app.models.enquiry import ContactMessage, CustomEnquiry, Redirect, StudioSetEnquiry
from app.models.order import Coupon, Order, OrderNote, OrderRefund, Review
from app.models.telemetry import AnalyticsEvent
from app.models.user import AdminRecoveryCode, AdminSession, AuditLog, SiteSetting, User
from app.routers.admin import require_permission
from app.schemas.admin import (
    AdminCollectionCreate,
    AdminCollectionUpdate,
    AdminCouponCreate,
    AdminCouponUpdate,
    AdminEnquiryStatusUpdate,
    AdminOrderNoteCreate,
    AdminOrderRefundCreate,
    AdminOrderStatusUpdate,
    AdminPasswordResetRequest,
    AdminRedirectCreate,
    AdminRedirectUpdate,
    AdminReviewModeration,
    AdminSiteSettingsUpdate,
    AdminUserCreate,
    AdminUserUpdate,
    AuditLogOut,
)
from app.services.audit import record_audit_log

router = APIRouter(prefix="/admin", tags=["admin-ops"])
public_settings_router = APIRouter(tags=["public-settings"])

SETTING_KEYS = (
    "seller_legal_name",
    "seller_address",
    "gstin",
    "grievance_officer_name",
    "grievance_officer_email",
    "grievance_officer_phone",
    "contact_email",
    "contact_phone",
    "whatsapp_number",
    "announcement_bar",
    "cod_enabled",
    "cod_max_order_paise",
    "bulk_discount_enabled",
    "bulk_discount_tiers_json",
    "promo_bar_items_json",
    "first_order_offer_text",
    "policy_shipping_title",
    "policy_shipping_body",
    "policy_privacy_title",
    "policy_privacy_body",
    "policy_terms_title",
    "policy_terms_body",
    "policy_footer_note",
    "shipping_flat_fee_paise",
    "free_shipping_threshold_paise",
    "shipping_city_overrides_json",
    "payment_online_enabled",
    "payment_whatsapp_enabled",
    "payment_methods_label",
    "payment_gateway_label",
    "social_links_json",
    "price_filter_buckets_json",
)

SETTING_DEFAULTS: dict[str, str] = {
    "cod_enabled": "false",
    "cod_max_order_paise": "500000",
    "bulk_discount_enabled": "false",
    "bulk_discount_tiers_json": "",
    "promo_bar_items_json": "",
    "first_order_offer_text": "",
    "shipping_flat_fee_paise": "0",
    "free_shipping_threshold_paise": "0",
    "shipping_city_overrides_json": "",
    "payment_online_enabled": "true",
    "payment_whatsapp_enabled": "true",
    "payment_methods_label": "UPI, cards and netbanking via Razorpay",
    "payment_gateway_label": "Razorpay",
    "policy_shipping_title": "Shipping and returns",
    "policy_shipping_body": (
        "Delivery time: Printed to order in Surat and dispatched by courier.\n"
        "Delivery charges: Shown clearly at checkout before payment.\n"
        "Damaged or wrong print: Contact us on WhatsApp with photos for replacement.\n"
        "Returns and refunds: Terms apply as agreed at order confirmation.\n"
        "Custom prints: Made to your exact wall size and confirmed before printing."
    ),
    "policy_privacy_title": "Privacy",
    "policy_privacy_body": (
        "What we collect: name, phone, address and order details needed to print, "
        "deliver and support your order.\n"
        "Why we collect it: to confirm size and delivery date, issue GST invoices, "
        "ship your order and answer enquiries.\n"
        "We do not sell your personal data.\n"
        "India DPDP Act rights: request access, correction or deletion of your personal "
        "data from your account page or by emailing us.\n"
        "Cookies and analytics: marketing tags stay blocked until you opt in via the "
        "consent banner."
    ),
    "policy_terms_title": "Terms of sale",
    "policy_terms_body": (
        "Orders are confirmed after we agree size, print preview and delivery date.\n"
        "Prices are in Indian rupees (INR).\n"
        "Payment: Paid online via supported checkout options or confirmed via WhatsApp enquiry.\n"
        "Governing law: Subject to applicable Indian law and Surat jurisdiction."
    ),
    "policy_footer_note": "Have these reviewed by a lawyer before launch.",
}


def _mask_phone(phone: str | None) -> str:
    if not phone:
        return ""
    digits = phone.strip()
    if len(digits) <= 4:
        return "*" * len(digits)
    return f"{'*' * (len(digits) - 4)}{digits[-4:]}"


def _mask_email(email: str | None) -> str:
    if not email or "@" not in email:
        return ""
    local, domain = email.split("@", 1)
    prefix = local[:2] if len(local) >= 2 else local[:1]
    return f"{prefix}***@{domain}"


def _whatsapp_link(phone: str | None, text: str) -> str:
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if not digits:
        return ""
    if len(digits) == 10:
        digits = f"91{digits}"
    base = get_settings().whatsapp_share_base_url.rstrip("/")
    return f"{base}/{digits}?text={quote(text)}"


def _load_settings_dict(db: Session) -> dict[str, str]:
    rows = list(db.scalars(select(SiteSetting)).all())
    data = {k: SETTING_DEFAULTS.get(k, "") for k in SETTING_KEYS}
    for row in rows:
        data[row.setting_key] = row.value_text
    return data


# ---------------- Public Site Settings ----------------


@public_settings_router.get("/site-settings")
def public_site_settings(db: Session = Depends(get_db)) -> dict[str, str]:  # noqa: B008
    return _load_settings_dict(db)


# ---------------- Collections ----------------


@router.get("/collections")
def admin_list_collections(
    _: User = Depends(require_permission("collections:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    cols = db.scalars(select(Collection).order_by(Collection.sort_order.asc(), Collection.id.asc()))
    return [
        {
            "id": c.id,
            "slug": c.slug,
            "name": c.name,
            "collection_type": c.collection_type,
            "intro_copy": c.intro_copy,
            "seo_title": c.seo_title,
            "seo_description": c.seo_description,
            "sort_order": c.sort_order,
            "status": c.status,
        }
        for c in cols
    ]


@router.post("/collections", status_code=status.HTTP_201_CREATED)
def admin_create_collection(
    payload: AdminCollectionCreate,
    request: Request,
    actor: User = Depends(require_permission("collections:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    col = Collection(**payload.model_dump())
    db.add(col)
    db.commit()
    db.refresh(col)
    record_audit_log(
        db, actor, "create", "collection", col.id, after={"slug": col.slug}, request=request
    )
    return {"id": col.id, "slug": col.slug, "name": col.name}


@router.patch("/collections/{collection_id}")
def admin_update_collection(
    collection_id: int,
    payload: AdminCollectionUpdate,
    request: Request,
    actor: User = Depends(require_permission("collections:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    col = db.get(Collection, collection_id)
    if col is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found.")
    changes = payload.model_dump(exclude_unset=True)
    before = {k: getattr(col, k) for k in changes}
    for field, value in changes.items():
        setattr(col, field, value)
    db.commit()
    record_audit_log(
        db,
        actor,
        "update",
        "collection",
        col.id,
        before=before,
        after={k: getattr(col, k) for k in changes},
        request=request,
    )
    return {"id": col.id, "slug": col.slug, "status": col.status}


@router.delete("/collections/{collection_id}")
def admin_delete_collection(
    collection_id: int,
    request: Request,
    actor: User = Depends(require_permission("collections:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    col = db.get(Collection, collection_id)
    if col is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found.")
    slug = col.slug
    db.delete(col)
    db.commit()
    record_audit_log(
        db, actor, "delete", "collection", collection_id, before={"slug": slug}, request=request
    )
    return {"status": "deleted"}


# ---------------- Orders ----------------


@router.get("/orders")
def admin_list_orders(
    status_filter: str | None = Query(default=None, alias="status"),
    payment_method: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    before_id: int | None = None,
    limit: int = Query(default=30, ge=1, le=100),
    _: User = Depends(require_permission("orders:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    stmt = select(Order).where(Order.deleted_at.is_(None))
    if status_filter:
        stmt = stmt.where(Order.status == status_filter)
    if payment_method:
        stmt = stmt.where(Order.payment_method == payment_method)
    if date_from:
        stmt = stmt.where(Order.created_at >= datetime.fromisoformat(date_from))
    if date_to:
        stmt = stmt.where(Order.created_at <= datetime.fromisoformat(date_to))
    if before_id is not None:
        stmt = stmt.where(Order.id < before_id)

    rows = list(db.scalars(stmt.order_by(Order.id.desc()).limit(limit + 1)).all())
    has_more = len(rows) > limit
    page = rows[:limit]
    return {
        "items": [
            {
                "id": o.id,
                "public_id": o.public_id,
                "order_number": o.order_number,
                "customer_name": o.customer_name,
                "customer_phone": o.customer_phone,
                "status": o.status,
                "allowed_transitions": allowed_next_order_statuses(o.status),
                "payment_method": o.payment_method,
                "total_paise": o.total_paise,
                "invoice_number": o.invoice_number,
                "created_at": o.created_at.isoformat() if o.created_at else None,
            }
            for o in page
        ],
        "next_cursor": page[-1].id if has_more and page else None,
        "has_more": has_more,
    }


@router.get("/orders/export.csv")
def admin_export_orders_csv(
    status_filter: str | None = Query(default=None, alias="status"),
    _: User = Depends(require_permission("orders:export")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> StreamingResponse:
    stmt = select(Order).where(Order.deleted_at.is_(None)).order_by(Order.id.desc()).limit(5000)
    if status_filter:
        stmt = stmt.where(Order.status == status_filter)
    orders = list(db.scalars(stmt).all())

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "order_number",
            "status",
            "customer_name",
            "customer_phone",
            "payment_method",
            "total_inr",
            "invoice_number",
            "created_at",
        ]
    )
    for o in orders:
        writer.writerow(
            [
                o.order_number,
                o.status,
                o.customer_name,
                o.customer_phone,
                o.payment_method,
                f"{o.total_paise / 100:.2f}",
                o.invoice_number or "",
                o.created_at.isoformat() if o.created_at else "",
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="orders-export.csv"'},
    )


@router.get("/orders/{order_id}")
def admin_get_order(
    order_id: int,
    _: User = Depends(require_permission("orders:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    order = db.scalar(
        select(Order)
        .where(Order.id == order_id, Order.deleted_at.is_(None))
        .options(selectinload(Order.items), selectinload(Order.payments))
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    notes = list(
        db.scalars(
            select(OrderNote)
            .where(OrderNote.order_id == order.id)
            .order_by(OrderNote.id.desc())
        ).all()
    )
    refunds = list(
        db.scalars(
            select(OrderRefund)
            .where(OrderRefund.order_id == order.id)
            .order_by(OrderRefund.id.desc())
        ).all()
    )
    return {
        "id": order.id,
        "public_id": order.public_id,
        "order_number": order.order_number,
        "customer_name": order.customer_name,
        "customer_phone": order.customer_phone,
        "customer_email": order.customer_email,
        "shipping_address": order.shipping_address_json,
        "status": order.status,
        "allowed_transitions": allowed_next_order_statuses(order.status),
        "payment_method": order.payment_method,
        "subtotal_paise": order.subtotal_paise,
        "discount_paise": order.discount_paise,
        "shipping_paise": order.shipping_paise,
        "cgst_paise": order.cgst_paise,
        "sgst_paise": order.sgst_paise,
        "igst_paise": order.igst_paise,
        "total_paise": order.total_paise,
        "invoice_number": order.invoice_number,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "items": [
            {
                "id": it.id,
                "title": it.title_snapshot,
                "size_label": it.size_label_snapshot,
                "sku": it.sku_snapshot,
                "quantity": it.quantity,
                "unit_price_paise": it.unit_price_paise,
                "line_total_paise": it.line_total_paise,
            }
            for it in order.items
        ],
        "payments": [
            {
                "id": pm.id,
                "provider": pm.provider,
                "provider_payment_id": pm.provider_payment_id,
                "amount_paise": pm.amount_paise,
                "status": pm.status,
            }
            for pm in order.payments
        ],
        "notes": [
            {
                "id": n.id,
                "author_user_id": n.author_user_id,
                "note": n.note,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in notes
        ],
        "refunds": [
            {
                "id": r.id,
                "amount_paise": r.amount_paise,
                "reason": r.reason,
                "reference": r.reference,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in refunds
        ],
    }


@router.patch("/orders/{order_id}/status")
def admin_update_order_status(
    order_id: int,
    payload: AdminOrderStatusUpdate,
    request: Request,
    actor: User = Depends(require_permission("orders:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    previous = order.status
    if not is_valid_order_transition(previous, payload.status):
        allowed = ", ".join(allowed_next_order_statuses(previous)) or "none (terminal)"
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot move order from '{previous}' to '{payload.status}'. "
                f"Allowed: {allowed}."
            ),
        )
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
        before={"status": previous},
        after={"order_number": order.order_number, "status": payload.status},
        request=request,
    )
    return {
        "id": order.id,
        "order_number": order.order_number,
        "status": order.status,
        "allowed_transitions": allowed_next_order_statuses(order.status),
    }


@router.post("/orders/{order_id}/notes", status_code=status.HTTP_201_CREATED)
def admin_add_order_note(
    order_id: int,
    payload: AdminOrderNoteCreate,
    request: Request,
    actor: User = Depends(require_permission("orders:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    note = OrderNote(order_id=order.id, author_user_id=actor.id, note=payload.note.strip())
    db.add(note)
    db.commit()
    db.refresh(note)
    record_audit_log(
        db,
        actor,
        "add_note",
        "order",
        order.id,
        after={"note_id": note.id},
        request=request,
    )
    return {"id": note.id, "note": note.note, "created_at": note.created_at.isoformat()}


@router.post("/orders/{order_id}/resend-invoice")
def admin_resend_invoice(
    order_id: int,
    request: Request,
    actor: User = Depends(require_permission("orders:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    record_audit_log(
        db,
        actor,
        "resend_invoice",
        "order",
        order.id,
        after={"order_number": order.order_number, "email": _mask_email(order.customer_email)},
        request=request,
    )
    return {"status": "queued", "order_number": order.order_number}


@router.post("/orders/{order_id}/refunds", status_code=status.HTTP_201_CREATED)
def admin_record_refund(
    order_id: int,
    payload: AdminOrderRefundCreate,
    request: Request,
    actor: User = Depends(require_permission("orders:refund")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if payload.amount_paise > order.total_paise:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Refund amount cannot exceed order total.",
        )
    refund = OrderRefund(
        order_id=order.id,
        amount_paise=payload.amount_paise,
        reason=payload.reason.strip(),
        reference=payload.reference.strip() if payload.reference else None,
        recorded_by_user_id=actor.id,
    )
    db.add(refund)
    db.commit()
    db.refresh(refund)
    record_audit_log(
        db,
        actor,
        "record_refund",
        "order",
        order.id,
        after={
            "refund_id": refund.id,
            "amount_paise": refund.amount_paise,
            "reference": refund.reference,
        },
        request=request,
    )
    return {
        "id": refund.id,
        "amount_paise": refund.amount_paise,
        "reason": refund.reason,
        "reference": refund.reference,
    }


@router.get("/orders/{order_id}/packing-slip", response_class=HTMLResponse)
def admin_order_packing_slip(
    order_id: int,
    _: User = Depends(require_permission("orders:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> HTMLResponse:
    order = db.scalar(
        select(Order).where(Order.id == order_id).options(selectinload(Order.items))
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    addr = order.shipping_address_json or {}
    items_html = "".join(
        f"<tr><td>{i.sku_snapshot}</td><td>{i.title_snapshot}</td>"
        f"<td>{i.size_label_snapshot}</td><td>{i.quantity}</td></tr>"
        for i in order.items
    )
    html = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>Packing Slip {order.order_number}</title>"
        "<style>body{font-family:sans-serif;padding:24px;color:#14261E}"
        "table{width:100%;border-collapse:collapse;margin-top:16px}"
        "th,td{border:1px solid #ccc;padding:8px;text-align:left}"
        "@media print{button{display:none}}</style></head><body>"
        "<button onclick='window.print()'>Print</button>"
        f"<h1>Packing Slip: {order.order_number}</h1>"
        f"<p><strong>{order.customer_name}</strong> | {order.customer_phone}<br>"
        f"{addr.get('line1','')} {addr.get('city','')} {addr.get('state','')} "
        f"{addr.get('pin_code','')}</p>"
        "<table><thead><tr><th>SKU</th><th>Item</th><th>Size</th><th>Qty</th></tr></thead>"
        f"<tbody>{items_html}</tbody></table></body></html>"
    )
    return HTMLResponse(content=html)


# ---------------- Enquiries ----------------


@router.get("/enquiries")
def admin_list_enquiries(
    status_filter: str | None = Query(default=None, alias="status"),
    _: User = Depends(require_permission("enquiries:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, list[dict[str, Any]]]:
    st_stmt = select(StudioSetEnquiry).order_by(StudioSetEnquiry.id.desc()).limit(100)
    cu_stmt = select(CustomEnquiry).order_by(CustomEnquiry.id.desc()).limit(100)
    co_stmt = select(ContactMessage).order_by(ContactMessage.id.desc()).limit(100)
    if status_filter:
        st_stmt = st_stmt.where(StudioSetEnquiry.status == status_filter)
        cu_stmt = cu_stmt.where(CustomEnquiry.status == status_filter)
        co_stmt = co_stmt.where(ContactMessage.status == status_filter)

    return {
        "studio": [
            {
                "id": e.id,
                "name": e.name,
                "phone": e.phone,
                "city": e.city,
                "set_tier": e.set_tier,
                "status": e.status,
                "admin_notes": e.admin_notes,
                "assigned_to_user_id": e.assigned_to_user_id,
                "whatsapp_url": _whatsapp_link(
                    e.phone,
                    f"Hi {e.name}, following up on your Backdrop Imperia studio set enquiry.",
                ),
            }
            for e in db.scalars(st_stmt).all()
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
                "admin_notes": e.admin_notes,
                "assigned_to_user_id": e.assigned_to_user_id,
                "whatsapp_url": _whatsapp_link(
                    e.phone,
                    (
                        f"Hi {e.name or 'there'}, following up on your custom "
                        f"{e.width_ft}x{e.height_ft} ft backdrop enquiry."
                    ),
                ),
            }
            for e in db.scalars(cu_stmt).all()
        ],
        "contact": [
            {
                "id": e.id,
                "name": e.name,
                "phone": e.phone,
                "message": e.message,
                "status": e.status,
                "admin_notes": e.admin_notes,
                "assigned_to_user_id": e.assigned_to_user_id,
                "whatsapp_url": _whatsapp_link(
                    e.phone, f"Hi {e.name}, replying to your Backdrop Imperia message."
                ),
            }
            for e in db.scalars(co_stmt).all()
        ],
    }


@router.patch("/enquiries/{kind}/{enquiry_id}")
def admin_update_enquiry(
    kind: str,
    enquiry_id: int,
    payload: AdminEnquiryStatusUpdate,
    request: Request,
    actor: User = Depends(require_permission("enquiries:write")),  # noqa: B008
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
    before = {
        "status": record.status,
        "admin_notes": record.admin_notes,
        "assigned_to_user_id": record.assigned_to_user_id,
    }
    record.status = payload.status
    if payload.admin_notes is not None:
        record.admin_notes = payload.admin_notes
    if payload.assigned_to_user_id is not None:
        record.assigned_to_user_id = payload.assigned_to_user_id
    db.commit()
    record_audit_log(
        db,
        actor,
        "status_change",
        f"enquiry_{kind}",
        record.id,
        before=before,
        after={
            "status": record.status,
            "admin_notes": record.admin_notes,
            "assigned_to_user_id": record.assigned_to_user_id,
        },
        request=request,
    )
    return {"id": record.id, "kind": kind, "status": record.status}


# ---------------- Reviews ----------------


@router.get("/reviews")
def admin_list_reviews(
    _: User = Depends(require_permission("reviews:read")),  # noqa: B008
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
    actor: User = Depends(require_permission("reviews:write")),  # noqa: B008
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
        before={"status": previous},
        after={"status": payload.status},
        request=request,
    )
    return {"id": review.id, "status": review.status}


# ---------------- Redirects ----------------


@router.get("/redirects")
def admin_list_redirects(
    _: User = Depends(require_permission("redirects:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    rows = db.scalars(select(Redirect).order_by(Redirect.id.desc()).limit(200))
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
    actor: User = Depends(require_permission("redirects:write")),  # noqa: B008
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
        after={"from_path": redir.from_path, "to_path": redir.to_path},
        request=request,
    )
    return {"id": redir.id, "from_path": redir.from_path, "to_path": redir.to_path}


@router.post("/redirects/import-csv")
async def admin_import_redirects_csv(
    request: Request,
    file: UploadFile = File(...),  # noqa: B008
    actor: User = Depends(require_permission("redirects:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, int]:
    raw = (await file.read()).decode("utf-8", errors="ignore")
    reader = csv.DictReader(io.StringIO(raw))
    created = 0
    updated = 0
    for row in reader:
        from_p = (row.get("from_path") or row.get("from") or "").strip()
        to_p = (row.get("to_path") or row.get("to") or "").strip()
        if not from_p or not to_p or not from_p.startswith("/"):
            continue
        code_raw = str(row.get("status_code") or "301").strip()
        code = 302 if code_raw == "302" else 301
        existing = db.scalar(select(Redirect).where(Redirect.from_path == from_p))
        if existing is None:
            db.add(Redirect(from_path=from_p, to_path=to_p, status_code=code, is_active=True))
            created += 1
        else:
            existing.to_path = to_p
            existing.status_code = code
            updated += 1
    db.commit()
    record_audit_log(
        db,
        actor,
        "csv_import",
        "redirect",
        "batch",
        after={"created": created, "updated": updated},
        request=request,
    )
    return {"created": created, "updated": updated}


@router.patch("/redirects/{redirect_id}")
def admin_update_redirect(
    redirect_id: int,
    payload: AdminRedirectUpdate,
    request: Request,
    actor: User = Depends(require_permission("redirects:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    redir = db.get(Redirect, redirect_id)
    if redir is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Redirect not found.")
    changes = payload.model_dump(exclude_unset=True)
    before = {k: getattr(redir, k) for k in changes}
    for field, value in changes.items():
        setattr(redir, field, value)
    db.commit()
    record_audit_log(
        db, actor, "update", "redirect", redir.id, before=before, after=changes, request=request
    )
    return {"id": redir.id, "from_path": redir.from_path, "to_path": redir.to_path}


@router.delete("/redirects/{redirect_id}")
def admin_delete_redirect(
    redirect_id: int,
    request: Request,
    actor: User = Depends(require_permission("redirects:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    redir = db.get(Redirect, redirect_id)
    if redir is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Redirect not found.")
    from_path = redir.from_path
    db.delete(redir)
    db.commit()
    record_audit_log(
        db,
        actor,
        "delete",
        "redirect",
        redirect_id,
        before={"from_path": from_path},
        request=request,
    )
    return {"status": "deleted"}


# ---------------- Coupons ----------------


@router.get("/coupons")
def admin_list_coupons(
    _: User = Depends(require_permission("coupons:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    rows = db.scalars(select(Coupon).order_by(Coupon.id.desc()))
    return [
        {
            "id": c.id,
            "code": c.code,
            "discount_type": c.discount_type,
            "discount_value": c.discount_value,
            "min_order_paise": c.min_order_paise,
            "max_discount_paise": c.max_discount_paise,
            "usage_limit": c.usage_limit,
            "used_count": c.used_count,
            "first_order_only": c.first_order_only,
            "starts_at": c.starts_at.isoformat() if c.starts_at else None,
            "ends_at": c.ends_at.isoformat() if c.ends_at else None,
            "status": c.status,
        }
        for c in rows
    ]


@router.post("/coupons", status_code=status.HTTP_201_CREATED)
def admin_create_coupon(
    payload: AdminCouponCreate,
    request: Request,
    actor: User = Depends(require_permission("coupons:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    code = payload.code.strip().upper()
    if db.scalar(select(Coupon).where(Coupon.code == code)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Coupon code already exists."
        )
    data = payload.model_dump()
    data["code"] = code
    coupon = Coupon(**data)
    db.add(coupon)
    db.commit()
    db.refresh(coupon)
    record_audit_log(
        db, actor, "create", "coupon", coupon.id, after={"code": coupon.code}, request=request
    )
    return {"id": coupon.id, "code": coupon.code, "status": coupon.status}


@router.patch("/coupons/{coupon_id}")
def admin_update_coupon(
    coupon_id: int,
    payload: AdminCouponUpdate,
    request: Request,
    actor: User = Depends(require_permission("coupons:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    coupon = db.get(Coupon, coupon_id)
    if coupon is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Coupon not found.")
    changes = payload.model_dump(exclude_unset=True)
    before = {k: getattr(coupon, k) for k in changes}
    for field, value in changes.items():
        setattr(coupon, field, value)
    db.commit()
    record_audit_log(
        db,
        actor,
        "update",
        "coupon",
        coupon.id,
        before=before,
        after=changes,
        request=request,
    )
    return {"id": coupon.id, "code": coupon.code, "status": coupon.status}


@router.delete("/coupons/{coupon_id}")
def admin_delete_coupon(
    coupon_id: int,
    request: Request,
    actor: User = Depends(require_permission("coupons:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    coupon = db.get(Coupon, coupon_id)
    if coupon is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Coupon not found.")
    code = coupon.code
    db.delete(coupon)
    db.commit()
    record_audit_log(
        db, actor, "delete", "coupon", coupon_id, before={"code": code}, request=request
    )
    return {"status": "deleted"}


# ---------------- Customers (read-only, privacy masked) ----------------


@router.get("/customers")
def admin_list_customers(
    before_id: int | None = None,
    limit: int = Query(default=30, ge=1, le=100),
    actor: User = Depends(require_permission("customers:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    stmt = select(Customer).where(Customer.deleted_at.is_(None))
    if before_id is not None:
        stmt = stmt.where(Customer.id < before_id)
    rows = list(db.scalars(stmt.order_by(Customer.id.desc()).limit(limit + 1)).all())
    has_more = len(rows) > limit
    page = rows[:limit]
    unmask = actor.role == "owner"
    return {
        "items": [
            {
                "id": c.id,
                "public_id": c.public_id,
                "full_name": c.full_name,
                "phone": c.phone if unmask else _mask_phone(c.phone),
                "email": c.email if unmask else _mask_email(c.email),
                "marketing_consent": c.marketing_consent,
                "status": c.status,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in page
        ],
        "next_cursor": page[-1].id if has_more and page else None,
        "has_more": has_more,
    }


@router.get("/customers/{customer_id}")
def admin_get_customer(
    customer_id: int,
    actor: User = Depends(require_permission("customers:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    customer = db.get(Customer, customer_id)
    if customer is None or customer.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    orders = list(
        db.scalars(
            select(Order)
            .where(Order.customer_id == customer.id, Order.deleted_at.is_(None))
            .order_by(Order.id.desc())
            .limit(50)
        ).all()
    )
    unmask = actor.role == "owner"
    return {
        "id": customer.id,
        "public_id": customer.public_id,
        "full_name": customer.full_name,
        "phone": customer.phone if unmask else _mask_phone(customer.phone),
        "email": customer.email if unmask else _mask_email(customer.email),
        "marketing_consent": customer.marketing_consent,
        "orders": [
            {
                "id": o.id,
                "order_number": o.order_number,
                "status": o.status,
                "total_paise": o.total_paise,
                "created_at": o.created_at.isoformat() if o.created_at else None,
            }
            for o in orders
        ],
    }


# ---------------- Site Settings ----------------


@router.get("/settings")
def admin_get_settings(
    _: User = Depends(require_permission("settings:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    return _load_settings_dict(db)


@router.put("/settings")
def admin_update_settings(
    payload: AdminSiteSettingsUpdate,
    request: Request,
    actor: User = Depends(require_permission("settings:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    before = _load_settings_dict(db)
    for key, value in payload.settings.items():
        if key not in SETTING_KEYS:
            continue
        row = db.scalar(select(SiteSetting).where(SiteSetting.setting_key == key))
        if row is None:
            db.add(
                SiteSetting(
                    setting_key=key,
                    value_text=value.strip(),
                    updated_by_user_id=actor.id,
                )
            )
        else:
            row.value_text = value.strip()
            row.updated_by_user_id = actor.id
    db.commit()
    after = _load_settings_dict(db)
    record_audit_log(
        db, actor, "update", "site_settings", "global", before=before, after=after, request=request
    )
    return after


# ---------------- Admin Users (owner only) ----------------


@router.get("/users")
def admin_list_users(
    _: User = Depends(require_permission("users:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    rows = db.scalars(select(User).order_by(User.id.asc()))
    return [
        {
            "id": u.id,
            "public_id": u.public_id,
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "status": u.status,
            "totp_enabled": u.totp_enabled,
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
        }
        for u in rows
    ]


@router.post("/users", status_code=status.HTTP_201_CREATED)
def admin_create_user(
    payload: AdminUserCreate,
    request: Request,
    actor: User = Depends(require_permission("users:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    email = payload.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already exists.")
    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        status="active",
        totp_enabled=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    record_audit_log(
        db,
        actor,
        "create",
        "user",
        user.id,
        after={"email": user.email, "role": user.role},
        request=request,
    )
    return {
        "id": user.id,
        "public_id": user.public_id,
        "email": user.email,
        "role": user.role,
        "status": user.status,
    }


@router.patch("/users/{user_id}")
def admin_update_user(
    user_id: int,
    payload: AdminUserUpdate,
    request: Request,
    actor: User = Depends(require_permission("users:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    changes = payload.model_dump(exclude_unset=True)
    before = {k: getattr(user, k) for k in changes}
    for field, value in changes.items():
        setattr(user, field, value)
    if changes.get("status") == "disabled":
        now = datetime.now(UTC)
        for sess in db.scalars(
            select(AdminSession).where(
                AdminSession.user_id == user.id, AdminSession.revoked_at.is_(None)
            )
        ).all():
            sess.revoked_at = now
    db.commit()
    record_audit_log(
        db, actor, "update", "user", user.id, before=before, after=changes, request=request
    )
    return {"id": user.id, "role": user.role, "status": user.status}


@router.post("/users/{user_id}/reset-password")
def admin_reset_user_password(
    user_id: int,
    payload: AdminPasswordResetRequest,
    request: Request,
    actor: User = Depends(require_permission("users:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    user.password_hash = hash_password(payload.new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    now = datetime.now(UTC)
    for sess in db.scalars(
        select(AdminSession).where(
            AdminSession.user_id == user.id, AdminSession.revoked_at.is_(None)
        )
    ).all():
        sess.revoked_at = now
    db.commit()
    record_audit_log(
        db,
        actor,
        "reset_password",
        "user",
        user.id,
        after={"password": "[REDACTED]"},
        request=request,
    )
    return {"status": "password_reset"}


@router.post("/users/{user_id}/reset-2fa")
def admin_reset_user_2fa(
    user_id: int,
    request: Request,
    actor: User = Depends(require_permission("users:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    user.totp_enabled = False
    user.totp_secret = None
    for code in db.scalars(
        select(AdminRecoveryCode).where(AdminRecoveryCode.user_id == user.id)
    ).all():
        db.delete(code)
    now = datetime.now(UTC)
    for sess in db.scalars(
        select(AdminSession).where(
            AdminSession.user_id == user.id, AdminSession.revoked_at.is_(None)
        )
    ).all():
        sess.revoked_at = now
    db.commit()
    record_audit_log(
        db,
        actor,
        "reset_2fa",
        "user",
        user.id,
        after={"totp_enabled": False},
        request=request,
    )
    return {"status": "2fa_reset"}


# ---------------- Conversion Funnel (read-only) ----------------


@router.get("/funnel")
def admin_funnel(
    days: int = Query(default=30, ge=1, le=90),
    _: User = Depends(require_permission("dashboard:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Consent-aware funnel metrics: step counts, drop-off, source/device, searches."""
    from collections import Counter
    from datetime import timedelta

    since = datetime.now(UTC) - timedelta(days=days)
    events = list(
        db.scalars(
            select(AnalyticsEvent)
            .where(AnalyticsEvent.created_at >= since, AnalyticsEvent.consent_granted.is_(True))
            .order_by(AnalyticsEvent.id.desc())
            .limit(20000)
        ).all()
    )

    step_names = ("view_item", "add_to_cart", "begin_checkout", "add_payment_info", "purchase")
    counts: Counter[str] = Counter()
    by_source: dict[str, Counter[str]] = {}
    by_device: dict[str, Counter[str]] = {}
    top_searches: Counter[str] = Counter()
    zero_searches: Counter[str] = Counter()
    whatsapp_clicks = 0

    for ev in events:
        counts[ev.event_name] += 1
        params = ev.payload_json or {}
        if ev.event_name == "whatsapp_click":
            whatsapp_clicks += 1
        if ev.event_name == "search":
            q_val = str(params.get("search_term") or params.get("q") or "").strip().lower()
            if q_val:
                top_searches[q_val] += 1
                res_cnt = params.get("results_count")
                if res_cnt is not None and int(res_cnt) == 0:
                    zero_searches[q_val] += 1

        src = str(params.get("utm_source") or "direct").strip().lower()[:40]
        dev = str(params.get("device") or "unknown").strip().lower()[:20]
        if ev.event_name in {"view_item", "purchase"}:
            by_source.setdefault(src, Counter())[ev.event_name] += 1
            by_device.setdefault(dev, Counter())[ev.event_name] += 1

    steps = []
    prev = 0
    for idx, name in enumerate(step_names):
        cnt = int(counts.get(name, 0))
        if idx == 0 or prev == 0:
            drop_off = 0.0
            conv = 100.0 if idx == 0 and cnt > 0 else 0.0
        else:
            conv = round(min(100.0, (cnt / prev) * 100), 1)
            drop_off = round(max(0.0, 100.0 - conv), 1)
        steps.append(
            {"step": name, "count": cnt, "step_conversion_pct": conv, "drop_off_pct": drop_off}
        )
        prev = cnt

    def _conv_rows(bucket: dict[str, Counter[str]]) -> list[dict[str, Any]]:
        out = []
        ranked = sorted(bucket.items(), key=lambda kv: kv[1]["view_item"], reverse=True)[:10]
        for key, ctr in ranked:
            views = ctr["view_item"]
            orders = ctr["purchase"]
            rate = round((orders / views) * 100, 2) if views > 0 else 0.0
            out.append({"key": key, "views": views, "purchases": orders, "conversion_pct": rate})
        return out

    return {
        "days": days,
        "total_events": len(events),
        "whatsapp_clicks": whatsapp_clicks,
        "steps": steps,
        "by_source": _conv_rows(by_source),
        "by_device": _conv_rows(by_device),
        "top_searches": [{"query": q, "count": c} for q, c in top_searches.most_common(10)],
        "zero_result_searches": [
            {"query": q, "count": c} for q, c in zero_searches.most_common(10)
        ],
    }


# ---------------- Audit Log (read-only) ----------------


@router.get("/audit-log", response_model=list[AuditLogOut])
def admin_audit_log(
    action: str | None = None,
    entity_type: str | None = None,
    actor_user_id: int | None = None,
    before_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    _: User = Depends(require_permission("audit:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[AuditLogOut]:
    stmt = select(AuditLog)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if actor_user_id is not None:
        stmt = stmt.where(AuditLog.actor_user_id == actor_user_id)
    if before_id is not None:
        stmt = stmt.where(AuditLog.id < before_id)
    rows = db.scalars(stmt.order_by(AuditLog.id.desc()).limit(limit))
    return [
        AuditLogOut(
            id=row.id,
            actor_user_id=row.actor_user_id,
            action=row.action,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            before_json=row.before_json,
            after_json=row.after_json,
            changes_json=row.changes_json,
            ip_address=row.ip_address,
            created_at=row.created_at,
        )
        for row in rows
    ]
