"""Process-local metrics and operational helpers.

The backend is intentionally dependency-light: a small in-memory registry is
enough to expose useful counters through ``/api/metrics`` without adding a
Prometheus stack. Counters reset when the process restarts.

This module is also the home for request IDs, structured request logging and
LLM usage accounting. Import it from the API layer and the agent nodes.
"""

from __future__ import annotations

import contextvars
import hashlib
import json
import logging
import math
import re
import threading
import time
import uuid
from collections import Counter, deque
from datetime import UTC, datetime

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.config import settings

_STARTED_AT = time.time()
_LOCK = threading.Lock()
_REQUEST_ID: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")

_REQUEST_TOTAL = 0
_STATUS_COUNTS: Counter[str] = Counter()
_ROUTE_COUNTS: Counter[str] = Counter()
_RATE_LIMITED: Counter[str] = Counter()
_LATENCIES: deque[float] = deque(maxlen=2000)
_LATENCY_SUM = 0.0
_LATENCY_MAX = 0.0

_PROVIDER_CALLS: Counter[str] = Counter()
_PROVIDER_FAILURES: Counter[str] = Counter()
_INPUT_TOKENS: Counter[str] = Counter()
_OUTPUT_TOKENS: Counter[str] = Counter()
_COSTS: Counter[str] = Counter()
_FALLBACKS: Counter[str] = Counter()

# Approximate USD per 1K tokens. Free-tier providers are deliberately 0.
_MODEL_PRICES: dict[str, tuple[float, float]] = {
    "gemini-2.5-flash": (0.0, 0.0),
    "gemini-2.5-pro": (0.0, 0.0),
    "gpt-oss-20b": (0.0, 0.0),
    "gpt-oss-120b": (0.0, 0.0),
    "llama-3.3-70b": (0.0, 0.0),
    "default": (0.0, 0.0),
}


def _price_for(model: str) -> tuple[float, float]:
    model = (model or "").lower()
    for name, price in _MODEL_PRICES.items():
        if name != "default" and name in model:
            return price
    return _MODEL_PRICES["default"]


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    inp, out = _price_for(model)
    return (input_tokens / 1000.0) * inp + (output_tokens / 1000.0) * out


def _normalize_route(method: str, path: str) -> str:
    """Collapse ids so counters stay bounded (``/api/sessions/{sid}``)."""
    parts = [p for p in path.split("/") if p]
    if len(parts) >= 3 and parts[0] == "api" and parts[1] == "sessions":
        parts[2] = "{sid}"
    if len(parts) >= 3 and parts[0] == "api" and parts[1] == "documents":
        if len(parts) == 3:
            # /api/documents/upload and /api/documents/text are fixed routes.
            if parts[2] not in ("upload", "text"):
                parts[2] = "{sid}"
        else:
            parts[2] = "{sid}"
            parts[3] = "{doc_id}"
    return f"{method.upper()} /" + "/".join(parts)


def record_request(method: str, path: str, status: int, latency_ms: float) -> None:
    global _REQUEST_TOTAL, _LATENCY_SUM, _LATENCY_MAX
    key = _normalize_route(method, path)
    with _LOCK:
        _REQUEST_TOTAL += 1
        _STATUS_COUNTS[str(status)] += 1
        _ROUTE_COUNTS[key] += 1
        _LATENCY_SUM += latency_ms
        _LATENCY_MAX = max(_LATENCY_MAX, latency_ms)
        _LATENCIES.append(latency_ms)


def record_rate_limit(scope: str) -> None:
    with _LOCK:
        _RATE_LIMITED[scope] += 1


def record_provider_call(
    provider: str,
    model: str = "",
    *,
    success: bool = True,
    input_tokens: int = 0,
    output_tokens: int = 0,
) -> None:
    key = provider or "unknown"
    with _LOCK:
        _PROVIDER_CALLS[key] += 1
        if not success:
            _PROVIDER_FAILURES[key] += 1
        if input_tokens:
            _INPUT_TOKENS[key] += int(input_tokens)
        if output_tokens:
            _OUTPUT_TOKENS[key] += int(output_tokens)
        if input_tokens or output_tokens:
            _COSTS[key] += estimate_cost(model, int(input_tokens), int(output_tokens))


def record_fallback(reason: str) -> None:
    key = (reason or "unknown")[:200]
    with _LOCK:
        _FALLBACKS[key] += 1


def extract_usage(message) -> tuple[int, int]:
    """Read token usage from a LangChain AIMessage (best effort)."""
    usage = getattr(message, "usage_metadata", None) or {}
    if usage:
        return (
            int(usage.get("input_tokens") or usage.get("prompt_tokens") or 0),
            int(usage.get("output_tokens") or usage.get("completion_tokens") or 0),
        )
    meta = getattr(message, "response_metadata", None) or {}
    token_usage = meta.get("token_usage") or meta.get("usage") or {}
    if token_usage:
        return (
            int(token_usage.get("prompt_tokens") or token_usage.get("input_tokens") or 0),
            int(token_usage.get("completion_tokens") or token_usage.get("output_tokens") or 0),
        )
    return 0, 0


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    index = min(len(values) - 1, max(0, math.ceil(pct * len(values)) - 1))
    return sorted(values)[index]


