#!/usr/bin/env python3
"""One-time, resumable, dry-run-first media reorganizer (PROMPT.md 1.15 / Step 16).

Copies existing flat/legacy files from `../media-storage` and original photos
(from `../Backdrop_Imperia_Photos` and `media/originals`) into the sharded
`/media` layout:
  - Products: `products/<shard>/<product_public_id>/{original,derived}/<slug>-<seq>-<width>w.<ext>`
  - Site/non-product: `site/<slug>-<seq>-<width>w.<ext>`
  - Unmatched legacy files: `tmp/legacy-<name>`

Updates `media_assets`, `media_variants`, and `stored_files` in MySQL in one
transaction per batch, writes a rollback journal, and NEVER deletes originals.

Usage:
    python scripts/media_reorganize.py                  # Dry run (default)
    python scripts/media_reorganize.py --apply          # Copy + update DB
    python scripts/media_reorganize.py --rollback <journal.json>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import shutil
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select

REPO_ROOT = Path(__file__).resolve().parent.parent
API_DIR = REPO_ROOT / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.media_paths import (
    build_product_derived_key,
    build_product_original_key,
    build_scoped_key,
    slugify_segment,
)
from app.core.storage_keys import validate_storage_key
from app.core.ulid import generate_ulid
from app.models.catalog import (
    MediaAsset,
    MediaVariant,
    Product,
    StoredFile,
)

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


def _index_originals(originals_dirs: list[Path]) -> dict[str, Path]:
    found: dict[str, Path] = {}
    for root in originals_dirs:
        if not root.is_dir():
            continue
        for p in root.rglob("*"):
            if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".avif"}:
                found[p.name.lower()] = p
    return found


def _load_manifests(manifests_dir: Path) -> dict[str, dict[str, Any]]:
    by_primary_key: dict[str, dict[str, Any]] = {}
    if not manifests_dir.is_dir():
        return by_primary_key
    for p in manifests_dir.glob("*.json"):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"WARN: skipping unreadable manifest {p.name}: {exc}")
            continue
        obj_key = data.get("object_key")
        if isinstance(obj_key, str) and obj_key:
            by_primary_key[obj_key] = data
            if obj_key.startswith("media/"):
                by_primary_key[obj_key[len("media/") :]] = data
    return by_primary_key


def _folder_stats(keys: list[str]) -> tuple[int, int, str]:
    counts: Counter[str] = Counter()
    for k in keys:
        parent = k.rsplit("/", 1)[0] if "/" in k else "."
        counts[parent] += 1
    if not counts:
        return 0, 0, ""
    top_dir, top_cnt = counts.most_common(1)[0]
    return len(counts), top_cnt, top_dir


def _copy_if_needed(src: Path, dst: Path, expected_sha: str | None = None) -> tuple[str, int, bool]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_file():
        existing_sha = sha256_file(dst)
        if expected_sha is None or existing_sha == expected_sha:
            return existing_sha, dst.stat().st_size, False
    shutil.copy2(src, dst)
    actual_sha = sha256_file(dst)
    if expected_sha and actual_sha != expected_sha:
        raise RuntimeError(f"Checksum mismatch after copy {src} -> {dst}")
    return actual_sha, dst.stat().st_size, True


def rollback(journal_path: Path, media_root: Path) -> int:
    if not journal_path.is_file():
        print(f"ERROR: Journal file not found: {journal_path}")
        return 1
    journal = json.loads(journal_path.read_text(encoding="utf-8"))
    print(f"Rolling back from journal {journal_path} ({len(journal.get('assets', []))} assets)...")

    with get_session_factory()() as db:
        for entry in journal.get("assets", []):
            asset = db.get(MediaAsset, entry["asset_id"])
            if asset is not None:
                asset.object_key = entry["old_object_key"]
                asset.storage_key = entry["old_storage_key"]
                asset.variants_json = entry["old_variants_json"]
        for entry in journal.get("variants", []):
            var = db.get(MediaVariant, entry["variant_id"])
            if var is not None:
                var.storage_key = entry["old_storage_key"]
        for entry in journal.get("stored_files_updated", []):
            sf = db.get(StoredFile, entry["stored_file_id"])
            if sf is not None:
                sf.storage_key = entry["old_storage_key"]
        for sf_id in journal.get("stored_files_inserted", []):
            sf = db.get(StoredFile, sf_id)
            if sf is not None:
                db.delete(sf)
        db.commit()

    removed = 0
    for rel_key in journal.get("files_created", []):
        target = (media_root / rel_key).resolve()
        if media_root.resolve() in target.parents and target.is_file():
            target.unlink()
            removed += 1

    print(f"ROLLBACK_COMPLETE removed_copied_files={removed} (originals were never touched)")
    return 0


def run_reorganize(
    source_root: Path,
    media_root: Path,
    originals_dirs: list[Path],
    apply: bool,
    batch_size: int,
) -> int:
    manifests = _load_manifests(REPO_ROOT / "media" / "manifests")
    originals_by_name = _index_originals(originals_dirs)
    print(
        f"Mode: {'APPLY' if apply else 'DRY-RUN'} | source_root={source_root} | "
        f"media_root={media_root} | manifests={len(manifests)} | "
        f"indexed_originals={len(originals_by_name)}"
    )

    journal: dict[str, Any] = {
        "created_at": datetime.now(UTC).isoformat(),
        "source_root": str(source_root),
        "media_root": str(media_root),
        "assets": [],
        "variants": [],
        "stored_files_updated": [],
        "stored_files_inserted": [],
        "files_created": [],
    }

    with get_session_factory()() as db:
        assets = list(
            db.scalars(select(MediaAsset).order_by(MediaAsset.id.asc())).all()
        )
        products_by_id = {
            p.id: p for p in db.scalars(select(Product)).all()
        }
        all_variants = list(db.scalars(select(MediaVariant)).all())
        variants_by_asset: dict[int, list[MediaVariant]] = {}
        for v in all_variants:
            variants_by_asset.setdefault(v.asset_id, []).append(v)
        sf_by_key = {
            sf.storage_key: sf for sf in db.scalars(select(StoredFile)).all()
        }

        old_keys = list(sf_by_key.keys())
        before_dirs, before_max, before_top = _folder_stats(old_keys)

        handled_old_sf_keys: set[str] = set()
        planned_new_keys: list[str] = []
        plan_copies = 0
        plan_skipped = 0
        plan_originals = 0
        plan_missing_src = 0
        batch_counter = 0

        for asset in assets:
            # Skip assets already migrated to the sharded layout.
            if asset.storage_key and asset.storage_key.startswith(
                ("products/", "site/", "collections/", "guides/", "videos/")
            ):
                planned_new_keys.append(asset.storage_key)
                continue

            old_obj = asset.object_key
            old_sk = asset.storage_key
            old_vjson = asset.variants_json
            product = products_by_id.get(asset.product_id) if asset.product_id else None
            seq = max(1, int(asset.sort_order or 1))
            if product is not None:
                slug = slugify_segment(product.slug)

                def target_key(
                    var_label: int | str,
                    ext: str,
                    _pid: str = product.public_id,
                    _slug: str = slug,
                    _seq: int = seq,
                ) -> str:
                    return build_product_derived_key(_pid, _slug, _seq, var_label, ext)

                def orig_target_key(
                    ext: str,
                    _pid: str = product.public_id,
                    _slug: str = slug,
                    _seq: int = seq,
                ) -> str:
                    return build_product_original_key(_pid, _slug, _seq, ext)
            else:
                slug = "pipeline-test" if "c85b230cc3535e75" in old_obj else slugify_segment(
                    asset.alt_text.replace("photography backdrop", "").strip() or f"asset-{asset.id}"
                )

                def target_key(
                    var_label: int | str,
                    ext: str,
                    _slug: str = slug,
                    _seq: int = seq,
                ) -> str:
                    return build_scoped_key("site", _slug, _seq, var_label, ext)

                def orig_target_key(
                    ext: str,
                    _slug: str = slug,
                    _seq: int = seq,
                ) -> str:
                    return build_scoped_key("site", _slug, _seq, "original", ext)

            old_dir_prefix = old_obj.rsplit("/", 1)[0]
            # Derive the set of legacy stored_files under this asset prefix.
            matching_old_sf = [
                k for k in sf_by_key if k.startswith(old_dir_prefix + "/")
            ]
            # Fallback if prefix differs by "media/"
            if not matching_old_sf and old_sk:
                alt_prefix = old_sk.rsplit("/", 1)[0]
                matching_old_sf = [
                    k for k in sf_by_key if k.startswith(alt_prefix + "/")
                ]

            new_primary_key = target_key(1280, "webp")
            old_to_new: dict[str, str] = {}

            for old_sf_key in sorted(matching_old_sf):
                fname = old_sf_key.rsplit("/", 1)[-1]
                stem, dot_ext = (
                    (fname.rsplit(".", 1)[0], fname.rsplit(".", 1)[1].lower())
                    if "." in fname
                    else (fname, "webp")
                )
                if stem == "blur":
                    new_sf_key = target_key("blur", dot_ext)
                elif stem.isdigit():
                    new_sf_key = target_key(int(stem), dot_ext)
                else:
                    new_sf_key = target_key(slugify_segment(stem), dot_ext)
                old_to_new[old_sf_key] = new_sf_key
                planned_new_keys.append(new_sf_key)
                handled_old_sf_keys.add(old_sf_key)

            # Match source original photo (never deleted).
            manifest = manifests.get(old_obj) or manifests.get(old_sk or "")
            orig_src: Path | None = None
            if manifest and isinstance(manifest.get("source_filename"), str):
                orig_src = originals_by_name.get(manifest["source_filename"].lower())

            orig_new_key: str | None = None
            if orig_src is not None and orig_src.is_file():
                orig_ext = orig_src.suffix.lower().lstrip(".") or "jpg"
                if orig_ext == "jpeg":
                    orig_ext = "jpg"
                orig_new_key = orig_target_key(orig_ext)
                planned_new_keys.append(orig_new_key)
                plan_originals += 1

            # Plan / execute copies for derived files.
            for old_sf_key, new_sf_key in old_to_new.items():
                src_path = source_root / old_sf_key
                if not src_path.is_file():
                    src_path = media_root / old_sf_key
                if not src_path.is_file():
                    plan_missing_src += 1
                    continue
                if apply:
                    dst_path = media_root / new_sf_key
                    sf_row = sf_by_key[old_sf_key]
                    actual_sha, actual_size, copied = _copy_if_needed(
                        src_path, dst_path, sf_row.checksum_sha256
                    )
                    if copied:
                        journal["files_created"].append(new_sf_key)
                        plan_copies += 1
                    else:
                        plan_skipped += 1
                    journal["stored_files_updated"].append(
                        {"stored_file_id": sf_row.id, "old_storage_key": old_sf_key}
                    )
                    sf_row.storage_key = validate_storage_key(new_sf_key)
                    sf_row.bytes = actual_size
                    sf_row.checksum_sha256 = actual_sha
                    sf_row.status = "ready"
                else:
                    plan_copies += 1

            # Copy original photo if found.
            if apply and orig_src is not None and orig_new_key is not None:
                dst_orig = media_root / orig_new_key
                actual_sha, actual_size, copied = _copy_if_needed(orig_src, dst_orig)
                if copied:
                    journal["files_created"].append(orig_new_key)
                existing_orig_sf = db.scalar(
                    select(StoredFile).where(StoredFile.storage_key == orig_new_key)
                )
                if existing_orig_sf is None:
                    new_sf = StoredFile(
                        public_id=generate_ulid(),
                        storage_key=validate_storage_key(orig_new_key),
                        kind="original",
                        mime=guess_mime(orig_src),
                        bytes=actual_size,
                        width=asset.width,
                        height=asset.height,
                        checksum_sha256=actual_sha,
                        status="ready",
                    )
                    db.add(new_sf)
                    db.flush()
                    journal["stored_files_inserted"].append(new_sf.id)

            # Update media_variants rows for this asset.
            for mv in variants_by_asset.get(asset.id, []):
                fmt = mv.format
                var_tok = mv.variant
                if var_tok.endswith("w") and var_tok[:-1].isdigit():
                    new_mv_key = target_key(int(var_tok[:-1]), fmt)
                else:
                    new_mv_key = target_key(var_tok, fmt)
                if apply:
                    journal["variants"].append(
                        {"variant_id": mv.id, "old_storage_key": mv.storage_key}
                    )
                    mv.storage_key = validate_storage_key(new_mv_key)

            # Update media_assets row + variants_json keys.
            new_vjson = old_vjson
            if isinstance(old_vjson, dict):
                cloned = json.loads(json.dumps(old_vjson))
                for w_str, entry in cloned.items():
                    if not isinstance(entry, dict) or not w_str.isdigit():
                        continue
                    for fmt in ("webp", "avif"):
                        if isinstance(entry.get(fmt), dict) and entry[fmt].get("key"):
                            entry[fmt]["key"] = target_key(int(w_str), fmt)
                new_vjson = cloned

            if apply:
                journal["assets"].append(
                    {
                        "asset_id": asset.id,
                        "old_object_key": old_obj,
                        "old_storage_key": old_sk,
                        "old_variants_json": old_vjson,
                    }
                )
                asset.object_key = validate_storage_key(new_primary_key)
                asset.storage_key = validate_storage_key(new_primary_key)
                asset.variants_json = new_vjson

                batch_counter += 1
                if batch_counter >= batch_size:
                    db.commit()
                    batch_counter = 0

        # Handle any leftover legacy stored_files not attached to a MediaAsset.
        leftover_keys = sorted(set(sf_by_key.keys()) - handled_old_sf_keys)
        for old_sf_key in leftover_keys:
            if old_sf_key.startswith(
                ("products/", "site/", "collections/", "guides/", "videos/", "documents/", "tmp/")
            ):
                planned_new_keys.append(old_sf_key)
                continue
            parts = old_sf_key.split("/")
            safe_name = slugify_segment("-".join(parts[-2:]).rsplit(".", 1)[0])
            ext = old_sf_key.rsplit(".", 1)[-1].lower() if "." in old_sf_key else "webp"
            new_tmp_key = validate_storage_key(f"tmp/legacy-{safe_name}.{ext}")
            planned_new_keys.append(new_tmp_key)
            src_path = source_root / old_sf_key
            if not src_path.is_file():
                src_path = media_root / old_sf_key
            if apply and src_path.is_file():
                sf_row = sf_by_key[old_sf_key]
                actual_sha, actual_size, copied = _copy_if_needed(
                    src_path, media_root / new_tmp_key, sf_row.checksum_sha256
                )
                if copied:
                    journal["files_created"].append(new_tmp_key)
                journal["stored_files_updated"].append(
                    {"stored_file_id": sf_row.id, "old_storage_key": old_sf_key}
                )
                sf_row.storage_key = new_tmp_key
                sf_row.bytes = actual_size
                sf_row.checksum_sha256 = actual_sha

        if apply:
            db.commit()

    after_dirs, after_max, after_top = _folder_stats(planned_new_keys)
    print("\n--- BEFORE / AFTER REPORT ---")
    print(f"Before: keys={len(old_keys)} folders={before_dirs} max_per_folder={before_max} ({before_top})")
    print(f"After : keys={len(planned_new_keys)} folders={after_dirs} max_per_folder={after_max} ({after_top})")
    print(
        f"Derived copied={plan_copies} skipped_existing={plan_skipped} "
        f"originals_matched={plan_originals} missing_src={plan_missing_src} "
        f"leftover_to_tmp={len([k for k in leftover_keys if not k.startswith(('products/','site/','collections/','guides/','videos/','documents/','tmp/'))])}"
    )

    if apply:
        journal_dir = REPO_ROOT / "media" / "manifests"
        journal_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        jpath = journal_dir / f"reorganize_journal_{stamp}.json"
        jpath.write_text(json.dumps(journal, indent=2), encoding="utf-8")
        print(f"Journal written: {jpath}")
    else:
        print("DRY-RUN complete. No files were copied and no database rows were modified.")
        print("Re-run with --apply to execute.")
    return 0 if plan_missing_src == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Reorganize legacy media into sharded /media layout.")
    parser.add_argument("--apply", action="store_true", help="Execute copies and DB updates.")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes (default).")
    parser.add_argument(
        "--source-root",
        default=str((REPO_ROOT.parent / "media-storage").resolve()),
        help="Legacy media root containing media/images/...",
    )
    parser.add_argument(
        "--originals-dir",
        action="append",
        default=None,
        help="Directories containing original source photos (copied, never deleted).",
    )
    parser.add_argument("--batch-size", type=int, default=25, help="Assets per DB commit batch.")
    parser.add_argument("--rollback", default=None, help="Path to journal JSON to roll back.")
    args = parser.parse_args()

    media_root = get_settings().resolved_media_local_root
    if args.rollback:
        return rollback(Path(args.rollback), media_root)

    originals_dirs = (
        [Path(p).resolve() for p in args.originals_dir]
        if args.originals_dir
        else [
            (REPO_ROOT.parent / "Backdrop_Imperia_Photos").resolve(),
            (REPO_ROOT / "media" / "originals").resolve(),
        ]
    )
    return run_reorganize(
        source_root=Path(args.source_root).resolve(),
        media_root=media_root,
        originals_dirs=originals_dirs,
        apply=bool(args.apply and not args.dry_run),
        batch_size=max(1, args.batch_size),
    )


if __name__ == "__main__":
    raise SystemExit(main())
