#!/usr/bin/env python3
"""Consolidate multi-format/multi-width media into single-format WebP (PROMPT.md 1.23, Step 24).

Per photo keeps ONLY:
  - original/ (untouched archive, never served)
  - derived/<base>-main.webp (native width capped at 2560, never upscaled, SSIM >= 0.985)
  - derived/<base>-thumb.webp (480px wide, never upscaled)
  - Inline base64 blur_data_url in MySQL (no blur.webp file)
  - Primary photo preview JPEGs (-og-1200w.jpg and -feed-1200w.jpg) are preserved untouched.

Every obsolete derivative (AVIF, extra WebP widths, blur.webp) is MOVED (never deleted)
into `media/tmp/consolidate-trash/<relpath>`, with old keys added to `media_key_aliases`
so legacy URLs resolve with HTTP 301. Full rollback is supported via the journal JSON.

Usage:
    api/.venv/bin/python scripts/media_consolidate.py --dry-run
    api/.venv/bin/python scripts/media_consolidate.py --apply --batch-size 50
    api/.venv/bin/python scripts/media_consolidate.py --rollback media/tmp/consolidate-journal.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from PIL import Image
from sqlalchemy import delete, select

REPO_ROOT = Path(__file__).resolve().parent.parent
API_DIR = REPO_ROOT / "api"
PROC_DIR = REPO_ROOT / "media" / "processing"
for p in (API_DIR, PROC_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from app.core.config import get_settings  # noqa: E402
from app.core.database import get_session_factory  # noqa: E402
from app.core.storage_keys import validate_storage_key  # noqa: E402
from app.core.ulid import generate_ulid  # noqa: E402
from app.models.catalog import MediaAsset, MediaKeyAlias, MediaVariant, StoredFile  # noqa: E402
from image_quality import (  # noqa: E402
    assert_single_delivery_format,
    atomic_write_bytes,
    encode_blur_data_url,
    encode_main_webp,
    encode_thumb_webp,
)

TRASH_SUBDIR = "tmp/consolidate-trash"
JOURNAL_DEFAULT = "tmp/consolidate-journal.json"
LEGACY_DERIV_RE = re.compile(r"^(.*)-(\d+w|blur)\.(avif|webp)$", re.IGNORECASE)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _upsert_stored_file(
    db: Any,
    key: str,
    kind: str,
    mime: str,
    data: bytes,
    width: int | None,
    height: int | None,
    *,
    quality: int | None = None,
    ssim_score: float | None = None,
) -> None:
    cs = _sha256_bytes(data)
    row = db.scalar(select(StoredFile).where(StoredFile.storage_key == key))
    if row is None:
        db.add(
            StoredFile(
                public_id=generate_ulid(),
                storage_key=key,
                kind=kind,
                mime=mime,
                bytes=len(data),
                width=width,
                height=height,
                quality=quality,
                ssim_score=ssim_score,
                checksum_sha256=cs,
                status="ready",
            )
        )
    else:
        row.kind = kind
        row.mime = mime
        row.bytes = len(data)
        row.width = width
        row.height = height
        row.quality = quality
        row.ssim_score = ssim_score
        row.checksum_sha256 = cs
        row.status = "ready"


def _add_alias(db: Any, old_key: str, new_key: str, cache: dict[str, str]) -> None:
    clean_old = old_key.lower()
    if clean_old == new_key:
        return
    if clean_old in cache:
        existing = db.scalar(select(MediaKeyAlias).where(MediaKeyAlias.old_key == clean_old))
        if existing is not None:
            existing.new_key = new_key
        cache[clean_old] = new_key
        return
    existing = db.scalar(select(MediaKeyAlias).where(MediaKeyAlias.old_key == clean_old))
    if existing is None:
        db.add(MediaKeyAlias(old_key=clean_old, new_key=new_key))
        db.flush()
    else:
        existing.new_key = new_key
    cache[clean_old] = new_key


def _locate_original_and_base(media_root: Path, asset: MediaAsset) -> tuple[Path | None, str, str]:
    """Return (original_path, derived_dir_rel, base_stem) for a MediaAsset."""
    ref_key = (asset.storage_key or asset.object_key).strip().lstrip("/").lower()
    if "/derived/" in ref_key:
        folder_rel, fname = ref_key.split("/derived/", 1)
        derived_rel = f"{folder_rel}/derived"
        base = re.sub(r"-(?:\d+w|main|thumb|blur)\.(?:avif|webp|jpe?g|png)$", "", fname)
        orig_dir = media_root / folder_rel / "original"
        orig_path: Path | None = None
        if orig_dir.is_dir():
            for cand in sorted(orig_dir.iterdir()):
                if cand.is_file() and cand.name != ".gitkeep":
                    orig_path = cand
                    break
        if orig_path is None:
            # Fallback to highest-res existing derivative if original is absent.
            for suffix in ("-1920w.webp", "-1280w.webp", "-main.webp"):
                p = media_root / f"{derived_rel}/{base}{suffix}"
                if p.is_file():
                    orig_path = p
                    break
        return orig_path, derived_rel, base

    # Scoped site/collection/guide assets (e.g. site/2026-12/pipeline-test-01-1280w.webp)
    folder_rel, fname = ref_key.rsplit("/", 1)
    base = re.sub(r"-(?:\d+w|main|thumb|blur|original)\.(?:avif|webp|jpe?g|png)$", "", fname)
    parent_dir = media_root / folder_rel
    orig_path = None
    if parent_dir.is_dir():
        for ext in (".jpg", ".png", ".webp", ".jpeg"):
            cand = parent_dir / f"{base}-original{ext}"
            if cand.is_file():
                orig_path = cand
                break
        if orig_path is None:
            for suffix in ("-1920w.webp", "-1280w.webp", "-main.webp"):
                cand = parent_dir / f"{base}{suffix}"
                if cand.is_file():
                    orig_path = cand
                    break
    return orig_path, folder_rel, base


def _rollback(media_root: Path, journal_path: Path) -> int:
    if not journal_path.is_file():
        print(f"ERROR: Journal not found: {journal_path}")
        return 1
    data = json.loads(journal_path.read_text(encoding="utf-8"))
    restored = 0
    for entry in reversed(data.get("moved_to_trash", [])):
        src = media_root / entry["trash_rel"]
        dst = media_root / entry["original_rel"]
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            restored += 1
    print(f"ROLLBACK_COMPLETE restored_files={restored}")
    print("Note: run `scripts/verify_media.py --sync` to re-register restored files in MySQL.")
    return 0


def run_consolidate(
    *,
    apply: bool,
    batch_size: int,
    limit: int | None,
    force: bool,
    journal_path: Path,
) -> int:
    media_root = get_settings().resolved_media_local_root
    trash_root = media_root / TRASH_SUBDIR

    before_files = 0
    before_bytes = 0
    obsolete_files = 0
    obsolete_bytes = 0
    kept_files = 0
    kept_bytes = 0
    new_bytes_est = 0
    processed = 0
    skipped = 0
    flagged = 0
    ssim_scores: list[float] = []
    moved_journal: list[dict[str, str]] = []
    sample_reports: list[dict[str, Any]] = []
    alias_cache: dict[str, str] = {}

    with get_session_factory()() as db:
        stmt = (
            select(MediaAsset)
            .where(MediaAsset.kind == "image", MediaAsset.deleted_at.is_(None))
            .order_by(MediaAsset.id.asc())
        )
        if limit is not None:
            stmt = stmt.limit(limit)
        assets = list(db.scalars(stmt).all())

        for idx, asset in enumerate(assets, start=1):
            orig_path, derived_rel, base = _locate_original_and_base(media_root, asset)
            if orig_path is None or not orig_path.is_file():
                skipped += 1
                continue

            main_key = validate_storage_key(f"{derived_rel}/{base}-main.webp")
            thumb_key = validate_storage_key(f"{derived_rel}/{base}-thumb.webp")
            assert_single_delivery_format([main_key, thumb_key])
            main_path = media_root / main_key
            thumb_path = media_root / thumb_key

            # Count legacy files inside this photo's derived folder.
            derived_dir = media_root / derived_rel
            legacy_paths: list[Path] = []
            if derived_dir.is_dir():
                for f in sorted(derived_dir.iterdir()):
                    if not f.is_file():
                        continue
                    name_low = f.name.lower()
                    if not name_low.startswith(base.lower() + "-"):
                        continue
                    if name_low in {
                        f"{base}-main.webp",
                        f"{base}-thumb.webp",
                        f"{base}-og-1200w.jpg",
                        f"{base}-feed-1200w.jpg",
                    }:
                        continue
                    if name_low.endswith(("-og-1200w.jpg", "-feed-1200w.jpg")):
                        continue
                    if "-original." in name_low:
                        continue
                    if LEGACY_DERIV_RE.match(name_low):
                        legacy_paths.append(f)

            # Tally original + existing kept files + legacy derivatives
            orig_sz = orig_path.stat().st_size
            existing_main = main_path.stat().st_size if main_path.is_file() else 0
            existing_thumb = thumb_path.stat().st_size if thumb_path.is_file() else 0
            existing_kept_count = int(main_path.is_file()) + int(thumb_path.is_file())
            before_files += 1 + existing_kept_count + len(legacy_paths)
            before_bytes += (
                orig_sz
                + existing_main
                + existing_thumb
                + sum(p.stat().st_size for p in legacy_paths)
            )
            obsolete_files += len(legacy_paths)
            obsolete_bytes += sum(p.stat().st_size for p in legacy_paths)

            if not force and main_path.is_file() and thumb_path.is_file() and not legacy_paths:
                skipped += 1
                kept_files += 3
                kept_bytes += orig_sz + existing_main + existing_thumb
                continue

            if not apply:
                # Fast dry-run size estimate using existing highest WebP.
                est_main = 0
                est_thumb = 0
                for lp in legacy_paths:
                    if lp.name.endswith("-1920w.webp"):
                        est_main = lp.stat().st_size
                    elif lp.name.endswith("-640w.webp"):
                        est_thumb = int(lp.stat().st_size * 0.72)
                if est_main == 0:
                    est_main = main_path.stat().st_size if main_path.is_file() else orig_sz
                if est_thumb == 0:
                    est_thumb = thumb_path.stat().st_size if thumb_path.is_file() else orig_sz // 5
                kept_files += 3
                kept_bytes += orig_sz + est_main + est_thumb
                new_bytes_est += est_main + est_thumb
                processed += 1
                continue

            with Image.open(orig_path) as raw_img:
                main_res = encode_main_webp(raw_img)
                thumb_bytes, thumb_w, thumb_h = encode_thumb_webp(raw_img)
                blur_data_url = encode_blur_data_url(raw_img)

            atomic_write_bytes(main_path, main_res.data)
            atomic_write_bytes(thumb_path, thumb_bytes)

            if main_res.flagged:
                flagged += 1
            ssim_scores.append(main_res.ssim)

            _upsert_stored_file(
                db,
                main_key,
                "image_variant",
                "image/webp",
                main_res.data,
                main_res.width,
                main_res.height,
                quality=main_res.quality,
                ssim_score=main_res.ssim,
            )
            _upsert_stored_file(
                db,
                thumb_key,
                "image_variant",
                "image/webp",
                thumb_bytes,
                thumb_w,
                thumb_h,
            )

            # Repoint MediaAsset to single main/thumb WebP + inline blur placeholder.
            old_primary = asset.object_key
            asset.object_key = main_key
            asset.storage_key = main_key
            asset.main_storage_key = main_key
            asset.thumb_storage_key = thumb_key
            asset.webp_quality = main_res.quality
            asset.ssim_score = main_res.ssim
            asset.quality_flagged = main_res.flagged
            asset.mime = "image/webp"
            asset.mime_type = "image/webp"
            asset.width = main_res.width
            asset.height = main_res.height
            asset.bytes = len(main_res.data)
            asset.blur_data_url = blur_data_url
            asset.blur_hash = blur_data_url
            asset.variants_json = {
                "main": {
                    "width": main_res.width,
                    "height": main_res.height,
                    "quality": main_res.quality,
                    "ssim": main_res.ssim,
                    "flagged": main_res.flagged,
                    "webp": {"key": main_key, "bytes": len(main_res.data)},
                },
                "thumb": {
                    "width": thumb_w,
                    "height": thumb_h,
                    "webp": {"key": thumb_key, "bytes": len(thumb_bytes)},
                },
            }
            if old_primary != main_key:
                _add_alias(db, old_primary, main_key, alias_cache)

            # Refresh media_variants for this asset (single format only: main + thumb WebP).
            db.execute(delete(MediaVariant).where(MediaVariant.asset_id == asset.id))
            db.add(
                MediaVariant(
                    asset_id=asset.id,
                    variant="main",
                    format="webp",
                    storage_key=main_key,
                    width=main_res.width,
                    height=main_res.height,
                    bytes=len(main_res.data),
                )
            )
            db.add(
                MediaVariant(
                    asset_id=asset.id,
                    variant="thumb",
                    format="webp",
                    storage_key=thumb_key,
                    width=thumb_w,
                    height=thumb_h,
                    bytes=len(thumb_bytes),
                )
            )

            # Move obsolete derivatives into trash folder (never delete!) & add 301 aliases.
            for lp in legacy_paths:
                rel_posix = lp.relative_to(media_root).as_posix().lower()
                target_alias = (
                    thumb_key
                    if any(w in lp.name.lower() for w in ("-320w.", "-640w.", "-blur."))
                    else main_key
                )
                _add_alias(db, rel_posix, target_alias, alias_cache)
                db.execute(delete(StoredFile).where(StoredFile.storage_key == rel_posix))

                trash_dst = trash_root / rel_posix
                trash_dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(lp), str(trash_dst))
                moved_journal.append(
                    {
                        "original_rel": rel_posix,
                        "trash_rel": f"{TRASH_SUBDIR}/{rel_posix}",
                    }
                )

            kept_files += 3
            kept_bytes += orig_sz + len(main_res.data) + len(thumb_bytes)
            new_bytes_est += len(main_res.data) + len(thumb_bytes)
            processed += 1

            if len(sample_reports) < 5:
                sample_reports.append(
                    {
                        "asset_id": asset.id,
                        "original": orig_path.relative_to(media_root).as_posix(),
                        "main": main_key,
                        "thumb": thumb_key,
                        "quality": main_res.quality,
                        "ssim": main_res.ssim,
                        "main_bytes": len(main_res.data),
                        "thumb_bytes": len(thumb_bytes),
                    }
                )

            if idx % batch_size == 0:
                db.commit()

        if apply:
            db.commit()
            journal_path.parent.mkdir(parents=True, exist_ok=True)
            journal_path.write_text(
                json.dumps(
                    {
                        "timestamp": datetime.now(UTC).isoformat(),
                        "processed": processed,
                        "moved_to_trash": moved_journal,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )

    saved_bytes = before_bytes - kept_bytes
    avg_before = before_files / max(1, processed + skipped)
    avg_after = kept_files / max(1, processed + skipped)
    mode = "APPLY" if apply else "DRY_RUN"
    print(f"CONSOLIDATE mode={mode} processed={processed} skipped={skipped} flagged={flagged}")
    print(f"FILES_PER_PHOTO before={avg_before:.2f} after={avg_after:.2f}")
    print(
        f"BEFORE files={before_files} MB={before_bytes/1024/1024:.2f} "
        f"| OBSOLETE files={obsolete_files} MB={obsolete_bytes/1024/1024:.2f}"
    )
    print(
        f"AFTER  files={kept_files} MB={kept_bytes/1024/1024:.2f} "
        f"| SAVED MB={saved_bytes/1024/1024:.2f} GB={saved_bytes/1024/1024/1024:.3f}"
    )
    if ssim_scores:
        print(
            f"SSIM min={min(ssim_scores):.5f} avg={sum(ssim_scores)/len(ssim_scores):.5f} "
            f"max={max(ssim_scores):.5f} flagged={flagged}"
        )
    if sample_reports:
        print("SAMPLES:")
        for s in sample_reports:
            print(" ", json.dumps(s))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Consolidate media to single-format WebP.")
    parser.add_argument("--apply", action="store_true", help="Apply consolidation and move files.")
    parser.add_argument("--dry-run", action="store_true", help="Dry run (default).")
    parser.add_argument("--batch-size", type=int, default=50, help="Commit batch size.")
    parser.add_argument("--limit", type=int, default=None, help="Limit asset count.")
    parser.add_argument("--force", action="store_true", help="Re-encode even if already done.")
    parser.add_argument("--rollback", type=str, default=None, help="Rollback from journal JSON.")
    parser.add_argument(
        "--journal",
        type=str,
        default=JOURNAL_DEFAULT,
        help="Journal path relative to MEDIA_ROOT.",
    )
    args = parser.parse_args()

    media_root = get_settings().resolved_media_local_root
    if args.rollback:
        return _rollback(media_root, Path(args.rollback))

    jpath = Path(args.journal)
    if not jpath.is_absolute():
        jpath = media_root / jpath
    return run_consolidate(
        apply=bool(args.apply and not args.dry_run),
        batch_size=args.batch_size,
        limit=args.limit,
        force=args.force,
        journal_path=jpath,
    )


if __name__ == "__main__":
    raise SystemExit(main())
