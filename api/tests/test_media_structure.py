"""Tests for Step 16: sharded /media folder structure, path builder, and scale guarantees."""

from __future__ import annotations

import shutil
import sys
from collections import Counter
from pathlib import Path

import pytest
from PIL import Image
from sqlalchemy import delete, select

REPO_ROOT = Path(__file__).resolve().parents[2]
MEDIA_PROC_DIR = REPO_ROOT / "media" / "processing"
if str(MEDIA_PROC_DIR) not in sys.path:
    sys.path.insert(0, str(MEDIA_PROC_DIR))

import process_media  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.core.database import get_session_factory  # noqa: E402
from app.core.media_paths import (  # noqa: E402
    MAX_DIR_DEPTH,
    MAX_ENTRIES_PER_DIR,
    build_document_key,
    build_product_derived_key,
    build_product_original_key,
    build_scoped_key,
    build_video_key,
    product_shard,
    slugify_segment,
)
from app.core.storage_keys import STORAGE_KEY_MAX_LENGTH, validate_storage_key  # noqa: E402
from app.core.ulid import generate_ulid  # noqa: E402
from app.core.urls import media_url  # noqa: E402
from app.integrations.storage import LocalStorageAdapter  # noqa: E402
from app.models.catalog import (  # noqa: E402
    MediaAsset,
    MediaVariant,
    Product,
    ProductMedia,
    StoredFile,
)
from app.repositories.media import upsert_media_asset  # noqa: E402
from app.schemas.media import MediaAssetRegisterRequest  # noqa: E402


def test_product_shard_is_deterministic_hex_and_spreads_ulids() -> None:
    ulid = "01MA9EG78BP2F62ECG5658W9Z0"
    shard_upper = product_shard(ulid)
    shard_lower = product_shard(ulid.lower())
    assert shard_upper == shard_lower
    assert len(shard_upper) == 2
    assert all(ch in "0123456789abcdef" for ch in shard_upper)

    # Even ULIDs sharing the same timestamp prefix "01" must spread across many buckets.
    shards = {product_shard(generate_ulid()) for _ in range(400)}
    assert len(shards) > 100


def test_slugify_segment_sanitizes_unsafe_names() -> None:
    assert slugify_segment("Jungle Safari & Arch!! 2026") == "jungle-safari-arch-2026"
    assert slugify_segment("../../etc/passwd") == "etc-passwd"
    assert slugify_segment("___") == "item"
    assert len(slugify_segment("a" * 300, max_len=60)) == 60


def test_path_builder_rejects_traversal_and_bad_extensions() -> None:
    pid = generate_ulid()
    with pytest.raises(ValueError, match="traversal|Invalid public_id"):
        build_product_derived_key("../evil", "slug", 1, 960, "webp")
    with pytest.raises(ValueError, match="Invalid public_id"):
        build_product_original_key("bad/id", "slug", 1, "jpg")
    with pytest.raises(ValueError, match="Disallowed media extension"):
        build_product_original_key(pid, "slug", 1, "php")
    with pytest.raises(ValueError, match="Disallowed media extension"):
        build_product_derived_key(pid, "slug", 1, 960, "svg")
    with pytest.raises(ValueError, match="Sequence number"):
        build_product_derived_key(pid, "slug", 0, 960, "webp")


def test_path_builders_emit_valid_relative_keys_under_max_length() -> None:
    pid = "01MA9EG78BP2F62ECG5658W9Z0"
    long_slug = "very-long-product-name-" * 20

    orig = build_product_original_key(pid, long_slug, 1, "jpeg")
    derived = build_product_derived_key(pid, long_slug, 2, 1280, "avif")
    blur = build_product_derived_key(pid, "Short Slug", 1, "blur", "webp")
    video = build_video_key(pid, "Studio Demo", 1, "video", "mp4")
    col = build_scoped_key("collections", "Newborn Sets", 1, 960, "webp")
    doc = build_document_key("GST Invoice 101", "pdf")

    for key in (orig, derived, blur, video, col, doc):
        assert validate_storage_key(key) == key
        assert len(key) <= STORAGE_KEY_MAX_LENGTH
        assert not key.startswith("/")
        assert "://" not in key
        assert len(key.split("/")) - 1 <= MAX_DIR_DEPTH

    assert orig.endswith(".jpg")
    assert "/original/" in orig
    assert "/derived/" in derived
    assert derived.endswith("-02-1280w.avif")
    assert blur.endswith("-01-blur.webp")
    assert video.startswith("videos/")
    assert col.startswith("collections/")
    assert doc == "documents/gst-invoice-101.pdf"


def test_5000_assets_never_exceed_1000_entries_per_folder() -> None:
    """Prove sharding guarantees every directory stays well under MAX_ENTRIES_PER_DIR."""
    shard_to_products: dict[str, set[str]] = {}
    dir_file_counts: Counter[str] = Counter()

    for idx in range(5000):
        pid = generate_ulid().lower()
        key = build_product_derived_key(pid, f"backdrop-theme-{idx}", 1, 1280, "webp")
        validate_storage_key(key)
        parts = key.split("/")
        assert len(parts) - 1 <= MAX_DIR_DEPTH
        shard_dir = "/".join(parts[:2])
        product_dir = parts[2]
        shard_to_products.setdefault(shard_dir, set()).add(product_dir)
        parent_dir = "/".join(parts[:-1])
        dir_file_counts[parent_dir] += 1

    assert len(shard_to_products) <= 256
    assert max(len(prods) for prods in shard_to_products.values()) <= MAX_ENTRIES_PER_DIR
    assert max(dir_file_counts.values()) <= MAX_ENTRIES_PER_DIR


