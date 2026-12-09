"""Provider resolution: explicit demo wins, unavailable providers explain themselves."""

from app.config import settings
from app.llm import resolve_provider, resolve_provider_info


def _set_available(monkeypatch, provider: str, available: bool) -> None:
    monkeypatch.setattr(settings.providers[provider], "available", available)


def test_explicit_demo_always_wins(monkeypatch):
    _set_available(monkeypatch, "gemini", True)

    resolved = resolve_provider_info("demo")

    assert resolved.provider == "demo"
    assert resolved.fallback_used is False
    assert resolve_provider("demo") == "demo"


def test_demo_default_is_not_overridden_by_keys(monkeypatch):
    monkeypatch.setattr(settings, "default_provider", "demo")
    _set_available(monkeypatch, "gemini", True)

    assert settings.active_provider == "demo"
    assert resolve_provider("") == "demo"


def test_unavailable_request_falls_back_with_reason(monkeypatch):
    _set_available(monkeypatch, "gemini", True)
    _set_available(monkeypatch, "groq", False)
    monkeypatch.setattr(settings, "default_provider", "gemini")

    resolved = resolve_provider_info("groq")

    assert resolved.provider == "gemini"
    assert resolved.fallback_used is True
    assert "GROQ_API_KEY" in resolved.fallback_reason
