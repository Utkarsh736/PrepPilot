"""Request IDs, metrics, and the readiness probe."""

from fastapi.testclient import TestClient

from app import observability
from app.main import app
from app.rag import sessions as sess


def test_request_id_is_generated_and_returned():
    with TestClient(app) as client:
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.headers["x-request-id"]


def test_request_id_is_propagated_when_supplied():
    with TestClient(app) as client:
        r = client.get("/api/health", headers={"X-Request-ID": "abc-123"})
        assert r.headers["x-request-id"] == "abc-123"


def test_error_responses_carry_the_request_id():
    with TestClient(app) as client:
        r = client.get("/api/sessions/does-not-exist")
        assert r.status_code == 404
        assert r.json()["request_id"] == r.headers["x-request-id"]


def test_route_normalization_keeps_static_document_paths():
    assert (
        observability._normalize_route("POST", "/api/documents/text")
        == "POST /api/documents/text"
    )
    assert (
        observability._normalize_route("POST", "/api/documents/upload")
        == "POST /api/documents/upload"
    )
    assert (
        observability._normalize_route("GET", "/api/documents/sess-1")
        == "GET /api/documents/{sid}"
    )
    assert (
        observability._normalize_route("DELETE", "/api/documents/sess-1/doc-2")
        == "DELETE /api/documents/{sid}/{doc_id}"
    )


def test_metrics_snapshot_counts_requests_and_provider_usage():
    observability.record_provider_call(
        "demo", "demo", success=True, input_tokens=10, output_tokens=20
    )
    observability.record_fallback("provider unavailable")
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        body = client.get("/api/metrics").json()

    assert body["requests"]["total"] >= 1
    assert body["requests"]["by_status"]["200"] >= 1
    assert body["providers"]["demo"]["calls"] == 1
    assert body["tokens"]["input"] == 10
    assert body["tokens"]["output"] == 20
    assert body["fallbacks"]["by_reason"]["provider unavailable"] == 1


def test_ready_reports_storage_and_chroma():
    with TestClient(app) as client:
        r = client.get("/api/ready")
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ready"
        assert body["checks"]["data_dir"]["ok"] is True
        assert body["checks"]["chroma"]["ok"] is True
        assert "status" in body["checks"]["embedding"]
        assert "configured" in body["checks"]["providers"]


def test_session_and_chat_are_counted():
    with TestClient(app) as client:
        sid = client.post("/api/sessions").json()["session_id"]
        try:
            client.post(
                "/api/chat",
                json={"session_id": sid, "message": "Start an HR interview", "mode": "hr"},
            )
            metrics = client.get("/api/metrics").json()
            assert metrics["requests"]["by_route"]["POST /api/chat"] >= 1
            assert metrics["requests"]["by_route"]["POST /api/sessions"] >= 1
        finally:
            sess.delete_session(sid)
