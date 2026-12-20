from dataclasses import dataclass


@dataclass(frozen=True)
class GstBreakdown:
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_tax_paise: int
    cgst_rate: float
    sgst_rate: float
    igst_rate: float
    is_intrastate: bool


def calculate_gst_inclusive(
    gross_paise: int,
    gst_rate_percent: int,
    buyer_state: str,
    seller_state: str,
) -> GstBreakdown:
    """Split a GST-inclusive amount into taxable value and CGST/SGST or IGST."""
    if gross_paise <= 0 or gst_rate_percent <= 0:
        return GstBreakdown(
            taxable_paise=max(0, gross_paise),
            cgst_paise=0,
            sgst_paise=0,
            igst_paise=0,
            total_tax_paise=0,
            cgst_rate=0.0,
            sgst_rate=0.0,
            igst_rate=0.0,
            is_intrastate=False,
        )

    divisor = 1.0 + (gst_rate_percent / 100.0)
    taxable_paise = round(gross_paise / divisor)
    total_tax_paise = gross_paise - taxable_paise
    is_intrastate = buyer_state.strip().lower() == seller_state.strip().lower()

    if is_intrastate:
        cgst_paise = total_tax_paise // 2
        sgst_paise = total_tax_paise - cgst_paise
        half_rate = gst_rate_percent / 2.0
        return GstBreakdown(
            taxable_paise=taxable_paise,
            cgst_paise=cgst_paise,
            sgst_paise=sgst_paise,
            igst_paise=0,
            total_tax_paise=total_tax_paise,
            cgst_rate=half_rate,
            sgst_rate=half_rate,
            igst_rate=0.0,
            is_intrastate=True,
        )

    return GstBreakdown(
        taxable_paise=taxable_paise,
        cgst_paise=0,
        sgst_paise=0,
        igst_paise=total_tax_paise,
        total_tax_paise=total_tax_paise,
        cgst_rate=0.0,
        sgst_rate=0.0,
        igst_rate=float(gst_rate_percent),
        is_intrastate=False,
    )
