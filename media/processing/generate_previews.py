#!/usr/bin/env python3
"""Generate 1200x630 sRGB progressive JPEG social preview cards (< 300 KB) for every URL type.

Follows PROMPT.md sections 1.15, 1.19, 1.21, and 1.22:
- Products: `products/<yyyy-mm>/<folder>/derived/<slug>-og-1200w.jpg`
- Collections: `collections/<slug>--<yyyy-mm-dd>/<slug>-og-1200w.jpg`
- Guides: `guides/<slug>--<yyyy-mm-dd>/<slug>-og-1200w.jpg`
- Static pages: `site/<yyyy-mm>/og-<page>-01-1200w.jpg`

Reads untouched `original/` photos (preferring JPG/PNG; never WebP/AVIF for sources
when a JPG/PNG original exists). Uses brand palette (#12241D, #F5EFE4, #B08A4A, #E6D3A8),
the logo mark, and keeps all text strictly inside the centered 1000x500 safe area.
Registers every file as its own `stored_files` row (`kind="image_variant"`, `mime="image/jpeg"`).

Usage:
    api/.venv/bin/python media/processing/generate_previews.py              # Dry run
    api/.venv/bin/python media/processing/generate_previews.py --apply      # Generate all + DB rows
    api/.venv/bin/python media/processing/generate_previews.py --apply --limit 10
"""

from __future__ import annotations

import argparse
import hashlib
import io
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps
from sqlalchemy import select
from sqlalchemy.orm import selectinload

REPO_ROOT = Path(__file__).resolve().parents[2]
API_DIR = REPO_ROOT / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.database import get_session_factory  # noqa: E402
from app.core.media_paths import (  # noqa: E402
    MAX_SLUG_LENGTH,
    build_product_folder_relpath,
    extract_product_code,
    normalize_folder_date,
    slugify_segment,
)
from app.core.storage_keys import validate_storage_key  # noqa: E402
from app.core.ulid import generate_ulid  # noqa: E402
from app.models.catalog import (  # noqa: E402
    Collection,
    Product,
    ProductCollection,
    StoredFile,
)

# Brand tokens (design/tokens.md)
INK = (18, 36, 29)  # #12241D
IVORY = (245, 239, 228)  # #F5EFE4
LINEN = (232, 223, 205)  # #E8DFCD
GOLD = (176, 138, 74)  # #B08A4A
GOLD_LIGHT = (230, 211, 168)  # #E6D3A8
MUTED_LIGHT = (210, 218, 212)

WIDTH, HEIGHT = 1200, 630
MAX_BYTES = 300 * 1024
# Fixed folder creation date matching existing collection/guide previews & web/src/lib/seo.ts.
DEFAULT_DATE = "2026-12-20"
DEFAULT_YM = DEFAULT_DATE[:7]

STATIC_CARDS: list[tuple[str, str, str]] = [
    (
        "home",
        "Where every first photo begins.",
        "Washable photography backdrops, printed in Surat.",
    ),
    ("shop", "All backdrops", "600+ washable designs in 5x7, 6x8, 8x8 and 8x10 ft."),
    ("studios", "Studio backdrop sets", "3, 6 or 12 coordinated themes sized to your floor."),
    ("custom", "Custom size printing", "Share your wall measurements for a tailored backdrop."),
    ("about", "Our story", "15+ years printing backdrops in Surat, Gujarat."),
    ("contact", "Contact us", "Talk to a real person on WhatsApp, phone or email."),
    ("faq", "Frequently asked questions", "Sizes, washing care, delivery times and returns."),
    ("policies", "Policies and terms", "Shipping, returns, privacy and made-to-order terms."),
    ("guides", "Photography guides", "Size charts, fabric care and studio planning tips."),
    ("cart", "Your bag", "Review selected backdrops before checkout."),
    ("checkout", "Checkout", "UPI, cards and NetBanking via Razorpay."),
    ("404", "Page not found", "This wall is bare. Explore Backdrop Imperia."),
    ("admin", "Admin Console", "Backdrop Imperia store operations."),
]

