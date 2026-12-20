#!/usr/bin/env python3
"""Search media using MySQL ONLY (never scans disk). PROMPT.md 1.15 / Step 16.

Usage:
    python scripts/media_find.py --slug premium-janmashtami-backdrops-for-divine-celebrations-1
    python scripts/media_find.py --sku BI-JM-1-5X7
    python scripts/media_find.py --kind image --fragment jungle --status ready
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sqlalchemy import select

REPO_ROOT = Path(__file__).resolve().parent.parent
API_DIR = REPO_ROOT / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.database import get_session_factory
from app.core.urls import media_url
from app.models.catalog import (
    MediaAsset,
    Product,
    ProductVariant,
    StoredFile,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Find media rows via MySQL (no disk scan).")
    parser.add_argument("--slug", default=None, help="Product slug (exact or partial).")
    parser.add_argument("--sku", default=None, help="Variant SKU (exact).")
    parser.add_argument(
        "--kind",
        default=None,
        help="Asset/file kind (image, video, original, image_variant, blur, invoice_pdf).",
    )
    parser.add_argument(
        "--fragment",
        default=None,
        help="Filename or storage_key substring.",
    )
    parser.add_argument("--status", default=None, help="Status filter (ready, pending, failed).")
    parser.add_argument("--files", action="store_true", help="Also list stored_files rows.")
    parser.add_argument("--limit", type=int, default=50, help="Max rows to print.")
    args = parser.parse_args()

    with get_session_factory()() as db:
        if args.kind in {"original", "image_variant", "blur", "video_poster", "invoice_pdf"}:
            sf_stmt = select(StoredFile).where(StoredFile.kind == args.kind)
            if args.fragment:
                sf_stmt = sf_stmt.where(StoredFile.storage_key.like(f"%{args.fragment.lower()}%"))
            if args.status:
                sf_stmt = sf_stmt.where(StoredFile.status == args.status)
            sf_rows = list(db.scalars(sf_stmt.order_by(StoredFile.id.asc()).limit(args.limit)).all())
            print(f"Found {len(sf_rows)} stored_files row(s):")
            for sf in sf_rows:
                print(
                    f"  [{sf.kind}] status={sf.status} bytes={sf.bytes} "
                    f"key={sf.storage_key} url={media_url(sf.storage_key)}"
                )
            return 0

        stmt = select(MediaAsset, Product).outerjoin(Product, Product.id == MediaAsset.product_id)
        if args.slug:
            stmt = stmt.where(Product.slug.like(f"%{args.slug.lower()}%"))
        if args.sku:
            subq = select(ProductVariant.product_id).where(ProductVariant.sku == args.sku)
            stmt = stmt.where(MediaAsset.product_id.in_(subq))
        if args.kind:
            stmt = stmt.where(MediaAsset.kind == args.kind)
        if args.status:
            stmt = stmt.where(MediaAsset.status == args.status)
        if args.fragment:
            frag = f"%{args.fragment.lower()}%"
            stmt = stmt.where(
                MediaAsset.storage_key.like(frag) | MediaAsset.alt_text.ilike(frag)
            )
        rows = list(
            db.execute(
                stmt.order_by(MediaAsset.product_id.asc(), MediaAsset.sort_order.asc()).limit(
                    args.limit
                )
            ).all()
        )
        print(f"Found {len(rows)} media asset(s) (MySQL query only, no disk scan):")
        for asset, product in rows:
            prod_label = f"{product.slug} ({product.public_id})" if product else "(unlinked)"
            key = asset.storage_key or asset.object_key
            print(
                f"  asset_id={asset.id} product={prod_label} kind={asset.kind} "
                f"status={asset.status} size={asset.width}x{asset.height}\n"
                f"    storage_key: {key}\n"
                f"    url        : {media_url(key)}"
            )
            if args.files:
                prefix = key.rsplit("/", 1)[0]
                if "/" in prefix:
                    prod_prefix = prefix.rsplit("/", 1)[0] + "/"
                else:
                    prod_prefix = prefix + "/"
                sf_rows = list(
                    db.scalars(
                        select(StoredFile)
                        .where(StoredFile.storage_key.like(f"{prod_prefix}%"))
                        .order_by(StoredFile.storage_key.asc())
                    ).all()
                )
                for sf in sf_rows:
                    print(
                        f"      - [{sf.kind}] {sf.storage_key} ({sf.bytes} B) "
                        f"-> {media_url(sf.storage_key)}"
                    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
