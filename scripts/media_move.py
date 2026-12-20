#!/usr/bin/env python3
"""Safe media move/rename updating disk + MySQL in one transaction + redirect alias.

PROMPT.md 1.15 / Step 16.

Usage:
    python scripts/media_move.py <old_storage_key> <new_storage_key> [--dry-run]
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from pathlib import Path

from sqlalchemy import select

REPO_ROOT = Path(__file__).resolve().parent.parent
API_DIR = REPO_ROOT / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.storage_keys import validate_storage_key
from app.core.urls import media_url
from app.models.catalog import MediaAsset, MediaVariant, StoredFile
from app.models.enquiry import Redirect


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def move_media(old_raw: str, new_raw: str, dry_run: bool = False) -> int:
    old_key = validate_storage_key(old_raw.strip().lstrip("/").lower())
    new_key = validate_storage_key(new_raw.strip().lstrip("/").lower())
    if old_key == new_key:
        print("ERROR: Source and destination keys are identical.")
        return 1

    media_root = get_settings().resolved_media_local_root
    src = (media_root / old_key).resolve()
    dst = (media_root / new_key).resolve()
    if media_root.resolve() not in src.parents or media_root.resolve() not in dst.parents:
        print("ERROR: Refusing path outside MEDIA_ROOT.")
        return 1
    if not src.is_file():
        print(f"ERROR: Source file missing on disk: {src}")
        return 1
    if dst.exists():
        print(f"ERROR: Destination already exists on disk: {dst}")
        return 1

    with get_session_factory()() as db:
        sf = db.scalar(select(StoredFile).where(StoredFile.storage_key == old_key))
        if sf is None:
            print(f"ERROR: Source key not found in stored_files: {old_key}")
            return 1
        conflict = db.scalar(select(StoredFile).where(StoredFile.storage_key == new_key))
        if conflict is not None:
            print(f"ERROR: Destination key already exists in stored_files: {new_key}")
            return 1

        if dry_run:
            print(f"DRY-RUN: would move {old_key} -> {new_key} and add 301 redirect alias.")
            return 0

        checksum = _sha256(src)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        if _sha256(dst) != checksum:
            dst.unlink(missing_ok=True)
            print("ERROR: Checksum mismatch during copy; aborted.")
            return 1

        try:
            sf.storage_key = new_key
            sf.checksum_sha256 = checksum
            for asset in db.scalars(
                select(MediaAsset).where(
                    (MediaAsset.storage_key == old_key) | (MediaAsset.object_key == old_key)
                )
            ).all():
                asset.storage_key = new_key
                asset.object_key = new_key
            for mv in db.scalars(
                select(MediaVariant).where(MediaVariant.storage_key == old_key)
            ).all():
                mv.storage_key = new_key

            from_path = f"/media/{old_key}"
            to_path = f"/media/{new_key}"
            existing_redir = db.scalar(
                select(Redirect).where(Redirect.from_path == from_path)
            )
            if existing_redir is None:
                db.add(
                    Redirect(
                        from_path=from_path,
                        to_path=to_path,
                        status_code=301,
                    )
                )
            else:
                existing_redir.to_path = to_path
                existing_redir.status_code = 301
            db.commit()
        except Exception as exc:
            db.rollback()
            dst.unlink(missing_ok=True)
            print(f"ERROR: Database update failed, rolled back file move: {exc}")
            raise

        src.unlink()

    print(f"MOVED: {old_key} -> {new_key}")
    print(f"NEW_URL: {media_url(new_key)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Safely move/rename a media file and update DB.")
    parser.add_argument("old_key", help="Current relative storage_key.")
    parser.add_argument("new_key", help="New relative storage_key.")
    parser.add_argument("--dry-run", action="store_true", help="Validate without changing files/DB.")
    args = parser.parse_args()
    return move_media(args.old_key, args.new_key, dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
