"""Provider resolution: explicit demo wins, unavailable providers explain themselves."""

import pytest

from app.config import settings
from app.llm import dspy_config, resolve_provider, resolve_provider_info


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


def test_client_key_makes_an_unavailable_provider_usable(monkeypatch):
    _set_available(monkeypatch, "groq", False)

    resolved = resolve_provider_info("groq", api_key="client-key")

    assert resolved.provider == "groq"
    assert resolved.byok is True
    assert resolved.fallback_used is False


def test_client_key_with_auto_picks_a_real_provider(monkeypatch):
    monkeypatch.setattr(settings, "default_provider", "demo")

    resolved = resolve_provider_info(None, api_key="client-key")

    assert resolved.provider != "demo"
    assert resolved.byok is True


def test_explicit_demo_ignores_a_client_key(monkeypatch):
    resolved = resolve_provider_info("demo", api_key="client-key")

    assert resolved.provider == "demo"
    assert resolved.byok is False


@pytest.mark.skipif(not dspy_config.DSPY_AVAILABLE, reason="dspy not installed")
def test_client_key_lms_are_not_cached(monkeypatch):
    built: list[str] = []

    def fake_build(pid: str, key: str):
        built.append(f"{pid}:{key}")
        return object()

    monkeypatch.setattr(dspy_config, "_build_lm", fake_build)
    monkeypatch.setattr(dspy_config, "_lms", {})

    dspy_config.get_dspy_lm("groq", "client-key")
    dspy_config.get_dspy_lm("groq", "client-key")

    assert built == ["groq:client-key", "groq:client-key"]
    assert dspy_config._lms == {}
