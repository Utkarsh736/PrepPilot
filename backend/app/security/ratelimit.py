"""Per-IP token-bucket rate limiting.

Buckets are process-local and keyed by scope + client IP: they reset on
restart and are not shared between instances, which suits the supported
single-instance deployment (see the Deployment section of the README).
``X-Forwarded-For`` is only honored when ``TRUST_PROXY=true``, and then the
client is taken ``TRUSTED_PROXY_HOPS`` entries from the end of the chain —
earlier entries may be client-supplied spoofing. Every rejected request is
counted in the metrics registry.
"""

from __future__ import annotations

import ipaddress
import math
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app import observability
from app.config import rate_limits, trust_proxy, trusted_proxy_hops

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


class DailyGuestBudget:
    """Process-local per-IP daily counter for server-funded chat turns.

    This is the deployment-wide backstop behind the per-session guest cap:
    rotating to a fresh session does not reset it. It resets on restart and
    is not shared between instances (like the token buckets above), so it is
    a guardrail for the supported single-instance deployment, not a durable
    quota across a fleet — see the Deployment section of the README.
    """

    def __init__(self) -> None:
        self._counts: dict[tuple[str, str], int] = {}
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            self._counts.clear()

    def _prune_locked(self, today: str) -> None:
        for key in [key for key in self._counts if key[0] != today]:
            self._counts.pop(key, None)

    @staticmethod
    def _day_start(now: datetime) -> datetime:
        return now.replace(hour=0, minute=0, second=0, microsecond=0)

    def peek(self, key: str, limit: int, now: datetime | None = None) -> tuple[bool, int, float]:
        """(allowed, remaining, retry_after_seconds) without consuming."""
        moment = now or datetime.now(UTC)
        day = moment.date().isoformat()
        with self._lock:
            self._prune_locked(day)
            used = self._counts.get((day, key), 0)
        if limit <= 0 or used < limit:
            return True, max(0, limit - used), 0.0
        retry = (self._day_start(moment) + timedelta(days=1) - moment).total_seconds()
        return False, 0, max(1.0, retry)

    def record(self, key: str, now: datetime | None = None) -> None:
        moment = now or datetime.now(UTC)
        day = moment.date().isoformat()
        with self._lock:
            self._prune_locked(day)
            self._counts[(day, key)] = self._counts.get((day, key), 0) + 1


#: Shared budget consulted by the chat endpoint for non-BYOK turns.
guest_ip_budget = DailyGuestBudget()


def client_ip(request: Request) -> str:
    """Identify the originating client for rate-limit buckets.

    Without ``TRUST_PROXY`` the direct peer address is used (behind a proxy
    that means every visitor shares the proxy's bucket). With it, the client
    is the ``X-Forwarded-For`` entry just before the last
    ``TRUSTED_PROXY_HOPS`` entries: each trusted proxy appends the address it
    saw, so entries after the client are proxy addresses and entries before
    it are unverified client-supplied claims. An unparseable candidate falls
    back to the direct peer rather than trusting a spoofed string.
    """
    remote = request.client.host if request.client else "unknown"
    if not trust_proxy():
        return remote
    entries = [
        entry.strip()
        for entry in request.headers.get("x-forwarded-for", "").split(",")
        if entry.strip()
    ]
    if not entries:
        return remote
    candidate = entries[max(0, len(entries) - trusted_proxy_hops())]
    try:
        ipaddress.ip_address(candidate)
    except ValueError:
        return remote
    return candidate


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
