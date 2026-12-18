"""Retention sweep for stored guest data.

Sessions hold resumes/job descriptions (as Chroma chunks) and full chat
history. They are guest-demo data with a bounded lifetime: a session whose
last activity is older than ``SESSION_RETENTION_DAYS`` (default 7) is
deleted — its JSON file and its Chroma collection — by a periodic sweep
started from the app lifespan (see ``app.main``).

The sweep is intentionally simple: local disk, single instance, same
supported deployment shape as the rest of the store. ``max_age_seconds=0``
disables it (see ``app.config.session_retention_seconds``).
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from app.config import session_retention_seconds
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


def purge_expired_sessions(
    max_age_seconds: int | None = None,
    now: float | None = None,
) -> dict:
    """Delete sessions (JSON + Chroma) inactive for longer than the limit.

    Returns ``{"expired": N, "deleted": N, "errors": N}``. Unreadable
    session files fall back to their mtime so corrupt leftovers still age
    out. A Chroma deletion failure is counted as an error but does not stop
    the session file removal (and vice versa the sweep keeps going).
    """
    limit = session_retention_seconds() if max_age_seconds is None else max_age_seconds
    if limit <= 0:
        return {"expired": 0, "deleted": 0, "errors": 0}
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

    if deleted or errors:
        log.info(
            "retention sweep: expired=%d deleted=%d errors=%d (max_age=%ss)",
            len(expired),
            deleted,
            errors,
            limit,
        )
    return {"expired": len(expired), "deleted": deleted, "errors": errors}
