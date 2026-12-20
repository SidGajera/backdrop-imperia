"""Canonical readable media path builder (PROMPT.md sections 1.15 and 1.21).

All paths are strictly relative to `MEDIA_ROOT`, ASCII-safe, lowercase, hyphenated,
and validated via `app.core.storage_keys.validate_storage_key`.

Layout (max depth 4, max 1,000 entries per folder):
- Products:
    `products/<yyyy-mm>/<product_code>--<slug>--<yyyy-mm-dd>/original/<slug>-<seq>.<ext>`
    `products/<yyyy-mm>/<product_code>--<slug>--<yyyy-mm-dd>/derived/<slug>-<seq>-<width>w.<ext>`
  When a month folder reaches 1,000 product folders, overflow goes into
  `<yyyy-mm>-02`, `<yyyy-mm>-03`, and so on.
- Collections:
    `collections/<slug>--<yyyy-mm-dd>/<slug>-<seq>-<width>w.<ext>`
- Guides:
    `guides/<slug>--<yyyy-mm-dd>/<slug>-<seq>-<width>w.<ext>`
- Site:
    `site/<yyyy-mm>/<slug>-<seq>-<width>w.<ext>`
- Videos:
    `videos/<yyyy-mm>/<product_code>--<slug>--<yyyy-mm-dd>/<slug>-<seq>-<variant>.<ext>`
- Documents:
    `documents/<yyyy-mm>/<name>--<id>--<yyyy-mm-dd>.pdf`

Renaming a product or its slug never forces a folder move: `media_folder_date` and
`media_folder_name` are locked on the product row when first assigned.
"""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, date, datetime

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
MAX_SLUG_LENGTH = 60

_VALID_EXTS = frozenset({"avif", "webp", "jpg", "png", "mp4", "webm", "pdf"})
_PUBLIC_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{3,63}$")
_CODE_PREFIX_RE = re.compile(r"^[a-z]{1,4}-\d+[a-z0-9]*$", re.IGNORECASE)
_NON_SLUG_RE = re.compile(r"[^a-z0-9]+")

# Naming pattern validators (used by verify_media).
_MONTH_BUCKET_RE = re.compile(r"^\d{4}-(?:0[1-9]|1[0-2])(?:-(?:0[2-9]|[1-9]\d))?$")
_ENTITY_FOLDER_RE = re.compile(r"^[a-z0-9-]+--[a-z0-9-]+--\d{4}-\d{2}-\d{2}(?:-\d+)?$")
_SIMPLE_DATED_FOLDER_RE = re.compile(r"^[a-z0-9-]+--\d{4}-\d{2}-\d{2}(?:-\d+)?$")
_FILE_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*\.(?:avif|webp|jpg|png|mp4|webm|pdf)$")
_DOC_FILE_RE = re.compile(
    r"^[a-z0-9-]+--[a-z0-9-]+--\d{4}-\d{2}-\d{2}\.(?:pdf|png|jpg|webp|avif)$"
)


def _clean_public_id(public_id: str) -> str:
    if not isinstance(public_id, str):
        raise ValueError("public_id must be a string.")
    if ".." in public_id or "/" in public_id or "\\" in public_id:
        raise ValueError(f"Invalid public_id (traversal rejected): {public_id!r}")
    clean = public_id.strip().lower()
    if not _PUBLIC_ID_RE.match(clean):
        raise ValueError(f"Invalid public_id: {public_id!r}")
    return clean


def product_shard(public_id: str) -> str:
    """Legacy helper retained for rollback/comparison utilities."""
    clean = _clean_public_id(public_id)
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()[:2]


def slugify_segment(raw: str, max_len: int = MAX_SLUG_LENGTH) -> str:
    """Sanitize any title/slug into a safe lowercase hyphenated segment capped at max_len."""
    if not isinstance(raw, str):
        return "item"
    text = raw.strip().lower()
    text = text.replace("..", " ").replace("/", " ").replace("\\", " ")
    text = _NON_SLUG_RE.sub("-", text).strip("-")
    effective_max = min(max_len, MAX_SLUG_LENGTH) if max_len > 0 else MAX_SLUG_LENGTH
    if len(text) > effective_max:
        text = text[:effective_max].rstrip("-")
    return text or "item"


