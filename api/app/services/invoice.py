from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from app.core.config import Settings
from app.models.order import Order

INK_HEX = colors.HexColor("#12241D")
GOLD_HEX = colors.HexColor("#7E5F26")
MUTED_HEX = colors.HexColor("#46564D")
RULE_HEX = colors.HexColor("#CFC6B2")
LINEN_HEX = colors.HexColor("#E8DFCD")


def _fmt_inr(paise: int) -> str:
    rupees = paise / 100.0
    return f"Rs. {rupees:,.2f}"


def generate_gst_invoice_pdf(order: Order, settings: Settings) -> bytes:
    """Render a GST-compliant tax invoice PDF for the given order."""
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    left = 18 * mm
    right = width - 18 * mm
    y = height - 20 * mm

    # Header band
    pdf.setFillColor(INK_HEX)
    pdf.rect(left, y - 16 * mm, right - left, 20 * mm, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(left + 6 * mm, y - 5 * mm, settings.seller_legal_name.upper())
    pdf.setFont("Helvetica", 9)
    pdf.drawString(left + 6 * mm, y - 11 * mm, "TAX INVOICE (GST COMPLIANT)")
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawRightString(right - 6 * mm, y - 6 * mm, f"Invoice: {order.invoice_number or 'DRAFT'}")
    pdf.setFont("Helvetica", 9)
    pdf.drawRightString(right - 6 * mm, y - 11.5 * mm, f"Order: {order.order_number}")

    y -= 26 * mm

    # Seller & Buyer blocks
    pdf.setFillColor(GOLD_HEX)
    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.drawString(left, y, "SOLD BY")
    pdf.drawString(left + 95 * mm, y, "BILL / SHIP TO")

    y -= 5 * mm
    pdf.setFillColor(INK_HEX)
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(left, y, settings.seller_legal_name)
    pdf.drawString(left + 95 * mm, y, order.customer_name)

    y -= 4.8 * mm
    pdf.setFillColor(MUTED_HEX)
    pdf.setFont("Helvetica", 9)
    pdf.drawString(left, y, settings.seller_address)
    addr = order.shipping_address_json or {}
    addr_line = str(addr.get("line1", ""))
    pdf.drawString(left + 95 * mm, y, addr_line[:48])

    y -= 4.5 * mm
    pdf.drawString(left, y, f"State: {settings.seller_state}")
    city_state_pin = (
        f"{addr.get('city', '')}, {addr.get('state', '')} {addr.get('pin_code', '')}"
    ).strip(", ")
    pdf.drawString(left + 95 * mm, y, city_state_pin)

    y -= 4.5 * mm
    pdf.setFillColor(INK_HEX)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(left, y, f"GSTIN: {settings.seller_gstin}")
    pdf.setFont("Helvetica", 9)
    pdf.drawString(left + 95 * mm, y, f"Phone: {order.customer_phone}")

    y -= 4.5 * mm
    pdf.setFillColor(MUTED_HEX)
    pdf.drawString(left, y, f"Place of supply: {order.place_of_supply or settings.seller_state}")
    if order.gstin:
        pdf.drawString(left + 95 * mm, y, f"Buyer GSTIN: {order.gstin}")

    y -= 6 * mm
    pdf.setStrokeColor(RULE_HEX)
    pdf.line(left, y, right, y)

    y -= 6 * mm
    pdf.setFillColor(INK_HEX)
    pdf.setFont("Helvetica", 9)
    created_str = order.created_at.strftime("%d %b %Y") if order.created_at else "N/A"
    pdf.drawString(left, y, f"Invoice date: {created_str}")
    pdf.drawString(left + 60 * mm, y, f"Payment method: {order.payment_method}")
    pdf.drawRightString(right, y, f"Status: {order.status.upper()}")

    y -= 8 * mm

    # Table header
    pdf.setFillColor(LINEN_HEX)
    pdf.rect(left, y - 6 * mm, right - left, 8 * mm, fill=1, stroke=0)
    pdf.setFillColor(INK_HEX)
    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.drawString(left + 2 * mm, y - 3.5 * mm, "Item")
    pdf.drawString(left + 62 * mm, y - 3.5 * mm, "Size")
    pdf.drawString(left + 84 * mm, y - 3.5 * mm, "HSN")
    pdf.drawString(left + 104 * mm, y - 3.5 * mm, "SKU")
    pdf.drawRightString(left + 132 * mm, y - 3.5 * mm, "Qty")
    pdf.drawRightString(left + 153 * mm, y - 3.5 * mm, "Rate")
    pdf.drawRightString(right - 2 * mm, y - 3.5 * mm, "Amount")

    y -= 11 * mm
    pdf.setFont("Helvetica", 9)
    for item in order.items:
        pdf.setFillColor(INK_HEX)
        pdf.drawString(left + 2 * mm, y, item.title_snapshot[:30])
        pdf.drawString(left + 62 * mm, y, item.size_label_snapshot)
        pdf.drawString(left + 84 * mm, y, item.hsn_code)
        pdf.setFont("Helvetica", 7.5)
        pdf.drawString(left + 104 * mm, y, item.sku_snapshot[:18])
        pdf.setFont("Helvetica", 9)
        pdf.drawRightString(left + 132 * mm, y, str(item.quantity))
        pdf.drawRightString(left + 153 * mm, y, _fmt_inr(item.unit_price_paise))
        pdf.drawRightString(right - 2 * mm, y, _fmt_inr(item.line_total_paise))
        y -= 6 * mm
        pdf.setStrokeColor(RULE_HEX)
        pdf.line(left, y + 2 * mm, right, y + 2 * mm)

    y -= 6 * mm

    # Tax & Totals breakdown
    total_tax = order.cgst_paise + order.sgst_paise + order.igst_paise
    taxable = order.total_paise - total_tax
    label_x = right - 68 * mm

    def _draw_row(label: str, value: str, bold: bool = False) -> None:
        nonlocal y
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", 10 if bold else 9)
        pdf.setFillColor(INK_HEX if bold else MUTED_HEX)
        pdf.drawString(label_x, y, label)
        pdf.setFillColor(INK_HEX)
        pdf.drawRightString(right - 2 * mm, y, value)
        y -= 5.8 * mm

    _draw_row("Subtotal (incl. GST)", _fmt_inr(order.subtotal_paise))
    if order.discount_paise > 0:
        _draw_row("Discount", f"-{_fmt_inr(order.discount_paise)}")
    _draw_row("Delivery", _fmt_inr(order.shipping_paise))
    _draw_row("Taxable value", _fmt_inr(taxable))

    if order.igst_paise > 0:
        _draw_row(f"IGST ({settings.gst_rate_percent}%)", _fmt_inr(order.igst_paise))
    else:
        half = settings.gst_rate_percent / 2.0
        _draw_row(f"CGST ({half:g}%)", _fmt_inr(order.cgst_paise))
        _draw_row(f"SGST ({half:g}%)", _fmt_inr(order.sgst_paise))

    pdf.setStrokeColor(INK_HEX)
    pdf.line(label_x, y + 2 * mm, right, y + 2 * mm)
    y -= 2 * mm
    _draw_row("Grand total (INR)", _fmt_inr(order.total_paise), bold=True)

    # Footer
    pdf.setStrokeColor(RULE_HEX)
    pdf.line(left, 24 * mm, right, 24 * mm)
    pdf.setFillColor(MUTED_HEX)
    pdf.setFont("Helvetica", 8)
    pdf.drawString(
        left,
        19 * mm,
        f"{settings.seller_legal_name} | Printed to order in Surat, Gujarat. "
        "This is a computer-generated GST tax invoice.",
    )
    pdf.drawRightString(right, 19 * mm, "Thank you for shooting with us.")

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()
