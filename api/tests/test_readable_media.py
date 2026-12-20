"""Unit and integration tests for Step 22 readable media paths, overflow, and 301 aliases."""

from __future__ import annotations

from collections import Counter

import pytest
from app.core.database import get_session_factory
from app.core.media_paths import (
    MAX_ENTRIES_PER_DIR,
    MAX_SLUG_LENGTH,
    build_document_key,
    build_product_derived_key,
    build_product_folder_relpath,
    build_product_original_key,
    build_scoped_key,
    build_video_key,
    extract_product_code,
    is_valid_readable_key,
    month_bucket_dir,
    product_folder_name,
    resolve_unique_folder_name,
)
from app.main import app
from app.models.catalog import MediaKeyAlias, Product
from fastapi.testclient import TestClient
from sqlalchemy import select


def test_readable_product_paths_and_slug_cap() -> None:
    long_slug = "super-long-cute-teddy-bears-boho-arch-rainbow-balloons-extra-words-here-12345"
    orig = build_product_original_key(
        "01ma9eg7ghjv9sdeybnr769v3j",
        long_slug,
        1,
        "jpg",
        product_code="BN-7C",
        folder_date="2026-12-20",
    )
    der = build_product_derived_key(
        "01ma9eg7ghjv9sdeybnr769v3j",
        long_slug,
        1,
        1280,
        "avif",
        product_code="BN-7C",
        folder_date="2026-12-20",
    )
    assert orig.startswith("products/2026-12/bn-7c--")
    assert "--2026-12-20/original/" in orig
    assert der.startswith("products/2026-12/bn-7c--")
    assert "--2026-12-20/derived/" in der
    assert der.endswith("-01-1280w.avif")
    folder_slug = der.split("/")[2].split("--")[1]
    assert len(folder_slug) <= MAX_SLUG_LENGTH
    assert is_valid_readable_key(orig)
    assert is_valid_readable_key(der)


def test_extract_product_code_strips_brand_prefix_and_size_suffix() -> None:
    assert extract_product_code("BI-BD-19-5X7") == "bd-19"
    assert extract_product_code("BN-7C-8X10") == "bn-7c"
    assert extract_product_code(None, "MT-67 Purple Floral") == "mt-67"
    assert extract_product_code(None, "Plain Backdrop", "01ma9eg7ghjv9sdeybnr769v3j") == "nr769v3j"


def test_collisions_and_traversal_rejection() -> None:
    existing = {"bn-7c--teddy--2026-12-20", "bn-7c--teddy--2026-12-20-2"}
    assert resolve_unique_folder_name("bn-7c--teddy--2026-12-20", existing) == (
        "bn-7c--teddy--2026-12-20-3"
    )
    with pytest.raises(ValueError, match="traversal"):
        product_folder_name("../evil", "slug", "2026-12-20")
    with pytest.raises(ValueError, match="traversal"):
        build_product_derived_key("01abc/evil", "slug", 1, 640, "webp")


def test_scoped_video_and_document_paths() -> None:
    col = build_scoped_key("collections", "Newborn Boho", 1, 640, "webp", folder_date="2026-12-20")
    guide = build_scoped_key("guides", "Lighting Setup", 2, 960, "avif", folder_date="2026-12-20")
    site = build_scoped_key("site", "Hero Banner", 1, 1920, "webp", folder_date="2026-12-20")
    vid = build_video_key(
        "01ma9eg7ghjv9sdeybnr769v3j",
        "Studio Tour",
        1,
        "mp4",
        "mp4",
        product_code="BN-7C",
        folder_date="2026-12-20",
    )
    doc = build_document_key("GST Invoice", "pdf", doc_id="BI10042", folder_date="2026-12-20")
    for key in (col, guide, site, vid, doc):
        assert is_valid_readable_key(key), f"Expected valid readable key: {key}"


def test_5000_products_never_exceed_1000_entries_per_month_bucket() -> None:
    buckets: Counter[str] = Counter()
    for i in range(5000):
        rel = build_product_folder_relpath(
            product_code=f"p-{i}",
            slug=f"backdrop-{i}",
            folder_date="2026-12-20",
            month_overflow_count=i,
        )
        bucket = rel.split("/")[1]
        buckets[bucket] += 1
    assert max(buckets.values()) <= MAX_ENTRIES_PER_DIR
    assert month_bucket_dir("2026-12-20", 0) == "2026-12"
    assert month_bucket_dir("2026-12-20", 1000) == "2026-12-02"
    assert month_bucket_dir("2026-12-20", 4999) == "2026-12-05"


def test_product_rename_keeps_locked_media_folder_and_alias_redirects_301() -> None:
    with get_session_factory()() as db:
        alias = db.scalar(select(MediaKeyAlias).limit(1))
        assert alias is not None, "Expected media_key_aliases rows after reorganization"
        old_key = alias.old_key
        new_key = alias.new_key

        product = db.scalar(select(Product).where(Product.media_folder_name.is_not(None)).limit(1))
        assert product is not None
        locked = product.media_folder_name
        # Building derived key with a changed slug still targets the locked folder.
        derived_after_rename = build_product_derived_key(
            product.public_id,
            "renamed-product-slug",
            1,
            640,
            "webp",
            folder_relpath=locked,
        )
        assert derived_after_rename.startswith(f"{locked}/derived/")

    client = TestClient(app)
    res = client.get(f"/api/v1/media/files/{old_key}", follow_redirects=False)
    assert res.status_code == 301
    assert res.headers["location"].endswith(new_key)
