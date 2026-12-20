"""Strict storage_key validator shared by API, migrations, and media scripts.

Rules (PROMPT.md section 1.5):
- lowercase only
- allowed characters: a-z, 0-9, -, _, ., and /
- no spaces, no "..", no leading slash, no backslashes
- max 255 chars
- never contains a domain, protocol, or port
"""

from __future__ import annotations

import re

STORAGE_KEY_MAX_LENGTH = 255
_ALLOWED_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9._/-]*$")
_HAS_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.-]*:")


def validate_storage_key(raw_key: str) -> str:
    """Validate and return a clean relative storage_key; raise ValueError on violation."""
    if not isinstance(raw_key, str):
        raise ValueError("storage_key must be a string.")
    if raw_key != raw_key.strip():
        raise ValueError(f"storage_key must not have leading/trailing whitespace: {raw_key!r}")
    if not raw_key:
        raise ValueError("storage_key must not be empty.")
    if len(raw_key) > STORAGE_KEY_MAX_LENGTH:
        raise ValueError(
            f"storage_key exceeds max length of {STORAGE_KEY_MAX_LENGTH} chars: {len(raw_key)}"
        )
    if raw_key.startswith("/"):
        raise ValueError(f"storage_key must not start with '/': {raw_key!r}")
    if "\\" in raw_key or " " in raw_key:
        raise ValueError(f"storage_key must not contain spaces or backslashes: {raw_key!r}")
    if _HAS_SCHEME_RE.match(raw_key.lower()) or "://" in raw_key:
        raise ValueError(f"storage_key must not contain a protocol/scheme: {raw_key!r}")
    if ":" in raw_key:
        raise ValueError(f"storage_key must not contain ':' or port numbers: {raw_key!r}")
    if raw_key != raw_key.lower():
        raise ValueError(f"storage_key must be lowercase: {raw_key!r}")
    if ".." in raw_key.split("/"):
        raise ValueError(f"storage_key must not contain '..' segments: {raw_key!r}")
    if "//" in raw_key:
        raise ValueError(f"storage_key must not contain '//': {raw_key!r}")
    if not _ALLOWED_KEY_RE.match(raw_key):
        raise ValueError(
            f"storage_key contains invalid characters (allowed: a-z 0-9 - _ . /): {raw_key!r}"
        )
    return raw_key
