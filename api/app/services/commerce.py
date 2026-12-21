import json
from datetime import UTC, datetime
from typing import Literal
from urllib.parse import quote
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, object_session, selectinload

from app.core.config import Settings
from app.integrations.razorpay import (
    compute_payment_signature,
    create_razorpay_order,
    effective_payment_secret,
    verify_payment_signature,
)
from app.models.catalog import Product, ProductVariant
from app.models.customer import Cart, CartItem
from app.models.order import Order, OrderItem, Payment
from app.models.user import SiteSetting
from app.schemas.commerce import (
    CartItemOut,
    CartOut,
    CheckoutRequest,
    CheckoutResponse,
    OrderItemOut,
    OrderSummaryOut,
    PaymentVerifyResponse,
    WebhookResponse,
)
from app.services.gst import calculate_gst_inclusive


class CommerceError(ValueError):
    """Domain error mapped cleanly to 4xx responses."""


def get_or_create_active_cart(session: Session, session_token: str) -> Cart:
    cart = session.scalar(
        select(Cart)
        .options(selectinload(Cart.items))
        .where(Cart.session_token == session_token, Cart.status == "active")
    )
    if cart is None:
        cart = Cart(session_token=session_token, status="active")
        session.add(cart)
        session.commit()
        session.refresh(cart)
    return cart


def _load_shipping_settings(
    session: Session, settings: Settings
) -> tuple[int, int, dict[str, int]]:
    rows = session.scalars(
        select(SiteSetting).where(
            SiteSetting.setting_key.in_(
                (
                    "shipping_flat_fee_paise",
                    "free_shipping_threshold_paise",
                    "shipping_city_overrides_json",
                )
            )
        )
    ).all()
    kv = {r.setting_key: r.value_text.strip() for r in rows}

    raw_flat = kv.get("shipping_flat_fee_paise", "")
    try:
        flat_fee = (
            max(0, int(raw_flat)) if raw_flat != "" else max(0, settings.shipping_flat_paise)
        )
    except ValueError:
        flat_fee = max(0, settings.shipping_flat_paise)

    raw_thresh = kv.get("free_shipping_threshold_paise", "")
    try:
        threshold = max(0, int(raw_thresh)) if raw_thresh != "" else 0
    except ValueError:
        threshold = 0

    overrides: dict[str, int] = {}
    raw_ov = kv.get("shipping_city_overrides_json", "")
    if raw_ov:
        try:
            parsed = json.loads(raw_ov)
            if isinstance(parsed, dict):
                for k, v in parsed.items():
                    if isinstance(k, str):
                        overrides[k.strip().lower()] = max(0, int(v))
        except (ValueError, TypeError):
            overrides = {}

    return flat_fee, threshold, overrides


def calculate_shipping(
    session: Session,
    subtotal_paise: int,
    settings: Settings,
    *,
    city: str | None = None,
    pin_code: str | None = None,
) -> tuple[int, Literal["free", "calculated", "pending_pin"], int, int]:
    """Return (shipping_paise, status, free_threshold_paise, amount_to_free_paise)."""
    if subtotal_paise <= 0:
        return 0, "free", 0, 0

    flat_fee, threshold, overrides = _load_shipping_settings(session, settings)
    amount_to_free = max(0, threshold - subtotal_paise) if threshold > 0 else 0

    if threshold > 0 and subtotal_paise >= threshold:
        return 0, "free", threshold, 0

    clean_city = (city or "").strip().lower()
    clean_pin = "".join(ch for ch in (pin_code or "") if ch.isdigit())

    if clean_city and clean_city in overrides:
        fee = overrides[clean_city]
        return fee, ("free" if fee == 0 else "calculated"), threshold, amount_to_free

    if clean_pin and len(clean_pin) == 6:
        return flat_fee, ("free" if flat_fee == 0 else "calculated"), threshold, amount_to_free

    if flat_fee == 0 and not overrides:
        return 0, "free", threshold, amount_to_free

    return flat_fee, "pending_pin", threshold, amount_to_free


