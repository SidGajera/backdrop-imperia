#!/usr/bin/env python3
"""Reconcile MySQL `stored_files` rows against physical files under MEDIA_ROOT.

Checks (PROMPT.md sections 1.5 and 1.15):
1. Every `stored_files` row exists on disk at `MEDIA_ROOT/<storage_key>`.
2. Every file under the media data folders of `MEDIA_ROOT` has a `stored_files` row.
3. Every file's live SHA-256 checksum matches `stored_files.checksum_sha256`.
4. Folder health checks:
   - No folder exceeds MAX_ENTRIES_PER_DIR (1,000 entries: files + subdirs).
   - No directory exceeds MAX_DIR_DEPTH (4 levels below MEDIA_ROOT).
   - No file sits outside the allowed `/media` layout (`products`, `collections`,
     `guides`, `site`, `videos`, `documents`, `import`, `tmp`).
   - Only allowed media extensions exist (`.avif`, `.webp`, `.jpg`, `.jpeg`,
     `.png`, `.mp4`, `.webm`, `.pdf`).

Non-media tool/metadata entries (`processing/`, `storage-config/`, `manifests/`,
`README.md`, `.gitkeep`) are excluded from the data-folder scan.

Exits non-zero (1) on any discrepancy or folder health violation.

Usage:
    api/.venv/bin/python scripts/verify_media.py          # Verify only (CI / deploy gate)
    api/.venv/bin/python scripts/verify_media.py --sync   # Backfill/sync rows from MEDIA_ROOT
"""

from __future__ import annotations

import argparse
import hashlib
import mimetypes
import sys
from collections import Counter
from pathlib import Path

from sqlalchemy import select

REPO_ROOT = Path(__file__).resolve().parent.parent
API_DIR = REPO_ROOT / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.database import get_session_factory  # noqa: E402
from app.core.media_paths import (  # noqa: E402
    ALLOWED_MEDIA_EXTENSIONS,
    ALLOWED_TOP_LEVEL_DIRS,
    MAX_DIR_DEPTH,
    MAX_ENTRIES_PER_DIR,
    is_valid_readable_key,
)
from app.core.storage_keys import validate_storage_key  # noqa: E402
from app.core.ulid import generate_ulid  # noqa: E402
from app.models.catalog import MediaAsset, StoredFile  # noqa: E402

