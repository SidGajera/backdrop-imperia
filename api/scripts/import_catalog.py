"""Import live Backdrop Imperia products and images into local/S3 media storage and MySQL.

Downloads original product photos to `../Backdrop_Imperia_Photos/<Category>/`
(with `index.csv`), processes each photo through the `/media/processing` pipeline
(EXIF GPS stripping, magic-byte MIME validation, AVIF + WebP at 320/640/960/1280/1920,
20px blur placeholder), writes manifests to `media/manifests/`, uploads derived files
to the configured StorageAdapter (`local` in dev, `s3` in prod), and upserts
collections, products, variants, and media_assets into MySQL.

Usage (from repo root):
    api/.venv/bin/python api/scripts/import_catalog.py --limit 10
    api/.venv/bin/python api/scripts/import_catalog.py --workers 4
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
API_DIR = REPO_ROOT / "api"
MEDIA_PROC_DIR = REPO_ROOT / "media" / "processing"
for _p in (str(API_DIR), str(MEDIA_PROC_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import process_media  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.database import get_session_factory  # noqa: E402
from app.integrations.storage import get_storage_adapter  # noqa: E402
from app.models.catalog import (  # noqa: E402
    Collection,
    MediaAsset,
    Product,
    ProductCollection,
    ProductVariant,
)
from app.repositories.media import upsert_media_asset  # noqa: E402
from app.schemas.media import MediaAssetRegisterRequest  # noqa: E402

STORE_URL = "https://backdropimperia.com"
HTTP_HEADERS = {"User-Agent": "Mozilla/5.0 (backdrop-imperia-importer)"}

PREFIX_TO_CATEGORY: dict[str, str] = {
    "XM": "Christmas",
    "KD": "Kids",
    "KB": "Kids",
    "BL": "Balloon",
    "BA": "Balloon",
    "BD": "Birthday",
    "BN": "Birthday",
    "LX": "Luxury",
    "BH": "Boho",
    "CT": "Curtain",
    "VT": "Vintage",
    "WG": "Wings",
    "TX": "Texture",
    "MT": "Maternity",
    "JM": "Janmashtami",
}

CATEGORY_TO_OCCASION: dict[str, str] = {
    "Christmas": "Festival",
    "Janmashtami": "Festival",
    "Maternity": "Maternity",
    "Boho": "Newborn",
    "Kids": "Birthday",
    "Birthday": "Birthday",
    "Balloon": "Birthday",
    "Luxury": "Studio",
    "Curtain": "Studio",
    "Vintage": "Studio",
    "Wings": "Studio",
    "Texture": "Studio",
}

CATEGORY_TO_STYLE: dict[str, str] = {
    "Christmas": "Festive",
    "Janmashtami": "Bold",
    "Maternity": "Minimal",
    "Boho": "Earthy",
    "Kids": "Pastel",
    "Birthday": "Pastel",
    "Balloon": "Bold",
    "Luxury": "Luxe",
    "Curtain": "Luxe",
    "Vintage": "Earthy",
    "Wings": "Bold",
    "Texture": "Minimal",
}

OCCASION_COLLECTION_SLUG: dict[str, str] = {
    "Newborn": "newborn",
    "Birthday": "birthday",
    "Maternity": "maternity",
    "Festival": "festival",
    "Studio": "studio",
}

CODE_START_RE = re.compile(r"^\s*([A-Za-z]{1,4})-([0-9A-Za-z]+)\s*\|")
CODE_END_RE = re.compile(r"\|\s*([A-Za-z]{1,4})-([0-9A-Za-z]+)\s*$")
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")
SIZE_RE = re.compile(r"(\d+)\s*[xX\u00d7]\s*(\d+)")
NON_SAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")
NON_SKU_RE = re.compile(r"[^A-Z0-9-]+")


def _safe(name: str) -> str:
    return NON_SAFE_RE.sub("_", name).strip("_") or "item"


def _strip_em_dash(text: str) -> str:
    return text.replace("\u2014", " - ").replace("\u2013", " to ")


def parse_code_and_category(title: str, handle: str) -> tuple[str, str]:
    clean_title = title or ""
    match = CODE_START_RE.match(clean_title) or CODE_END_RE.search(clean_title)
    if match:
        prefix = match.group(1).upper()
        code = f"{prefix}-{match.group(2).upper()}"
        category = PREFIX_TO_CATEGORY.get(prefix, f"Other_{prefix}")
        return code, category
    # Fallback: infer from title keywords
    lower = clean_title.lower()
    for kw, cat in (
        ("janmashtami", "Janmashtami"),
        ("christmas", "Christmas"),
        ("xmas", "Christmas"),
        ("maternity", "Maternity"),
        ("boho", "Boho"),
        ("balloon", "Balloon"),
        ("birthday", "Birthday"),
        ("curtain", "Curtain"),
        ("vintage", "Vintage"),
        ("luxury", "Luxury"),
        ("wing", "Wings"),
        ("texture", "Texture"),
        ("kids", "Kids"),
    ):
        if kw in lower:
            return handle[:24].upper(), cat
    return handle[:24].upper(), "Other"


def clean_product_name(title: str, code: str) -> str:
    t = _strip_em_dash(title or "").strip()
    t = CODE_START_RE.sub("", t)
    t = CODE_END_RE.sub("", t)
    parts = [p.strip() for p in t.split("|") if p.strip()]
    parts = [p for p in parts if p.lower() not in {"washable fabric", "backdrop imperia"}]
    core = parts[0] if parts else (t or code)
    # Remove trailing boilerplate words if overly long
    if len(core) > 120:
        core = core[:117].rsplit(" ", 1)[0]
    if code and not core.upper().startswith(code):
        return f"{code} {core}".strip()[:200]
    return core[:200]


def strip_html_to_text(raw_html: str | None) -> str:
    if not raw_html:
        return ""
    text = TAG_RE.sub(" ", raw_html)
    text = html.unescape(text)
    text = text.replace("\xa0", " ")
    text = _strip_em_dash(text)
    return WS_RE.sub(" ", text).strip()


def parse_paise(raw_price: str | None) -> int:
    if not raw_price:
        return 0
    try:
        dec = Decimal(str(raw_price).strip())
        return max(0, int((dec * 100).quantize(Decimal("1"))))
    except InvalidOperation:
        return 0


def parse_size(label: str) -> tuple[str, int | None, int | None]:
    raw = (label or "Standard").strip()
    m = SIZE_RE.search(raw)
    if m:
        w, h = int(m.group(1)), int(m.group(2))
        return f"{w} x {h} ft", w, h
    return raw[:40], None, None


def make_sku(code: str, handle: str, size_label: str, idx: int) -> str:
    base = NON_SKU_RE.sub("-", (code or handle).upper()).strip("-")[:32]
    size_tok = NON_SKU_RE.sub("", size_label.upper().replace("FT", "").replace("FEET", ""))[:12]
    if not size_tok:
        size_tok = f"V{idx}"
    sku = f"BI-{base}-{size_tok}"
    return sku[:64]


def fetch_bytes(url: str, retries: int = 3) -> bytes:
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HTTP_HEADERS)
            with urllib.request.urlopen(req, timeout=60) as resp:
                return bytes(resp.read())
        except Exception as err:  # noqa: BLE001
            last_err = err
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Download failed for {url}: {last_err}")


def fetch_all_products(limit: int | None = None) -> list[dict[str, Any]]:
    products: list[dict[str, Any]] = []
    page = 1
    while True:
        url = f"{STORE_URL}/products.json?limit=250&page={page}"
        raw = fetch_bytes(url).decode("utf-8")
        batch = json.loads(raw).get("products", [])
        if not batch:
            break
        products.extend(batch)
        if limit is not None and len(products) >= limit:
            return products[:limit]
        page += 1
        time.sleep(0.3)
    return products


def download_one(item: dict[str, Any]) -> tuple[dict[str, Any], Path | None, str | None]:
    path: Path = item["path"]
    if path.exists() and path.stat().st_size > 0:
        return item, path, None
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = fetch_bytes(item["src"])
        path.write_bytes(data)
        return item, path, None
    except Exception as err:  # noqa: BLE001
        if path.exists():
            path.unlink(missing_ok=True)
        return item, None, str(err)


def process_one_image(
    source_path: Path,
    alt_text: str,
    product_slug: str,
    product_public_id: str | None,
    sort_order: int,
    derived_root: Path,
    manifests_root: Path,
) -> dict[str, Any]:
    mime_type = process_media.sniff_mime(source_path)
    asset_id = process_media.sha256_prefix(source_path, length=16)
    manifest_path = manifests_root / f"{asset_id}.json"

    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        settings = get_settings()
        if settings.media_storage_driver == "local":
            local_file = settings.resolved_media_local_root / manifest["object_key"]
            if local_file.is_file():
                manifest["alt_text"] = alt_text
                manifest["product_slug"] = product_slug
                manifest["sort_order"] = sort_order
                return manifest

    now = datetime.now(UTC)
    year_month = (f"{now.year:04d}", f"{now.month:02d}")
    storage = get_storage_adapter()
    payload = process_media.process_image(
        source_path=source_path,
        mime_type=mime_type,
        asset_id=asset_id,
        year_month=year_month,
        derived_root=derived_root,
        storage=storage,
        product_public_id=product_public_id,
        product_slug=product_slug,
        seq=max(1, sort_order),
        store_original=True,
    )
    payload["alt_text"] = alt_text[:300]
    payload["product_slug"] = product_slug
    payload["sort_order"] = sort_order
    payload["processed_at"] = now.isoformat()
    payload["storage_driver"] = get_settings().media_storage_driver

    manifests_root.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def ensure_collections(db: Session) -> dict[str, Collection]:
    defs: list[tuple[str, str, str, int]] = [
        (
            "newborn",
            "Newborn",
            "Soft boho, arches, and texture printed on matte washable fabric.",
            1,
        ),
        (
            "birthday",
            "Birthday",
            "Rainbow, castle, jungle, and balloon themes made to order.",
            2,
        ),
        (
            "maternity",
            "Maternity",
            "Quiet, elegant, timeless backdrops for maternity portraits.",
            3,
        ),
        (
            "festival",
            "Festival",
            "Traditional and festive sets printed to order in Surat.",
            4,
        ),
        (
            "studio",
            "Studio sets",
            "Coordinated 3, 6, or 12 theme sets sized for working studios.",
            5,
        ),
        ("boho", "Boho", "Warm earthy boho backdrops printed on matte washable fabric.", 6),
        ("kids", "Kids", "Playful themed backdrops for kids milestones and birthdays.", 7),
        ("balloon", "Balloon", "Balloon arch and celebration themes printed to order.", 8),
        ("christmas", "Christmas", "Winter, tree, door, and cottage holiday backdrops.", 9),
        (
            "janmashtami",
            "Janmashtami",
            "Festive Janmashtami backdrops for divine celebrations.",
            10,
        ),
        ("vintage", "Vintage", "Classic painted and vintage portrait backdrops.", 11),
        ("luxury", "Luxury", "Architectural, chandelier, and model shoot backdrops.", 12),
        ("curtain", "Curtain", "Soft draped curtain backdrops for studio portraits.", 13),
        ("wings", "Wings", "Statement wing backdrops for milestone and festive shoots.", 14),
        ("texture", "Texture", "Subtle matte texture backdrops for clean studio light.", 15),
    ]
    result: dict[str, Collection] = {}
    for slug, name, intro, sort_order in defs:
        col = db.scalar(select(Collection).where(Collection.slug == slug))
        if col is None:
            col = Collection(
                slug=slug,
                name=name,
                collection_type="occasion" if sort_order <= 5 else "theme",
                intro_copy=intro,
                seo_title=f"{name} Photography Backdrops, Washable Fabric | Backdrop Imperia",
                seo_description=intro,
                sort_order=sort_order,
                status="published",
            )
            db.add(col)
            db.flush()
        result[slug] = col
    return result


def upsert_product(
    db: Session,
    raw: dict[str, Any],
    code: str,
    category: str,
    collections: dict[str, Collection],
    featured_flag: bool,
) -> Product:
    handle = str(raw.get("handle") or "").strip().lower()[:180]
    raw_title = str(raw.get("title") or handle)
    name = clean_product_name(raw_title, code)
    occasion = CATEGORY_TO_OCCASION.get(category, "Birthday")
    style = CATEGORY_TO_STYLE.get(category, "Pastel")

    body_text = strip_html_to_text(raw.get("body_html"))
    default_desc = (
        f"Washable, glare-free {category.lower()} photography backdrop printed to order in Surat. "
        "Folds flat for storage and hangs smoothly for studio or home shoots."
    )
    description = body_text or default_desc
    short_desc = description[:490].rsplit(" ", 1)[0] if len(description) > 490 else description
    if len(short_desc) < 20:
        short_desc = default_desc

    raw_variants = raw.get("variants") or []
    parsed_prices = [
        p for v in raw_variants if (p := parse_paise(v.get("price"))) > 0
    ]
    starting_price = min(parsed_prices) if parsed_prices else 129900

    product = db.scalar(select(Product).where(Product.slug == handle))
    seo_title = (
        f"{name} Photography Backdrop for {occasion}, Washable Fabric | Backdrop Imperia"[:200]
    )
    if product is None:
        product = Product(
            slug=handle,
            name=name,
            occasion=occasion,
            style=style,
            badge=None,
            short_description=short_desc,
            description=description,
            fabric_details="Matte washable fabric, 320 gsm, wrinkle resistant",
            care_instructions=(
                "Gentle cold wash, line dry in shade, steam or iron lightly on reverse."
            ),
            hsn_code="6307",
            starting_price_paise=starting_price,
            is_featured=featured_flag,
            seo_title=seo_title,
            seo_description=short_desc[:315],
            status="published",
        )
        db.add(product)
        db.flush()
    else:
        product.name = name
        product.occasion = occasion
        product.style = style
        product.short_description = short_desc
        product.description = description
        product.starting_price_paise = starting_price
        if featured_flag:
            product.is_featured = True
        product.status = "published"
        db.flush()

    # Upsert variants with guaranteed unique SKUs <= 64 chars.
    existing_variants = list(
        db.scalars(select(ProductVariant).where(ProductVariant.product_id == product.id)).all()
    )
    used_skus = set(db.scalars(select(ProductVariant.sku)).all())
    by_size = {v.size_label: v for v in existing_variants}

    for idx, rv in enumerate(raw_variants, start=1):
        price_paise = parse_paise(rv.get("price")) or starting_price
        compare_raw = parse_paise(rv.get("compare_at_price"))
        compare_at = compare_raw if compare_raw > price_paise else None
        size_label, w_ft, h_ft = parse_size(str(rv.get("title") or rv.get("option1") or "Standard"))

        existing_v = by_size.get(size_label)
        if existing_v is not None:
            existing_v.price_paise = price_paise
            existing_v.compare_at_paise = compare_at
            existing_v.width_ft = w_ft
            existing_v.height_ft = h_ft
            existing_v.sort_order = idx
            existing_v.status = "active"
            continue

        base_sku = make_sku(code, handle, size_label, idx)
        sku = base_sku
        suffix = 2
        while sku in used_skus:
            tail = f"-{suffix}"
            sku = f"{base_sku[: 64 - len(tail)]}{tail}"
            suffix += 1
        used_skus.add(sku)

        variant = ProductVariant(
            product_id=product.id,
            sku=sku,
            size_label=size_label,
            width_ft=w_ft,
            height_ft=h_ft,
            price_paise=price_paise,
            compare_at_paise=compare_at,
            sort_order=idx,
            status="active",
        )
        db.add(variant)
        by_size[size_label] = variant

    # Link to both primary occasion collection and category collection.
    target_slugs = {OCCASION_COLLECTION_SLUG.get(occasion, "birthday")}
    cat_slug = category.lower()
    if cat_slug in collections:
        target_slugs.add(cat_slug)

    for col_slug in target_slugs:
        col = collections.get(col_slug)
        if col is None:
            continue
        exists = db.scalar(
            select(ProductCollection).where(
                ProductCollection.product_id == product.id,
                ProductCollection.collection_id == col.id,
            )
        )
        if exists is None:
            db.add(ProductCollection(product_id=product.id, collection_id=col.id, sort_order=0))

    return product


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Import live catalog & photos into media storage + MySQL."
    )
    parser.add_argument(
        "--limit", type=int, default=None, help="Limit number of products to import."
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Parallel worker threads for downloads/encoding.",
    )
    parser.add_argument(
        "--out-dir",
        default=str(REPO_ROOT.parent / "Backdrop_Imperia_Photos"),
        help="Folder to save original photos and index.csv (outside git repo).",
    )
    parser.add_argument("--skip-db", action="store_true", help="Download and process media only.")
    args = parser.parse_args()

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    derived_root = REPO_ROOT / "media" / "derived"
    manifests_root = REPO_ROOT / "media" / "manifests"
    settings = get_settings()

    print(
        f"Fetching products from {STORE_URL}/products.json (limit={args.limit}, "
        f"storage_driver={settings.media_storage_driver}, "
        f"media_root={settings.resolved_media_local_root})..."
    )
    raw_products = fetch_all_products(limit=args.limit)
    print(f"Fetched {len(raw_products)} product(s).")

    # Prepare download plan + CSV rows.
    download_items: list[dict[str, Any]] = []
    csv_rows: list[dict[str, str]] = []
    featured_categories_seen: set[str] = set()
    product_meta: list[tuple[dict[str, Any], str, str, bool]] = []

    used_paths: set[Path] = set()
    for raw in raw_products:
        title = str(raw.get("title") or "")
        handle = str(raw.get("handle") or "")
        code, category = parse_code_and_category(title, handle)
        featured_flag = False
        if category not in featured_categories_seen and len(featured_categories_seen) < 8:
            featured_categories_seen.add(category)
            featured_flag = True
        product_meta.append((raw, code, category, featured_flag))

        folder = out_dir / _safe(category)
        for idx, img in enumerate(raw.get("images") or [], start=1):
            src = img.get("src")
            if not src:
                continue
            ext = Path(urlparse(src).path).suffix.lower() or ".jpg"
            filename = f"{_safe(code)}_{_safe(category)}_{idx}{ext}"
            dest = folder / filename
            if dest in used_paths:
                filename = f"{_safe(code)}_{_safe(handle[:12])}_{idx}{ext}"
                dest = folder / filename
            used_paths.add(dest)
            alt_text = f"{clean_product_name(title, code)} photography backdrop"
            download_items.append(
                {
                    "src": src,
                    "path": dest,
                    "slug": handle.lower()[:180],
                    "alt_text": alt_text,
                    "sort_order": idx,
                    "code": code,
                    "category": category,
                    "filename": filename,
                    "title": title,
                }
            )
            csv_rows.append(
                {
                    "code": code,
                    "collection": category,
                    "photo_name": filename,
                    "title": title,
                    "product_url": f"{STORE_URL}/products/{handle}",
                }
            )

    # 1. Write index.csv
    csv_path = out_dir / "index.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["code", "collection", "photo_name", "title", "product_url"]
        )
        writer.writeheader()
        writer.writerows(csv_rows)
    print(f"Wrote {len(csv_rows)} row(s) to {csv_path}.")

    # 2. Download images in parallel
    print(f"Downloading {len(download_items)} image(s) with {args.workers} workers...")
    downloaded: list[tuple[dict[str, Any], Path]] = []
    dl_failed: list[tuple[str, str]] = []
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = [pool.submit(download_one, item) for item in download_items]
        for done_idx, fut in enumerate(as_completed(futures), start=1):
            item, local_path, err = fut.result()
            if local_path is not None:
                downloaded.append((item, local_path))
            else:
                dl_failed.append((item["src"], err or "unknown error"))
            if done_idx % 50 == 0 or done_idx == len(download_items):
                print(
                    f"  Download progress: {done_idx}/{len(download_items)} "
                    f"(failed={len(dl_failed)})"
                )

    # 2.5 Upsert products before media processing so sharded paths have real product public_ids.
    slug_to_product_id: dict[str, int] = {}
    slug_to_public_id: dict[str, str] = {}
    if not args.skip_db:
        print(f"Ensuring {len(product_meta)} product(s) exist in MySQL for sharded media paths...")
        with get_session_factory()() as db:
            collections = ensure_collections(db)
            for raw, code, category, featured_flag in product_meta:
                prod = upsert_product(db, raw, code, category, collections, featured_flag)
                slug_to_product_id[prod.slug] = prod.id
                slug_to_public_id[prod.slug] = prod.public_id
            db.commit()

    # 3. Process images -> sharded /media/{products,site}/... + AVIF + WebP + blur + manifests
    print(f"Processing {len(downloaded)} image(s) with {args.workers} workers...")
    manifests: list[dict[str, Any]] = []
    proc_failed: list[tuple[str, str]] = []
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        future_map = {
            pool.submit(
                process_one_image,
                local_path,
                item["alt_text"],
                item["slug"],
                slug_to_public_id.get(item["slug"]),
                item["sort_order"],
                derived_root,
                manifests_root,
            ): item
            for item, local_path in downloaded
        }
        for done_idx, fut in enumerate(as_completed(future_map), start=1):
            item = future_map[fut]
            try:
                manifests.append(fut.result())
            except Exception as err:  # noqa: BLE001
                proc_failed.append((str(item["path"]), str(err)))
            if done_idx % 25 == 0 or done_idx == len(downloaded):
                print(
                    f"  Processing progress: {done_idx}/{len(downloaded)} "
                    f"(failed={len(proc_failed)})",
                    flush=True,
                )

    if args.skip_db:
        print("Skipping database upsert (--skip-db).")
        return 0

    # 4. Register media_assets, media_variants, product_media, and stored_files in MySQL
    print(f"Registering {len(manifests)} media asset(s) into MySQL...")
    session_factory = get_session_factory()
    with session_factory() as db:
        # Deduplicate by object_key (same photo reused across products).
        seen_keys: set[str] = set()
        linked_count = 0
        for manifest in manifests:
            obj_key = manifest["object_key"]
            if obj_key in seen_keys:
                continue
            seen_keys.add(obj_key)
            product_id = slug_to_product_id.get(manifest["product_slug"])
            reg = MediaAssetRegisterRequest(
                object_key=obj_key,
                asset_type="image",
                mime_type="image/webp",
                width=manifest.get("width"),
                height=manifest.get("height"),
                duration_seconds=None,
                alt_text=manifest["alt_text"],
                blur_data_url=manifest.get("blur_data_url"),
                variants_json=manifest.get("variants"),
                product_id=product_id,
                sort_order=int(manifest.get("sort_order") or 0),
                status="ready",
            )
            upsert_media_asset(db, reg)
            # Register every physical file row in stored_files.
            for sf in manifest.get("stored_files") or []:
                from app.core.ulid import generate_ulid
                from app.models.catalog import StoredFile

                existing_sf = db.scalar(
                    select(StoredFile).where(StoredFile.storage_key == sf["key"])
                )
                if existing_sf is None:
                    db.add(
                        StoredFile(
                            public_id=generate_ulid(),
                            storage_key=sf["key"],
                            kind=sf["kind"],
                            mime=sf["mime"],
                            bytes=int(sf["bytes"]),
                            width=sf.get("width"),
                            height=sf.get("height"),
                            checksum_sha256=sf["checksum"],
                            status="ready",
                        )
                    )
                else:
                    existing_sf.checksum_sha256 = sf["checksum"]
                    existing_sf.bytes = int(sf["bytes"])
                    existing_sf.status = "ready"
            # If asset already existed without product_id, ensure linkage is populated.
            existing_asset = db.scalar(
                select(MediaAsset).where(MediaAsset.object_key == obj_key)
            )
            if (
                existing_asset is not None
                and product_id is not None
                and existing_asset.product_id != product_id
            ):
                existing_asset.product_id = product_id
                existing_asset.alt_text = reg.alt_text
                existing_asset.sort_order = reg.sort_order
            linked_count += 1
        db.commit()

    print(
        f"IMPORT_COMPLETE products={len(slug_to_product_id)} "
        f"downloaded={len(downloaded)} dl_failed={len(dl_failed)} "
        f"processed={len(manifests)} proc_failed={len(proc_failed)} "
        f"media_registered={linked_count}"
    )
    if dl_failed:
        print("Download failures (first 10):", dl_failed[:10])
    if proc_failed:
        print("Processing failures (first 10):", proc_failed[:10])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