def build_cart_output(
    session: Session,
    cart: Cart,
    settings: Settings,
    *,
    city: str | None = None,
    pin_code: str | None = None,
) -> CartOut:
    if not cart.items:
        return CartOut(
            items=[],
            item_count=0,
            subtotal_paise=0,
            shipping_paise=0,
            shipping_status="free",
            free_shipping_threshold_paise=0,
            amount_to_free_shipping_paise=0,
            total_paise=0,
        )

    product_ids = {item.product_id for item in cart.items}
    variant_ids = {item.variant_id for item in cart.items}

    products = {
        p.id: p
        for p in session.scalars(
            select(Product)
            .options(selectinload(Product.media_assets))
            .where(Product.id.in_(product_ids))
        ).all()
    }
    variants = {
        v.id: v
        for v in session.scalars(
            select(ProductVariant).where(ProductVariant.id.in_(variant_ids))
        ).all()
    }

    out_items: list[CartItemOut] = []
    subtotal = 0
    item_count = 0

    for item in sorted(cart.items, key=lambda i: i.id):
        product = products.get(item.product_id)
        variant = variants.get(item.variant_id)
        if product is None or variant is None:
            continue
        ready_media = sorted(
            (m for m in product.media_assets if m.status == "ready"),
            key=lambda m: (m.sort_order, m.id),
        )
        primary_media = ready_media[0] if ready_media else None
        line_total = variant.price_paise * item.quantity
        subtotal += line_total
        item_count += item.quantity
        out_items.append(
            CartItemOut(
                id=item.id,
                product_id=product.id,
                product_slug=product.slug,
                product_name=product.name,
                variant_id=variant.id,
                sku=variant.sku,
                size_label=variant.size_label,
                quantity=item.quantity,
                unit_price_paise=variant.price_paise,
                line_total_paise=line_total,
                media_key=primary_media.object_key if primary_media else None,
                media_alt=primary_media.alt_text if primary_media else None,
            )
        )

    shipping, shipping_status, free_threshold, amount_to_free = calculate_shipping(
        session,
        subtotal,
        settings,
        city=city,
        pin_code=pin_code,
    )
    return CartOut(
        items=out_items,
        item_count=item_count,
        subtotal_paise=subtotal,
        shipping_paise=shipping,
        shipping_status=shipping_status,
        free_shipping_threshold_paise=free_threshold,
        amount_to_free_shipping_paise=amount_to_free,
        total_paise=subtotal + shipping,
    )


def add_item_to_cart(
    session: Session,
    cart: Cart,
    variant_id: int,
    quantity: int,
) -> Cart:
    variant = session.scalar(
        select(ProductVariant).where(
            ProductVariant.id == variant_id,
            ProductVariant.status == "active",
        )
    )
    if variant is None:
        raise CommerceError("Selected size variant not found or unavailable.")

    product = session.scalar(
        select(Product).where(Product.id == variant.product_id, Product.status == "published")
    )
    if product is None:
        raise CommerceError("Selected product is not available.")

    existing = session.scalar(
        select(CartItem).where(
            CartItem.cart_id == cart.id,
            CartItem.variant_id == variant.id,
        )
    )
    if existing is None:
        session.add(
            CartItem(
                cart_id=cart.id,
                product_id=product.id,
                variant_id=variant.id,
                quantity=quantity,
                unit_price_paise=variant.price_paise,
            )
        )
    else:
        existing.quantity = min(50, existing.quantity + quantity)
        existing.unit_price_paise = variant.price_paise

    session.commit()
    session.expire_all()
    return get_or_create_active_cart(session, cart.session_token)


def update_cart_item_qty(
    session: Session,
    cart: Cart,
    item_id: int,
    quantity: int,
) -> Cart:
    item = session.scalar(
        select(CartItem).where(CartItem.id == item_id, CartItem.cart_id == cart.id)
    )
    if item is None:
        raise CommerceError("Cart item not found.")

    if quantity <= 0:
        session.delete(item)
    else:
        item.quantity = quantity
    session.commit()
    session.expire_all()
    return get_or_create_active_cart(session, cart.session_token)


