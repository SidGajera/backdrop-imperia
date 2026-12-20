"""Idempotent seed script for Backdrop Imperia collections and 12 sample products.

Only seeds real brand themes from design/tokens.md and design/screens/.
No generated art, no fake photos, no fake reviews, no fake stock counts.
Products keep media empty until real photos are uploaded through /media/processing
so the storefront renders neutral grey placeholder blocks.
"""

from typing import Any

from app.core.database import get_session_factory
from app.models.catalog import Collection, Product, ProductCollection, ProductVariant
from sqlalchemy import select
from sqlalchemy.orm import Session

DEFAULT_COLLECTIONS: list[dict[str, Any]] = [
    {
        "slug": "newborn",
        "name": "Newborn",
        "collection_type": "occasion",
        "intro_copy": "Soft boho, arches, and texture printed on matte washable fabric.",
        "seo_title": "Newborn Photography Backdrops, Washable Fabric | Backdrop Imperia",
        "seo_description": (
            "Matte, wrinkle resistant newborn photography backdrops printed to order in Surat."
        ),
        "sort_order": 1,
        "status": "published",
    },
    {
        "slug": "birthday",
        "name": "Birthday",
        "collection_type": "occasion",
        "intro_copy": "Rainbow, castle, jungle, and balloon themes made to order.",
        "seo_title": "Birthday Photography Backdrops, Washable Fabric | Backdrop Imperia",
        "seo_description": (
            "Washable birthday photography backdrops in custom and standard sizes."
        ),
        "sort_order": 2,
        "status": "published",
    },
    {
        "slug": "maternity",
        "name": "Maternity",
        "collection_type": "occasion",
        "intro_copy": "Quiet, elegant, timeless backdrops for maternity portraits.",
        "seo_title": "Maternity Photography Backdrops, Washable Fabric | Backdrop Imperia",
        "seo_description": (
            "Matte, glare-free maternity photography backdrops printed to order in Surat."
        ),
        "sort_order": 3,
        "status": "published",
    },
    {
        "slug": "festival",
        "name": "Festival",
        "collection_type": "occasion",
        "intro_copy": "Traditional and festive sets printed to order in Surat.",
        "seo_title": "Festival Photography Backdrops, Washable Fabric | Backdrop Imperia",
        "seo_description": (
            "Traditional and festive photography backdrops printed on washable fabric."
        ),
        "sort_order": 4,
        "status": "published",
    },
    {
        "slug": "studio",
        "name": "Studio sets",
        "collection_type": "occasion",
        "intro_copy": "Coordinated 3, 6, or 12 theme sets sized for working studios.",
        "seo_title": "Studio Photography Backdrop Sets | Backdrop Imperia",
        "seo_description": (
            "Coordinated washable backdrop sets for working photography studios."
        ),
        "sort_order": 5,
        "status": "published",
    },
]

STANDARD_SIZES: list[tuple[str, str, int, int, int]] = [
    ("5X7", "5 x 7 ft", 5, 7, 0),
    ("6X8", "6 x 8 ft", 6, 8, 30000),
    ("8X8", "8 x 8 ft", 8, 8, 50000),
    ("8X10", "8 x 10 ft", 8, 10, 70000),
]

