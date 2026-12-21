#!/usr/bin/env python3
"""Backdrop Imperia media processing pipeline.

Reads originals from `media/originals` (or a single file path), validates MIME
by content (magic bytes), enforces size limits, runs optional ClamAV scan hook,
strips EXIF/GPS metadata, generates:
  - Images: AVIF and WebP at widths 320, 640, 960, 1280, 1920 + 20px blur placeholder
  - Videos: H.264 MP4 (CRF 23, -preset veryfast) + WebP/AVIF poster + 20px blur placeholder

Uploads all derived assets via the configured StorageAdapter (`local` or `s3`),
writes JSON manifests to `media/manifests/`, and registers metadata in MySQL.

Usage (from repo root):
    api/.venv/bin/python media/processing/process_media.py
    api\\.venv\\Scripts\\python.exe media\\processing\\process_media.py
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image, ImageFilter, ImageOps

REPO_ROOT = Path(__file__).resolve().parents[2]
API_DIR = REPO_ROOT / "api"
PROC_DIR = Path(__file__).resolve().parent
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))
if str(PROC_DIR) not in sys.path:
    sys.path.insert(0, str(PROC_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.database import get_session_factory  # noqa: E402
from app.core.media_paths import (  # noqa: E402
    build_product_derived_key,
    build_product_original_key,
    build_scoped_key,
    build_video_key,
    slugify_segment,
)
from app.core.ulid import generate_ulid  # noqa: E402
from app.integrations.storage import StorageAdapter, get_storage_adapter  # noqa: E402
from app.models.catalog import StoredFile  # noqa: E402
from app.repositories.media import upsert_media_asset  # noqa: E402
from app.schemas.media import MediaAssetRegisterRequest  # noqa: E402
from image_quality import (  # noqa: E402
    MAIN_MAX_WIDTH,
    THUMB_WIDTH,
    assert_single_delivery_format,
    encode_blur_data_url,
    encode_main_webp,
    encode_thumb_webp,
)
from sqlalchemy import select  # noqa: E402

IMAGE_WIDTHS = (THUMB_WIDTH, MAIN_MAX_WIDTH)
BLUR_WIDTH = 20
DEFAULT_MAX_IMAGE_BYTES = 25 * 1024 * 1024
DEFAULT_MAX_VIDEO_BYTES = 200 * 1024 * 1024
IGNORED_FILENAMES = {".gitkeep", ".DS_Store", "Thumbs.db"}


def sniff_mime(path: Path) -> str:
    """Detect media MIME type strictly from file header magic bytes."""
    with path.open("rb") as handle:
        header = handle.read(32)

    if len(header) >= 3 and header[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if len(header) >= 8 and header[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "image/webp"
    if len(header) >= 12 and header[4:8] == b"ftyp":
        brand = header[8:12]
        if brand in {b"avif", b"avis", b"mif1", b"msf1"}:
            return "image/avif"
        if brand == b"qt  ":
            return "video/quicktime"
        if brand in {b"isom", b"iso2", b"mp41", b"mp42", b"avc1", b"M4V ", b"MSNV"}:
            return "video/mp4"
    if len(header) >= 4 and header[:4] == b"\x1a\x45\xdf\xa3":
        return "video/webm"

    raise ValueError(f"Unsupported or unrecognized media content for {path.name}.")


def sha256_prefix(path: Path, length: int = 16) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()[:length]


def run_clamav_hook(path: Path) -> None:
    """Optional antivirus scan hook before publishing when CLAMAV_SCAN=true."""
    if os.getenv("CLAMAV_SCAN", "false").lower() != "true":
        return
    clamscan = shutil.which("clamscan")
    if not clamscan:
        raise RuntimeError("CLAMAV_SCAN=true but `clamscan` binary is not installed.")
    result = subprocess.run(
        [clamscan, "--no-summary", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 1:
        raise RuntimeError(f"ClamAV flagged {path.name}: {result.stdout.strip()}")
    if result.returncode != 0:
        raise RuntimeError(f"ClamAV scan failed for {path.name}: {result.stderr.strip()}")


def _has_gps_exif(image: Image.Image) -> bool:
    exif = image.getexif()
    if not exif:
        return False
    # EXIF tag 0x8825 (34853) is GPSInfo
    return 34853 in exif


def _normalize_image(image: Image.Image) -> Image.Image:
    transposed = ImageOps.exif_transpose(image)
    if transposed.mode in ("RGBA", "LA") or (
        transposed.mode == "P" and "transparency" in transposed.info
    ):
        return transposed.convert("RGBA")
    return transposed.convert("RGB")


def _encode_blur_placeholder(image: Image.Image, target_path: Path) -> str:
    ratio = image.height / image.width
    blur_height = max(1, round(BLUR_WIDTH * ratio))
    tiny = image.resize((BLUR_WIDTH, blur_height), Image.Resampling.LANCZOS)
    blurred = tiny.filter(ImageFilter.GaussianBlur(radius=1.2))

    # Re-encode cleanly without EXIF metadata.
    buf = BytesIO()
    blurred.save(buf, format="WEBP", quality=55, method=4)
    raw = buf.getvalue()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(raw)
    encoded = base64.b64encode(raw).decode("ascii")
    return f"data:image/webp;base64,{encoded}"


def _human_alt_from_filename(filename: str) -> str:
    stem = Path(filename).stem.replace("_", " ").replace("-", " ").strip()
    return f"{stem.capitalize()} photography backdrop" if stem else "Photography backdrop"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _record_stored_file(
    session: Any,
    storage_key: str,
    kind: str,
    mime: str,
    data: bytes,
    width: int | None = None,
    height: int | None = None,
) -> None:
    checksum = _sha256_bytes(data)
    existing = session.scalar(select(StoredFile).where(StoredFile.storage_key == storage_key))
    if existing is None:
        session.add(
            StoredFile(
                public_id=generate_ulid(),
                storage_key=storage_key,
                kind=kind,
                mime=mime,
                bytes=len(data),
                width=width,
                height=height,
                checksum_sha256=checksum,
                status="ready",
            )
        )
    else:
        existing.kind = kind
        existing.mime = mime
        existing.bytes = len(data)
        existing.width = width
        existing.height = height
        existing.checksum_sha256 = checksum
        existing.status = "ready"


def process_image(
    source_path: Path,
    mime_type: str,
    asset_id: str,
    year_month: tuple[str, str],
    derived_root: Path,
    storage: StorageAdapter,
    product_public_id: str | None = None,
    product_slug: str | None = None,
    product_code: str | None = None,
    folder_date: str | None = None,
    folder_relpath: str | None = None,
    seq: int = 1,
    scope: str = "site",
    store_original: bool = True,
) -> dict[str, Any]:
    effective_date = folder_date or f"{year_month[0]}-{year_month[1]}-01"
    slug = slugify_segment(product_slug or source_path.stem)
    src_ext = source_path.suffix.lower().lstrip(".") or "jpg"
    if src_ext == "jpeg":
        src_ext = "jpg"
    if src_ext not in {"avif", "webp", "jpg", "png"}:
        src_ext = "jpg"

    def _derived_key(width_or_label: int | str, ext: str) -> str:
        if product_public_id:
            return build_product_derived_key(
                product_public_id,
                slug,
                seq,
                width_or_label,
                ext,
                product_code=product_code,
                folder_date=effective_date,
                folder_relpath=folder_relpath,
            )
        return build_scoped_key(
            scope,
            slug,
            seq,
            width_or_label,
            ext,
            folder_date=effective_date,
        )

    original_key: str | None = None
    original_bytes: bytes | None = None
    if store_original:
        original_bytes = source_path.read_bytes()
        original_key = (
            build_product_original_key(
                product_public_id,
                slug,
                seq,
                src_ext,
                product_code=product_code,
                folder_date=effective_date,
                folder_relpath=folder_relpath,
            )
            if product_public_id
            else build_scoped_key(
                scope,
                slug,
                seq,
                "original",
                src_ext,
                folder_date=effective_date,
            )
        )
        storage.put_bytes(original_key, original_bytes, mime_type)

    out_dir = derived_root / "tmp" / asset_id
    out_dir.mkdir(parents=True, exist_ok=True)

    with Image.open(source_path) as raw_img:
        had_gps = _has_gps_exif(raw_img)
        clean_img = _normalize_image(raw_img)

    src_w, src_h = clean_img.size
    variants: dict[str, dict[str, Any]] = {}
    stored_files: list[dict[str, Any]] = []
    if original_key is not None and original_bytes is not None:
        stored_files.append(
            {
                "key": original_key,
                "kind": "original",
                "mime": mime_type,
                "bytes": len(original_bytes),
                "width": src_w,
                "height": src_h,
                "checksum": _sha256_bytes(original_bytes),
            }
        )

    main_res = encode_main_webp(clean_img, max_width=MAIN_MAX_WIDTH)
    thumb_bytes, thumb_w, thumb_h = encode_thumb_webp(clean_img, thumb_width=THUMB_WIDTH)
    blur_data_url = encode_blur_data_url(clean_img)

    main_key = _derived_key("main", "webp")
    thumb_key = _derived_key("thumb", "webp")
    assert_single_delivery_format([main_key, thumb_key])

    main_url = storage.put_bytes(main_key, main_res.data, "image/webp")
    thumb_url = storage.put_bytes(thumb_key, thumb_bytes, "image/webp")

    stored_files.append(
        {
            "key": main_key,
            "kind": "image_variant",
            "mime": "image/webp",
            "bytes": len(main_res.data),
            "width": main_res.width,
            "height": main_res.height,
            "quality": main_res.quality,
            "ssim_score": main_res.ssim,
            "checksum": _sha256_bytes(main_res.data),
        }
    )
    stored_files.append(
        {
            "key": thumb_key,
            "kind": "image_variant",
            "mime": "image/webp",
            "bytes": len(thumb_bytes),
            "width": thumb_w,
            "height": thumb_h,
            "checksum": _sha256_bytes(thumb_bytes),
        }
    )

    variants["main"] = {
        "width": main_res.width,
        "height": main_res.height,
        "quality": main_res.quality,
        "ssim": main_res.ssim,
        "flagged": main_res.flagged,
        "webp": {"key": main_key, "url": main_url, "bytes": len(main_res.data)},
    }
    variants["thumb"] = {
        "width": thumb_w,
        "height": thumb_h,
        "webp": {"key": thumb_key, "url": thumb_url, "bytes": len(thumb_bytes)},
    }

    shutil.rmtree(out_dir, ignore_errors=True)

    return {
        "asset_id": asset_id,
        "asset_type": "image",
        "source_filename": source_path.name,
        "source_mime": mime_type,
        "source_bytes": source_path.stat().st_size,
        "exif_gps_detected_and_stripped": had_gps,
        "width": main_res.width,
        "height": main_res.height,
        "duration_seconds": None,
        "object_key": main_key,
        "main_storage_key": main_key,
        "thumb_storage_key": thumb_key,
        "webp_quality": main_res.quality,
        "ssim_score": main_res.ssim,
        "quality_flagged": main_res.flagged,
        "original_key": original_key,
        "alt_text": _human_alt_from_filename(source_path.name),
        "blur_data_url": blur_data_url,
        "blur": {"inline": True, "width": BLUR_WIDTH},
        "variants": variants,
        "stored_files": stored_files,
    }


def _probe_video_duration(path: Path) -> int:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return 0
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        return max(0, round(float(result.stdout.strip())))
    except ValueError:
        return 0


def process_video(
    source_path: Path,
    mime_type: str,
    asset_id: str,
    year_month: tuple[str, str],
    derived_root: Path,
    storage: StorageAdapter,
) -> dict[str, Any]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("`ffmpeg` is required to process video files.")

    _ = year_month
    slug = slugify_segment(source_path.stem)
    out_dir = derived_root / "tmp" / asset_id
    out_dir.mkdir(parents=True, exist_ok=True)

    mp4_path = out_dir / "video.mp4"
    poster_raw_path = out_dir / "poster_raw.png"

    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(source_path),
            "-map_metadata",
            "-1",
            "-c:v",
            "libx264",
            "-crf",
            "23",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            str(mp4_path),
        ],
        check=True,
        capture_output=True,
    )

    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-ss",
            "0.5",
            "-i",
            str(mp4_path),
            "-frames:v",
            "1",
            str(poster_raw_path),
        ],
        capture_output=True,
        check=False,
    )
    if not poster_raw_path.is_file():
        subprocess.run(
            [ffmpeg, "-y", "-i", str(mp4_path), "-frames:v", "1", str(poster_raw_path)],
            check=True,
            capture_output=True,
        )

    with Image.open(poster_raw_path) as raw_poster:
        clean_poster = _normalize_image(raw_poster)
    poster_w, poster_h = clean_poster.size

    poster_webp_path = out_dir / "poster.webp"
    poster_avif_path = out_dir / "poster.avif"
    clean_poster.save(poster_webp_path, format="WEBP", quality=82, method=4)
    clean_poster.save(poster_avif_path, format="AVIF", quality=55)
    blur_path = out_dir / "blur.webp"
    blur_data_url = _encode_blur_placeholder(clean_poster, blur_path)
    poster_raw_path.unlink(missing_ok=True)

    mp4_key = build_video_key(asset_id, slug, 1, "video", "mp4")
    poster_webp_key = build_video_key(asset_id, slug, 1, "poster", "webp")
    poster_avif_key = build_video_key(asset_id, slug, 1, "poster", "avif")
    blur_key = build_video_key(asset_id, slug, 1, "blur", "webp")

    mp4_url = storage.put_bytes(mp4_key, mp4_path.read_bytes(), "video/mp4")
    poster_webp_url = storage.put_bytes(
        poster_webp_key, poster_webp_path.read_bytes(), "image/webp"
    )
    poster_avif_url = storage.put_bytes(
        poster_avif_key, poster_avif_path.read_bytes(), "image/avif"
    )
    blur_url = storage.put_bytes(blur_key, blur_path.read_bytes(), "image/webp")
    duration = _probe_video_duration(mp4_path)

    return {
        "asset_id": asset_id,
        "asset_type": "video",
        "source_filename": source_path.name,
        "source_mime": mime_type,
        "source_bytes": source_path.stat().st_size,
        "exif_gps_detected_and_stripped": True,
        "width": poster_w,
        "height": poster_h,
        "duration_seconds": duration,
        "object_key": mp4_key,
        "alt_text": _human_alt_from_filename(source_path.name),
        "blur_data_url": blur_data_url,
        "blur": {"key": blur_key, "url": blur_url, "width": BLUR_WIDTH},
        "variants": {
            "mp4": {"key": mp4_key, "url": mp4_url, "bytes": mp4_path.stat().st_size},
            "poster": {
                "width": poster_w,
                "height": poster_h,
                "webp": {"key": poster_webp_key, "url": poster_webp_url},
                "avif": {"key": poster_avif_key, "url": poster_avif_url},
            },
        },
    }


def register_in_db(manifest: dict[str, Any]) -> int:
    payload = MediaAssetRegisterRequest(
        object_key=manifest["object_key"],
        main_storage_key=manifest.get("main_storage_key"),
        thumb_storage_key=manifest.get("thumb_storage_key"),
        webp_quality=manifest.get("webp_quality"),
        ssim_score=manifest.get("ssim_score"),
        quality_flagged=bool(manifest.get("quality_flagged", False)),
        asset_type=manifest["asset_type"],
        mime_type="image/webp" if manifest["asset_type"] == "image" else "video/mp4",
        width=manifest["width"],
        height=manifest["height"],
        duration_seconds=manifest["duration_seconds"],
        alt_text=manifest["alt_text"],
        blur_data_url=manifest["blur_data_url"],
        variants_json=manifest["variants"],
        status="ready",
    )
    session_factory = get_session_factory()
    with session_factory() as session:
        asset = upsert_media_asset(session, payload)
        for sf in manifest.get("stored_files") or []:
            raw_key = str(sf["key"])
            checksum = str(sf["checksum"])
            existing_sf = session.scalar(
                select(StoredFile).where(StoredFile.storage_key == raw_key)
            )
            if existing_sf is None:
                session.add(
                    StoredFile(
                        public_id=generate_ulid(),
                        storage_key=raw_key,
                        kind=str(sf["kind"]),
                        mime=str(sf["mime"]),
                        bytes=int(sf["bytes"]),
                        width=sf.get("width"),
                        height=sf.get("height"),
                        quality=sf.get("quality"),
                        ssim_score=sf.get("ssim_score"),
                        checksum_sha256=checksum,
                        status="ready",
                    )
                )
            else:
                existing_sf.bytes = int(sf["bytes"])
                existing_sf.width = sf.get("width")
                existing_sf.height = sf.get("height")
                existing_sf.quality = sf.get("quality")
                existing_sf.ssim_score = sf.get("ssim_score")
                existing_sf.checksum_sha256 = checksum
                existing_sf.status = "ready"
        session.commit()
        return int(asset.id)


def process_file(
    source_path: Path,
    derived_root: Path,
    manifest_root: Path,
    storage: StorageAdapter,
    max_image_bytes: int,
    max_video_bytes: int,
    register_db: bool,
) -> dict[str, Any]:
    size = source_path.stat().st_size
    if size <= 0:
        raise ValueError(f"Empty file: {source_path.name}")

    mime_type = sniff_mime(source_path)
    is_image = mime_type.startswith("image/")
    limit = max_image_bytes if is_image else max_video_bytes
    if size > limit:
        raise ValueError(f"{source_path.name} ({size} bytes) exceeds limit of {limit} bytes.")

    run_clamav_hook(source_path)
    asset_id = sha256_prefix(source_path)
    now = datetime.now(UTC)
    year_month = (f"{now:%Y}", f"{now:%m}")

    if is_image:
        manifest = process_image(
            source_path, mime_type, asset_id, year_month, derived_root, storage
        )
    else:
        manifest = process_video(
            source_path, mime_type, asset_id, year_month, derived_root, storage
        )

    manifest["storage_driver"] = storage.driver_name
    manifest["processed_at"] = now.isoformat()

    manifest_root.mkdir(parents=True, exist_ok=True)
    manifest_path = manifest_root / f"{asset_id}.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    if register_db:
        manifest["db_asset_id"] = register_in_db(manifest)
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return manifest


def collect_sources(target: Path) -> list[Path]:
    if target.is_file():
        return [target]
    if not target.is_dir():
        return []
    return sorted(
        p
        for p in target.iterdir()
        if p.is_file() and p.name not in IGNORED_FILENAMES and not p.name.startswith(".")
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Process originals into CDN-ready media variants.")
    parser.add_argument(
        "input",
        nargs="?",
        default=str(REPO_ROOT / "media" / "originals"),
        help="File or directory of originals (default: media/originals).",
    )
    parser.add_argument(
        "--skip-register",
        action="store_true",
        help="Skip registering assets in MySQL.",
    )
    parser.add_argument(
        "--max-image-mb",
        type=int,
        default=DEFAULT_MAX_IMAGE_BYTES // (1024 * 1024),
    )
    parser.add_argument(
        "--max-video-mb",
        type=int,
        default=DEFAULT_MAX_VIDEO_BYTES // (1024 * 1024),
    )
    args = parser.parse_args()

    settings = get_settings()
    storage = get_storage_adapter()
    sources = collect_sources(Path(args.input))
    if not sources:
        print(f"No media files found in {args.input}.")
        return 0

    derived_root = REPO_ROOT / "media" / "derived"
    manifest_root = REPO_ROOT / "media" / "manifests"
    max_img = args.max_image_mb * 1024 * 1024
    max_vid = args.max_video_mb * 1024 * 1024

    target_location = (
        settings.resolved_media_local_root
        if storage.driver_name == "local"
        else settings.s3_bucket
    )
    print(
        f"Processing {len(sources)} file(s) using driver='{settings.media_storage_driver}' "
        f"(root='{target_location}')"
    )
    for src in sources:
        manifest = process_file(
            source_path=src,
            derived_root=derived_root,
            manifest_root=manifest_root,
            storage=storage,
            max_image_bytes=max_img,
            max_video_bytes=max_vid,
            register_db=not args.skip_register,
        )
        print(
            f"OK {src.name} -> id={manifest['asset_id']} type={manifest['asset_type']} "
            f"key={manifest['object_key']} db_id={manifest.get('db_asset_id', 'skipped')} "
            f"gps_stripped={manifest['exif_gps_detected_and_stripped']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