def remove_cart_item(session: Session, cart: Cart, item_id: int) -> Cart:
    item = session.scalar(
        select(CartItem).where(CartItem.id == item_id, CartItem.cart_id == cart.id)
    )
    if item is None:
        raise CommerceError("Cart item not found.")
    session.delete(item)
    session.commit()
    session.expire_all()
    return get_or_create_active_cart(session, cart.session_token)


def _build_whatsapp_order_url(
    order: Order,
    settings: Settings,
    session: Session | None = None,
) -> str:
    from app.integrations.notifications import resolve_owner_whatsapp_digits

    digits = resolve_owner_whatsapp_digits(settings, session)
    root = settings.whatsapp_share_base_url.rstrip("/")
    base = f"{root}/{digits}" if digits else f"{root}/"
    item_lines = ", ".join(
        f"{item.title_snapshot} ({item.size_label_snapshot} x {item.quantity})"
        for item in order.items
    )
    total_inr = round(order.total_paise / 100)
    message = (
        f"Hello Backdrop Imperia, please confirm my enquiry {order.order_number}: "
        f"{item_lines}. Total Rs. {total_inr:,}. City: "
        f"{order.shipping_address_json.get('city', '')}."
    )
    return f"{base}?text={quote(message)}"


def to_order_summary(order: Order, settings: Settings) -> OrderSummaryOut:
    return OrderSummaryOut(
        order_number=order.order_number,
        invoice_number=order.invoice_number,
        status=order.status,
        payment_method=order.payment_method,
        subtotal_paise=order.subtotal_paise,
        discount_paise=order.discount_paise,
        shipping_paise=order.shipping_paise,
        cgst_paise=order.cgst_paise,
        sgst_paise=order.sgst_paise,
        igst_paise=order.igst_paise,
        total_paise=order.total_paise,
        currency=order.currency,
        place_of_supply=order.place_of_supply,
        items=[
            OrderItemOut(
                title_snapshot=i.title_snapshot,
                size_label_snapshot=i.size_label_snapshot,
                sku_snapshot=i.sku_snapshot,
                hsn_code=i.hsn_code,
                quantity=i.quantity,
                unit_price_paise=i.unit_price_paise,
                line_total_paise=i.line_total_paise,
            )
            for i in order.items
        ],
        whatsapp_url=_build_whatsapp_order_url(order, settings, object_session(order)),
        invoice_url=f"{settings.api_v1_prefix}/orders/{order.order_number}/invoice.pdf",
        created_at=order.created_at,
    )