SAMPLE_PRODUCTS: list[dict[str, Any]] = [
    {
        "slug": "newborn-boho",
        "sku_prefix": "BI-NB-BOHO",
        "name": "Newborn Boho",
        "occasion": "Newborn",
        "style": "Earthy",
        "badge": "Bestseller",
        "collections": ["newborn"],
        "starting_price_paise": 129900,
        "is_featured": True,
        "short_description": (
            "Soft arched rainbow in muted terracotta and sage on matte washable fabric."
        ),
        "description": (
            "Printed to order in Surat on matte, wrinkle resistant fabric for quiet newborn "
            "portraits. Leaves clear room around props and cribs with no studio glare."
        ),
    },
    {
        "slug": "jungle-safari",
        "sku_prefix": "BI-BD-JUNGLE",
        "name": "Jungle Safari",
        "occasion": "Birthday",
        "style": "Earthy",
        "badge": "Bestseller",
        "collections": ["birthday"],
        "starting_price_paise": 129900,
        "is_featured": True,
        "short_description": (
            "Soft watercolour palms and a quiet row of animals on matte washable fabric."
        ),
        "description": (
            "Designed with plenty of calm floor space in the center for the birthday child. "
            "Hang it, shoot cake smashes, wash it, and shoot again."
        ),
    },
    {
        "slug": "barbie-house",
        "sku_prefix": "BI-BD-BARBIE",
        "name": "Barbie House",
        "occasion": "Birthday",
        "style": "Bold",
        "badge": "Bestseller",
        "collections": ["birthday"],
        "starting_price_paise": 129900,
        "is_featured": True,
        "short_description": (
            "Playful blush pink arched facade printed on glare-free washable fabric."
        ),
        "description": (
            "Rich rose arches suited for first birthdays and themed studio minis. "
            "Matte finish prevents hotspot reflections under strobes."
        ),
    },
    {
        "slug": "fairytale-castle",
        "sku_prefix": "BI-BD-CASTLE",
        "name": "Fairytale Castle",
        "occasion": "Birthday",
        "style": "Pastel",
        "badge": "Popular",
        "collections": ["birthday"],
        "starting_price_paise": 139900,
        "is_featured": True,
        "short_description": (
            "Pastel storybook castle against soft lavender clouds for milestone shoots."
        ),
        "description": (
            "Printed on wrinkle resistant fabric that folds flat for storage and hangs smoothly "
            "for birthday portraits and studio sets."
        ),
    },
    {
        "slug": "balloon-arch",
        "sku_prefix": "BI-BD-BALLOON",
        "name": "Balloon Arch",
        "occasion": "Birthday",
        "style": "Pastel",
        "badge": "Popular",
        "collections": ["birthday"],
        "starting_price_paise": 129900,
        "is_featured": True,
        "short_description": (
            "Soft sage, blush, and cream balloon arch against a calm neutral wall."
        ),
        "description": (
            "Skip hours of balloon inflation with a reusable washable backdrop that delivers "
            "consistent studio lighting every shoot."
        ),
    },
    {
        "slug": "beach-day",
        "sku_prefix": "BI-BD-BEACH",
        "name": "Beach Day",
        "occasion": "Birthday",
        "style": "Earthy",
        "badge": "New",
        "collections": ["birthday"],
        "starting_price_paise": 149900,
        "is_featured": False,
        "short_description": (
            "Sunlit coastal sand and calm turquoise tide on matte portrait fabric."
        ),
        "description": (
            "Natural horizon line scaled for seated toddler and family shoots. "
            "Easy to wash after sandy prop setups or outdoor-themed cake smashes."
        ),
    },
    {
        "slug": "traditional-jharokha",
        "sku_prefix": "BI-FT-JHAROKHA",
        "name": "Traditional Jharokha",
        "occasion": "Festival",
        "style": "Bold",
        "badge": "Festival",
        "collections": ["festival"],
        "starting_price_paise": 129900,
        "is_featured": True,
        "short_description": (
            "Heritage carved arch in warm ochre and burgundy for festive family frames."
        ),
        "description": (
            "Crafted for Diwali, naming ceremonies, and traditional portraits. "
            "Matte fabric keeps gold details subtle and camera-friendly."
        ),
    },
    {
        "slug": "studio-curtain",
        "sku_prefix": "BI-ST-CURTAIN",
        "name": "Studio Curtain",
        "occasion": "Studio",
        "style": "Luxe",
        "badge": "Luxury",
        "collections": ["studio", "maternity"],
        "starting_price_paise": 179900,
        "is_featured": True,
        "short_description": (
            "Deep bottle green drapery backdrop for moody studio and maternity portraits."
        ),
        "description": (
            "High-contrast editorial drapery look printed on heavy washable fabric. "
            "Pairs cleanly with warm key lighting and classic wooden seating."
        ),
    },
    {
        "slug": "watercolour-rainbow",
        "sku_prefix": "BI-BD-WCRAIN",
        "name": "Watercolour Rainbow",
        "occasion": "Birthday",
        "style": "Pastel",
        "badge": "Bestseller",
        "collections": ["birthday"],
        "starting_price_paise": 129900,
        "is_featured": True,
        "short_description": (
            "Delicate hand-painted pastel rainbow arch on warm ivory ground."
        ),
        "description": (
            "Works across newborn, sitter, and first-birthday milestones with balanced "
            "spacing for cakes, banners, and minimalist props."
        ),
    },
    {
        "slug": "rainbow-birthday",
        "sku_prefix": "BI-BD-RAINBOW",
        "name": "Rainbow Birthday",
        "occasion": "Birthday",
        "style": "Pastel",
        "badge": "Popular",
        "collections": ["birthday"],
        "starting_price_paise": 129900,
        "is_featured": False,
        "short_description": (
            "Cheerful pastel arcs tailored for first birthday portraits and cake smashes."
        ),
        "description": (
            "Printed on matte washable fabric that resists creasing in travel bags and "
            "cleans easily between back-to-back sessions."
        ),
    },
    {
        "slug": "maternity-taupe",
        "sku_prefix": "BI-MT-TAUPE",
        "name": "Maternity Taupe",
        "occasion": "Maternity",
        "style": "Earthy",
        "badge": None,
        "collections": ["maternity"],
        "starting_price_paise": 129900,
        "is_featured": False,
        "short_description": (
            "Timeless hand-brushed taupe texture crafted for calm maternity silhouettes."
        ),
        "description": (
            "Neutral textured canvas that keeps skin tones natural and lets flowing gowns "
            "stand out without visual clutter."
        ),
    },
    {
        "slug": "festive-marigold-arch",
        "sku_prefix": "BI-FT-MARIGOLD",
        "name": "Festive Marigold Arch",
        "occasion": "Festival",
        "style": "Bold",
        "badge": "New",
        "collections": ["festival"],
        "starting_price_paise": 159900,
        "is_featured": False,
        "short_description": (
            "Warm marigold garland arch suited for Diwali, haldi, and milestone portraits."
        ),
        "description": (
            "Crisp floral arch printed on washable matte fabric so festive setups stay "
            "reusable season after season."
        ),
    },
]