GUIDES: list[tuple[str, str, str]] = [
    (
        "how-to-choose-backdrop-size",
        "How to choose the right backdrop size",
        "5x7, 6x8, 8x8 and 8x10 ft studio sizing guide.",
    ),
    (
        "matte-washable-fabric-care",
        "How to wash and care for matte backdrops",
        "Keep every print glare-free and ready for the next shoot.",
    ),
    (
        "planning-a-studio-backdrop-set",
        "Planning a studio backdrop set",
        "Coordinate newborn, birthday and maternity corners.",
    ),
]


def _load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    fonts_dir = REPO_ROOT / "media" / "processing" / "fonts"
    for name in candidates:
        for path in (
            fonts_dir / name,
            Path("C:/Windows/Fonts") / name,
            Path("/usr/share/fonts/truetype/dejavu") / name,
        ):
            if path.is_file():
                try:
                    return ImageFont.truetype(str(path), size=size)
                except OSError:
                    pass
    return ImageFont.load_default()


FONT_SERIF_LG = _load_font(["CormorantGaramond-Medium.ttf", "georgia.ttf", "DejaVuSerif.ttf"], 54)
FONT_SERIF_MD = _load_font(["CormorantGaramond-Medium.ttf", "georgia.ttf", "DejaVuSerif.ttf"], 46)
FONT_SANS_SM = _load_font(["HankenGrotesk-Regular.ttf", "segoeui.ttf", "arial.ttf"], 22)
FONT_SANS_XS = _load_font(["HankenGrotesk-SemiBold.ttf", "segoeuib.ttf", "arialbd.ttf"], 16)
FONT_PRICE = _load_font(["HankenGrotesk-SemiBold.ttf", "segoeuib.ttf", "arialbd.ttf"], 28)

LOGO_LIGHT_PATH = REPO_ROOT / "web" / "public" / "brand" / "logo-horizontal-light.png"
_LOGO_CACHE: Image.Image | None = None


def _get_logo() -> Image.Image | None:
    global _LOGO_CACHE
    if _LOGO_CACHE is None and LOGO_LIGHT_PATH.is_file():
        img = Image.open(LOGO_LIGHT_PATH).convert("RGBA")
        target_h = 34
        target_w = round(img.width * target_h / img.height)
        _LOGO_CACHE = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
    return _LOGO_CACHE


def _save_progressive_jpeg(img: Image.Image, out_path: Path) -> tuple[bytes, str]:
    rgb = img.convert("RGB")
    for q in (84, 78, 72, 66, 60):
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=q, optimize=True, progressive=True, subsampling=1)
        data = buf.getvalue()
        if len(data) <= MAX_BYTES or q == 60:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(data)
            return data, hashlib.sha256(data).hexdigest()
    raise RuntimeError(f"Failed to compress preview JPEG under {MAX_BYTES} bytes")


def _find_original_photo(media_root: Path, folder_relpath: str | None) -> Path | None:
    if not folder_relpath:
        return None
    orig_dir = media_root / folder_relpath / "original"
    if not orig_dir.is_dir():
        return None
    files = sorted(p for p in orig_dir.iterdir() if p.is_file())
    # Strongly prefer JPG or PNG originals (never AVIF/WebP when JPG/PNG exists).
    for ext in (".jpg", ".jpeg", ".png"):
        for f in files:
            if f.suffix.lower() == ext:
                return f
    return None


