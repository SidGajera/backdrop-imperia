import time

from app.core.cache import InMemoryCache
from app.core.rate_limit import InMemoryRateLimiter


def test_in_memory_rate_limiter_enforces_window() -> None:
    limiter = InMemoryRateLimiter()

    first = limiter.check("ip:1", limit=2, window_seconds=60)
    second = limiter.check("ip:1", limit=2, window_seconds=60)
    third = limiter.check("ip:1", limit=2, window_seconds=60)
    other = limiter.check("ip:2", limit=2, window_seconds=60)

    assert first.allowed is True
    assert first.remaining == 1
    assert second.allowed is True
    assert second.remaining == 0
    assert third.allowed is False
    assert third.retry_after_seconds >= 1
    assert other.allowed is True

    limiter.reset("ip:1")
    after_reset = limiter.check("ip:1", limit=2, window_seconds=60)
    assert after_reset.allowed is True


def test_in_memory_cache_ttl_and_delete() -> None:
    cache = InMemoryCache()
    assert cache.get("missing") is None

    cache.set("k1", "v1", ttl_seconds=10)
    assert cache.get("k1") == "v1"

    cache.delete("k1")
    assert cache.get("k1") is None

    cache.set("short", "val", ttl_seconds=1)
    assert cache.get("short") == "val"
    time.sleep(1.05)
    assert cache.get("short") is None

    cache.set("a", "1", ttl_seconds=10)
    cache.clear()
    assert cache.get("a") is None
