"""Canonical sharded media path builder (PROMPT.md section 1.15).

All paths are strictly relative to `MEDIA_ROOT`, lowercase, hyphenated, and
validated via `app.core.storage_keys.validate_storage_key`.

Sharding uses the first 2 hex characters of `sha256(public_id.lower())` (256
buckets: `00` through `ff`). Because ULIDs begin with a timestamp prefix (`01...`
for decades), hashing spreads products evenly across all 256 folders and keeps
every folder well under 1,000 entries even at 50,000+ products.
"""

from __future__ import annotations

import hashlib
import re

from app.core.storage_keys import STORAGE_KEY_MAX_LENGTH, validate_storage_key

ALLOWED_TOP_LEVEL_DIRS = frozenset(
    {
        "products",
        "collections",
        "guides",
        "site",
        "videos",
        "documents",
        "import",
        "tmp",
    }
)
ALLOWED_MEDIA_EXTENSIONS = frozenset(
    {
        ".avif",
        ".webp",
        ".jpg",
        ".jpeg",
        ".png",
        ".mp4",
        ".webm",
        ".pdf",
    }
)
MAX_ENTRIES_PER_DIR = 1000
MAX_DIR_DEPTH = 4

_VALID_EXTS = frozenset({"avif", "webp", "jpg", "png", "mp4", "webm", "pdf"})
_PUBLIC_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{3,63}$")
_NON_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _clean_public_id(public_id: str) -> str:
    if not isinstance(public_public := public_id, str):
        raise ValueError("public_id must be a string.")
    if ".." in public_public or "/" in public_public or "\\" in public_public:
        raise ValueError(f"Invalid public_id (traversal rejected): {public_public!r}")
    clean = public_public.strip().lower()
    if not _PUBLIC_ID_RE.match(clean):
        raise ValueError(f"Invalid public_id: {public_public!r}")
    return clean


def product_shard(public_id: str) -> str:
    """Return a deterministic 2-hex-char shard (`00`-`ff`) for a product or video public_id."""
    clean = _clean_public_id(public_id)
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()[:2]


def slugify_segment(raw: str, max_len: int = 80) -> str:
    """Sanitize any title/slug into a safe lowercase hyphenated filename segment."""
    if not isinstance(raw, str):
        return "item"
    text = raw.strip().lower()
    text = text.replace("..", " ").replace("/", " ").replace("\\", " ")
    text = _NON_SLUG_RE.sub("-", text).strip("-")
    if max_len > 0 and len(text) > max_len:
        text = text[:max_len].rstrip("-")
    return text or "item"


def normalize_ext(ext: str) -> str:
    clean = ext.strip().lower().lstrip(".")
    if clean == "jpeg":
        clean = "jpg"
    if clean not in _VALID_EXTS:
        raise ValueError(f"Disallowed media extension: {ext!r}")
    return clean


def _validate_seq(seq: int) -> str:
    if not isinstance(seq, int) or isinstance(seq, bool) or seq < 1 or seq > 9999:
        raise ValueError(f"Sequence number must be 1..9999, got {seq!r}")
    return f"{seq:02d}"


def _fit_slug_for_key(prefix: str, slug: str, suffix: str) -> str:
    budget = STORAGE_KEY_MAX_LENGTH - len(prefix) - len(suffix)
    if budget < 1:
        raise ValueError(f"Key prefix+suffix exceeds max length {STORAGE_KEY_MAX_LENGTH}.")
    trimmed = slugify_segment(slug, max_len=budget)
    return validate_storage_key(f"{prefix}{trimmed}{suffix}")


def _format_variant_suffix(width_or_label: int | str) -> str:
    if isinstance(width_or_label, int):
        if width_or_label < 1 or width_or_label > 10000:
            raise ValueError(f"Invalid width: {width_or_label}")
        return f"{width_or_label}w"
    label = slugify_segment(str(width_or_label), max_len=24)
    if label.isdigit():
        return f"{label}w"
    return label


def build_product_original_key(
    product_public_id: str,
    slug: str,
    seq: int,
    ext: str,
) -> str:
    pid = _clean_public_id(product_public_id)
    shard = product_shard(pid)
    seq_tok = _validate_seq(seq)
    clean_ext = normalize_ext(ext)
    prefix = f"products/{shard}/{pid}/original/"
    suffix = f"-{seq_tok}.{clean_ext}"
    return _fit_slug_for_key(prefix, slug, suffix)


def build_product_derived_key(
    product_public_id: str,
    slug: str,
    seq: int,
    width_or_label: int | str,
    ext: str,
) -> str:
    pid = _clean_public_id(product_public_id)
    shard = product_shard(pid)
    seq_tok = _validate_seq(seq)
    var_tok = _format_variant_suffix(width_or_label)
    clean_ext = normalize_ext(ext)
    prefix = f"products/{shard}/{pid}/derived/"
    suffix = f"-{seq_tok}-{var_tok}.{clean_ext}"
    return _fit_slug_for_key(prefix, slug, suffix)


def build_video_key(
    video_public_id: str,
    slug: str,
    seq: int,
    variant: str,
    ext: str,
) -> str:
    vid = _clean_public_id(video_public_id)
    shard = product_shard(vid)
    seq_tok = _validate_seq(seq)
    var_tok = slugify_segment(variant, max_len=20)
    clean_ext = normalize_ext(ext)
    prefix = f"videos/{shard}/"
    suffix = f"-{seq_tok}-{var_tok}.{clean_ext}"
    return _fit_slug_for_key(prefix, slug, suffix)


def build_scoped_key(
    scope: str,
    slug: str,
    seq: int,
    width_or_label: int | str | None,
    ext: str,
) -> str:
    """Build a key under `collections/`, `guides/`, or `site/`."""
    clean_scope = scope.strip().lower()
    if clean_scope not in {"collections", "guides", "site"}:
        raise ValueError(f"Unsupported scoped media directory: {scope!r}")
    seq_tok = _validate_seq(seq)
    clean_ext = normalize_ext(ext)
    prefix = f"{clean_scope}/"
    if width_or_label is None:
        suffix = f"-{seq_tok}.{clean_ext}"
    else:
        suffix = f"-{seq_tok}-{_format_variant_suffix(width_or_label)}.{clean_ext}"
    return _fit_slug_for_key(prefix, slug, suffix)


def build_document_key(slug: str, ext: str = "pdf") -> str:
    clean_ext = normalize_ext(ext)
    return _fit_slug_for_key("documents/", slug, f".{clean_ext}")