def create_order_from_cart(
    session: Session,
    cart: Cart,
    payload: CheckoutRequest,
    settings: Settings,
) -> CheckoutResponse:
    cart_out = build_cart_output(
        session,
        cart,
        settings,
        city=payload.city,
        pin_code=payload.pin_code,
    )
    if not cart_out.items:
        raise CommerceError("Your bag is empty.")

    gst = calculate_gst_inclusive(
        gross_paise=cart_out.total_paise,
        gst_rate_percent=settings.gst_rate_percent,
        buyer_state=payload.state,
        seller_state=settings.seller_state,
    )

    now = datetime.now(UTC)
    order_number = f"BI{now:%y%m%d}{uuid4().hex[:6].upper()}"
    initial_status = (
        "whatsapp_enquiry" if payload.payment_method == "whatsapp_enquiry" else "pending_payment"
    )

    order = Order(
        order_number=order_number,
        customer_name=payload.customer_name.strip(),
        customer_phone=payload.customer_phone.strip(),
        customer_email=payload.customer_email.strip() if payload.customer_email else None,
        shipping_address_json={
            "line1": payload.address_line1.strip(),
            "line2": payload.address_line2.strip() if payload.address_line2 else None,
            "city": payload.city.strip(),
            "state": payload.state.strip(),
            "pin_code": payload.pin_code.strip(),
            "country": "India",
        },
        status=initial_status,
        payment_method=payload.payment_method,
        subtotal_paise=cart_out.subtotal_paise,
        discount_paise=0,
        shipping_paise=cart_out.shipping_paise,
        cgst_paise=gst.cgst_paise,
        sgst_paise=gst.sgst_paise,
        igst_paise=gst.igst_paise,
        total_paise=cart_out.total_paise,
        currency="INR",
        gstin=payload.gstin.strip().upper() if payload.gstin else None,
        place_of_supply=payload.state.strip(),
        utm_source=payload.utm_source,
        utm_medium=payload.utm_medium,
        utm_campaign=payload.utm_campaign,
        fbclid=payload.fbclid,
        gclid=payload.gclid,
        marketing_consent=payload.marketing_consent,
        notes=payload.notes,
    )
    session.add(order)
    session.flush()

    order.invoice_number = f"BI-{now:%Y}-{order.id:05d}"

    product_ids = {item.product_id for item in cart_out.items}
    products = {
        p.id: p for p in session.scalars(select(Product).where(Product.id.in_(product_ids))).all()
    }

    for item in cart_out.items:
        prod = products.get(item.product_id)
        session.add(
            OrderItem(
                order_id=order.id,
                product_id=item.product_id,
                variant_id=item.variant_id,
                title_snapshot=item.product_name,
                size_label_snapshot=item.size_label,
                sku_snapshot=item.sku,
                hsn_code=prod.hsn_code if prod else "6307",
                quantity=item.quantity,
                unit_price_paise=item.unit_price_paise,
                line_total_paise=item.line_total_paise,
            )
        )

    razorpay_order_id: str | None = None
    razorpay_key_id: str | None = None
    razorpay_amount_paise: int | None = None
    razorpay_mode: str | None = None

    if payload.payment_method == "razorpay":
        rzp = create_razorpay_order(
            settings=settings,
            amount_paise=order.total_paise,
            receipt=order.order_number,
            notes={"order_number": order.order_number},
        )
        razorpay_order_id = rzp.provider_order_id
        razorpay_key_id = rzp.key_id
        razorpay_amount_paise = rzp.amount_paise
        razorpay_mode = rzp.mode

        session.add(
            Payment(
                order_id=order.id,
                provider="razorpay",
                provider_order_id=rzp.provider_order_id,
                idempotency_key=f"init:{rzp.provider_order_id}",
                amount_paise=order.total_paise,
                currency="INR",
                status="created",
            )
        )

    cart.status = "converted"
    session.commit()

    loaded = get_order_by_number(session, order.order_number)
    assert loaded is not None
    return CheckoutResponse(
        order=to_order_summary(loaded, settings),
        razorpay_order_id=razorpay_order_id,
        razorpay_key_id=razorpay_key_id,
        razorpay_amount_paise=razorpay_amount_paise,
        razorpay_mode=razorpay_mode,
    )


def get_order_by_number(session: Session, order_number: str) -> Order | None:
    return session.scalar(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.payments))
        .where(Order.order_number == order_number)
    )


def verify_and_capture_razorpay_payment(
    session: Session,
    order_number: str,
    provider_order_id: str,
    provider_payment_id: str,
    signature: str,
    settings: Settings,
) -> PaymentVerifyResponse:
    order = get_order_by_number(session, order_number)
    if order is None:
        raise CommerceError("Order not found.")

    payment = next(
        (p for p in order.payments if p.provider_order_id == provider_order_id),
        None,
    )
    if payment is None:
        raise CommerceError("Matching payment record not found for this order.")

    if payment.status == "captured" and order.status == "paid":
        return PaymentVerifyResponse(
            order_number=order.order_number,
            status=order.status,
            payment_status=payment.status,
            already_processed=True,
        )

    secret = effective_payment_secret(settings)
    if not verify_payment_signature(provider_order_id, provider_payment_id, signature, secret):
        raise CommerceError("Invalid Razorpay payment signature.")

    payment.provider_payment_id = provider_payment_id
    payment.status = "captured"
    order.status = "paid"
    session.commit()

    return PaymentVerifyResponse(
        order_number=order.order_number,
        status=order.status,
        payment_status=payment.status,
        already_processed=False,
    )


