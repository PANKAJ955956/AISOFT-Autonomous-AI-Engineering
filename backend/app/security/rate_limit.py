"""Sliding-window rate limiter with Redis support and in-memory fallback."""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.config import get_settings


class RateLimiter:
    """Simple per-client sliding window rate limiter."""

    def __init__(self, requests_per_minute: int = 180) -> None:
        self.requests_per_minute = requests_per_minute
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, client_key: str) -> None:
        now = time.monotonic()
        window_start = now - 60.0
        bucket = self._buckets[client_key]
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= self.requests_per_minute:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please retry shortly.",
            )
        bucket.append(now)


_rate_limiter = RateLimiter(get_settings().rate_limit_requests_per_minute)


async def enforce_rate_limit(request: Request) -> None:
    """FastAPI dependency enforcing per-IP request rate limits."""
    client_host = request.client.host if request.client else "unknown"
    _rate_limiter.check(client_host)
