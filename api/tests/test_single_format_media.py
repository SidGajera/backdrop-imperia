"""Step 24 tests: single-format WebP pipeline, SSIM gate, no upscaling, and aliases."""

from __future__ import annotations

import sys
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from sqlalchemy import select

REPO_ROOT = Path(__file__).resolve().parents[2]
PROC_DIR = REPO_ROOT / "media" / "processing"
if str(PROC_DIR) not in sys.path:
    sys.path.insert(0, str(PROC_DIR))

from app.core.database import get_session_factory  # noqa: E402
from app.models.catalog import MediaAsset, MediaKeyAlias, StoredFile  # noqa: E402
from app.repositories.media import upsert_media_asset  # noqa: E402
from app.schemas.media import MediaAssetRegisterRequest  # noqa: E402
from image_quality import (  # noqa: E402
    THUMB_WIDTH,
    assert_single_delivery_format,
    compute_ssim,
    encode_blur_data_url,
    encode_main_webp,
    encode_thumb_webp,
)


def _make_sample_photo(width: int, height: int) -> Image.Image:
    img = Image.new("RGB", (width, height), (240, 232, 218))
    draw = ImageDraw.Draw(img)
    draw.rectangle([width // 8, height // 8, width * 7 // 8, height * 7 // 8], fill=(18, 36, 29))
    draw.ellipse([width // 4, height // 4, width * 3 // 4, height * 3 // 4], fill=(176, 138, 74))
    return img


def test_refuses_second_delivery_format() -> None:
    assert_single_delivery_format(
        [
            "products/2026-12/ab-1--test--2026-12-20/original/test-01.png",
            "products/2026-12/ab-1--test--2026-12-20/derived/test-01-main.webp",
            "products/2026-12/ab-1--test--2026-12-20/derived/test-01-thumb.webp",
            "products/2026-12/ab-1--test--2026-12-20/derived/test-og-1200w.jpg",
            "products/2026-12/ab-1--test--2026-12-20/derived/test-feed-1200w.jpg",
        ]
    )
    with pytest.raises(ValueError, match="Single-format policy violation"):
        assert_single_delivery_format(
            [
                "products/2026-12/ab-1--test--2026-12-20/derived/test-01-main.webp",
                "products/2026-12/ab-1--test--2026-12-20/derived/test-01-1280w.avif",
            ]
        )
    with pytest.raises(ValueError, match="Single-format policy violation"):
        assert_single_delivery_format(
            [
                "products/2026-12/ab-1--test--2026-12-20/derived/test-01-main.jpg",
            ]
        )


def test_no_upscaling_and_ssim_gate() -> None:
    small = _make_sample_photo(400, 300)
    res_small = encode_main_webp(small)
    assert res_small.width == 400
    assert res_small.height == 300
    assert res_small.ssim >= 0.985
    assert res_small.flagged is False
    assert 88 <= res_small.quality <= 100

    # Identical image SSIM must be 1.0
    assert compute_ssim(small, small) == pytest.approx(1.0, abs=1e-6)

    # Large image capped at 2560
    huge = _make_sample_photo(3000, 2000)
    res_huge = encode_main_webp(huge)
    assert res_huge.width == 2560
    assert res_huge.height == 1707
    assert res_huge.ssim >= 0.985

    # Encoded bytes must be valid WebP
    with Image.open(BytesIO(res_small.data)) as dec:
        assert dec.format == "WEBP"


def test_thumb_width_480_and_inline_blur_placeholder() -> None:
    photo = _make_sample_photo(1200, 900)
    t_bytes, tw, th = encode_thumb_webp(photo)
    assert tw == THUMB_WIDTH
    assert th == 360
    with Image.open(BytesIO(t_bytes)) as dec:
        assert dec.format == "WEBP"

    # Small photo thumb never upscales
    tiny = _make_sample_photo(300, 200)
    _, ttw, tth = encode_thumb_webp(tiny)
    assert ttw == 300
    assert tth == 200

    blur = encode_blur_data_url(photo)
    assert blur.startswith("data:image/webp;base64,")
    assert len(blur) < 4000


def test_repository_rejects_avif_variants() -> None:
    payload = MediaAssetRegisterRequest(
        object_key="site/2026-12/unit-test-single-01-main.webp",
        main_storage_key="site/2026-12/unit-test-single-01-main.webp",
        thumb_storage_key="site/2026-12/unit-test-single-01-thumb.webp",
        webp_quality=90,
        ssim_score=0.992,
        asset_type="image",
        mime_type="image/webp",
        width=800,
        height=600,
        alt_text="Unit test single format photo",
        blur_data_url="data:image/webp;base64,AAAA",
        variants_json={
            "800": {
                "width": 800,
                "height": 600,
                "avif": {"key": "site/2026-12/unit-test-single-01-800w.avif", "bytes": 123},
            }
        },
        status="ready",
    )
    with get_session_factory()() as db:
        with pytest.raises(ValueError, match="AVIF delivery variants are disallowed"):
            upsert_media_asset(db, payload)
        db.rollback()


def test_real_db_single_format_and_previews_when_consolidated() -> None:
    """Verify MySQL single-format columns, aliases, and preview JPEG specs after consolidation."""
    media_root = REPO_ROOT / "media"
    with get_session_factory()() as db:
        sample = db.scalar(
            select(MediaAsset).where(
                MediaAsset.kind == "image",
                MediaAsset.main_storage_key.is_not(None),
                MediaAsset.deleted_at.is_(None),
            )
        )
        if sample is None:
            pytest.skip("media_consolidate.py --apply has not run yet")
        assert sample.main_storage_key is not None
        assert sample.thumb_storage_key is not None
        assert sample.webp_quality is not None
        assert sample.ssim_score is not None
        assert sample.blur_data_url is not None
        assert sample.blur_data_url.startswith("data:image/webp;base64,")

        # Verify at least one 301 alias maps old derivative -> single format WebP.
        alias = db.scalar(
            select(MediaKeyAlias).where(MediaKeyAlias.old_key.like("%-1280w.webp"))
        )
        if alias is not None:
            assert alias.new_key.endswith("-main.webp")

        # Verify og/feed JPEG preview rows under 300 KB and exact dims.
        og_rows = list(
            db.scalars(select(StoredFile).where(StoredFile.kind == "og_preview").limit(5)).all()
        )
        for row in og_rows:
            assert row.mime == "image/jpeg"
            assert row.width == 1200 and row.height == 630
            assert row.bytes <= 300 * 1024
            assert (media_root / row.storage_key).is_file()

        feed_rows = list(
            db.scalars(select(StoredFile).where(StoredFile.kind == "feed_preview").limit(5)).all()
        )
        for row in feed_rows:
            assert row.mime == "image/jpeg"
            assert row.width == 1200 and row.height == 1200
            assert row.bytes <= 300 * 1024
            assert (media_root / row.storage_key).is_file()
