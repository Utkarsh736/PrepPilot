"""Retention sweep: expired sessions lose their JSON + Chroma collection."""

import json
import time
from typing import ClassVar

from fastapi.testclient import TestClient

from app.main import app
from app.rag import retention
from app.rag import sessions as sess

DAY = 24 * 3600


def _create(client: TestClient) -> str:
    r = client.post("/api/sessions")
    assert r.status_code == 200
    return r.json()["session_id"]


def _backdate(sid: str, age_seconds: float) -> None:
    path = sess.SESSIONS_DIR / f"{sid}.json"
    data = json.loads(path.read_text())
    data["created_at"] = time.time() - age_seconds
    data["messages"] = []
    data["documents"] = []
    path.write_text(json.dumps(data))


class _FakeStore:
    deleted: ClassVar[list[str]] = []

    def __init__(self, session_id: str):
        self.session_id = session_id

    def delete_collection(self) -> bool:
        type(self).deleted.append(self.session_id)
        return True


def test_purge_deletes_expired_sessions_and_collections(monkeypatch):
    _FakeStore.deleted = []
    monkeypatch.setattr(retention, "VectorStore", _FakeStore)
    monkeypatch.setattr(retention, "_list_collection_names", list)
    now = time.time()
    with TestClient(app) as client:
        old_sid = _create(client)
        _backdate(old_sid, age_seconds=8 * DAY)
        fresh_sid = _create(client)
        try:
            result = retention.purge_expired_sessions(max_age_seconds=7 * DAY, now=now)

            assert result["expired"] >= 1
            assert result["deleted"] >= 1
            assert result["errors"] == 0
            assert old_sid in _FakeStore.deleted
            assert not (sess.SESSIONS_DIR / f"{old_sid}.json").exists()
            # A fresh session is untouched.
            assert (sess.SESSIONS_DIR / f"{fresh_sid}.json").exists()
            assert fresh_sid not in _FakeStore.deleted
        finally:
            sess.delete_session(old_sid)
            sess.delete_session(fresh_sid)


def test_purge_recent_activity_keeps_session(monkeypatch):
    # Last activity (a recent message) matters, not the creation timestamp.
    _FakeStore.deleted = []
    monkeypatch.setattr(retention, "VectorStore", _FakeStore)
    monkeypatch.setattr(retention, "_list_collection_names", list)
    now = time.time()
    with TestClient(app) as client:
        sid = _create(client)
        try:
            _backdate(sid, age_seconds=30 * DAY)
            path = sess.SESSIONS_DIR / f"{sid}.json"
            data = json.loads(path.read_text())
            data["messages"] = [{"id": "m1", "role": "user", "content": "hi", "meta": {}, "ts": now - 3600}]
            path.write_text(json.dumps(data))

            result = retention.purge_expired_sessions(max_age_seconds=7 * DAY, now=now)
            assert sid not in _FakeStore.deleted
            assert result["expired"] == 0 or sid not in _FakeStore.deleted
            assert path.exists()
        finally:
            sess.delete_session(sid)


def test_retention_disabled_with_zero_max_age():
    result = retention.purge_expired_sessions(max_age_seconds=0)
    assert result == {"expired": 0, "deleted": 0, "orphans_deleted": 0, "errors": 0}


def test_purge_removes_orphan_collections(monkeypatch):
    deleted_names: list[str] = []
    monkeypatch.setattr(retention, "VectorStore", _FakeStore)
    with TestClient(app) as client:
        fresh_sid = _create(client)
        try:
            monkeypatch.setattr(
                retention,
                "_list_collection_names",
                lambda: ["sess-gone123", f"sess-{fresh_sid}", "unrelated-collection"],
            )
            monkeypatch.setattr(
                retention,
                "_delete_named_collection",
                lambda name: deleted_names.append(name),
            )

            result = retention.purge_expired_sessions(max_age_seconds=7 * DAY)

            assert result["orphans_deleted"] == 1
            # The lifespan's background sweep may have run the same pass.
            assert set(deleted_names) == {"sess-gone123"}
        finally:
            sess.delete_session(fresh_sid)
