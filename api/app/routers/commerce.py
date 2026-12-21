import json

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.cookies import (
    CART_COOKIE_NAME,
    generate_cart_token,
    sign_cart_token,
    verify_cart_cookie,
)
from app.core.database import get_db
from app.integrations.razorpay import (
    RazorpayError,
    effective_webhook_secret,
    verify_webhook_signature,
)
from app.schemas.commerce import (
    CartItemAddRequest,
    CartItemUpdateRequest,
    CartOut,
    CheckoutRequest,
    CheckoutResponse,
    OrderSummaryOut,
    PaymentVerifyResponse,
    RazorpayVerifyRequest,
    WebhookResponse,
)
from app.services.commerce import (
    CommerceError,
    add_item_to_cart,
    build_cart_output,
    create_order_from_cart,
    get_or_create_active_cart,
    get_order_by_number,
    process_razorpay_webhook_event,
    remove_cart_item,
    simulate_local_test_payment,
    to_order_summary,
    update_cart_item_qty,
    verify_and_capture_razorpay_payment,
)
from app.services.invoice import generate_gst_invoice_pdf

router = APIRouter(tags=["commerce"])


def _resolve_cart_token(request: Request, response: Response) -> str:
    settings = get_settings()
    raw_cookie = request.cookies.get(CART_COOKIE_NAME)
    token = verify_cart_cookie(raw_cookie, settings.jwt_secret)
    if token is None:
        token = generate_cart_token()
        signed = sign_cart_token(token, settings.jwt_secret)
        response.set_cookie(
            key=CART_COOKIE_NAME,
            value=signed,
            httponly=True,
            samesite="lax",
            secure=settings.is_production,
            max_age=60 * 60 * 24 * 30,
            path="/",
        )
    return token


@router.get("/cart", response_model=CartOut)
def get_cart(
    request: Request,
    response: Response,
    city: str | None = None,
    pin_code: str | None = None,
    db: Session = Depends(get_db),  # noqa: B008
) -> CartOut:
    token = _resolve_cart_token(request, response)
    cart = get_or_create_active_cart(db, token)
    return build_cart_output(db, cart, get_settings(), city=city, pin_code=pin_code)


@router.post("/cart/items", response_model=CartOut, status_code=status.HTTP_201_CREATED)
def add_cart_item(
    payload: CartItemAddRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
) -> CartOut:
    token = _resolve_cart_token(request, response)
    cart = get_or_create_active_cart(db, token)
    try:
        updated = add_item_to_cart(db, cart, payload.variant_id, payload.quantity)
    except CommerceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return build_cart_output(db, updated, get_settings())


@router.patch("/cart/items/{item_id}", response_model=CartOut)
def patch_cart_item(
    item_id: int,
    payload: CartItemUpdateRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
) -> CartOut:
    token = _resolve_cart_token(request, response)
    cart = get_or_create_active_cart(db, token)
    try:
        updated = update_cart_item_qty(db, cart, item_id, payload.quantity)
    except CommerceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return build_cart_output(db, updated, get_settings())


@router.delete("/cart/items/{item_id}", response_model=CartOut)
def delete_cart_item(
    item_id: int,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
) -> CartOut:
    token = _resolve_cart_token(request, response)
    cart = get_or_create_active_cart(db, token)
    try:
        updated = remove_cart_item(db, cart, item_id)
    except CommerceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return build_cart_output(db, updated, get_settings())


@router.post("/checkout", response_model=CheckoutResponse, status_code=status.HTTP_201_CREATED)
def checkout(
    payload: CheckoutRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
) -> CheckoutResponse:
    settings = get_settings()
    token = verify_cart_cookie(request.cookies.get(CART_COOKIE_NAME), settings.jwt_secret)
    if token is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Your bag is empty.")

    cart = get_or_create_active_cart(db, token)
    try:
        result = create_order_from_cart(db, cart, payload, settings)
    except CommerceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RazorpayError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    # Issue a fresh signed cart cookie after conversion.
    new_token = generate_cart_token()
    response.set_cookie(
        key=CART_COOKIE_NAME,
        value=sign_cart_token(new_token, settings.jwt_secret),
        httponly=True,
        samesite="lax",
        secure=settings.is_production,
        max_age=60 * 60 * 24 * 30,
        path="/",
    )
    return result


@router.post("/payments/razorpay/verify", response_model=PaymentVerifyResponse)
def verify_razorpay_payment(
    payload: RazorpayVerifyRequest,
    db: Session = Depends(get_db),  # noqa: B008
) -> PaymentVerifyResponse:
    try:
        return verify_and_capture_razorpay_payment(
            session=db,
            order_number=payload.order_number,
            provider_order_id=payload.razorpay_order_id,
            provider_payment_id=payload.razorpay_payment_id,
            signature=payload.razorpay_signature,
            settings=get_settings(),
        )
    except CommerceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/payments/razorpay/test-complete/{order_number}",
    response_model=PaymentVerifyResponse,
)
def complete_test_payment(
    order_number: str,
    db: Session = Depends(get_db),  # noqa: B008
) -> PaymentVerifyResponse:
    """Local dev/test-mode simulator endpoint; disabled in production and with live keys."""
    try:
        return simulate_local_test_payment(db, order_number, get_settings())
    except CommerceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/webhooks/razorpay", response_model=WebhookResponse)
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: str | None = Header(default=None),
    x_razorpay_event_id: str | None = Header(default=None),
    db: Session = Depends(get_db),  # noqa: B008
) -> WebhookResponse:
    settings = get_settings()
    raw_body = await request.body()
    if not verify_webhook_signature(
        raw_body, x_razorpay_signature, effective_webhook_secret(settings)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Razorpay webhook signature.",
        )

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid webhook JSON body.",
        ) from exc

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Webhook payload must be a JSON object.",
        )

    event_name = str(payload.get("event", ""))
    event_id = x_razorpay_event_id or str(payload.get("event_id") or "")
    if not event_id:
        import hashlib

        event_id = hashlib.sha256(raw_body).hexdigest()[:32]

    return process_razorpay_webhook_event(db, event_id, event_name, payload)


@router.get("/orders/{order_number}", response_model=OrderSummaryOut)
def get_order(
    order_number: str,
    db: Session = Depends(get_db),  # noqa: B008
) -> OrderSummaryOut:
    order = get_order_by_number(db, order_number)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    return to_order_summary(order, get_settings())


@router.get("/orders/{order_number}/invoice.pdf")
def download_invoice_pdf(
    order_number: str,
    db: Session = Depends(get_db),  # noqa: B008
) -> Response:
    settings = get_settings()
    order = get_order_by_number(db, order_number)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    pdf_bytes = generate_gst_invoice_pdf(order, settings)
    filename = f"invoice-{order.invoice_number or order.order_number}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
