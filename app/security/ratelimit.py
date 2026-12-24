"""Per-user token-bucket rate limits (OWASP API4, LLM10).

In MOCK this is in memory and per process. In AWS, API Gateway throttling sits in front of it.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass


@dataclass
class _Bucket:
    tokens: float
    updated: float


class RateLimiter:
    def __init__(self) -> None:
        self._b: dict[tuple[str, str], _Bucket] = {}
        self._lock = threading.Lock()

    def allow(self, who: str, name: str, per_period: int, period_s: float) -> bool:
        now = time.monotonic()
        rate = per_period / period_s
        with self._lock:
            b = self._b.get((who, name))
            if b is None:
                b = self._b[(who, name)] = _Bucket(tokens=float(per_period), updated=now)
            b.tokens = min(float(per_period), b.tokens + (now - b.updated) * rate)
            b.updated = now
            if b.tokens >= 1:
                b.tokens -= 1
                return True
            return False

    def reset(self) -> None:
        with self._lock:
            self._b.clear()
