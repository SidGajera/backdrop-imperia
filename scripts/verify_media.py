#!/usr/bin/env python3
"""Reconcile MySQL `stored_files` rows against physical files under MEDIA_ROOT.

Checks (PROMPT.md section 1.5):
1. Every `stored_files` row exists on disk at `MEDIA_ROOT/<storage_key>`.
2. Every file under `MEDIA_ROOT` has a corresponding `stored_files` row.
3. Every file's live SHA-256 checksum matches `stored_files.checksum_sha256`.

Exits non-zero (1) on any missing file, orphan file, invalid key, or checksum mismatch.

Usage:
    api/.venv/bin/python scripts/verify_media.py          # Verify only (CI / deploy gate)
    api/.venv/bin/python scripts/verify_media.py --sync   # Backfill/sync rows from MEDIA_ROOT
"""

from __future__ import annotations

import argparse
import hashlib
import mimetypes
import sys
from pathlib import Path

from sqlalchemy import select

REPO_ROOT = Path(__file__).resolve().parent.parent
API_DIR = REPO_ROOT / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.database import get_session_factory  # noqa: E402
from app.core.storage_keys import validate_storage_key  # noqa: E402
from app.core.ulid import generate_ulid  # noqa: E402
from app.models.catalog import StoredFile  # noqa: E402

IGNORED_NAMES = {".gitkeep", ".ds_store", "thumbs.db"}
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
    if name.endswith(".pdf") or "/invoices/" in f"/{storage_key}":
        return "invoice_pdf"
    if name == "blur.webp":
        return "blur"
    if name.startswith("poster."):
        return "video_poster"
    if name.endswith((".mp4", ".webm", ".mov")):
        return "video"
    if name.startswith("original."):
        return "original"
    return "image_variant"


def scan_disk(media_root: Path) -> dict[str, Path]:
    files: dict[str, Path] = {}
    if not media_root.is_dir():
        return files
    for path in sorted(media_root.rglob("*")):
        if not path.is_file() or path.name.lower() in IGNORED_NAMES:
            continue
        rel = path.relative_to(media_root).as_posix().lower()
        files[rel] = path
    return files


def sync_from_disk(media_root: Path, disk_files: dict[str, Path]) -> int:
    inserted = 0
    updated = 0
    with get_session_factory()() as db:
        existing = {
            row.storage_key: row for row in db.scalars(select(StoredFile)).all()
        }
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


def verify(media_root: Path, disk_files: dict[str, Path]) -> int:
    missing: list[str] = []
    invalid_keys: list[str] = []
    mismatches: list[str] = []

    with get_session_factory()() as db:
        db_rows = list(db.scalars(select(StoredFile)).all())

    db_keys: set[str] = set()
    for row in db_rows:
        try:
            validate_storage_key(row.storage_key)
        except ValueError as err:
            invalid_keys.append(f"{row.storage_key}: {err}")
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

    print(
        f"MEDIA_VERIFY root={media_root} db_rows={len(db_rows)} disk_files={len(disk_files)} "
        f"missing={len(missing)} orphans={len(orphans)} "
        f"checksum_mismatches={len(mismatches)} invalid_keys={len(invalid_keys)}"
    )
    if invalid_keys:
        print("INVALID_KEYS (first 10):", invalid_keys[:10])
    if missing:
        print("MISSING_FILES (first 10):", missing[:10])
    if orphans:
        print("ORPHAN_FILES (first 10):", orphans[:10])
    if mismatches:
        print("CHECKSUM_MISMATCHES (first 10):", mismatches[:10])

    if invalid_keys or missing or orphans or mismatches:
        print("FAIL: Media verification found discrepancies.")
        return 1
    print("OK: All stored_files rows and files under MEDIA_ROOT match cleanly.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify stored_files rows against MEDIA_ROOT.")
    parser.add_argument(
        "--sync",
        action="store_true",
        help="Insert/update stored_files rows from files currently in MEDIA_ROOT before verifying.",
    )
    args = parser.parse_args()

    media_root = get_settings().resolved_media_local_root
    disk_files = scan_disk(media_root)
    if args.sync:
        sync_from_disk(media_root, disk_files)
    return verify(media_root, disk_files)


if __name__ == "__main__":
    raise SystemExit(main())
