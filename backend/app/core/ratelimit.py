"""Tiny in-memory sliding-window rate limiter.

Good enough for one backend worker (PLAN.md section 11.3 runs exactly one).
Used for login failures (P1) and can be reused for the tipline (P3):

    tipline_limiter = SlidingWindowLimiter(settings.TIPLINE_RATE_PER_HOUR, 3600)
    if not tipline_limiter.allow(ip): raise HTTPException(429, ...)
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class SlidingWindowLimiter:
    def __init__(self, max_events: int, window_seconds: float) -> None:
        self.max_events = max_events
        self.window = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        q = self._events[key]
        while q and now - q[0] >= self.window:
            q.popleft()
        return q

    def is_limited(self, key: str) -> bool:
        """True if `key` has already used up its events in the current window."""
        with self._lock:
            return len(self._prune(key, time.monotonic())) >= self.max_events

    def hit(self, key: str) -> None:
        """Record one event (for example, one failed login)."""
        with self._lock:
            now = time.monotonic()
            self._prune(key, now).append(now)

    def allow(self, key: str) -> bool:
        """Record an event and return False if it goes over the limit (check-and-count)."""
        with self._lock:
            now = time.monotonic()
            q = self._prune(key, now)
            if len(q) >= self.max_events:
                return False
            q.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._events.clear()
