"""In-memory TTL cache supporting stale reads on upstream failure."""

from cachetools import LRUCache, TTLCache


class StaleTTLCache[K, V]:
    """Two-tier in-memory cache keeping expired values available for stale fallback."""

    def __init__(self, maxsize: int, ttl_seconds: float) -> None:
        self._fresh: TTLCache[K, V] = TTLCache(maxsize=maxsize, ttl=ttl_seconds)
        self._stale: LRUCache[K, V] = LRUCache(maxsize=maxsize)

    def get_fresh(self, key: K) -> V | None:
        """Return value only if within TTL."""
        return self._fresh.get(key)

    def get_stale(self, key: K) -> V | None:
        """Return last known value even after TTL expiration."""
        return self._stale.get(key)

    def set(self, key: K, value: V) -> None:
        """Store value in both fresh TTL and stale LRU layers."""
        self._fresh[key] = value
        self._stale[key] = value
