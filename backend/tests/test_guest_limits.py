"""Guest session usage caps and the bring-your-own-key escape hatch."""

from fastapi.testclient import TestClient

from app.agents import nodes
from app.llm import dspy_config
from app.main import app
from app.rag import sessions as sess


def _create(client: TestClient) -> str:
    r = client.post("/api/sessions")
    assert r.status_code == 200
    return r.json()["session_id"]


def _chat(
    client: TestClient,
    sid: str,
    *,
    api_key: str | None = None,
    provider: str | None = None,
):
    body = {"session_id": sid, "message": "Start an HR interview", "mode": "hr"}
    if api_key is not None:
        body["api_key"] = api_key
    if provider is not None:
        body["provider"] = provider
    return client.post("/api/chat", json=body)


def test_guest_chat_limit_is_enforced(monkeypatch):
    monkeypatch.setenv("GUEST_CHAT_LIMIT", "1")
    with TestClient(app) as client:
        sid = _create(client)
        try:
            first = _chat(client, sid)
            assert first.status_code == 200
            assert first.json()["usage"]["remaining"] == 0

            blocked = _chat(client, sid)
            assert blocked.status_code == 429
            assert "own provider API key" in blocked.json()["detail"]
            assert blocked.headers["x-guest-limit-remaining"] == "0"
        finally:
            sess.delete_session(sid)


def test_guest_ip_daily_budget_spans_sessions(monkeypatch):
    # Rotating to a fresh session must not reset the server-funded budget:
    # two turns on two sessions exhaust it, the third session is blocked.
    monkeypatch.setenv("GUEST_CHAT_IP_DAILY_LIMIT", "2")
    with TestClient(app) as client:
        # Create/chat one session at a time: each creation replaces the
        # client's session cookie, so interleaving keeps tokens aligned.
        sids = []
        try:
            sids.append(_create(client))
            assert _chat(client, sids[-1]).status_code == 200
            sids.append(_create(client))
            assert _chat(client, sids[-1]).status_code == 200
            sids.append(_create(client))

            blocked = _chat(client, sids[-1])
            assert blocked.status_code == 429
            assert blocked.headers["x-guest-ip-limit"] == "2"
            assert blocked.headers["x-guest-ip-remaining"] == "0"
            assert int(blocked.headers["retry-after"]) > 0
        finally:
            for sid in sids:
                sess.delete_session(sid)


def test_byok_turns_do_not_consume_the_ip_budget(monkeypatch):
    monkeypatch.setenv("GUEST_CHAT_IP_DAILY_LIMIT", "1")
    monkeypatch.setattr(nodes, "get_llm", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(dspy_config, "classify_intent", lambda *_args, **_kwargs: None)
    with TestClient(app) as client:
        sids = []
        try:
            byok_sid = _create(client)
            sids.append(byok_sid)
            for _ in range(2):
                r = _chat(client, byok_sid, api_key="guest-supplied-key", provider="groq")
                assert r.status_code == 200

            # The two BYOK turns above did not touch the budget of 1.
            guest_sid = _create(client)
            sids.append(guest_sid)
            assert _chat(client, guest_sid, provider="demo").status_code == 200
            assert _chat(client, guest_sid, provider="demo").status_code == 429
        finally:
            for sid in sids:
                sess.delete_session(sid)


def test_key_with_demo_provider_does_not_bypass_the_limit(monkeypatch):
    monkeypatch.setenv("GUEST_CHAT_LIMIT", "1")
    with TestClient(app) as client:
        sid = _create(client)
        try:
            assert _chat(client, sid, api_key="not-really-used", provider="demo").status_code == 200
            blocked = _chat(client, sid, api_key="not-really-used", provider="demo")
            assert blocked.status_code == 429
        finally:
            sess.delete_session(sid)


def test_own_key_lifts_the_guest_limit(monkeypatch):
    monkeypatch.setenv("GUEST_CHAT_LIMIT", "1")
    # A supplied key selects a real provider; keep the test offline by making
    # the model and DSPy classifier unavailable so the graph uses fallbacks.
    monkeypatch.setattr(nodes, "get_llm", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(dspy_config, "classify_intent", lambda *_args, **_kwargs: None)
    with TestClient(app) as client:
        sid = _create(client)
        try:
            for _ in range(3):
                r = _chat(client, sid, api_key="guest-supplied-key", provider="groq")
                assert r.status_code == 200
                assert r.json()["byok_used"] is True

            view = client.get(f"/api/sessions/{sid}").json()
            assert view["usage"]["byok_requests"] == 3
            assert view["usage"]["guest_requests"] == 0
        finally:
            sess.delete_session(sid)
