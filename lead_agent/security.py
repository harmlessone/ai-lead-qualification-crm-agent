from __future__ import annotations

import hashlib
import hmac
import time
from collections import defaultdict, deque


def verify_signature(body: bytes, signature: str | None, secret: str) -> bool:
    if not signature or not secret or not signature.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature[7:], expected)


def hash_identifier(value: str, key: str) -> str:
    return hmac.new(key.encode(), value.strip().lower().encode(), hashlib.sha256).hexdigest()


class RateLimiter:
    def __init__(self, limit: int, window_seconds: int = 60) -> None:
        if min(limit, window_seconds) <= 0:
            raise ValueError("rate limiter values must be positive")
        self.limit = limit
        self.window_seconds = window_seconds
        self._requests: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, identity: str, now: float | None = None) -> bool:
        timestamp = time.monotonic() if now is None else now
        requests = self._requests[identity]
        while requests and timestamp - requests[0] >= self.window_seconds:
            requests.popleft()
        if len(requests) >= self.limit:
            return False
        requests.append(timestamp)
        return True
