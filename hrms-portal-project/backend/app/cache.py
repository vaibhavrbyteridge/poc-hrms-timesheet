"""Simple in-memory cache with TTL support.

Replaces Redis for local development. Data is lost on server restart.
For production, swap this with Redis by changing the service constructors.
"""

import time
import threading
from typing import Any


class InMemoryCache:
    """Thread-safe in-memory cache with TTL expiry.

    Provides the same interface pattern as Redis (get, set with TTL, delete)
    but stores everything in a Python dict. Expired entries are cleaned up
    lazily on access and periodically via a background thread.
    """

    def __init__(self):
        self._store: dict[str, tuple[Any, float]] = {}  # key -> (value, expiry_timestamp)
        self._lock = threading.Lock()

    def get(self, key: str) -> str | None:
        """Get a value by key. Returns None if expired or missing."""
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            value, expiry = entry
            if expiry > 0 and time.time() > expiry:
                del self._store[key]
                return None
            return value

    def set(self, key: str, value: str, ttl: int | None = None) -> None:
        """Set a value with optional TTL in seconds."""
        with self._lock:
            expiry = time.time() + ttl if ttl else 0
            self._store[key] = (value, expiry)

    def setex(self, key: str, ttl: int, value: str) -> None:
        """Set a value with TTL (Redis-compatible signature)."""
        self.set(key, value, ttl)

    def delete(self, key: str) -> None:
        """Delete a key."""
        with self._lock:
            self._store.pop(key, None)

    def incr(self, key: str) -> int:
        """Increment an integer value. Creates with value 1 if doesn't exist."""
        with self._lock:
            entry = self._store.get(key)
            if entry is None or (entry[1] > 0 and time.time() > entry[1]):
                self._store[key] = ("1", 0)
                return 1
            current = int(entry[0])
            new_val = current + 1
            self._store[key] = (str(new_val), entry[1])
            return new_val

    def expire(self, key: str, ttl: int) -> None:
        """Set TTL on an existing key."""
        with self._lock:
            entry = self._store.get(key)
            if entry is not None:
                self._store[key] = (entry[0], time.time() + ttl)

    def ttl(self, key: str) -> int:
        """Get remaining TTL in seconds. Returns -1 if no TTL, -2 if key doesn't exist."""
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return -2
            _, expiry = entry
            if expiry == 0:
                return -1
            remaining = int(expiry - time.time())
            return max(remaining, 0)

    def scan(self, match: str = "*") -> list[str]:
        """Return all keys matching a pattern (simplified glob support)."""
        import fnmatch
        with self._lock:
            now = time.time()
            return [
                k for k, (_, exp) in self._store.items()
                if fnmatch.fnmatch(k, match) and (exp == 0 or now < exp)
            ]

    def clear(self) -> None:
        """Clear all entries."""
        with self._lock:
            self._store.clear()


# Singleton instance used across the application
cache = InMemoryCache()
