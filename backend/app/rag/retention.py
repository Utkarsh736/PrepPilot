"""Retention sweep for stored guest data.

Sessions hold resumes/job descriptions (as Chroma chunks) and full chat
history. They are guest-demo data with a bounded lifetime: a session whose
last activity is older than ``SESSION_RETENTION_DAYS`` (default 7) is
deleted — its JSON file and its Chroma collection — by a periodic sweep
started from the app lifespan (see ``app.main``). The same sweep deletes
``sess-*`` Chroma collections that no longer have a session file (orphans
from manual deletions or failed cleanups). Run it on demand with
``uv run python -m app.rag.retention`` from ``backend/``.

The sweep is intentionally simple: local disk, single instance, same
supported deployment shape as the rest of the store. ``max_age_seconds=0``
disables it (see ``app.config.session_retention_seconds``).
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from app.config import session_retention_seconds, settings
from app.rag import sessions as sess
from app.rag.store import VectorStore

log = logging.getLogger("preppilot.retention")


def _last_activity(session: dict) -> float | None:
    stamps: list[float] = []
    for value in [session.get("created_at")]:
        if isinstance(value, (int, float)):
            stamps.append(float(value))
    for msg in session.get("messages") or []:
        ts = msg.get("ts") if isinstance(msg, dict) else None
        if isinstance(ts, (int, float)):
            stamps.append(float(ts))
    for doc in session.get("documents") or []:
        ts = doc.get("created_at") if isinstance(doc, dict) else None
        if isinstance(ts, (int, float)):
            stamps.append(float(ts))
    return max(stamps) if stamps else None


def _existing_session_ids() -> set[str]:
    return {path.stem for path in sess.SESSIONS_DIR.glob("*.json")}


def _list_collection_names() -> list[str]:
    from chromadb import PersistentClient

    client = PersistentClient(path=str(settings.data_dir / "chroma"))
    return [collection.name for collection in client.list_collections()]


def _delete_named_collection(name: str) -> None:
    from chromadb import PersistentClient

    PersistentClient(path=str(settings.data_dir / "chroma")).delete_collection(name)


def _purge_orphan_collections(existing_ids: set[str]) -> int:
    """Delete ``sess-*`` collections whose session file is gone.

    Collection names are ``sess-<session_id>`` (see VectorStore); a name
    with no matching session file is leftover from a manual deletion or a
    failed cleanup and only holds stale vectors.
    """
    deleted = 0
    for name in _list_collection_names():
        if name.startswith("sess-") and name[len("sess-"):] not in existing_ids:
            _delete_named_collection(name)
            deleted += 1
            log.info("retention: deleted orphan Chroma collection %s", name)
    return deleted


def purge_expired_sessions(
    max_age_seconds: int | None = None,
    now: float | None = None,
) -> dict:
    """Delete sessions (JSON + Chroma) inactive for longer than the limit.

    Returns ``{"expired", "deleted", "orphans_deleted", "errors"}`` counts.
    Unreadable session files fall back to their mtime so corrupt leftovers
    still age out. A Chroma deletion failure is counted as an error but does
    not stop the session file removal (and vice versa the sweep keeps
    going); collections it failed on become orphans and are retried by the
    orphan pass at the end of the same sweep.
    """
    limit = session_retention_seconds() if max_age_seconds is None else max_age_seconds
    if limit <= 0:
        return {"expired": 0, "deleted": 0, "orphans_deleted": 0, "errors": 0}
    cutoff = (time.time() if now is None else now) - limit

    expired: list[tuple[str, Path]] = []
    for path in sorted(sess.SESSIONS_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text())
        except Exception:
            try:
                last = path.stat().st_mtime
            except OSError:
                continue
            sid = path.stem
        else:
            last = _last_activity(data)
            sid = data.get("session_id") or path.stem
        if last is not None and last <= cutoff:
            expired.append((str(sid), path))

    deleted = 0
    errors = 0
    for sid, path in expired:
        try:
            VectorStore(sid).delete_collection()
        except Exception:
            errors += 1
            log.warning("retention: Chroma cleanup failed for session %s", sid)
        try:
            path.unlink(missing_ok=True)
            deleted += 1
        except Exception:
            errors += 1
            log.warning("retention: session file removal failed for %s", sid)

    orphans_deleted = 0
    try:
        orphans_deleted = _purge_orphan_collections(_existing_session_ids())
    except Exception:
        errors += 1
        log.warning("retention: orphan Chroma sweep failed", exc_info=True)

    if deleted or errors or orphans_deleted:
        log.info(
            "retention sweep: expired=%d deleted=%d orphans_deleted=%d errors=%d (max_age=%ss)",
            len(expired),
            deleted,
            orphans_deleted,
            errors,
            limit,
        )
    return {
        "expired": len(expired),
        "deleted": deleted,
        "orphans_deleted": orphans_deleted,
        "errors": errors,
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    print(json.dumps(purge_expired_sessions()))