def extract_product_code(
    sku_or_code: str | None,
    name: str | None = None,
    public_id: str | None = None,
) -> str:
    """Derive lowercased product code (e.g. `bn-7c`, `mt-67`), falling back to last 8 of ULID."""
    for candidate in (sku_or_code,):
        if candidate and isinstance(candidate, str):
            raw = candidate.strip()
            if ".." in raw or "/" in raw or "\\" in raw:
                raise ValueError(f"Invalid product code (traversal rejected): {raw!r}")
            # Strip optional leading brand prefix (e.g. "BI-") and size suffix ("-5X7").
            raw_norm = re.sub(r"^bi-", "", raw, flags=re.IGNORECASE)
            raw_norm = re.sub(r"-\d+x\d+$", "", raw_norm, flags=re.IGNORECASE)
            parts = [p for p in re.split(r"[^a-zA-Z0-9]+", raw_norm) if p]
            if len(parts) >= 2 and _CODE_PREFIX_RE.match(f"{parts[0]}-{parts[1]}"):
                return f"{parts[0]}-{parts[1]}".lower()
            clean = slugify_segment(raw_norm, max_len=24)
            if clean and clean != "item":
                return clean
    if name and isinstance(name, str):
        first_token = name.strip().split(" ", 1)[0]
        if _CODE_PREFIX_RE.match(first_token):
            return first_token.lower()
    if public_id:
        pid = _clean_public_id(public_id)
        return pid[-8:]
    raise ValueError("Either sku_or_code, name with code prefix, or public_id is required.")


def normalize_folder_date(value: date | datetime | str | None = None) -> str:
    """Normalize a folder creation date to `YYYY-MM-DD` (UTC)."""
    if value is None:
        return datetime.now(UTC).strftime("%Y-%m-%d")
    if isinstance(value, datetime):
        return value.astimezone(UTC).strftime("%Y-%m-%d") if value.tzinfo else value.strftime(
            "%Y-%m-%d"
        )
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    text = str(value).strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", text):
        return text
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return parsed.strftime("%Y-%m-%d")


def month_bucket_dir(folder_date: date | datetime | str, existing_count: int = 0) -> str:
    """Return `<yyyy-mm>` or overflow bucket `<yyyy-mm>-02`, `<yyyy-mm>-03`, ... at 1,000 cap."""
    ym = normalize_folder_date(folder_date)[:7]
    if existing_count < 0:
        raise ValueError("existing_count must be >= 0")
    bucket_idx = existing_count // MAX_ENTRIES_PER_DIR
    if bucket_idx == 0:
        return ym
    return f"{ym}-{bucket_idx + 1:02d}"


def product_folder_name(
    product_code: str,
    slug: str,
    folder_date: date | datetime | str,
    collision_index: int = 0,
) -> str:
    """Return `<product_code>--<slug>--<yyyy-mm-dd>` (optional `-2`, `-3` on collision)."""
    if ".." in product_code or "/" in product_code or "\\" in product_code:
        raise ValueError(f"Invalid product_code (traversal rejected): {product_code!r}")
    if ".." in slug or "/" in slug or "\\" in slug:
        raise ValueError(f"Invalid slug (traversal rejected): {slug!r}")
    code_clean = slugify_segment(product_code, max_len=24)
    slug_clean = slugify_segment(slug, max_len=MAX_SLUG_LENGTH)
    day_clean = normalize_folder_date(folder_date)
    base = f"{code_clean}--{slug_clean}--{day_clean}"
    if collision_index > 0:
        return f"{base}-{collision_index + 1}"
    return base


def resolve_unique_folder_name(
    base_folder: str,
    existing_folders: set[str],
) -> str:
    """Append `-2`, `-3`, ... if `base_folder` already exists in the target month bucket."""
    if base_folder not in existing_folders:
        return base_folder
    idx = 2
    while f"{base_folder}-{idx}" in existing_folders:
        idx += 1
    return f"{base_folder}-{idx}"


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
    budget = min(MAX_SLUG_LENGTH, STORAGE_KEY_MAX_LENGTH - len(prefix) - len(suffix))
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


def build_product_folder_relpath(
    *,
    product_code: str,
    slug: str,
    folder_date: date | datetime | str,
    month_overflow_count: int = 0,
    collision_index: int = 0,
) -> str:
    """Return `products/<yyyy-mm[-NN]>/<code--slug--yyyy-mm-dd>`."""
    bucket = month_bucket_dir(folder_date, month_overflow_count)
    folder = product_folder_name(product_code, slug, folder_date, collision_index)
    return f"products/{bucket}/{folder}"


def build_product_original_key(
    product_public_id: str,
    slug: str,
    seq: int,
    ext: str,
    *,
    product_code: str | None = None,
    folder_date: date | datetime | str | None = None,
    folder_relpath: str | None = None,
    month_overflow_count: int = 0,
    collision_index: int = 0,
) -> str:
    pid = _clean_public_id(product_public_id)
    seq_tok = _validate_seq(seq)
    clean_ext = normalize_ext(ext)
    if folder_relpath:
        base = folder_relpath.strip("/").lower()
    else:
        code = extract_product_code(product_code, slug, pid)
        day = normalize_folder_date(folder_date)
        base = build_product_folder_relpath(
            product_code=code,
            slug=slug,
            folder_date=day,
            month_overflow_count=month_overflow_count,
            collision_index=collision_index,
        )
    prefix = f"{base}/original/"
    suffix = f"-{seq_tok}.{clean_ext}"
    return _fit_slug_for_key(prefix, slug, suffix)


