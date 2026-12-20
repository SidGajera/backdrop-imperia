"""Caching interface with an in-process TTL implementation.

Limitation:
    InMemoryCache stores values inside a single Python process.
    When running multiple gunicorn workers or multiple servers, each process
    maintains an independent cache. Swap in a Redis-backed implementation of
    CacheBackend later without changing any callers.
"""

import time
from functools import lru_cache
from threading import Lock
from typing import Protocol


class CacheBackend(Protocol):
    def get(self, key: str) -> str | None: ...

    def set(self, key: str, value: str, ttl_seconds: int) -> None: ...

    def delete(self, key: str) -> None: ...

    def clear(self) -> None: ...


class InMemoryCache:
    """Thread-safe in-process TTL cache (single server process only)."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[str, float]] = {}
        self._lock = Lock()

    def get(self, key: str) -> str | None:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            value, expires_at = entry
            if now >= expires_at:
                self._store.pop(key, None)
                return None
            return value

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        if ttl_seconds <= 0:
            self.delete(key)
            return
        expires_at = time.monotonic() + ttl_seconds
        with self._lock:
            self._store[key] = (value, expires_at)

    def delete(self, key: str) -> None:
        with self._lock:
            self._store.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


@lru_cache(maxsize=1)
def get_cache() -> CacheBackend:
    return InMemoryCache()
