"""Session persistence — one JSON file per session under data/sessions/.

Storage is deliberately the local filesystem (``DATA_DIR``): the supported
deployment is a single instance, optionally on a persistent volume. On
ephemeral hosts the directory resets on restart/redeploy, and multiple
instances would not see each other's sessions — see the Deployment section
of the README before scaling out.

A session holds:
* chat history (user / assistant messages, with rich metadata),
* document registry (mirrors what was ingested into Chroma),
* interview state (current pending question, mode, questions asked,
  per-answer scores) so coaches behave like a real interviewer across turns.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import threading
import time
import uuid
from pathlib import Path

from app.config import settings

_lock = threading.Lock()
SESSIONS_DIR = settings.data_dir / "sessions"
SESSIONS_DIR.mkdir(parents=True, exist_ok=True)

MAX_HISTORY_MESSAGES = 80  # rolling window persisted
SESSION_COOKIE = "pp_session"
SESSION_TOKEN_BYTES = 32


def _session_path(session_id: str) -> Path:
    safe = "".join(c for c in session_id if c.isalnum() or c in "-_")
    return SESSIONS_DIR / f"{safe}.json"


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def verify_token(session: dict, token: str) -> bool:
    """Constant-time check of a session bearer token."""
    stored = (session.get("auth") or {}).get("token_hash") or ""
    if not stored or not token:
        return False
    return hmac.compare_digest(stored, _hash_token(token))


def new_session() -> tuple[dict, str]:
    """Create a session and return ``(session, raw_token)``.

    Only the token hash is persisted; the raw token is handed to the caller
    once so it can be set as an HttpOnly cookie or returned to an API client.
    """
    sid = uuid.uuid4().hex[:16]
    token = secrets.token_urlsafe(SESSION_TOKEN_BYTES)
    session = {
        "session_id": sid,
        "created_at": time.time(),
        "auth": {"token_hash": _hash_token(token), "created_at": time.time()},
        "messages": [],
        "documents": [],
        "interview": {
            "mode": "auto",            # auto | hr | technical | coding | culture_fit
            "current_type": "",        # type of the running interview
            "pending_question": "",    # question awaiting an answer
            "asked_questions": [],     # list[str]
            "turn_count": 0,
            "scores": [],              # list of evaluation dicts
        },
        "totals": {"messages": 0, "documents": 0},
        "usage": {"chat_requests": 0, "guest_requests": 0, "byok_requests": 0},
    }
    _save(session)
    return session, token


def _save(session: dict) -> None:
    path = _session_path(session["session_id"])
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(session, ensure_ascii=False, indent=1))
    tmp.replace(path)


def load_session(session_id: str) -> dict | None:
    path = _session_path(session_id)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text())
        # forward compatibility for older shapes
        data.setdefault("interview", {})
        data["interview"].setdefault("mode", "auto")
        data["interview"].setdefault("pending_question", "")
        data["interview"].setdefault("asked_questions", [])
        data["interview"].setdefault("turn_count", 0)
        data["interview"].setdefault("scores", [])
        data.setdefault("documents", [])
        data.setdefault("messages", [])
        chat_usage(data)
        return data
    except Exception:
        return None


def get_or_create(session_id: str | None) -> dict:
    if session_id:
        session = load_session(session_id)
        if session is not None:
            return session
    return new_session()


def delete_session(session_id: str) -> bool:
    path = _session_path(session_id)
    if path.exists():
        path.unlink(missing_ok=True)
        return True
    return False


def list_sessions() -> list[dict]:
    out = []
    for path in SESSIONS_DIR.glob("*.json"):
        try:
            data = json.loads(path.read_text())
            out.append(
                {
                    "session_id": data.get("session_id"),
                    "created_at": data.get("created_at"),
                    "message_count": len(data.get("messages", [])),
                    "document_count": len(data.get("documents", [])),
                }
            )
        except Exception:
            continue
    return sorted(out, key=lambda s: s.get("created_at") or 0, reverse=True)


# ---------------------------------------------------------------------------
# Mutations
# ---------------------------------------------------------------------------


def add_message(
    session: dict,
    role: str,
    content: str,
    meta: dict | None = None,
) -> dict:
    msg = {
        "id": uuid.uuid4().hex[:10],
        "role": role,
        "content": content,
        "ts": time.time(),
        "meta": meta or {},
    }
    with _lock:
        session["messages"].append(msg)
        if len(session["messages"]) > MAX_HISTORY_MESSAGES:
            session["messages"] = session["messages"][-MAX_HISTORY_MESSAGES:]
        session["totals"]["messages"] += 1
        _save(session)
    return msg


def add_document(session: dict, doc_record: dict) -> None:
    with _lock:
        session["documents"].append(doc_record)
        session["totals"]["documents"] += 1
        _save(session)


def total_upload_bytes(session: dict) -> int:
    return sum(int(doc.get("size_bytes") or 0) for doc in session.get("documents", []))


def chat_usage(session: dict) -> dict:
    usage = session.setdefault("usage", {})
    usage.setdefault("chat_requests", 0)
    usage.setdefault("guest_requests", 0)
    usage.setdefault("byok_requests", 0)
    return usage


def consume_chat_quota(session: dict, limit: int, byok: bool = False) -> tuple[bool, int]:
    """Count a chat turn and enforce the free guest allowance.

    A caller that supplies their own provider key is never capped. The check
    and increment happen under the session lock so parallel tabs cannot race
    past the limit.
    """
    with _lock:
        usage = chat_usage(session)
        if byok:
            usage["byok_requests"] += 1
        else:
            if usage["guest_requests"] >= limit:
                return False, 0
            usage["guest_requests"] += 1
        usage["chat_requests"] += 1
        _save(session)
        return True, max(0, limit - usage["guest_requests"])


def remove_document(session: dict, doc_id: str) -> dict | None:
    with _lock:
        for i, doc in enumerate(session["documents"]):
            if doc["doc_id"] == doc_id:
                removed = session["documents"].pop(i)
                _save(session)
                return removed
    return None


def update_interview(session: dict, **fields) -> None:
    with _lock:
        session["interview"].update(fields)
        _save(session)


def history_excerpt(session: dict, max_messages: int = 12, max_chars: int = 4000) -> list[dict]:
    """Recent turns for prompt context (newest last)."""
    msgs = session["messages"][-max_messages:]
    out: list[dict] = []
    total = 0
    for m in msgs:
        content = m["content"]
        if total + len(content) > max_chars:
            content = content[: max(0, max_chars - total)] + " …"
        out.append({"role": m["role"], "content": content})
        total += len(content)
    return out


def context_flags(session: dict) -> dict:
    """Which knowledge slices exist for this session (drives grounding)."""
    types = {d.get("doc_type") for d in session.get("documents", [])}
    return {
        "has_profile": bool(types & {"resume", "work_experience", "education"}),
        "has_resume": "resume" in types,
        "has_jd": "job_description" in types,
        "doc_count": len(session.get("documents", [])),
    }
