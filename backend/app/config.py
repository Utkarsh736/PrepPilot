"""Application configuration — loads `.env` and exposes provider settings."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

# ---------------------------------------------------------------------
# Env access helpers
# ---------------------------------------------------------------------


def _env(key: str, default: str = "") -> str:
    return (os.getenv(key) or default).strip()


def _bool(key: str, default: bool = False) -> bool:
    val = _env(key).lower()
    if not val:
        return default
    return val in ("1", "true", "yes", "on")


# ---------------------------------------------------------------------
# Provider registry
# ---------------------------------------------------------------------


@dataclass
class ProviderInfo:
    """A single switchable LLM provider."""

    id: str
    label: str
    env_key: str
    model: str
    note: str
    available: bool = False


def _providers() -> dict[str, ProviderInfo]:
    gemini_key = _env("GOOGLE_API_KEY")
    groq_key = _env("GROQ_API_KEY")
    openrouter_key = _env("OPENROUTER_API_KEY")

    return {
        "gemini": ProviderInfo(
            id="gemini",
            label="Google Gemini",
            env_key="GOOGLE_API_KEY",
            model=_env("GEMINI_MODEL", "gemini-2.5-flash"),
            note="Recommended — free tier; also powers embeddings when available",
            available=bool(gemini_key),
        ),
        "groq": ProviderInfo(
            id="groq",
            label="Groq",
            env_key="GROQ_API_KEY",
            model=_env("GROQ_MODEL", "openai/gpt-oss-20b"),
            note="Free tier (gpt-oss / Qwen) — very fast LPU inference",
            available=bool(groq_key),
        ),
        "openrouter": ProviderInfo(
            id="openrouter",
            label="OpenRouter",
            env_key="OPENROUTER_API_KEY",
            model=_env("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free"),
            note="Gateway to many free models (`:free` suffix)",
            available=bool(openrouter_key),
        ),
    }


@dataclass
class Settings:
    """Central settings object, computed once at import time."""

    default_provider: str
    temperature: float
    rag_top_k: int
    data_dir: Path
    app_env: str
    log_format: str
    embedding_provider: str
    embedding_prewarm: str
    embedding_ready_required: bool
    providers: dict[str, ProviderInfo] = field(default_factory=_providers)

    @property
    def active_provider(self) -> str:
        """The provider actually used when none is requested explicitly.

        Falls back through the default provider (if its key exists) to any
        provider with a key, and finally to `demo` when the environment has
        no API keys at all.
        """
        default = self.default_provider
        # An explicit demo default always wins, even when keys are present.
        if default == "demo":
            return "demo"
        if default in self.providers and self.providers[default].available:
            return default
        for pid, info in self.providers.items():
            if info.available:
                return pid
        return "demo"

    @property
    def any_key_configured(self) -> bool:
        return any(p.available for p in self.providers.values())

    @property
    def google_key(self) -> str:
        return _env("GOOGLE_API_KEY")

    @property
    def groq_key(self) -> str:
        return _env("GROQ_API_KEY")

    @property
    def openrouter_key(self) -> str:
        return _env("OPENROUTER_API_KEY")


settings = Settings(
    default_provider=_env("MODEL_PROVIDER", "gemini").lower(),
    temperature=float(_env("LLM_TEMPERATURE", "0.7")),
    rag_top_k=int(_env("RAG_TOP_K", "8")),
    data_dir=Path(_env("DATA_DIR", str(BACKEND_DIR / "data"))).resolve(),
    app_env=_env("APP_ENV", "development").lower(),
    log_format=_env("LOG_FORMAT", "text").lower(),
    embedding_provider=_env("EMBEDDING_PROVIDER", "gemini").lower(),
    embedding_prewarm=_env("EMBEDDING_PREWARM", "auto").lower(),
    embedding_ready_required=_bool("EMBEDDING_READY_REQUIRED", False),
)

settings.data_dir.mkdir(parents=True, exist_ok=True)

# Doc types accepted by the knowledge base
DOC_TYPES = ("resume", "job_description", "work_experience", "education", "other")

# Interview types supported by the coach agents
INTERVIEW_TYPES = ("hr", "technical", "coding", "culture_fit")


def _parse_cors_origins(raw: str) -> list[str]:
    """Comma-separated origins (``*`` is handled by :func:`cors_origins`)."""
    return [o.strip() for o in (raw or "").split(",") if o.strip()]


def cors_origins() -> list[str]:
    """Allowed browser origins.

    Development defaults to the local Next.js origins. Production must name
    its origins explicitly and may never combine ``*`` with credentials.
    """
    raw = _env("CORS_ORIGINS")
    origins = _parse_cors_origins(raw)
    if settings.app_env == "production":
        if not origins:
            raise RuntimeError(
                "CORS_ORIGINS must be set explicitly when APP_ENV=production"
            )
        if "*" in origins:
            raise RuntimeError("CORS_ORIGINS may not contain '*' in production")
        return origins
    if not origins:
        return ["http://localhost:3000", "http://127.0.0.1:3000"]
    if "*" in origins:
        return ["*"]
    return origins


def session_cookie_samesite() -> str:
    """``SameSite`` attribute for the ``pp_session`` cookie: lax|strict|none.

    The deployed topology is a Vercel frontend on one host calling a
    separately hosted FastAPI backend on another — a *cross-site* fetch.
    Browsers withhold ``Lax`` cookies from cross-site requests (``Lax`` only
    rides along on same-site requests and top-level GET navigations), so a
    production default of ``lax`` would fail every session-authenticated
    call with 401 even when CORS allows the origin and the client sends
    ``credentials: "include"``. Production therefore defaults to ``none``;
    development keeps ``lax`` (localhost:3000 → localhost:8000 is same-site,
    so the cookie still flows, with CSRF protection intact). Set
    ``SESSION_COOKIE_SAMESITE=lax`` explicitly for a same-origin production
    deployment (frontend and API behind one host) to restore that protection.
    """
    raw = _env("SESSION_COOKIE_SAMESITE").lower()
    if raw:
        if raw not in ("lax", "strict", "none"):
            raise RuntimeError(
                f"SESSION_COOKIE_SAMESITE must be lax, strict or none, got {raw!r}"
            )
        return raw
    return "none" if settings.app_env == "production" else "lax"


def session_cookie_secure() -> bool:
    """``Secure`` attribute for the session cookie.

    Always set in production, and forced whenever ``SameSite=None`` — browsers
    reject ``None`` cookies without ``Secure``. That implies the cross-site
    production topology needs the API on HTTPS (a ``Secure`` cookie is only
    sent over https, aside from the localhost secure-context exception).
    """
    return settings.app_env == "production" or session_cookie_samesite() == "none"


def _int_env(key: str, default: int, minimum: int = 0) -> int:
    try:
        return max(minimum, int(_env(key) or default))
    except ValueError:
        return default


def max_upload_bytes() -> int:
    return _int_env("MAX_UPLOAD_BYTES", 8 * 1024 * 1024, minimum=1024)


def max_documents_per_session() -> int:
    return _int_env("MAX_DOCUMENTS_PER_SESSION", 20, minimum=1)


def max_session_upload_bytes() -> int:
    return _int_env("MAX_SESSION_UPLOAD_BYTES", 32 * 1024 * 1024, minimum=1024)


def max_document_pages() -> int:
    """Maximum PDF pages examined during parsing (pathological-PDF guard)."""
    return _int_env("MAX_DOCUMENT_PAGES", 100, minimum=1)


def max_parsed_text_chars() -> int:
    """Maximum extracted text characters accepted from one document."""
    return _int_env("MAX_PARSED_TEXT_CHARS", 1_000_000, minimum=1024)


def max_chunks_per_document() -> int:
    """Maximum embedded chunks per document (bounds embedding work)."""
    return _int_env("MAX_CHUNKS_PER_DOCUMENT", 1000, minimum=1)


def session_retention_seconds() -> int:
    """Idle lifetime of a stored session before the retention sweep deletes
    it (session JSON + Chroma collection). ``0`` disables the sweep."""
    return _int_env("SESSION_RETENTION_DAYS", 7, minimum=0) * 24 * 3600


def retention_cleanup_interval_seconds() -> int:
    return _int_env("RETENTION_CLEANUP_INTERVAL_SECONDS", 3600, minimum=60)


def guest_chat_limit() -> int:
    """Free chat turns per session before a guest must supply their own key."""
    return _int_env("GUEST_CHAT_LIMIT", 30, minimum=1)


def guest_chat_ip_daily_limit() -> int:
    """Server-funded chat turns per client IP per UTC day. Zero disables.

    The per-session guest cap alone is trivially rotated (start a new
    session, get a fresh allowance), so when the deployment pays for the
    provider calls, each IP also gets a daily budget shared across all its
    sessions. Bring-your-own-key turns are exempt — the visitor's provider
    pays for those — but still subject to the per-minute IP rate limits.
    """
    return _int_env("GUEST_CHAT_IP_DAILY_LIMIT", 100, minimum=0)


def production_storage_warning() -> str | None:
    """Warn that production persistence is a single local directory.

    Sessions and Chroma live under ``DATA_DIR`` on local disk. That is the
    supported deployment shape for one instance with a persistent volume;
    on ephemeral hosts (e.g. Render's free plan) the data resets on
    restart/redeploy, and multiple instances would each see only their own
    slice. Surfaced at startup so the choice is never silent.
    """
    if settings.app_env != "production":
        return None
    return (
        f"sessions/Chroma persist to local disk at {settings.data_dir} — on an "
        "ephemeral instance that data resets on restart/redeploy. Mount a "
        "persistent volume there, and run a single instance: rate-limit and "
        "guest-budget counters are process-local and storage is not shared "
        "between instances."
    )


def trust_proxy() -> bool:
    return _bool("TRUST_PROXY", False)


def trusted_proxy_hops() -> int:
    """Number of trusted proxies between the internet and this app.

    Only used when ``TRUST_PROXY=true``. Each proxy appends the address it
    received the connection from to ``X-Forwarded-For``, so the real client
    is the entry just before the last ``hops`` entries — anything earlier
    may be client-supplied spoofing. ``1`` matches hosts with a single
    proxy layer (e.g. Render); count every trusted hop on other hosts.
    """
    return _int_env("TRUSTED_PROXY_HOPS", 1, minimum=1)


def rate_limits() -> dict[str, int]:
    """Requests per minute per client IP. Zero disables a bucket."""
    return {
        "global": _int_env("RATE_LIMIT_GLOBAL_PER_MIN", 240),
        "chat": _int_env("RATE_LIMIT_CHAT_PER_MIN", 30),
        "upload": _int_env("RATE_LIMIT_UPLOAD_PER_MIN", 10),
        "session": _int_env("RATE_LIMIT_SESSION_PER_MIN", 10),
        "window_seconds": 60,
    }


ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".markdown"}