def build_product_derived_key(
    product_public_id: str,
    slug: str,
    seq: int,
    width_or_label: int | str,
    ext: str,
    *,
    product_code: str | None = None,
    folder_date: date | datetime | str | None = None,
    folder_relpath: str | None = None,
    month_overflow_count: int = 0,
    collision_index: int = 0,
) -> str:
    pid = _clean_public_id(product_public_id)
    seq_tok = _validate_seq(seq)
    var_tok = _format_variant_suffix(width_or_label)
    clean_ext = normalize_ext(ext)
    if folder_relpath:
        base = folder_relpath.strip("/").lower()
    else:
        code = extract_product_code(product_code, slug, pid)
        day = normalize_folder_date(folder_date)
        base = build_product_folder_relpath(
            product_code=code,
            slug=slug,
            folder_date=day,
            month_overflow_count=month_overflow_count,
            collision_index=collision_index,
        )
    prefix = f"{base}/derived/"
    suffix = f"-{seq_tok}-{var_tok}.{clean_ext}"
    return _fit_slug_for_key(prefix, slug, suffix)


def build_video_key(
    video_public_id: str,
    slug: str,
    seq: int,
    variant: str,
    ext: str,
    *,
    product_code: str | None = None,
    folder_date: date | datetime | str | None = None,
    month_overflow_count: int = 0,
) -> str:
    vid = _clean_public_id(video_public_id)
    seq_tok = _validate_seq(seq)
    var_tok = slugify_segment(variant, max_len=20)
    clean_ext = normalize_ext(ext)
    code = extract_product_code(product_code, slug, vid)
    day = normalize_folder_date(folder_date)
    bucket = month_bucket_dir(day, month_overflow_count)
    folder = product_folder_name(code, slug, day)
    prefix = f"videos/{bucket}/{folder}/"
    suffix = f"-{seq_tok}-{var_tok}.{clean_ext}"
    return _fit_slug_for_key(prefix, slug, suffix)


def build_scoped_key(
    scope: str,
    slug: str,
    seq: int,
    width_or_label: int | str | None,
    ext: str,
    *,
    folder_date: date | datetime | str | None = None,
) -> str:
    """Build a readable key under `collections/`, `guides/`, or `site/`."""
    clean_scope = scope.strip().lower()
    if clean_scope not in {"collections", "guides", "site"}:
        raise ValueError(f"Unsupported scoped media directory: {scope!r}")
    seq_tok = _validate_seq(seq)
    clean_ext = normalize_ext(ext)
    day = normalize_folder_date(folder_date)
    if clean_scope == "site":
        bucket = day[:7]
        prefix = f"site/{bucket}/"
    else:
        safe_slug = slugify_segment(slug, max_len=MAX_SLUG_LENGTH)
        prefix = f"{clean_scope}/{safe_slug}--{day}/"
    if width_or_label is None:
        suffix = f"-{seq_tok}.{clean_ext}"
    else:
        suffix = f"-{seq_tok}-{_format_variant_suffix(width_or_label)}.{clean_ext}"
    return _fit_slug_for_key(prefix, slug, suffix)


def build_document_key(
    slug: str,
    ext: str = "pdf",
    *,
    doc_id: str | None = None,
    folder_date: date | datetime | str | None = None,
) -> str:
    clean_ext = normalize_ext(ext)
    day = normalize_folder_date(folder_date)
    bucket = day[:7]
    name_clean = slugify_segment(slug, max_len=MAX_SLUG_LENGTH)
    id_clean = slugify_segment(doc_id or "doc", max_len=32)
    return validate_storage_key(f"documents/{bucket}/{name_clean}--{id_clean}--{day}.{clean_ext}")


def is_valid_readable_key(key: str) -> bool:
    """Verify a storage_key matches the PROMPT.md 1.15 readable folder naming rules."""
    parts = key.split("/")
    if not parts or parts[0] not in ALLOWED_TOP_LEVEL_DIRS:
        return False
    top = parts[0]
    if top == "products":
        return (
            len(parts) == 5
            and bool(_MONTH_BUCKET_RE.match(parts[1]))
            and bool(_ENTITY_FOLDER_RE.match(parts[2]))
            and parts[3] in {"original", "derived"}
            and bool(_FILE_RE.match(parts[4]))
        )
    if top in {"collections", "guides"}:
        return (
            len(parts) == 3
            and bool(_SIMPLE_DATED_FOLDER_RE.match(parts[1]))
            and bool(_FILE_RE.match(parts[2]))
        )
    if top == "site":
        return (
            len(parts) == 3
            and bool(_MONTH_BUCKET_RE.match(parts[1]))
            and bool(_FILE_RE.match(parts[2]))
        )
    if top == "videos":
        return (
            len(parts) == 4
            and bool(_MONTH_BUCKET_RE.match(parts[1]))
            and bool(_ENTITY_FOLDER_RE.match(parts[2]))
            and bool(_FILE_RE.match(parts[3]))
        )
    if top == "documents":
        return (
            len(parts) == 3
            and bool(_MONTH_BUCKET_RE.match(parts[1]))
            and bool(_DOC_FILE_RE.match(parts[2]))
        )
    return top in {"import", "tmp"}
