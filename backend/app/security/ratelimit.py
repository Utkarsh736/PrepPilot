"""Per-IP token-bucket rate limiting.

Buckets are process-local and keyed by scope + client IP. ``X-Forwarded-For``
is only honored when ``TRUST_PROXY=true`` so a direct client cannot spoof its
address. Every rejected request is counted in the metrics registry.
"""

from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app import observability
from app.config import rate_limits, trust_proxy

# Operational endpoints must stay reachable even when a client is throttled.
_SKIP_PATHS = {"/api/health", "/api/ready", "/api/metrics"}


@dataclass
class Decision:
    allowed: bool
    scope: str
    limit: int
    remaining: int
    reset_after: float
    retry_after: float = 0.0


class _TokenBucket:
    def __init__(self, capacity: int, window_seconds: float):
        self.capacity = max(1, capacity)
        self.rate = self.capacity / max(1.0, window_seconds)
        self.tokens = float(self.capacity)
        self.updated = time.monotonic()
        self.last_used = self.updated

    def consume(self) -> tuple[bool, int, float, float]:
        now = time.monotonic()
        elapsed = max(0.0, now - self.updated)
        self.updated = now
        self.last_used = now
        self.tokens = min(float(self.capacity), self.tokens + elapsed * self.rate)
        if self.tokens >= 1.0:
            self.tokens -= 1.0
            return True, int(self.tokens), 0.0, (self.capacity - self.tokens) / self.rate
        retry = max(0.001, (1.0 - self.tokens) / self.rate)
        return False, 0, retry, (self.capacity - self.tokens) / self.rate


class RateLimiter:
    def __init__(self) -> None:
        self._buckets: dict[tuple[str, str], _TokenBucket] = {}
        self._lock = threading.Lock()
        self._last_sweep = time.monotonic()

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()

    def _consume(self, scope: str, key: str, capacity: int, window: float) -> Decision | None:
        if capacity <= 0:
            return None
        with self._lock:
            self._maybe_sweep(window)
            bucket_key = (scope, key)
            bucket = self._buckets.get(bucket_key)
            if bucket is None or bucket.capacity != capacity:
                bucket = _TokenBucket(capacity, window)
                self._buckets[bucket_key] = bucket
            allowed, remaining, retry, reset_after = bucket.consume()
        return Decision(
            allowed=allowed,
            scope=scope,
            limit=capacity,
            remaining=remaining,
            reset_after=reset_after,
            retry_after=retry,
        )

    def _maybe_sweep(self, window: float) -> None:
        now = time.monotonic()
        if now - self._last_sweep < 60:
            return
        self._last_sweep = now
        stale = [key for key, bucket in self._buckets.items() if now - bucket.last_used > window * 3]
        for key in stale:
            self._buckets.pop(key, None)

    def check_request(self, request: Request) -> Decision | None:
        if request.url.path in _SKIP_PATHS:
            return None

        limits = rate_limits()
        window = float(limits["window_seconds"])
        ip = client_ip(request)

        overall = self._consume("global", ip, limits["global"], window)
        if overall is not None and not overall.allowed:
            return overall

        scope = scope_for_request(request.method, request.url.path)
        if not scope:
            return overall

        specific = self._consume(scope, f"{scope}:{ip}", limits[scope], window)
        if specific is None:
            return overall
        if not specific.allowed:
            return specific

        if overall is None:
            return specific
        # Report the stricter of the two successful buckets.
        return Decision(
            allowed=True,
            scope=specific.scope,
            limit=specific.limit,
            remaining=min(overall.remaining, specific.remaining),
            reset_after=max(overall.reset_after, specific.reset_after),
        )


def client_ip(request: Request) -> str:
    if trust_proxy():
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip() or "unknown"
    return request.client.host if request.client else "unknown"


def scope_for_request(method: str, path: str) -> str:
    method = method.upper()
    if method == "POST" and path == "/api/sessions":
        return "session"
    if method == "POST" and path == "/api/chat":
        return "chat"
    if method == "POST" and path.startswith("/api/documents/"):
        return "upload"
    return ""


limiter = RateLimiter()


def _headers(decision: Decision) -> dict[str, str]:
    headers = {
        "X-RateLimit-Limit": str(decision.limit),
        "X-RateLimit-Remaining": str(max(0, decision.remaining)),
        "X-RateLimit-Reset": str(max(0, math.ceil(decision.reset_after))),
    }
    if not decision.allowed:
        headers["Retry-After"] = str(max(1, math.ceil(decision.retry_after)))
    return headers


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        decision = limiter.check_request(request)
        if decision is not None and not decision.allowed:
            observability.record_rate_limit(decision.scope)
            return JSONResponse(
                status_code=429,
                content={
                    "detail": (
                        f"Rate limit exceeded for {decision.scope} requests. "
                        f"Retry in {max(1, math.ceil(decision.retry_after))}s."
                    ),
                    "request_id": getattr(request.state, "request_id", ""),
                },
                headers=_headers(decision),
            )

        response = await call_next(request)
        if decision is not None:
            response.headers.update(_headers(decision))
        return response