def test_import_three_sample_products_files_rows_and_urls(tmp_path: Path) -> None:
    """Integration test: process 3 sample product images into sharded layout and real MySQL."""
    media_root = tmp_path / "media"
    derived_tmp = tmp_path / "work"
    src_dir = tmp_path / "src"
    src_dir.mkdir(parents=True)

    test_settings = Settings(
        app_env="development",
        media_root=str(media_root),
        media_base_url="https://media.example.test",
        api_public_url="https://api.example.test",
        site_url="https://shop.example.test",
        admin_url="https://shop.example.test/admin",
        cors_origins="",
    )
    adapter = LocalStorageAdapter(
        root_dir=media_root,
        public_base_url=test_settings.media_base_url,
        upload_endpoint_url="https://api.example.test/api/v1/media/upload",
        signing_secret="test-secret",
    )

    colors = [(180, 120, 90), (90, 140, 160), (140, 160, 110)]
    created_product_ids: list[int] = []
    created_asset_ids: list[int] = []
    created_sf_keys: list[str] = []

    session_factory = get_session_factory()
    try:
        for i, rgb in enumerate(colors, start=1):
            img_path = src_dir / f"sample_{i}.jpg"
            Image.new("RGB", (640, 480), color=rgb).save(img_path, format="JPEG", quality=90)
            slug = f"zz-step16-test-backdrop-{generate_ulid().lower()[-8:]}"

            with session_factory() as db:
                prod = Product(
                    slug=slug,
                    name=f"Step 16 Test Backdrop {i}",
                    occasion="Birthday",
                    style="Pastel",
                    short_description="Test backdrop created by test_media_structure.",
                    starting_price_paise=129900,
                    status="draft",
                )
                db.add(prod)
                db.commit()
                db.refresh(prod)
                created_product_ids.append(prod.id)
                pid = prod.public_id

            manifest = process_media.process_image(
                source_path=img_path,
                mime_type="image/jpeg",
                asset_id=f"test16_{i}",
                year_month=("2026", "12"),
                derived_root=derived_tmp,
                storage=adapter,
                product_public_id=pid,
                product_slug=slug,
                seq=1,
                store_original=True,
            )

            expected_prefix = f"products/{product_shard(pid)}/{pid.lower()}/"
            assert manifest["object_key"].startswith(expected_prefix + "derived/")
            assert manifest["original_key"].startswith(expected_prefix + "original/")
            assert (media_root / manifest["object_key"]).is_file()
            assert (media_root / manifest["original_key"]).is_file()

            public_url = media_url(manifest["object_key"], settings=test_settings)
            assert public_url == f"https://media.example.test/{manifest['object_key']}"

            with session_factory() as db:
                asset = upsert_media_asset(
                    db,
                    MediaAssetRegisterRequest(
                        object_key=manifest["object_key"],
                        asset_type="image",
                        mime_type="image/webp",
                        width=manifest["width"],
                        height=manifest["height"],
                        alt_text=f"Step 16 test backdrop {i}",
                        blur_data_url=manifest["blur_data_url"],
                        variants_json=manifest["variants"],
                        product_id=created_product_ids[-1],
                        sort_order=1,
                        status="ready",
                    ),
                )
                created_asset_ids.append(asset.id)
                for sf in manifest["stored_files"]:
                    assert (media_root / sf["key"]).is_file()
                    assert "://" not in sf["key"]
                    created_sf_keys.append(sf["key"])
                    db.add(
                        StoredFile(
                            public_id=generate_ulid(),
                            storage_key=sf["key"],
                            kind=sf["kind"],
                            mime=sf["mime"],
                            bytes=sf["bytes"],
                            width=sf.get("width"),
                            height=sf.get("height"),
                            checksum_sha256=sf["checksum"],
                            status="ready",
                        )
                    )
                db.commit()

                # Verify DB rows exist cleanly with relative keys only.
                assert db.scalar(
                    select(MediaAsset).where(MediaAsset.storage_key == manifest["object_key"])
                )
                assert db.scalar(
                    select(ProductMedia).where(ProductMedia.product_id == created_product_ids[-1])
                )
                variants = list(
                    db.scalars(
                        select(MediaVariant).where(MediaVariant.asset_id == asset.id)
                    ).all()
                )
                assert len(variants) == 10
                assert all(v.storage_key.startswith(expected_prefix + "derived/") for v in variants)
    finally:
        with session_factory() as db:
            if created_sf_keys:
                db.execute(delete(StoredFile).where(StoredFile.storage_key.in_(created_sf_keys)))
            if created_asset_ids:
                db.execute(delete(MediaAsset).where(MediaAsset.id.in_(created_asset_ids)))
            if created_product_ids:
                db.execute(delete(Product).where(Product.id.in_(created_product_ids)))
            db.commit()
        shutil.rmtree(derived_tmp, ignore_errors=True)
