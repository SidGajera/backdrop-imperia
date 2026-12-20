#!/usr/bin/env python3
"""Resumable, dry-run-first Step 22 media reorganizer (hash shard -> readable layout).

Moves files from the legacy Step 16 hash-sharded layout:
  `products/<shard>/<public_id>/{original,derived}/<filename>`
  `site/<filename>`
into the Step 22 readable layout (PROMPT.md 1.15):
  `products/<yyyy-mm>/<product_code>--<slug>--<yyyy-mm-dd>/{original,derived}/<slug>-<seq>[-<var>].<ext>`
  `site/<yyyy-mm>/<filename>`

Updates `stored_files`, `media_assets`, `media_variants`, `products.media_folder_date`,
`products.media_folder_name`, and inserts `media_key_aliases` rows so old URLs
resolve with HTTP 301. Writes a rollback journal and NEVER deletes originals from
legacy backup folders without archiving first.

Usage:
    api/.venv/bin/python scripts/media_reorganize.py                  # Dry run (default)
    api/.venv/bin/python scripts/media_reorganize.py --apply          # Copy + update DB + alias
    api/.venv/bin/python scripts/media_reorganize.py --rollback <journal.json>
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import selectinload

REPO_ROOT = Path(__file__).resolve().parent.parent
API_DIR = REPO_ROOT / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.media_paths import (
    MAX_ENTRIES_PER_DIR,
    MAX_SLUG_LENGTH,
    build_product_folder_relpath,
    extract_product_code,
    is_valid_readable_key,
    month_bucket_dir,
    normalize_folder_date,
    product_folder_name,
    resolve_unique_folder_name,
    slugify_segment,
)
from app.core.storage_keys import STORAGE_KEY_MAX_LENGTH, validate_storage_key
from app.models.catalog import (
    MediaAsset,
    MediaKeyAlias,
    MediaVariant,
    Product,
    StoredFile,
)

LEGACY_PRODUCT_RE = re.compile(
    r"^products/[0-9a-f]{2}/([a-z0-9_-]+)/(original|derived)/([^/]+)$"
)
LEGACY_SITE_RE = re.compile(r"^site/([^/]+)$")


def _fit_filename(prefix: str, filename: str) -> str:
    """Shorten slug portion of filename if full key would exceed VARCHAR(255)."""
    candidate = f"{prefix}{filename}"
    if len(candidate) <= STORAGE_KEY_MAX_LENGTH:
        return validate_storage_key(candidate)
    m = re.match(r"^(.+?)(-\d{2,}(?:-[a-z0-9]+)?\.[a-z0-9]+)$", filename)
    if m:
        stem, suffix = m.group(1), m.group(2)
        budget = min(MAX_SLUG_LENGTH, STORAGE_KEY_MAX_LENGTH - len(prefix) - len(suffix))
        if budget >= 1:
            return validate_storage_key(f"{prefix}{slugify_segment(stem, budget)}{suffix}")
    stem, dot, ext = filename.rpartition(".")
    if dot:
        budget = STORAGE_KEY_MAX_LENGTH - len(prefix) - len(ext) - 1
        return validate_storage_key(f"{prefix}{slugify_segment(stem, budget)}.{ext}")
    return validate_storage_key(candidate[:STORAGE_KEY_MAX_LENGTH])


def plan_reorganization() -> tuple[list[dict[str, str]], dict[int, tuple[str, str]]]:
    """Compute old_key -> new_key plan and product folder metadata assignments."""
    moves: list[dict[str, str]] = []
    product_folders: dict[int, tuple[str, str]] = {}
    used_folders_by_bucket: dict[str, set[str]] = {}
    bucket_counts: Counter[str] = Counter()

    with get_session_factory()() as db:
        products = list(
            db.scalars(select(Product).options(selectinload(Product.variants))).all()
        )
        by_pid: dict[str, Product] = {}
        for p in products:
            pid = p.public_id.lower()
            by_pid[pid] = p
            if p.media_folder_name:
                rel = p.media_folder_name.strip("/").lower()
                parts = rel.split("/")
                if len(parts) == 3 and parts[0] == "products":
                    used_folders_by_bucket.setdefault(parts[1], set()).add(parts[2])
                    bucket_counts[parts[1]] = len(used_folders_by_bucket[parts[1]])

        def _assign_folder(product: Product) -> str:
            if product.id in product_folders:
                return product_folders[product.id][1]
            if product.media_folder_name:
                fdate = normalize_folder_date(product.media_folder_date or product.created_at)
                product_folders[product.id] = (fdate, product.media_folder_name)
                return product.media_folder_name
            fdate = normalize_folder_date(product.media_folder_date or product.created_at)
            first_sku = product.variants[0].sku if product.variants else None
            code = extract_product_code(first_sku, product.name, product.public_id)
            ym = fdate[:7]
            overflow_idx = 0
            while True:
                bucket = month_bucket_dir(fdate, overflow_idx * MAX_ENTRIES_PER_DIR)
                if bucket_counts[bucket] < MAX_ENTRIES_PER_DIR:
                    break
                overflow_idx += 1
            base_name = product_folder_name(code, product.slug, fdate)
            existing_set = used_folders_by_bucket.setdefault(bucket, set())
            unique_name = resolve_unique_folder_name(base_name, existing_set)
            existing_set.add(unique_name)
            bucket_counts[bucket] = len(existing_set)
            relpath = f"products/{bucket}/{unique_name}"
            if ym != bucket[:7]:
                relpath = build_product_folder_relpath(
                    product_code=code,
                    slug=product.slug,
                    folder_date=fdate,
                    month_overflow_count=overflow_idx * MAX_ENTRIES_PER_DIR,
                )
            product_folders[product.id] = (fdate, relpath)
            return relpath

        rows = list(db.scalars(select(StoredFile).order_by(StoredFile.id.asc())).all())
        for sf in rows:
            old_key = sf.storage_key
            if is_valid_readable_key(old_key):
                continue
            mp = LEGACY_PRODUCT_RE.match(old_key)
            if mp:
                pid, sub, fname = mp.group(1), mp.group(2), mp.group(3)
                product = by_pid.get(pid)
                if product is not None:
                    rel_folder = _assign_folder(product)
                    new_key = _fit_filename(f"{rel_folder}/{sub}/", fname)
                    if new_key != old_key:
                        moves.append({"old_key": old_key, "new_key": new_key})
                continue
            ms = LEGACY_SITE_RE.match(old_key)
            if ms:
                fname = ms.group(1)
                ym = normalize_folder_date(sf.created_at)[:7]
                new_key = _fit_filename(f"site/{ym}/", fname)
                if new_key != old_key:
                    moves.append({"old_key": old_key, "new_key": new_key})

    return moves, product_folders


def apply_moves(
    media_root: Path,
    moves: list[dict[str, str]],
    product_folders: dict[int, tuple[str, str]],
    batch_size: int = 250,
) -> Path:
    journal_dir = media_root / "manifests"
    journal_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    journal_path = journal_dir / f"reorg_readable_{ts}.json"
    journal_entries: list[dict[str, str]] = []
    copied_old_dirs: set[Path] = set()

    mapping = {m["old_key"]: m["new_key"] for m in moves}

    # First copy files safely to target readable paths before switching DB rows.
    for m in moves:
        src = media_root / m["old_key"]
        dst = media_root / m["new_key"]
        if not src.is_file():
            raise FileNotFoundError(f"Source file missing on disk: {src}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.is_file():
            shutil.copy2(src, dst)
        journal_entries.append(m)
        if m["old_key"].startswith("products/"):
            copied_old_dirs.add(media_root / m["old_key"].rsplit("/", 2)[0])

    # Update DB rows in transaction batches + write media_key_aliases rows.
    session_factory = get_session_factory()
    with session_factory() as db:
        for pid, (fdate_str, relpath) in product_folders.items():
            product = db.get(Product, pid)
            if product is not None:
                if product.media_folder_date is None:
                    product.media_folder_date = datetime.strptime(fdate_str, "%Y-%m-%d").date()
                if not product.media_folder_name:
                    product.media_folder_name = relpath
        db.commit()

    for idx in range(0, len(moves), batch_size):
        batch = moves[idx : idx + batch_size]
        batch_map = {m["old_key"]: m["new_key"] for m in batch}
        old_keys = list(batch_map.keys())
        with session_factory() as db:
            for sf in db.scalars(
                select(StoredFile).where(StoredFile.storage_key.in_(old_keys))
            ).all():
                sf.storage_key = batch_map[sf.storage_key]

            for ma in db.scalars(
                select(MediaAsset).where(MediaAsset.storage_key.in_(old_keys))
            ).all():
                if ma.storage_key and ma.storage_key in batch_map:
                    new_k = batch_map[ma.storage_key]
                    ma.storage_key = new_k
                    ma.object_key = new_k
            for ma in db.scalars(
                select(MediaAsset).where(MediaAsset.object_key.in_(old_keys))
            ).all():
                if ma.object_key in batch_map:
                    new_k = batch_map[ma.object_key]
                    ma.object_key = new_k
                    if ma.storage_key is None or ma.storage_key in batch_map:
                        ma.storage_key = new_k

            for mv in db.scalars(
                select(MediaVariant).where(MediaVariant.storage_key.in_(old_keys))
            ).all():
                mv.storage_key = batch_map[mv.storage_key]

            existing_aliases = set(
                db.scalars(
                    select(MediaKeyAlias.old_key).where(MediaKeyAlias.old_key.in_(old_keys))
                ).all()
            )
            for ok, nk in batch_map.items():
                if ok not in existing_aliases:
                    db.add(MediaKeyAlias(old_key=ok, new_key=nk))
            db.commit()

    journal_path.write_text(
        json.dumps(
            {
                "created_at": datetime.now(UTC).isoformat(),
                "total_moves": len(journal_entries),
                "product_folders": len(product_folders),
                "moves": journal_entries,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # Remove old hash-sharded copies only AFTER DB commit & journal write succeeded,
    # keeping backups safely outside the project root when requested via archive flag.
    _ = mapping
    return journal_path


def archive_old_files(media_root: Path, moves: list[dict[str, str]], backup_root: Path) -> int:
    """Move superseded hash-shard/flat source files to an external backup directory."""
    moved = 0
    backup_root.mkdir(parents=True, exist_ok=True)
    for m in moves:
        src = media_root / m["old_key"]
        dst = backup_root / m["old_key"]
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            moved += 1
    # Clean up now-empty legacy directories under products/ and site/.
    for sub in ("products", "site"):
        base = media_root / sub
        if not base.is_dir():
            continue
        for d in sorted((p for p in base.rglob("*") if p.is_dir()), reverse=True):
            try:
                if not any(d.iterdir()):
                    d.rmdir()
            except OSError:
                pass
    return moved


def rollback(journal_path: Path) -> int:
    data: dict[str, Any] = json.loads(journal_path.read_text(encoding="utf-8"))
    moves: list[dict[str, str]] = data.get("moves") or []
    media_root = get_settings().resolved_media_local_root
    rev_map = {m["new_key"]: m["old_key"] for m in moves}

    for m in moves:
        src = media_root / m["new_key"]
        dst = media_root / m["old_key"]
        if src.is_file() and not dst.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    with get_session_factory()() as db:
        new_keys = list(rev_map.keys())
        for sf in db.scalars(select(StoredFile).where(StoredFile.storage_key.in_(new_keys))).all():
            sf.storage_key = rev_map[sf.storage_key]
        for ma in db.scalars(select(MediaAsset).where(MediaAsset.storage_key.in_(new_keys))).all():
            if ma.storage_key and ma.storage_key in rev_map:
                ma.storage_key = rev_map[ma.storage_key]
                ma.object_key = ma.storage_key
        for mv in db.scalars(
            select(MediaVariant).where(MediaVariant.storage_key.in_(new_keys))
        ).all():
            mv.storage_key = rev_map[mv.storage_key]
        db.commit()
    print(f"ROLLBACK_COMPLETE restored={len(moves)} from={journal_path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Reorganize /media into readable Step 22 layout.")
    parser.add_argument("--apply", action="store_true", help="Execute copy and DB migration.")
    parser.add_argument(
        "--archive-old-to",
        type=Path,
        default=None,
        help="Move old hash-sharded source files out of /media to this external backup folder.",
    )
    parser.add_argument("--rollback", type=Path, default=None, help="Rollback from a journal JSON.")
    args = parser.parse_args()

    if args.rollback:
        return rollback(args.rollback)

    media_root = get_settings().resolved_media_local_root
    moves, product_folders = plan_reorganization()

    print(
        f"REORG_PLAN mode={'APPLY' if args.apply else 'DRY_RUN'} "
        f"root={media_root} moves={len(moves)} product_folders={len(product_folders)}"
    )
    for sample in moves[:8]:
        print(f"  {sample['old_key']}  ->  {sample['new_key']}")

    if not args.apply:
        print("DRY_RUN complete. Re-run with --apply to execute.")
        return 0

    journal = apply_moves(media_root, moves, product_folders)
    print(f"APPLY_COMPLETE journal={journal} moves={len(moves)}")
    if args.archive_old_to:
        archived = archive_old_files(media_root, moves, args.archive_old_to)
        print(f"ARCHIVE_COMPLETE moved_old_files={archived} to={args.archive_old_to}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
