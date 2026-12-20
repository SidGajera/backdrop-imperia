"""Rate limiting interface with an in-process sliding-window implementation.

Limitation:
    InMemoryRateLimiter stores counters inside a single Python process.
    When running multiple gunicorn workers or multiple servers, each process
    maintains its own counters. Swap in a Redis-backed implementation of
    RateLimiter later without changing any callers.
"""

import time
from collections import deque
from dataclasses import dataclass
from functools import lru_cache
from threading import Lock
from typing import Protocol


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    limit: int
    remaining: int
    retry_after_seconds: int


class RateLimiter(Protocol):
    def check(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        """Consume one slot for `key` within `window_seconds` and return decision."""
        ...

    def reset(self, key: str | None = None) -> None:
        """Reset counters for one key or all keys."""
        ...


class InMemoryRateLimiter:
    """Thread-safe in-process sliding-window limiter (single server process only)."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = {}
        self._lock = Lock()

    def check(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            bucket = self._buckets.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                return RateLimitDecision(
                    allowed=False,
                    limit=limit,
                    remaining=0,
                    retry_after_seconds=retry_after,
                )

            bucket.append(now)
            remaining = max(0, limit - len(bucket))
            return RateLimitDecision(
                allowed=True,
                limit=limit,
                remaining=remaining,
                retry_after_seconds=0,
            )

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._buckets.clear()
            else:
                self._buckets.pop(key, None)


@lru_cache(maxsize=1)
def get_rate_limiter() -> RateLimiter:
    return InMemoryRateLimiter()
