#!/usr/bin/env python3
"""Idempotent seed for Step 30 CMS content tables.

Populates exact current storefront content so pages look identical after switching
from hardcoded config/components to MySQL. Safe to re-run repeatedly.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import get_session_factory  # noqa: E402
from app.models.cms import (  # noqa: E402
    CmsBanner,
    CmsFaq,
    CmsFeatureFlag,
    CmsGuide,
    CmsHomepageSection,
    CmsMenu,
    CmsMenuItem,
    CmsMessageTemplate,
    CmsPage,
    CmsPageVersion,
    CmsTrustStat,
)
from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402


def seed_cms(db: Session) -> dict[str, int]:
    now = datetime.now(UTC)
    counts: dict[str, int] = {}

    # 1. Menus & Menu Items
    menus_spec = [
        (
            "header_main",
            "Header primary navigation",
            [
                ("Shop", "/shop"),
                ("For studios", "/studios"),
                ("Custom size", "/custom"),
                ("Our story", "/about"),
                ("Contact", "/contact"),
            ],
        ),
        (
            "footer_shop",
            "Footer Shop column",
            [
                ("All backdrops", "/shop"),
                ("Newborn", "/collections/newborn"),
                ("Birthday", "/collections/birthday"),
                ("Maternity", "/collections/maternity"),
            ],
        ),
        (
            "footer_company",
            "Footer Company column",
            [
                ("For studios", "/studios"),
                ("Custom size", "/custom"),
                ("Our story", "/about"),
                ("Your bag", "/cart"),
            ],
        ),
        (
            "footer_help",
            "Footer Help column",
            [
                ("FAQ", "/faq"),
                ("Shipping and returns", "/policies#shipping"),
                ("Privacy", "/policies#privacy"),
                ("Terms", "/policies#terms"),
                ("Shoot Planner", "/planner"),
                ("Verified reviews", "/reviews"),
            ],
        ),
    ]
    menu_item_count = 0
    for code, title, items in menus_spec:
        menu = db.scalar(select(CmsMenu).where(CmsMenu.code == code))
        if menu is None:
            menu = CmsMenu(code=code, title=title, status="published")
            db.add(menu)
            db.flush()
        existing_items = list(db.scalars(select(CmsMenuItem).where(CmsMenuItem.menu_id == menu.id)))
        if not existing_items:
            for idx, (label, href) in enumerate(items):
                db.add(
                    CmsMenuItem(
                        menu_id=menu.id,
                        label=label,
                        href=href,
                        sort_order=idx,
                        is_visible=True,
                        status="published",
                    )
                )
                menu_item_count += 1
    counts["menu_items_added"] = menu_item_count

    # 2. Trust Stats (with last_verified_at)
    trust_spec = [
        ("years_printing", "15+", "years in the backdrop business", "fifteen-years", 0),
        ("deliveries_made", "50,000+", "deliveries to studios and families", "delivery", 1),
        ("studios_supplied", "2,500+", "studios we supply", "studio-sets", 2),
    ]
    ts_added = 0
    for key, val, label, icon, order in trust_spec:
        if db.scalar(select(CmsTrustStat).where(CmsTrustStat.stat_key == key)) is None:
            db.add(
                CmsTrustStat(
                    stat_key=key,
                    value_text=val,
                    label=label,
                    icon_name=icon,
                    last_verified_at=now,
                    sort_order=order,
                    is_visible=True,
                    status="published",
                )
            )
            ts_added += 1
    counts["trust_stats_added"] = ts_added

    # 3. FAQs (exact current items, 4 flagged show_on_home)
    faqs_spec = [
        (
            "Home",
            "Can you print to my wall size?",
            "Yes. Alongside 5 x 7, 6 x 8, 8 x 8 and 8 x 10 ft, we print custom wall and "
            "floor sizes on request. Share your measurements on the custom size page and we "
            "confirm price and delivery before you pay.",
            True,
            0,
        ),
        (
            "Home",
            "Can I wash it?",
            "Yes. Every backdrop is printed on washable, wrinkle resistant fabric.",
            True,
            1,
        ),
        (
            "Home",
            "How fast can you deliver?",
            "Every backdrop is printed to order in Surat. We confirm the dispatch date on "
            "WhatsApp before printing.",
            True,
            2,
        ),
        (
            "Home",
            "Do studios get a better rate?",
            "Yes. Pick 3, 6 or 12 themes in our studio sets for bundle pricing matched to "
            "your floor sizes.",
            True,
            3,
        ),
        (
            "Sizes and fabric",
            "Which sizes do you print?",
            "Standard sizes are 5 x 7 ft, 6 x 8 ft, 8 x 8 ft and 8 x 10 ft. Custom wall "
            "and floor sizes are printed on request.",
            False,
            0,
        ),
        (
            "Sizes and fabric",
            "What is the fabric?",
            "Matte, washable, wrinkle resistant fabric designed for zero studio glare.",
            False,
            1,
        ),
        (
            "Care",
            "How do I wash a backdrop?",
            "Every backdrop is washable. Cold gentle wash and air dry flat.",
            False,
            0,
        ),
        (
            "Care",
            "How do I remove creases?",
            "Hang the backdrop flat before your shoot or use gentle low steam from the "
            "reverse side.",
            False,
            1,
        ),
        (
            "Delivery",
            "How long does delivery take?",
            "Printed to order in Surat. Tracking is shared on WhatsApp once dispatched.",
            False,
            0,
        ),
        (
            "Delivery",
            "Do you deliver across India?",
            "Yes, we ship to studios and families across India with tracking shared on WhatsApp.",
            False,
            1,
        ),
        (
            "Returns",
            "What if the print is wrong or damaged?",
            "Message us on WhatsApp with photos of any print defect or damage so we can review "
            "and replace it.",
            False,
            0,
        ),
        (
            "Returns",
            "Can I cancel an order?",
            "Custom and made-to-order backdrops begin printing after confirmation. Message us "
            "quickly on WhatsApp for any change.",
            False,
            1,
        ),
    ]
    faq_added = 0
    if not db.scalars(select(CmsFaq)).first():
        for grp, q, a, on_home, order in faqs_spec:
            db.add(
                CmsFaq(
                    group_name=grp,
                    question=q,
                    answer=a,
                    show_on_home=on_home,
                    sort_order=order,
                    status="published",
                )
            )
            faq_added += 1
    counts["faqs_added"] = faq_added

    # 4. Guides (exact current 3 guides)
    guides_spec = [
        (
            "how-to-choose-backdrop-size",
            "How to choose the right photography backdrop size",
            "A practical guide to matching 5 x 7, 6 x 8, 8 x 8 and 8 x 10 ft backdrops to "
            "newborn, birthday and maternity shoots.",
            3,
            [
                {
                    "heading": "Start with who is inside the frame",
                    "paragraphs": [
                        "A 5 x 7 ft backdrop works comfortably for newborn baskets, seated babies "
                        "and tight upper-body portraits where the camera stays close.",
                        "For first-birthday cake smashes and standing toddlers, 6 x 8 ft or "
                        "8 x 8 ft leaves extra room on both sides so edges stay out of the crop "
                        "when subjects move.",
                    ],
                },
                {
                    "heading": "Leave floor sweep for full-length portraits",
                    "paragraphs": [
                        "Maternity gowns and family frames look seamless when the fabric curves "
                        "from the wall onto the floor. Choose 8 x 10 ft when you want a gentle "
                        "sweep under standing subjects.",
                        "If your studio wall is wider or taller than standard sizes, send the "
                        "exact measurements on the Custom size page before paying.",
                    ],
                },
            ],
        ),
        (
            "matte-washable-fabric-care",
            "Caring for matte washable photography backdrops",
            "How to wash, dry, store and remove creases from washable fabric backdrops without "
            "introducing shine or fading.",
            3,
            [
                {
                    "heading": "Keep studio lighting soft and glare-free",
                    "paragraphs": [
                        "Unlike glossy vinyl, matte fabric absorbs harsh highlights from strobes "
                        "and continuous LEDs so skin tones stay natural.",
                        "After cake smashes or messy baby sessions, blot spills promptly before "
                        "washing gently in cold water.",
                    ],
                },
                {
                    "heading": "Removing creases before a shoot",
                    "paragraphs": [
                        "Hang the backdrop flat with spring clamps a short while before clients "
                        "arrive, or apply gentle low steam from the reverse side.",
                        "Store backdrops rolled loosely or folded inside dry cloth bags to keep "
                        "colors crisp across repeat bookings.",
                    ],
                },
            ],
        ),
        (
            "planning-a-studio-backdrop-set",
            "Planning a 3, 6 or 12 theme studio backdrop set",
            "How working photography studios rotate neutral, birthday and festive backdrops "
            "across the calendar without repeating sets.",
            4,
            [
                {
                    "heading": "Balance timeless neutrals with seasonal themes",
                    "paragraphs": [
                        "A starter 3-theme set works well with one soft newborn neutral, one "
                        "playful birthday backdrop and one deep studio texture for maternity or "
                        "family portraits.",
                        "Studios booking weekly cake smashes often pick 6 or 12 themes in matched "
                        "floor sizes so setups switch in under five minutes.",
                    ],
                },
                {
                    "heading": "Confirm sizes once, reorder easily",
                    "paragraphs": [
                        "Keeping a consistent width across your main stands makes clamps, "
                        "lighting angles and floor boards predictable for every session.",
                    ],
                },
            ],
        ),
    ]
    g_added = 0
    for slug, title, desc, mins, sections in guides_spec:
        if db.scalar(select(CmsGuide).where(CmsGuide.slug == slug)) is None:
            db.add(
                CmsGuide(
                    slug=slug,
                    title=title,
                    description=desc,
                    reading_minutes=mins,
                    sections_json=sections,
                    published_at=now,
                    status="published",
                )
            )
            g_added += 1
    counts["guides_added"] = g_added

    # 5. Homepage Sections
    sections_spec = [
        (
            "hero",
            "hero",
            "Hero",
            0,
            {
                "eyebrow": "Photography backdrops, printed to order",
                "headline_prefix": "Where every first photo",
                "headline_em": "begins.",
                "subtitle": (
                    "Washable, wrinkle resistant fabric backdrops for newborn, birthday and "
                    "maternity shoots. Hang it, shoot it, wash it, shoot again."
                ),
                "primary_cta_label": "Shop backdrops",
                "secondary_cta_label": "Send us your wall size",
            },
        ),
        ("trust_strip", "trust_strip", "Trust stats strip", 1, {}),
        (
            "ticker",
            "ticker",
            "Feature ticker",
            2,
            {
                "items": [
                    {"label": "Washable", "icon": "washable-fabric"},
                    {"label": "Wrinkle resistant", "icon": "quality-check"},
                    {"label": "Matte, no glare", "icon": "texture"},
                    {"label": "Any size you need", "icon": "custom-size"},
                    {"label": "Printed in Surat", "icon": "fifteen-years"},
                ]
            },
        ),
        ("moments", "moment_grid", "Shop by the moment", 3, {"title": "Shop by the moment"}),
        (
            "bestsellers",
            "bestsellers",
            "The bestsellers",
            4,
            {
                "eyebrow": "Most ordered",
                "title": "The bestsellers",
                "subtitle": (
                    "One backdrop, used again for every festival, birthday and milestone. "
                    "That is why parents and studios re-order."
                ),
            },
        ),
        ("how_it_works", "steps", "How it works", 5, {}),
        ("why_different", "split_feature", "Why it feels different", 6, {}),
        ("studio_banner", "studio_banner", "Photographers and studios", 7, {}),
        ("reviews_band", "reviews", "Verified reviews band", 8, {}),
        ("faq_preview", "faq_preview", "Guarantee and FAQ preview", 9, {}),
        ("closing_cta", "closing_cta", "Closing CTA banner", 10, {}),
    ]
    sec_added = 0
    for key, stype, title, order, payload in sections_spec:
        if (
            db.scalar(select(CmsHomepageSection).where(CmsHomepageSection.section_key == key))
            is None
        ):
            db.add(
                CmsHomepageSection(
                    section_key=key,
                    section_type=stype,
                    title=title,
                    sort_order=order,
                    is_visible=True,
                    status="published",
                    payload_json=payload,
                )
            )
            sec_added += 1
    counts["homepage_sections_added"] = sec_added

    # 6. Pages (with initial version 1)
    pages_spec = [
        (
            "about",
            "Made in Surat, for the people who make memories.",
            "Our story",
            "",
            "Our Story",
            "Printed to order in Surat, Gujarat.",
        ),
        (
            "studios",
            "Studio sets, made to match your floor.",
            "For photographers and studios",
            "Pick 3, 6 or 12 themes and we print them in the sizes your studio uses.",
            "Studio Sets",
            "Bundle photography backdrop sets for working studios.",
        ),
        (
            "custom",
            "Tell us the wall and the date.",
            "Custom size and urgent shoots",
            "A person reads your brief and replies on WhatsApp. If we cannot make it in time, "
            "we say so before you pay.",
            "Custom Size Backdrops & Urgent Shoots",
            "Send your wall size, theme and shoot date.",
        ),
        (
            "contact",
            "Talk to a person, not a form.",
            "Contact us",
            "WhatsApp is the fastest way to reach us.",
            "Contact Us",
            "Reach Backdrop Imperia in Surat on WhatsApp, phone or email.",
        ),
        (
            "shop",
            "All backdrops",
            "Shop",
            "Printed on washable fabric and made to your size. Pick the moment, narrow it down, "
            "order on WhatsApp or add to bag.",
            "All Photography Backdrops",
            "Browse washable photography backdrops printed to order in Surat.",
        ),
        (
            "reviews",
            "Customer reviews",
            "Verified orders only",
            "Every review published here comes from a confirmed, completed order. "
            "We never import, buy or invent ratings.",
            "Verified Customer Reviews",
            "Honest feedback from verified Backdrop Imperia orders only.",
        ),
    ]
    pg_added = 0
    for slug, title, eyebrow, body, seo_t, seo_d in pages_spec:
        if db.scalar(select(CmsPage).where(CmsPage.slug == slug)) is None:
            pg = CmsPage(
                slug=slug,
                title=title,
                eyebrow=eyebrow,
                body_text=body,
                seo_title=seo_t,
                seo_description=seo_d,
                status="published",
                published_at=now,
            )
            db.add(pg)
            db.flush()
            db.add(
                CmsPageVersion(
                    page_id=pg.id,
                    version_number=1,
                    title=title,
                    eyebrow=eyebrow,
                    body_text=body,
                    seo_title=seo_t,
                    seo_description=seo_d,
                )
            )
            pg_added += 1
    counts["pages_added"] = pg_added

    # 7. Banners
    if not db.scalars(select(CmsBanner)).first():
        db.add(
            CmsBanner(
                placement="promo_bar",
                title="Default announcement",
                body_text="Printed to order in Surat",
                sort_order=0,
                status="published",
            )
        )
        counts["banners_added"] = 1
    else:
        counts["banners_added"] = 0

    # 8. Message Templates
    templates_spec = [
        (
            "whatsapp_header_order",
            "whatsapp",
            None,
            "Hello Backdrop Imperia, I would like to order a backdrop.",
            "No variables",
        ),
        (
            "whatsapp_product_enquiry",
            "whatsapp",
            None,
            "Hello Backdrop Imperia, I have a question about {product_name} ({size_label}). "
            "{product_url}",
            "{product_name}, {size_label}, {product_url}",
        ),
        (
            "whatsapp_cart_confirm",
            "whatsapp",
            None,
            "Hello Backdrop Imperia, I would like to confirm my bag: {summary}. "
            "Subtotal {subtotal}.",
            "{summary}, {subtotal}",
        ),
        (
            "whatsapp_planner_confirm",
            "whatsapp",
            None,
            "Hello Backdrop Imperia, I used the Shoot Planner for a {shoot_type} shoot. "
            "Wall: {width}x{height} ft. Suggested size: {size_label}.",
            "{shoot_type}, {width}, {height}, {size_label}",
        ),
    ]
    tpl_added = 0
    for key, chan, subj, body, vars_help in templates_spec:
        if (
            db.scalar(select(CmsMessageTemplate).where(CmsMessageTemplate.template_key == key))
            is None
        ):
            db.add(
                CmsMessageTemplate(
                    template_key=key,
                    channel=chan,
                    subject=subj,
                    body_template=body,
                    variables_help=vars_help,
                    status="published",
                )
            )
            tpl_added += 1
    counts["templates_added"] = tpl_added

    # 9. Feature Flags (COD & Bulk discount OFF by default)
    flags_spec = [
        ("cod_enabled", "Cash on Delivery", "Show COD option up to max order limit.", False),
        (
            "bulk_discount_enabled",
            "Tiered bulk discount",
            "Display tiered studio bulk discounts before payment.",
            False,
        ),
        (
            "first_order_popup_enabled",
            "First-order welcome popup",
            "Show polite once-per-session popup when offer text is set.",
            False,
        ),
        ("accounts_enabled", "Customer accounts", "Enable passwordless OTP accounts.", True),
        ("reviews_enabled", "Verified reviews page", "Show /reviews verified-only page.", True),
    ]
    fl_added = 0
    for key, label, desc, enabled in flags_spec:
        if db.scalar(select(CmsFeatureFlag).where(CmsFeatureFlag.flag_key == key)) is None:
            db.add(
                CmsFeatureFlag(
                    flag_key=key,
                    label=label,
                    description=desc,
                    is_enabled=enabled,
                    status="published",
                )
            )
            fl_added += 1
    counts["feature_flags_added"] = fl_added

    db.commit()
    return counts


def main() -> int:
    with get_session_factory()() as db:
        result = seed_cms(db)
    print("SEED_CMS_OK", result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
