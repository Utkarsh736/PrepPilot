"""Session ownership: HttpOnly cookie plus Authorization: Bearer fallback."""

import pytest
from fastapi.testclient import TestClient

from app.config import (
    session_cookie_samesite,
    session_cookie_secure,
    settings,
)
from app.main import app
from app.rag import sessions as sess


def _create(client: TestClient) -> tuple[str, str]:
    r = client.post("/api/sessions")
    assert r.status_code == 200
    sid = r.json()["session_id"]
    token = r.cookies.get(sess.SESSION_COOKIE)
    assert token
    return sid, token


def _cleanup(sid: str) -> None:
    sess.delete_session(sid)


def test_create_session_sets_httponly_cookie_and_stores_only_a_hash():
    with TestClient(app) as client:
        sid, token = _create(client)
        try:
            cookie = client.cookies.get(sess.SESSION_COOKIE)
            assert cookie == token

            raw = (sess.SESSIONS_DIR / f"{sid}.json").read_text()
            assert "token_hash" in raw
            assert token not in raw
            assert "token" not in client.post("/api/sessions").json()
        finally:
            _cleanup(sid)


def test_missing_and_wrong_tokens_are_rejected():
    with TestClient(app) as client:
        sid, _ = _create(client)
        try:
            client.cookies.clear()

            assert client.get(f"/api/sessions/{sid}").status_code == 401
            assert (
                client.get(
                    f"/api/sessions/{sid}",
                    headers={"Authorization": "Bearer wrong-token"},
                ).status_code
                == 401
            )
            assert (
                client.post(
                    "/api/chat",
                    json={"session_id": sid, "message": "hello", "mode": "auto"},
                ).status_code
                == 401
            )
        finally:
            _cleanup(sid)


def test_bearer_token_grants_access_without_cookie():
    with TestClient(app) as client:
        sid, token = _create(client)
        try:
            with TestClient(app) as api_client:
                r = api_client.get(
                    f"/api/sessions/{sid}",
                    headers={"Authorization": f"Bearer {token}"},
                )
                assert r.status_code == 200
                assert r.json()["session_id"] == sid
        finally:
            _cleanup(sid)


def test_delete_session_revokes_access_and_clears_cookie():
    with TestClient(app) as client:
        sid, _ = _create(client)
        r = client.delete(f"/api/sessions/{sid}")
        assert r.status_code == 200
        assert r.json()["deleted"] is True
        assert r.json()["collection_deleted"] is True
        assert client.cookies.get(sess.SESSION_COOKIE) is None
        assert client.get(f"/api/sessions/{sid}").status_code == 404


def test_cookie_samesite_defaults_to_lax_in_development(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.delenv("SESSION_COOKIE_SAMESITE", raising=False)
    assert session_cookie_samesite() == "lax"
    assert session_cookie_secure() is False


def test_cookie_samesite_defaults_to_none_and_secure_in_production(monkeypatch):
    # Separately hosted Vercel frontend + API is cross-site: a Lax cookie
    # would never accompany the browser's API fetches.
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.delenv("SESSION_COOKIE_SAMESITE", raising=False)
    assert session_cookie_samesite() == "none"
    assert session_cookie_secure() is True


def test_cookie_samesite_explicit_value_wins_and_none_forces_secure(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setenv("SESSION_COOKIE_SAMESITE", "none")
    assert session_cookie_samesite() == "none"
    assert session_cookie_secure() is True

    # Same-origin production can keep Lax CSRF protection explicitly.
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setenv("SESSION_COOKIE_SAMESITE", "lax")
    assert session_cookie_samesite() == "lax"
    assert session_cookie_secure() is True


def test_cookie_samesite_rejects_unknown_value(monkeypatch):
    monkeypatch.setenv("SESSION_COOKIE_SAMESITE", "sometimes")
    with pytest.raises(RuntimeError):
        session_cookie_samesite()


def test_create_session_sets_cookie_with_configured_samesite(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setenv("CORS_ORIGINS", "https://app.example.com")
    monkeypatch.delenv("SESSION_COOKIE_SAMESITE", raising=False)
    with TestClient(app) as client:
        r = client.post("/api/sessions")
        sid = r.json()["session_id"]
        try:
            set_cookie = r.headers["set-cookie"].lower()
            assert "samesite=none" in set_cookie
            assert "secure" in set_cookie
            assert "httponly" in set_cookie
        finally:
            _cleanup(sid)


def test_upload_requires_session_ownership():
    with TestClient(app) as client:
        sid, _ = _create(client)
        try:
            client.cookies.clear()
            r = client.post(
                "/api/documents/text",
                json={
                    "session_id": sid,
                    "text": "A long enough pasted document body for validation.",
                    "doc_type": "resume",
                    "name": "resume.txt",
                },
            )
            assert r.status_code == 401
        finally:
            _cleanup(sid)
