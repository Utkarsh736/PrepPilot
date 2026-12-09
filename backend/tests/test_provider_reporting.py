"""Provider attribution used by /api/chat and the fallback badge."""

from app.agents.nodes import _provider_update


def test_demo_selection_is_not_a_fallback():
    out = _provider_update({"provider": "demo"}, llm_used=False)

    assert out["provider_used"] == "demo"
    assert out["fallback_used"] is False
    assert out["fallback_reason"] == ""


def test_successful_llm_call_reports_configured_provider():
    out = _provider_update({"provider": "gemini"}, llm_used=True)

    assert out["provider_used"] == "gemini"
    assert out["fallback_used"] is False


def test_runtime_failure_reports_demo_fallback_and_reason():
    out = _provider_update(
        {"provider": "groq"},
        llm_used=False,
        error="RateLimitError: quota exceeded",
    )

    assert out["provider_used"] == "demo"
    assert out["fallback_used"] is True
    assert "RateLimitError" in out["fallback_reason"]


def test_provider_resolution_fallback_is_preserved_on_success():
    out = _provider_update(
        {
            "provider": "gemini",
            "fallback_used": True,
            "fallback_reason": "provider 'groq' has no API key; using gemini",
        },
        llm_used=True,
    )

    assert out["provider_used"] == "gemini"
    assert out["fallback_used"] is True
    assert "groq" in out["fallback_reason"]
