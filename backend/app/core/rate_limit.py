"""Simple in-memory rate limiting helpers."""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from threading import Lock
import time


@dataclass(slots=True)
class InMemoryRateLimiter:
    _events: dict[tuple[str, str], deque[float]] = field(default_factory=lambda: defaultdict(deque))
    _lock: Lock = field(default_factory=Lock)

    def check(self, bucket: str, key: str, limit: int, window_seconds: int) -> int | None:
        if limit <= 0 or window_seconds <= 0:
            return None

        now = time.monotonic()
        threshold = now - window_seconds
        bucket_key = (bucket, key)

        with self._lock:
            events = self._events[bucket_key]
            while events and events[0] <= threshold:
                events.popleft()
            if len(events) >= limit:
                retry_after = max(1, int(window_seconds - (now - events[0])))
                return retry_after
            events.append(now)
            return None