IGNORED_NAMES = {".gitkeep", ".ds_store", "thumbs.db", "readme.md"}
EXCLUDED_TOP_LEVEL_DIRS = {
    "processing",
    "storage-config",
    "manifests",
    "originals",
    "derived",
    "tmp",
}
MIME_OVERRIDES = {
    ".avif": "image/avif",
    ".webp": "image/webp",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".pdf": "application/pdf",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def guess_mime(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in MIME_OVERRIDES:
        return MIME_OVERRIDES[ext]
    guessed, _ = mimetypes.guess_type(path.name)
    return guessed or "application/octet-stream"


def infer_kind(storage_key: str) -> str:
    name = storage_key.rsplit("/", 1)[-1]
    if name.endswith(".pdf") or storage_key.startswith("documents/"):
        return "invoice_pdf"
    if name.endswith("-og-1200w.jpg") or (name.startswith("og-") and name.endswith("-1200w.jpg")):
        return "og_preview"
    if name.endswith("-feed-1200w.jpg"):
        return "feed_preview"
    if name == "blur.webp" or name.endswith("-blur.webp"):
        return "blur"
    if name.startswith("poster.") or "-poster." in name:
        return "video_poster"
    if name.endswith((".mp4", ".webm", ".mov")):
        return "video"
    if "/original/" in f"/{storage_key}" or name.startswith("original."):
        return "original"
    return "image_variant"


def scan_disk(
    media_root: Path,
) -> tuple[dict[str, Path], list[str], list[str], list[str], list[str]]:
    """Scan MEDIA_ROOT and return (files, outside_layout, over_limit_dirs, too_deep, bad_exts)."""
    files: dict[str, Path] = {}
    outside_layout: list[str] = []
    over_limit_dirs: list[str] = []
    too_deep: list[str] = []
    bad_exts: list[str] = []
    entry_counts: Counter[str] = Counter()

    if not media_root.is_dir():
        return files, outside_layout, over_limit_dirs, too_deep, bad_exts

    for path in sorted(media_root.rglob("*")):
        rel_parts = path.relative_to(media_root).parts
        if not rel_parts:
            continue
        top = rel_parts[0].lower()
        if top in EXCLUDED_TOP_LEVEL_DIRS:
            continue
        if len(rel_parts) == 1 and path.is_file() and path.name.lower() in IGNORED_NAMES:
            continue

        if path.is_dir():
            if top not in ALLOWED_TOP_LEVEL_DIRS:
                outside_layout.append(path.relative_to(media_root).as_posix())
                continue
            if len(rel_parts) > MAX_DIR_DEPTH:
                too_deep.append(path.relative_to(media_root).as_posix())
            parent_rel = path.parent.relative_to(media_root).as_posix()
            if parent_rel != ".":
                entry_counts[parent_rel] += 1
            continue

        if path.name.lower() in IGNORED_NAMES:
            continue

        rel_posix = path.relative_to(media_root).as_posix()
        rel_lower = rel_posix.lower()
        if top not in ALLOWED_TOP_LEVEL_DIRS or len(rel_parts) < 2:
            outside_layout.append(rel_posix)
            continue

        if len(rel_parts) - 1 > MAX_DIR_DEPTH:
            too_deep.append(rel_posix)

        parent_rel = path.parent.relative_to(media_root).as_posix()
        entry_counts[parent_rel] += 1

        if path.suffix.lower() not in ALLOWED_MEDIA_EXTENSIONS:
            bad_exts.append(rel_posix)

        files[rel_lower] = path

    for folder_rel, count in sorted(entry_counts.items()):
        if count > MAX_ENTRIES_PER_DIR:
            over_limit_dirs.append(f"{folder_rel} ({count} entries > {MAX_ENTRIES_PER_DIR})")

    return files, outside_layout, over_limit_dirs, too_deep, bad_exts


def sync_from_disk(media_root: Path, disk_files: dict[str, Path]) -> int:
    _ = media_root
    inserted = 0
    updated = 0
    with get_session_factory()() as db:
        existing = {row.storage_key: row for row in db.scalars(select(StoredFile)).all()}
        for raw_key, path in disk_files.items():
            key = validate_storage_key(raw_key)
            size = path.stat().st_size
            checksum = sha256_file(path)
            mime = guess_mime(path)
            kind = infer_kind(key)
            row = existing.get(key)
            if row is None:
                db.add(
                    StoredFile(
                        public_id=generate_ulid(),
                        storage_key=key,
                        kind=kind,
                        mime=mime,
                        bytes=size,
                        checksum_sha256=checksum,
                        status="ready",
                    )
                )
                inserted += 1
            elif row.checksum_sha256 != checksum or row.bytes != size:
                row.checksum_sha256 = checksum
                row.bytes = size
                row.mime = mime
                row.kind = kind
                row.status = "ready"
                updated += 1
        db.commit()
    print(f"SYNC_COMPLETE inserted={inserted} updated={updated} disk_files={len(disk_files)}")
    return inserted + updated


def find_extra_media_dirs(repo_root: Path) -> list[str]:
    """Fail if any second media/storage/uploads/images folder exists in the project."""
    extra: list[str] = []
    forbidden_rel = (
        "media-storage",
        "uploads",
        "images",
        "storage",
        "web/public/media",
        "web/public/images",
        "api/media",
        "api/uploads",
    )
    for rel in forbidden_rel:
        if (repo_root / rel).exists():
            extra.append(rel)
    return extra


def verify(
    media_root: Path,
    disk_files: dict[str, Path],
    outside_layout: list[str],
    over_limit_dirs: list[str],
    too_deep: list[str],
    bad_exts: list[str],
) -> int:
    missing: list[str] = []
    invalid_keys: list[str] = []
    bad_names: list[str] = []
    mismatches: list[str] = []
    extra_media_dirs = find_extra_media_dirs(REPO_ROOT)

    # Also verify subdirectory count <= 1,000 inside month/category buckets.
    for bucket_name in ("products", "collections", "guides", "site", "videos", "documents"):
        top_dir = media_root / bucket_name
        if not top_dir.is_dir():
            continue
        direct_entries = [e for e in top_dir.iterdir() if e.name != ".gitkeep"]
        if len(direct_entries) > MAX_ENTRIES_PER_DIR:
            over_limit_dirs.append(
                f"{bucket_name} ({len(direct_entries)} entries > {MAX_ENTRIES_PER_DIR})"
            )
        for child in direct_entries:
            if child.is_dir():
                sub_entries = [s for s in child.iterdir() if s.name != ".gitkeep"]
                if len(sub_entries) > MAX_ENTRIES_PER_DIR:
                    rel = child.relative_to(media_root).as_posix()
                    over_limit_dirs.append(
                        f"{rel} ({len(sub_entries)} entries > {MAX_ENTRIES_PER_DIR})"
                    )

    with get_session_factory()() as db:
        db_rows = list(db.scalars(select(StoredFile)).all())
        image_assets = list(
            db.scalars(
                select(MediaAsset).where(
                    MediaAsset.kind == "image", MediaAsset.deleted_at.is_(None)
                )
            ).all()
        )

    duplicate_formats: list[str] = []
    missing_single_format: list[str] = []
    for key in disk_files:
        if key.endswith(".avif"):
            duplicate_formats.append(key)
        elif key.endswith((".jpg", ".jpeg")) and "/original/" not in f"/{key}":
            is_static_og = key.startswith("site/") and "/og-" in key and key.endswith("-1200w.jpg")
            if not is_static_og and not key.endswith(
                ("-og-1200w.jpg", "-feed-1200w.jpg", "-original.jpg")
            ):
                duplicate_formats.append(key)

    for asset in image_assets:
        if not asset.main_storage_key or asset.main_storage_key not in disk_files:
            missing_single_format.append(f"asset:{asset.id}:main")
        if not asset.thumb_storage_key or asset.thumb_storage_key not in disk_files:
            missing_single_format.append(f"asset:{asset.id}:thumb")
        if not asset.blur_data_url:
            missing_single_format.append(f"asset:{asset.id}:blur_data_url")

    trash_dir = media_root / "tmp" / "consolidate-trash"
    trash_bytes = 0
    if trash_dir.is_dir():
        trash_bytes = sum(f.stat().st_size for f in trash_dir.rglob("*") if f.is_file())

    db_keys: set[str] = set()
    for row in db_rows:
        try:
            validate_storage_key(row.storage_key)
        except ValueError as err:
            invalid_keys.append(f"{row.storage_key}: {err}")
        if not is_valid_readable_key(row.storage_key):
            bad_names.append(row.storage_key)
        db_keys.add(row.storage_key)

        disk_path = disk_files.get(row.storage_key)
        if disk_path is None:
            missing.append(row.storage_key)
            continue
        actual_hash = sha256_file(disk_path)
        if actual_hash != row.checksum_sha256:
            mismatches.append(
                f"{row.storage_key}: db={row.checksum_sha256[:12]} disk={actual_hash[:12]}"
            )

    orphans = sorted(set(disk_files.keys()) - db_keys)

    folder_counts: Counter[str] = Counter(
        k.rsplit("/", 1)[0] for k in disk_files if "/" in k
    )
    max_folder_count = max(folder_counts.values(), default=0)

    print(
        f"MEDIA_VERIFY root={media_root} db_rows={len(db_rows)} disk_files={len(disk_files)} "
        f"folders={len(folder_counts)} max_per_folder={max_folder_count} "
        f"missing={len(missing)} orphans={len(orphans)} "
        f"checksum_mismatches={len(mismatches)} invalid_keys={len(invalid_keys)} "
        f"bad_names={len(bad_names)} extra_media_dirs={len(extra_media_dirs)} "
        f"outside_layout={len(outside_layout)} over_limit_dirs={len(over_limit_dirs)} "
        f"too_deep={len(too_deep)} bad_exts={len(bad_exts)} "
        f"duplicate_formats={len(duplicate_formats)} "
        f"missing_single_format={len(missing_single_format)} "
        f"trash_saved_mb={trash_bytes/1024/1024:.2f}"
    )
    if duplicate_formats:
        print("DUPLICATE_FORMATS (first 10):", duplicate_formats[:10])
    if missing_single_format:
        print("MISSING_SINGLE_FORMAT (first 10):", missing_single_format[:10])
    if invalid_keys:
        print("INVALID_KEYS (first 10):", invalid_keys[:10])
    if bad_names:
        print("BAD_NAMES (first 10):", bad_names[:10])
    if extra_media_dirs:
        print("EXTRA_MEDIA_DIRS:", extra_media_dirs)
    if missing:
        print("MISSING_FILES (first 10):", missing[:10])
    if orphans:
        print("ORPHAN_FILES (first 10):", orphans[:10])
    if mismatches:
        print("CHECKSUM_MISMATCHES (first 10):", mismatches[:10])
    if outside_layout:
        print("OUTSIDE_LAYOUT (first 10):", outside_layout[:10])
    if over_limit_dirs:
        print("OVER_LIMIT_DIRS (first 10):", over_limit_dirs[:10])
    if too_deep:
        print("TOO_DEEP (first 10):", too_deep[:10])
    if bad_exts:
        print("BAD_EXTENSIONS (first 10):", bad_exts[:10])

    if (
        invalid_keys
        or bad_names
        or extra_media_dirs
        or missing
        or orphans
        or mismatches
        or outside_layout
        or over_limit_dirs
        or too_deep
        or bad_exts
        or duplicate_formats
        or missing_single_format
    ):
        print("FAIL: Media verification found discrepancies.")
        return 1
    print("OK: All stored_files rows, files, and folder health checks pass.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify stored_files rows and /media health.")
    parser.add_argument(
        "--sync",
        action="store_true",
        help="Insert/update stored_files rows from files currently in MEDIA_ROOT before verifying.",
    )
    args = parser.parse_args()

    media_root = get_settings().resolved_media_local_root
    disk_files, outside_layout, over_limit_dirs, too_deep, bad_exts = scan_disk(media_root)
    if args.sync:
        sync_from_disk(media_root, disk_files)
    return verify(media_root, disk_files, outside_layout, over_limit_dirs, too_deep, bad_exts)


if __name__ == "__main__":
    raise SystemExit(main())
