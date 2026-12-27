"""Thread-safe bounded TTL cache used by backend service objects."""
from __future__ import annotations

import threading
import time
from collections import OrderedDict
from typing import Any


class TTLCache:
    def __init__(self, *, default_ttl: float = 60.0,
                 max_entries: int = 128) -> None:
        self.default_ttl = max(0.0, float(default_ttl))
        self.max_entries = max(1, int(max_entries))
        self._items: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._lock = threading.RLock()

    def get(self, key: str, default=None):
        now = time.monotonic()
        with self._lock:
            item = self._items.get(str(key))
            if item is None:
                return default
            expires_at, value = item
            if expires_at <= now:
                self._items.pop(str(key), None)
                return default
            self._items.move_to_end(str(key))
            return value

    def set(self, key: str, value: Any, *, ttl: float | None = None) -> None:
        lifetime = self.default_ttl if ttl is None else max(0.0, float(ttl))
        cache_key = str(key)
        with self._lock:
            if lifetime <= 0:
                self._items.pop(cache_key, None)
                return
            self._items[cache_key] = (time.monotonic() + lifetime, value)
            self._items.move_to_end(cache_key)
            while len(self._items) > self.max_entries:
                self._items.popitem(last=False)

    def invalidate(self, key: str) -> bool:
        with self._lock:
            return self._items.pop(str(key), None) is not None

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

    def __len__(self) -> int:
        now = time.monotonic()
        with self._lock:
            expired = [key for key, (deadline, _value) in self._items.items()
                       if deadline <= now]
            for key in expired:
                self._items.pop(key, None)
            return len(self._items)
