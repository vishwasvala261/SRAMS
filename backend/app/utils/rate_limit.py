"""Thread-safe in-memory sliding-window rate limiter for auth & public report endpoints."""

from collections import deque
import threading
import time
from typing import Deque, Dict, Tuple


class SlidingWindowRateLimiter:
    """Bounded per-key sliding-window counter with stale-bucket pruning."""

    def __init__(self, max_buckets: int = 4096) -> None:
        self._lock = threading.Lock()
        self._buckets: Dict[str, Deque[float]] = {}
        self._max_buckets = max_buckets

    def check(self, key: str, limit: int, window_seconds: int) -> Tuple[bool, int]:
        """Return `(allowed, retry_after_seconds)` for the given bucket key."""
        now = time.monotonic()
        cutoff = now - float(window_seconds)
        with self._lock:
            if len(self._buckets) >= self._max_buckets and key not in self._buckets:
                self._buckets.clear()
            dq = self._buckets.get(key)
            if dq is None:
                dq = deque()
                self._buckets[key] = dq
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= limit:
                retry_after = max(1, int(dq[0] + window_seconds - now) + 1)
                return False, retry_after
            dq.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()