def snapshot() -> dict:
    with _LOCK:
        latencies = list(_LATENCIES)
        latency_count = len(latencies)
        return {
            "uptime_s": round(time.time() - _STARTED_AT, 1),
            "requests": {
                "total": _REQUEST_TOTAL,
                "by_status": dict(_STATUS_COUNTS),
                "by_route": dict(_ROUTE_COUNTS),
                "rate_limited": dict(_RATE_LIMITED),
            },
            "latency_ms": {
                "count": latency_count,
                "avg": round(_LATENCY_SUM / latency_count, 1) if latency_count else 0.0,
                "p50": round(_percentile(latencies, 0.50), 1),
                "p95": round(_percentile(latencies, 0.95), 1),
                "max": round(_LATENCY_MAX, 1),
            },
            "providers": {
                provider: {
                    "calls": _PROVIDER_CALLS[provider],
                    "failures": _PROVIDER_FAILURES[provider],
                    "input_tokens": _INPUT_TOKENS[provider],
                    "output_tokens": _OUTPUT_TOKENS[provider],
                    "cost_usd": round(_COSTS[provider], 6),
                }
                for provider in sorted(
                    set(_PROVIDER_CALLS)
                    | set(_PROVIDER_FAILURES)
                    | set(_INPUT_TOKENS)
                    | set(_OUTPUT_TOKENS)
                )
            },
            "fallbacks": {
                "total": sum(_FALLBACKS.values()),
                "by_reason": dict(_FALLBACKS),
            },
            "tokens": {
                "input": sum(_INPUT_TOKENS.values()),
                "output": sum(_OUTPUT_TOKENS.values()),
            },
            "cost_usd": round(sum(_COSTS.values()), 6),
        }


def reset() -> None:
    """Test helper — clear every counter."""
    global _REQUEST_TOTAL, _LATENCY_SUM, _LATENCY_MAX
    with _LOCK:
        _REQUEST_TOTAL = 0
        _STATUS_COUNTS.clear()
        _ROUTE_COUNTS.clear()
        _RATE_LIMITED.clear()
        _LATENCIES.clear()
        _LATENCY_SUM = 0.0
        _LATENCY_MAX = 0.0
        _PROVIDER_CALLS.clear()
        _PROVIDER_FAILURES.clear()
        _INPUT_TOKENS.clear()
        _OUTPUT_TOKENS.clear()
        _COSTS.clear()
        _FALLBACKS.clear()


# ---------------------------------------------------------------------------
# Request IDs + structured logging
# ---------------------------------------------------------------------------


def current_request_id() -> str:
    return _REQUEST_ID.get()


def _clean_request_id(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "", value or "")[:64]


def _session_hash(request) -> str:
    token = request.cookies.get("pp_session", "")
    if token:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()[:12]
    match = re.search(r"/api/(?:sessions|documents)/([^/?#]+)", request.url.path)
    if match:
        return hashlib.sha256(match.group(1).encode("utf-8")).hexdigest()[:12]
    return ""


class JsonLogFormatter(logging.Formatter):
    """Emit one JSON object per line, including request-scoped fields."""

    _EXTRA = (
        "request_id",
        "route",
        "status",
        "latency_ms",
        "session_hash",
        "provider",
        "fallback",
    )

    def format(self, record: logging.LogRecord) -> str:
        payload: dict = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in self._EXTRA:
            value = getattr(record, key, None)
            if value not in (None, ""):
                payload[key] = value
        if record.exc_info:
            payload["error"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging() -> None:
    handler = logging.StreamHandler()
    if settings.log_format == "json":
        handler.setFormatter(JsonLogFormatter())
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attach a request ID, time the request, log it, and record metrics."""

    async def dispatch(self, request, call_next):
        request_id = _clean_request_id(request.headers.get("x-request-id", "")) or uuid.uuid4().hex
        token = _REQUEST_ID.set(request_id)
        request.state.request_id = request_id
        started = time.perf_counter()
        try:
            try:
                response = await call_next(request)
            except Exception:
                latency = (time.perf_counter() - started) * 1000
                record_request(request.method, request.url.path, 500, latency)
                logging.getLogger("preppilot.request").exception(
                    "request failed",
                    extra={
                        "request_id": request_id,
                        "route": f"{request.method} {request.url.path}",
                        "status": 500,
                        "latency_ms": round(latency, 1),
                        "session_hash": _session_hash(request),
                    },
                )
                return JSONResponse(
                    status_code=500,
                    content={
                        "detail": "Internal server error",
                        "request_id": request_id,
                    },
                    headers={"X-Request-ID": request_id},
                )

            latency = (time.perf_counter() - started) * 1000
            record_request(request.method, request.url.path, response.status_code, latency)
            response.headers["X-Request-ID"] = request_id
            logging.getLogger("preppilot.request").info(
                "request",
                extra={
                    "request_id": request_id,
                    "route": f"{request.method} {request.url.path}",
                    "status": response.status_code,
                    "latency_ms": round(latency, 1),
                    "session_hash": _session_hash(request),
                    "provider": getattr(request.state, "provider_used", ""),
                    "fallback": getattr(request.state, "fallback_used", False),
                },
            )
            return response
        finally:
            _REQUEST_ID.reset(token)

