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
    """Comma-separated origins, or * for allow-all (dev default)."""
    raw = (raw or "").strip()
    if not raw or raw == "*":
        return ["*"]
    return [o.strip() for o in raw.split(",") if o.strip()]


def cors_origins() -> list[str]:
    return _parse_cors_origins(_env("CORS_ORIGINS", "*"))


def max_upload_bytes() -> int:
    raw = _env("MAX_UPLOAD_BYTES")
    if not raw:
        return 8 * 1024 * 1024  # 8 MB default
    try:
        return max(1024, int(raw))
    except ValueError:
        return 8 * 1024 * 1024


ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".markdown"}