def simulate_local_test_payment(
    session: Session,
    order_number: str,
    settings: Settings,
) -> PaymentVerifyResponse:
    """Dev-only helper to complete a `test_simulator` order through HMAC verification."""
    if settings.is_production or (
        settings.razorpay_key_id.strip()
        and not settings.razorpay_key_id.strip().startswith("rzp_test_mock")
    ):
        raise CommerceError("Test simulator payment endpoint is disabled.")

    order = get_order_by_number(session, order_number)
    if order is None:
        raise CommerceError("Order not found.")
    payment = next((p for p in order.payments if p.provider == "razorpay"), None)
    if payment is None or not payment.provider_order_id:
        raise CommerceError("No Razorpay payment initialized for this order.")

    fake_payment_id = f"pay_test_{uuid4().hex[:14]}"
    sig = compute_payment_signature(
        payment.provider_order_id,
        fake_payment_id,
        effective_payment_secret(settings),
    )
    return verify_and_capture_razorpay_payment(
        session=session,
        order_number=order.order_number,
        provider_order_id=payment.provider_order_id,
        provider_payment_id=fake_payment_id,
        signature=sig,
        settings=settings,
    )


def process_razorpay_webhook_event(
    session: Session,
    event_id: str,
    event_name: str,
    payload: dict[str, object],
) -> WebhookResponse:
    existing_event = session.scalar(
        select(Payment).where(Payment.idempotency_key == f"webhook:{event_id}")
    )
    if existing_event is not None:
        order = session.get(Order, existing_event.order_id)
        return WebhookResponse(
            status="already_processed",
            event_id=event_id,
            order_number=order.order_number if order else None,
        )

    if event_name not in {"payment.captured", "order.paid"}:
        return WebhookResponse(status="ignored", event_id=event_id)

    payload_inner = payload.get("payload")
    provider_order_id: str | None = None
    provider_payment_id: str | None = None
    if isinstance(payload_inner, dict):
        payment_entity = (
            payload_inner.get("payment", {}).get("entity", {})
            if isinstance(payload_inner.get("payment"), dict)
            else {}
        )
        order_entity = (
            payload_inner.get("order", {}).get("entity", {})
            if isinstance(payload_inner.get("order"), dict)
            else {}
        )
        if isinstance(payment_entity, dict):
            provider_order_id = payment_entity.get("order_id")
            provider_payment_id = payment_entity.get("id")
        if not provider_order_id and isinstance(order_entity, dict):
            provider_order_id = order_entity.get("id")

    if not provider_order_id:
        return WebhookResponse(status="ignored", event_id=event_id)

    payment = session.scalar(
        select(Payment).where(Payment.provider_order_id == provider_order_id)
    )
    if payment is None:
        return WebhookResponse(status="unmatched_order", event_id=event_id)

    order = session.get(Order, payment.order_id)
    if order is None:
        return WebhookResponse(status="unmatched_order", event_id=event_id)

    # Record idempotency key on a dedicated webhook payment record if initial payment exists.
    payment.status = "captured"
    if provider_payment_id:
        payment.provider_payment_id = provider_payment_id
    order.status = "paid"

    session.add(
        Payment(
            order_id=order.id,
            provider="razorpay",
            provider_order_id=provider_order_id,
            provider_payment_id=provider_payment_id,
            idempotency_key=f"webhook:{event_id}",
            amount_paise=payment.amount_paise,
            currency=payment.currency,
            status="webhook_recorded",
            raw_event_json=payload,
        )
    )
    session.commit()
    return WebhookResponse(
        status="processed",
        event_id=event_id,
        order_number=order.order_number,
    )
