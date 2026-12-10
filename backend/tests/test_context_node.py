"""Context-node behaviour with and without uploaded documents."""

from app.agents import nodes


def test_context_node_skips_retrieval_when_no_documents(monkeypatch):
    def _should_not_be_called(_sid):
        raise AssertionError("VectorStore must not be constructed without documents")

    monkeypatch.setattr(nodes, "VectorStore", _should_not_be_called)

    out = nodes.context_node(
        {
            "session_id": "test-session",
            "user_message": "Start an HR interview",
            "intent": "interview",
            "doc_types_present": [],
        }
    )

    assert out["context_chunks"] == []
    assert out["context_text"] == ""
    assert out["has_profile"] is False
    assert out["has_jd"] is False
    assert out["pipeline"][0]["detail"] == "skipped (no documents uploaded)"


def test_context_node_runs_retrieval_when_documents_exist(monkeypatch):
    class FakeStore:
        def __init__(self, _sid):
            pass

        def retrieve(self, *_args, **_kwargs):
            return []

    monkeypatch.setattr(nodes, "VectorStore", FakeStore)
    monkeypatch.setattr(nodes, "get_llm", lambda _provider, **_kwargs: None)

    out = nodes.context_node(
        {
            "session_id": "test-session",
            "user_message": "Start an HR interview",
            "intent": "interview",
            "doc_types_present": ["resume"],
        }
    )

    assert out["context_chunks"] == []
    assert "0 chunks retrieved" in out["pipeline"][0]["detail"]