def seed_collections(session: Session) -> int:
    inserted = 0
    for data in DEFAULT_COLLECTIONS:
        existing = session.scalar(
            select(Collection).where(Collection.slug == data["slug"])
        )
        if existing is None:
            session.add(Collection(**data))
            inserted += 1
    session.commit()
    return inserted


def seed_products(session: Session) -> tuple[int, int]:
    collections_by_slug = {
        col.slug: col for col in session.scalars(select(Collection)).all()
    }
    products_inserted = 0
    variants_inserted = 0

    for item in SAMPLE_PRODUCTS:
        product = session.scalar(
            select(Product).where(Product.slug == item["slug"])
        )
        if product is None:
            product = Product(
                slug=item["slug"],
                name=item["name"],
                occasion=item["occasion"],
                style=item["style"],
                badge=item["badge"],
                short_description=item["short_description"],
                description=item["description"],
                fabric_details="Matte washable, wrinkle resistant fabric.",
                care_instructions="Gentle cold wash. Hang dry. Low steam from the reverse side.",
                hsn_code="6307",
                starting_price_paise=item["starting_price_paise"],
                is_featured=item["is_featured"],
                seo_title=(
                    f"{item['name']} Photography Backdrop for {item['occasion']}, "
                    "Washable Fabric | Backdrop Imperia"
                ),
                seo_description=item["short_description"],
                status="published",
            )
            session.add(product)
            session.flush()
            products_inserted += 1

        base_price = int(item["starting_price_paise"])
        for sort_order, (code, label, width_ft, height_ft, delta) in enumerate(STANDARD_SIZES):
            sku = f"{item['sku_prefix']}-{code}"
            existing_variant = session.scalar(
                select(ProductVariant).where(ProductVariant.sku == sku)
            )
            if existing_variant is None:
                session.add(
                    ProductVariant(
                        product_id=product.id,
                        sku=sku,
                        size_label=label,
                        width_ft=width_ft,
                        height_ft=height_ft,
                        price_paise=base_price + delta,
                        sort_order=sort_order,
                        status="active",
                    )
                )
                variants_inserted += 1

        for sort_order, col_slug in enumerate(item["collections"]):
            col = collections_by_slug.get(col_slug)
            if col is None:
                continue
            existing_link = session.scalar(
                select(ProductCollection).where(
                    ProductCollection.product_id == product.id,
                    ProductCollection.collection_id == col.id,
                )
            )
            if existing_link is None:
                session.add(
                    ProductCollection(
                        product_id=product.id,
                        collection_id=col.id,
                        sort_order=sort_order,
                    )
                )

    session.commit()
    return products_inserted, variants_inserted


def main() -> None:
    session_factory = get_session_factory()
    with session_factory() as session:
        cols_added = seed_collections(session)
        prods_added, vars_added = seed_products(session)
    print(
        f"Seed complete. Inserted {cols_added} collections, "
        f"{prods_added} products, {vars_added} variants."
    )


if __name__ == "__main__":
    main()