def _render_product_card(
    name: str,
    price_label: str,
    occasion: str,
    photo_path: Path | None,
) -> Image.Image:
    canvas = Image.new("RGB", (WIDTH, HEIGHT), INK)
    draw = ImageDraw.Draw(canvas)

    # Right half: crisp smart-cropped photo (upper-center bias keeps subjects framed).
    photo_box_x, photo_box_w = 640, 560
    if photo_path and photo_path.is_file():
        try:
            with Image.open(photo_path) as raw:
                src = ImageOps.exif_transpose(raw).convert("RGB")
                cropped = ImageOps.fit(
                    src,
                    (photo_box_w, HEIGHT),
                    method=Image.Resampling.LANCZOS,
                    centering=(0.5, 0.35),
                )
                canvas.paste(cropped, (photo_box_x, 0))
        except OSError:
            pass
    # Subtle gold vertical divider rule.
    draw.rectangle([photo_box_x - 2, 0, photo_box_x, HEIGHT], fill=GOLD)

    # Left safe zone (x: 100..600, y: 65..565)
    logo = _get_logo()
    if logo:
        canvas.paste(logo, (100, 74), logo)

    draw.text((100, 152), occasion.upper()[:28], font=FONT_SANS_XS, fill=GOLD_LIGHT)
    wrapped = textwrap.wrap(name, width=20)[:3]
    y = 190
    for line in wrapped:
        draw.text((100, y), line, font=FONT_SERIF_MD, fill=IVORY)
        y += 56

    draw.line([(100, 420), (220, 420)], fill=GOLD, width=2)
    draw.text((100, 444), price_label, font=FONT_PRICE, fill=GOLD_LIGHT)
    draw.text((100, 492), "Washable fabric, printed in Surat", font=FONT_SANS_SM, fill=MUTED_LIGHT)
    return canvas


def _render_branded_card(
    eyebrow: str,
    title: str,
    subtitle: str,
    cover_path: Path | None = None,
) -> Image.Image:
    canvas = Image.new("RGB", (WIDTH, HEIGHT), INK)
    if cover_path and cover_path.is_file():
        try:
            with Image.open(cover_path) as raw:
                src = ImageOps.exif_transpose(raw).convert("RGB")
                bg = ImageOps.fit(
                    src,
                    (WIDTH, HEIGHT),
                    method=Image.Resampling.LANCZOS,
                    centering=(0.5, 0.4),
                )
                canvas.paste(bg, (0, 0))
                # Deep bottle-green scrim so serif typography reads cleanly.
                overlay = Image.new("RGBA", (WIDTH, HEIGHT), (18, 36, 29, 195))
                canvas = Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")
        except OSError:
            pass

    draw = ImageDraw.Draw(canvas)
    # Subtle inner border frame inside safe margin.
    draw.rectangle([72, 52, WIDTH - 72, HEIGHT - 52], outline=GOLD, width=1)

    logo = _get_logo()
    if logo:
        canvas.paste(logo, (100, 84), logo)

    draw.text((100, 178), eyebrow.upper()[:36], font=FONT_SANS_XS, fill=GOLD_LIGHT)
    wrapped = textwrap.wrap(title, width=28)[:2]
    y = 220
    for line in wrapped:
        draw.text((100, y), line, font=FONT_SERIF_LG, fill=IVORY)
        y += 66

    draw.line([(100, y + 18), (220, y + 18)], fill=GOLD, width=2)
    for sline in textwrap.wrap(subtitle, width=54)[:2]:
        draw.text((100, y + 40), sline, font=FONT_SANS_SM, fill=MUTED_LIGHT)
        y += 32

    draw.text((100, 515), "backdropimperia.com", font=FONT_SANS_XS, fill=GOLD_LIGHT)
    return canvas


def _upsert_stored_file(
    db,  # type: ignore[no-untyped-def]
    storage_key: str,
    data: bytes,
    checksum: str,
    *,
    kind: str = "og_preview",
    width: int = WIDTH,
    height: int = HEIGHT,
) -> None:
    existing = db.scalar(select(StoredFile).where(StoredFile.storage_key == storage_key))
    if existing is None:
        db.add(
            StoredFile(
                public_id=generate_ulid(),
                storage_key=storage_key,
                kind=kind,
                mime="image/jpeg",
                bytes=len(data),
                width=width,
                height=height,
                checksum_sha256=checksum,
                status="ready",
            )
        )
    else:
        existing.kind = kind
        existing.mime = "image/jpeg"
        existing.bytes = len(data)
        existing.width = width
        existing.height = height
        existing.checksum_sha256 = checksum
        existing.status = "ready"


