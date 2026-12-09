"""Embedding bootstrap: one shared local model and cache-aware warmup."""

import pytest

from app.config import settings
from app.rag import store


@pytest.fixture(autouse=True)
def _reset_embedding_state():
    store._embedding_fn = None
    store._embedding_name = ""
    store._embedding_kind = ""
    store._embedding_initialized = False
    store._embedding_status = "not_loaded"
    store._embedding_error = ""
    store._warm_started = False
    yield


def test_local_embedding_function_is_shared(monkeypatch):
    monkeypatch.setattr(settings, "embedding_provider", "local")

    fn1, name1 = store._get_embedding_function()
    fn2, name2 = store._get_embedding_function()

    assert fn1 is not None
    assert fn1 is fn2
    assert name1 == name2
    assert store._embedding_kind == "local"
    assert store.embedding_info()["kind"] == "local"


def test_auto_prewarm_skips_when_cache_is_missing(monkeypatch):
    monkeypatch.setattr(settings, "embedding_provider", "local")
    monkeypatch.setattr(settings, "embedding_prewarm", "auto")
    monkeypatch.setattr(store, "_local_model_cache_present", lambda: False)

    store.prewarm_local_embeddings()

    assert store._warm_started is False


def test_off_prewarm_does_nothing(monkeypatch):
    monkeypatch.setattr(settings, "embedding_provider", "local")
    monkeypatch.setattr(settings, "embedding_prewarm", "off")

    store.prewarm_local_embeddings()

    assert store._warm_started is False


def test_required_embeddings_fail_fast_without_cache(monkeypatch):
    monkeypatch.setattr(settings, "embedding_provider", "local")
    monkeypatch.setattr(settings, "embedding_prewarm", "auto")
    monkeypatch.setattr(settings, "embedding_ready_required", True)
    monkeypatch.setattr(store, "_local_model_cache_present", lambda: False)

    with pytest.raises(RuntimeError, match="EMBEDDING_PREWARM=always"):
        store.prewarm_local_embeddings()
