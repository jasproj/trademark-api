"""In-memory TTL cache."""
from __future__ import annotations
import asyncio, time
from typing import Any

class TTLCache:
    def __init__(self, default_ttl: int = 86400, max_entries: int = 20000):
        self._store: dict[str, tuple[float, Any]] = {}
        self._ttl = default_ttl
        self._max = max_entries
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> Any | None:
        async with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if time.monotonic() > expires_at:
                self._store.pop(key, None)
                return None
            return value

    async def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        async with self._lock:
            now = time.monotonic()
            expired = [k for k, (exp, _) in self._store.items() if now > exp]
            for k in expired:
                self._store.pop(k, None)
            if len(self._store) >= self._max:
                sorted_items = sorted(self._store.items(), key=lambda x: x[1][0])
                for k, _ in sorted_items[:max(1, self._max // 5)]:
                    self._store.pop(k, None)
            self._store[key] = (time.monotonic() + (ttl if ttl is not None else self._ttl), value)

    @property
    def size(self) -> int:
        return len(self._store)

cache = TTLCache()
