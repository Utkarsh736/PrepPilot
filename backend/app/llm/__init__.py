"""LangChain chat-model factory: Gemini / Groq / OpenRouter.

Every agent node asks `get_llm(provider, temperature=...)` for a chat model.
When no API keys are configured the factory returns ``None`` and the agent
nodes fall back to deterministic demo-mode logic (see app/agents/fallbacks.py),
so the whole product stays usable without any key.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from app.config import settings

# A lightweight struct so nodes can log/echo which concrete model answered.


class LLMInfo:
    def __init__(self, provider: str, model: str, demo: bool):
        self.provider = provider
        self.model = model
        self.demo = demo

    def __repr__(self) -> str:  # pragma: no cover
        return f"LLMInfo({self.provider}:{self.model}, demo={self.demo})"


@dataclass(frozen=True)
class ProviderResolution:
    """The provider that will actually serve a request, plus why."""

    requested: str
    provider: str
    fallback_used: bool = False
    fallback_reason: str = ""
    byok: bool = False


def _default_byok_provider() -> str:
    default = settings.default_provider
    if default in settings.providers and default != "demo":
        return default
    return next(pid for pid in settings.providers if pid != "demo")


def resolve_provider_info(
    requested: str | None,
    api_key: str | None = None,
) -> ProviderResolution:
    """Map a requested provider to one that is usable, with fallback details.

    Demo Mode is an explicit user choice: it always wins, even when API keys
    happen to be configured in the environment. A client-supplied key makes
    any known provider usable even when the server has no key for it.
    """
    req = (requested or "").strip().lower()
    key = (api_key or "").strip()

    if req == "demo":
        return ProviderResolution("demo", "demo")

    if req and req != "auto":
        info = settings.providers.get(req)
        if info is None:
            active = settings.active_provider
            return ProviderResolution(
                req,
                active,
                fallback_used=active != req,
                fallback_reason=(
                    f"unknown provider '{req}'; using {active}" if active != req else ""
                ),
            )
        if info.available or key:
            return ProviderResolution(req, req, byok=bool(key))
        active = settings.active_provider
        return ProviderResolution(
            req,
            active,
            fallback_used=True,
            fallback_reason=(
                f"provider '{req}' has no API key ({info.env_key}); using {active}"
            ),
        )

    if key:
        provider = _default_byok_provider()
        return ProviderResolution(req or "auto", provider, byok=True)

    return ProviderResolution(req or "auto", settings.active_provider)


def resolve_provider(requested: str | None, api_key: str | None = None) -> str:
    """Map a requested provider to one that is actually usable."""
    return resolve_provider_info(requested, api_key).provider


def get_llm(
    provider: str | None = None,
    temperature: float | None = None,
    api_key: str | None = None,
):
    """Return a LangChain chat model for the provider, or ``None`` in demo mode.

    ``api_key`` is an optional bring-your-own-key override. It is never
    persisted or logged. Raises nothing — callers check for ``None`` and
    branch to demo fallbacks.
    """
    key = (api_key or "").strip()
    pid = resolve_provider(provider, key or None)
    temp = settings.temperature if temperature is None else temperature

    if pid == "demo":
        return None

    info = settings.providers[pid]
    try:
        if pid == "gemini":
            from langchain_google_genai import ChatGoogleGenerativeAI

            return ChatGoogleGenerativeAI(
                model=info.model,
                google_api_key=key or settings.google_key,
                temperature=temp,
                max_output_tokens=4096,
                timeout=90,
            )
        if pid == "groq":
            from langchain_groq import ChatGroq

            return ChatGroq(
                model=info.model,
                api_key=key or settings.groq_key,
                temperature=temp,
                timeout=90,
            )
        if pid == "openrouter":
            from langchain_openai import ChatOpenAI

            return ChatOpenAI(
                model=info.model,
                api_key=key or settings.openrouter_key,
                base_url="https://openrouter.ai/api/v1",
                temperature=temp,
                max_tokens=4096,
                timeout=90,
            )
    except Exception:  # pragma: no cover - defensive: broken install => demo mode
        return None
    return None


@lru_cache(maxsize=8)
def _llm_cache_key(provider: str, temperature: float) -> tuple:
    return (provider, temperature)


def llm_info(provider: str | None, api_key: str | None = None) -> LLMInfo:
    """Metadata about the LLM that will serve this request (for the UI)."""
    pid = resolve_provider(provider, api_key)
    if pid == "demo":
        return LLMInfo("demo", "demo-coach (no API key)", demo=True)
    return LLMInfo(pid, settings.providers[pid].model, demo=False)
