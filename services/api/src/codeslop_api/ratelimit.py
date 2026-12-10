"""A small in-memory sliding-window rate limiter.

Good enough for a single API process. A multi-instance deployment should move
this to the reverse proxy or a shared store; see docs/security.md.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from threading import Lock


class RateLimiter:
    def __init__(self, limit: int, window_seconds: float = 60.0, clock: Callable[[], float] = time.monotonic):
        self.limit = limit
        self.window = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()

    def check(self, key: str) -> float | None:
        """Record a hit. Return None if allowed, else the seconds to wait before retrying."""
        if self.limit <= 0:
            return None
        now = self._clock()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] >= self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return self.window - (now - hits[0])
            hits.append(now)
            if len(self._hits) > 10_000:  # bound memory: forget idle clients
                for idle in [k for k, v in self._hits.items() if not v or now - v[-1] >= self.window]:
                    del self._hits[idle]
            return None