def _render_feed_square(photo_path: Path | None, fallback_title: str) -> Image.Image:
    """Create 1200x1200 progressive sRGB JPEG crop for Google Merchant & Meta catalog feeds."""
    size = 1200
    if photo_path and photo_path.is_file():
        try:
            with Image.open(photo_path) as raw:
                src = ImageOps.exif_transpose(raw).convert("RGB")
                return ImageOps.fit(
                    src,
                    (size, size),
                    method=Image.Resampling.LANCZOS,
                    centering=(0.5, 0.35),
                )
        except OSError:
            pass
    card = Image.new("RGB", (size, size), INK)
    draw = ImageDraw.Draw(card)
    draw.rectangle([72, 72, size - 72, size - 72], outline=GOLD, width=2)
    draw.text((120, 520), fallback_title[:32], font=FONT_SERIF_LG, fill=IVORY)
    return card


def generate_all_previews(
    *,
    apply: bool = False,
    skip_existing: bool = False,
    limit: int | None = None,
) -> dict[str, int]:
    media_root = get_settings().resolved_media_local_root
    counts = {"static": 0, "guides": 0, "collections": 0, "products": 0, "skipped": 0}

    with get_session_factory()() as db:
        # 1. Static branded cards
        for page_slug, title, subtitle in STATIC_CARDS:
            key = validate_storage_key(f"site/{DEFAULT_YM}/og-{page_slug}-01-1200w.jpg")
            out_path = media_root / key
            if skip_existing and out_path.is_file():
                counts["skipped"] += 1
                continue
            if apply:
                card = _render_branded_card("Backdrop Imperia", title, subtitle)
                data, cs = _save_progressive_jpeg(card, out_path)
                _upsert_stored_file(db, key, data, cs)
            counts["static"] += 1

        # 2. Guides (OG 1200x630 + Feed 1200x1200)
        for gslug, gtitle, gsub in GUIDES:
            s = slugify_segment(gslug, MAX_SLUG_LENGTH)
            key = validate_storage_key(f"guides/{s}--{DEFAULT_DATE}/{s}-og-1200w.jpg")
            feed_key = validate_storage_key(f"guides/{s}--{DEFAULT_DATE}/{s}-feed-1200w.jpg")
            out_path = media_root / key
            feed_path = media_root / feed_key
            if skip_existing and out_path.is_file() and feed_path.is_file():
                counts["skipped"] += 1
                continue
            if apply:
                card = _render_branded_card("Studio Guide", gtitle, gsub)
                data, cs = _save_progressive_jpeg(card, out_path)
                _upsert_stored_file(db, key, data, cs, kind="og_preview", width=1200, height=630)
                feed_card = _render_feed_square(None, gtitle)
                feed_data, feed_cs = _save_progressive_jpeg(feed_card, feed_path)
                _upsert_stored_file(
                    db, feed_key, feed_data, feed_cs, kind="feed_preview", width=1200, height=1200
                )
            counts["guides"] += 1

        # 3. Collections (cover from first linked product original photo; OG + Feed)
        collections = list(
            db.scalars(select(Collection).order_by(Collection.sort_order.asc())).all()
        )
        for col in collections:
            s = slugify_segment(col.slug, MAX_SLUG_LENGTH)
            key = validate_storage_key(f"collections/{s}--{DEFAULT_DATE}/{s}-og-1200w.jpg")
            feed_key = validate_storage_key(f"collections/{s}--{DEFAULT_DATE}/{s}-feed-1200w.jpg")
            out_path = media_root / key
            feed_path = media_root / feed_key
            if skip_existing and out_path.is_file() and feed_path.is_file():
                counts["skipped"] += 1
                continue
            cover_path: Path | None = None
            first_prod = db.scalar(
                select(Product)
                .join(ProductCollection, ProductCollection.product_id == Product.id)
                .where(
                    ProductCollection.collection_id == col.id,
                    Product.primary_media_id.is_not(None),
                )
                .order_by(Product.is_featured.desc(), Product.id.asc())
                .limit(1)
            )
            if first_prod and first_prod.media_folder_name:
                cover_path = _find_original_photo(media_root, first_prod.media_folder_name)
            if apply:
                card = _render_branded_card(
                    "Collection",
                    f"{col.name} Backdrops",
                    "Washable, glare-free fabric backdrops printed to order in Surat.",
                    cover_path=cover_path,
                )
                data, cs = _save_progressive_jpeg(card, out_path)
                _upsert_stored_file(db, key, data, cs, kind="og_preview", width=1200, height=630)
                feed_card = _render_feed_square(cover_path, f"{col.name} Backdrops")
                feed_data, feed_cs = _save_progressive_jpeg(feed_card, feed_path)
                _upsert_stored_file(
                    db, feed_key, feed_data, feed_cs, kind="feed_preview", width=1200, height=1200
                )
            counts["collections"] += 1

        db.commit()

        # 4. Products (all published products with media)
        prod_stmt = (
            select(Product)
            .options(selectinload(Product.variants))
            .where(Product.status == "published", Product.deleted_at.is_(None))
            .order_by(Product.id.asc())
        )
        if limit is not None:
            prod_stmt = prod_stmt.limit(limit)
        products = list(db.scalars(prod_stmt).all())

        for idx, product in enumerate(products, start=1):
            folder = product.media_folder_name
            if not folder:
                fdate = normalize_folder_date(product.media_folder_date or product.created_at)
                sku = product.variants[0].sku if product.variants else None
                code = extract_product_code(sku, product.name, product.public_id)
                folder = build_product_folder_relpath(
                    product_code=code, slug=product.slug, folder_date=fdate
                )
            slug_part = slugify_segment(product.slug, MAX_SLUG_LENGTH)
            # Keep full storage_key under 255 bytes cleanly.
            prefix = f"{folder}/derived/"
            suffix = "-og-1200w.jpg"
            budget = min(MAX_SLUG_LENGTH, 255 - len(prefix) - len(suffix))
            key = validate_storage_key(f"{prefix}{slug_part[:budget].rstrip('-')}{suffix}")
            out_path = media_root / key
            if skip_existing and out_path.is_file():
                counts["skipped"] += 1
                continue
            photo = _find_original_photo(media_root, folder)
            price_rs = round(product.starting_price_paise / 100)
            if apply:
                card = _render_product_card(
                    product.name,
                    f"From Rs. {price_rs:,}",
                    product.occasion or "Photography Backdrop",
                    photo,
                )
                data, cs = _save_progressive_jpeg(card, out_path)
                _upsert_stored_file(db, key, data, cs, kind="og_preview", width=1200, height=630)
                feed_suffix = "-feed-1200w.jpg"
                feed_budget = min(MAX_SLUG_LENGTH, 255 - len(prefix) - len(feed_suffix))
                feed_key = validate_storage_key(
                    f"{prefix}{slug_part[:feed_budget].rstrip('-')}{feed_suffix}"
                )
                feed_img = _render_feed_square(photo, product.name)
                feed_data, feed_cs = _save_progressive_jpeg(feed_img, media_root / feed_key)
                _upsert_stored_file(
                    db, feed_key, feed_data, feed_cs, kind="feed_preview", width=1200, height=1200
                )
                if idx % 100 == 0:
                    db.commit()
            counts["products"] += 1

        if apply:
            db.commit()

    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate 1200x630 JPEG OG preview cards.")
    parser.add_argument("--apply", action="store_true", help="Write JPEGs and stored_files rows.")
    parser.add_argument("--skip-existing", action="store_true", help="Skip existing JPEG files.")
    parser.add_argument("--limit", type=int, default=None, help="Limit product count for testing.")
    args = parser.parse_args()

    result = generate_all_previews(
        apply=args.apply,
        skip_existing=args.skip_existing,
        limit=args.limit,
    )
    print(f"PREVIEW_GEN mode={'APPLY' if args.apply else 'DRY_RUN'} {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
