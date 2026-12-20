"""Zero-dependency Crockford Base32 ULID generator (26 chars, lexicographically sortable)."""

from __future__ import annotations

import os
import time

_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def _encode_base32(value: int, length: int) -> str:
    chars = ["0"] * length
    for idx in range(length - 1, -1, -1):
        chars[idx] = _CROCKFORD[value & 0x1F]
        value >>= 5
    return "".join(chars)


def generate_ulid(timestamp_ms: int | None = None) -> str:
    ts = int(time.time() * 1000) if timestamp_ms is None else int(timestamp_ms)
    ts &= (1 << 48) - 1
    rand_int = int.from_bytes(os.urandom(10), byteorder="big")
    return f"{_encode_base32(ts, 10)}{_encode_base32(rand_int, 16)}"
