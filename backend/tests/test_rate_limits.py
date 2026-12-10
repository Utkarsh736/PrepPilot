"""Rate limits and per-session upload quotas."""

from fastapi.testclient import TestClient

from app.main import app
from app.rag import sessions as sess


def _create(client: TestClient) -> str:
    r = client.post("/api/sessions")
    assert r.status_code == 200
    return r.json()["session_id"]


def test_session_creation_is_rate_limited(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_SESSION_PER_MIN", "2")
    with TestClient(app) as client:
        assert client.post("/api/sessions").status_code == 200
        assert client.post("/api/sessions").status_code == 200
        blocked = client.post("/api/sessions")
        assert blocked.status_code == 429
        assert blocked.headers["retry-after"]
        assert blocked.headers["x-ratelimit-limit"] == "2"


def test_proxy_header_is_ignored_unless_enabled(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_SESSION_PER_MIN", "1")
    monkeypatch.setenv("TRUST_PROXY", "false")
    with TestClient(app) as client:
        assert client.post("/api/sessions", headers={"X-Forwarded-For": "1.1.1.1"}).status_code == 200
        # Same real client IP → still limited even with a different spoofed XFF.
        blocked = client.post("/api/sessions", headers={"X-Forwarded-For": "2.2.2.2"})
        assert blocked.status_code == 429


def test_proxy_header_is_honored_when_enabled(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_SESSION_PER_MIN", "1")
    monkeypatch.setenv("TRUST_PROXY", "true")
    with TestClient(app) as client:
        assert client.post("/api/sessions", headers={"X-Forwarded-For": "1.1.1.1"}).status_code == 200
        assert client.post("/api/sessions", headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 200


def test_document_count_quota(monkeypatch):
    monkeypatch.setenv("MAX_DOCUMENTS_PER_SESSION", "1")
    with TestClient(app) as client:
        sid = _create(client)
        try:
            first = client.post(
                "/api/documents/text",
                json={
                    "session_id": sid,
                    "text": "A sufficiently long resume body for the first upload.",
                    "doc_type": "resume",
                },
            )
            assert first.status_code == 200
            second = client.post(
                "/api/documents/text",
                json={
                    "session_id": sid,
                    "text": "A sufficiently long job description body for the second upload.",
                    "doc_type": "job_description",
                },
            )
            assert second.status_code == 413
        finally:
            sess.delete_session(sid)


def test_session_upload_byte_quota(monkeypatch):
    monkeypatch.setenv("MAX_SESSION_UPLOAD_BYTES", "1024")
    with TestClient(app) as client:
        sid = _create(client)
        try:
            body = "x" * 1500
            r = client.post(
                "/api/documents/text",
                json={"session_id": sid, "text": body, "doc_type": "other"},
            )
            assert r.status_code == 413
        finally:
            sess.delete_session(sid)
