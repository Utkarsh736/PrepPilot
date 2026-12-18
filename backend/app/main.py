"""FastAPI application — the HTTP surface of the agentic backend.

Endpoints
---------
GET  /api/health                     status, provider availability, embedding info
GET  /api/models                     switchable providers (drives the UI selector)
POST /api/sessions                   create a session
GET  /api/sessions/{sid}             session snapshot (history, docs, flags)
DELETE /api/sessions/{sid}           delete session
POST /api/documents/upload           multipart file OR pasted text → parse → Chroma
GET  /api/documents/{sid}            list session documents
DELETE /api/documents/{sid}/{doc_id} remove a document (Chroma + registry)
POST /api/chat                       run the LangGraph pipeline for a message
"""

from __future__ import annotations

import asyncio
import logging
import math
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app import observability
from app.agents.graph import copilot_graph
from app.config import (
    DOC_TYPES,
    INTERVIEW_TYPES,
    cors_origins,
    guest_chat_ip_daily_limit,
    guest_chat_limit,
    max_documents_per_session,
    max_session_upload_bytes,
    max_upload_bytes,
    production_storage_warning,
    retention_cleanup_interval_seconds,
    session_cookie_samesite,
    session_cookie_secure,
    settings,
)
from app.llm import get_llm, llm_info, resolve_provider_info
from app.observability import RequestContextMiddleware
from app.rag import sessions as sess
from app.rag.parser import ParseError, parse_pasted_text, parse_upload
from app.rag.retention import purge_expired_sessions
from app.rag.store import (
    ChunkLimitError,
    VectorStore,
    embedding_info,
    embedding_status_info,
    prewarm_local_embeddings,
)
from app.security.ratelimit import RateLimitMiddleware, client_ip, guest_ip_budget

observability.configure_logging()
log = logging.getLogger("preppilot")


async def _retention_loop() -> None:
    """Periodic retention sweep (see app.rag.retention). Runs in a thread
    via to_thread so Chroma/filesystem work never blocks the event loop."""
    while True:
        try:
            await asyncio.to_thread(purge_expired_sessions)
        except Exception:
            log.exception("retention sweep failed")
        await asyncio.sleep(retention_cleanup_interval_seconds())


@asynccontextmanager
async def lifespan(app: FastAPI):
    mode = "AI providers active" if settings.any_key_configured else "DEMO MODE (no API keys)"
    prewarm_local_embeddings()
    # Status-only snapshot: logging must not initialize the embedding
    # backend (prewarm=off should boot without touching Chroma/ONNX).
    emb = embedding_status_info()
    log.info(
        "Prep Pilot backend up — %s | default=%s | embeddings=%s (%s, cache=%s) | cors=%s",
        mode,
        settings.active_provider,
        emb.get("provider"),
        emb.get("status"),
        emb.get("cache_present"),
        cors_origins(),
    )
    storage_warning = production_storage_warning()
    if storage_warning:
        log.warning(storage_warning)
    retention_task = asyncio.create_task(_retention_loop())
    try:
        yield
    finally:
        retention_task.cancel()
    log.info("Prep Pilot backend shutting down")


app = FastAPI(title="Prep Pilot Backend", version="0.3.0", lifespan=lifespan)

_cors_origins = cors_origins()

# Middleware order (outermost last): CORS → request context → rate limit.
app.add_middleware(RateLimitMiddleware)
app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=_cors_origins != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    max_age=600,
)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "request_id": getattr(request.state, "request_id", ""),
        },
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "detail": jsonable_encoder(exc.errors()),
            "request_id": getattr(request.state, "request_id", ""),
        },
    )


# =====================================================================
# Session authentication
# =====================================================================


def _request_token(request: Request) -> str:
    """Bearer header wins, then the HttpOnly session cookie."""
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        token = header[7:].strip()
        if token:
            return token
    return request.cookies.get(sess.SESSION_COOKIE, "")


def require_session(request: Request, session_id: str) -> dict:
    """Load a session only when the caller proves ownership of it."""
    session = sess.load_session(session_id)
    if session is None:
        raise HTTPException(404, "Session not found")
    if not sess.verify_token(session, _request_token(request)):
        raise HTTPException(401, "Session token missing or invalid")
    return session


# =====================================================================
# Models / schemas
# =====================================================================


class ChatRequest(BaseModel):
    session_id: str
    message: str = Field(min_length=1, max_length=12000)
    mode: str = "auto"
    provider: str | None = None
    # Optional bring-your-own-key. Never stored or echoed back.
    api_key: str | None = Field(default=None, max_length=512)


class TextDocumentRequest(BaseModel):
    session_id: str
    text: str = Field(min_length=20, max_length=60000)
    doc_type: str = "other"
    name: str = "pasted-text"


# =====================================================================
# Health / models
# =====================================================================


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "default_provider": settings.active_provider,
        "any_key_configured": settings.any_key_configured,
        "embedding": embedding_status_info(),
        "doc_types": list(DOC_TYPES),
        "interview_types": list(INTERVIEW_TYPES),
    }


@app.get("/api/metrics")
async def metrics():
    """JSON snapshot of process-local request, provider and fallback counters."""
    return observability.snapshot()


@app.get("/api/ready")
async def ready(deep: bool = False):
    """Readiness probe: storage, Chroma, embeddings, and provider presence."""
    checks: dict = {}
    required_ok = True

    try:
        probe = settings.data_dir / ".ready-probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        checks["data_dir"] = {"ok": True, "path": str(settings.data_dir)}
    except Exception as exc:
        required_ok = False
        checks["data_dir"] = {"ok": False, "path": str(settings.data_dir), "error": str(exc)[:200]}

    try:
        import chromadb

        client = chromadb.PersistentClient(path=str(settings.data_dir / "chroma"))
        client.heartbeat()
        checks["chroma"] = {"ok": True, "path": str(settings.data_dir / "chroma")}
    except Exception as exc:
        required_ok = False
        checks["chroma"] = {"ok": False, "error": str(exc)[:200]}

    emb = embedding_info()
    emb_required = settings.embedding_ready_required
    emb_ok = (not emb_required) or emb.get("status") == "ready"
    if not emb_ok:
        required_ok = False
    checks["embedding"] = {
        "ok": emb_ok,
        "required": emb_required,
        "status": emb.get("status", "not_loaded"),
        "provider": emb.get("provider", ""),
        "error": emb.get("error", ""),
    }

    checks["providers"] = {
        "ok": True,
        "any_key_configured": settings.any_key_configured,
        "configured": {
            pid: info.available for pid, info in settings.providers.items()
        },
    }

    if deep:
        provider = settings.active_provider
        try:
            llm = get_llm(provider)
            if llm is None:
                checks["deep_provider"] = {
                    "ok": True,
                    "provider": provider,
                    "note": "demo mode — no live call",
                }
            else:
                llm.invoke("Reply with the single word OK.")
                checks["deep_provider"] = {"ok": True, "provider": provider}
        except Exception as exc:
            checks["deep_provider"] = {
                "ok": False,
                "provider": provider,
                "error": str(exc)[:200],
            }

    return JSONResponse(
        status_code=200 if required_ok else 503,
        content={
            "status": "ready" if required_ok else "not_ready",
            "checks": checks,
        },
    )


@app.get("/api/models")
async def models():
    out = []
    for pid, info in settings.providers.items():
        out.append(
            {
                "id": pid,
                "label": info.label,
                "model": info.model,
                "note": info.note,
                "available": info.available,
                "env_key": info.env_key,
            }
        )
    out.append(
        {
            "id": "demo",
            "label": "Demo Mode",
            "model": "template + heuristics",
            "note": "Always available — no API key needed",
            "available": True,
            "env_key": "",
        }
    )
    return {"default": settings.active_provider, "models": out}


# =====================================================================
# Sessions
# =====================================================================


@app.post("/api/sessions")
async def create_session(response: Response):
    s, token = sess.new_session()
    # SameSite/Secure come from config: `lax` in development, `none`+`Secure`
    # by default in production so the cookie accompanies cross-site fetches
    # from the Vercel frontend to this separately hosted API. See
    # config.session_cookie_samesite.
    response.set_cookie(
        key=sess.SESSION_COOKIE,
        value=token,
        max_age=30 * 24 * 3600,
        httponly=True,
        samesite=session_cookie_samesite(),
        secure=session_cookie_secure(),
        path="/",
    )
    return _session_view(s)


@app.get("/api/sessions/{sid}")
async def get_session(sid: str, request: Request):
    s = require_session(request, sid)
    return _session_view(s)


@app.delete("/api/sessions/{sid}")
async def delete_session(sid: str, request: Request, response: Response):
    require_session(request, sid)
    try:
        collection_deleted = VectorStore(sid).delete_collection()
    except Exception:
        collection_deleted = False
    ok = sess.delete_session(sid)
    # Match the attributes used when the cookie was set, or browsers may
    # treat the deletion as a different cookie and keep the original.
    response.delete_cookie(
        sess.SESSION_COOKIE,
        path="/",
        httponly=True,
        samesite=session_cookie_samesite(),
        secure=session_cookie_secure(),
    )
    return {"deleted": ok, "collection_deleted": collection_deleted}


def _usage_view(s: dict) -> dict:
    usage = sess.chat_usage(s)
    limit = guest_chat_limit()
    return {
        **usage,
        "guest_limit": limit,
        "remaining": max(0, limit - usage["guest_requests"]),
    }


def _session_view(s: dict) -> dict:
    return {
        "session_id": s["session_id"],
        "created_at": s["created_at"],
        "documents": s.get("documents", []),
        "interview": s.get("interview", {}),
        "flags": sess.context_flags(s),
        "usage": _usage_view(s),
        "messages": [
            {
                "id": m["id"],
                "role": m["role"],
                "content": m["content"],
                "meta": m.get("meta", {}),
                "ts": m["ts"],
            }
            for m in s.get("messages", [])
        ],
    }


# =====================================================================
# Documents (knowledge base ingestion)
# =====================================================================


async def _read_upload_bounded(file: UploadFile, limit: int) -> bytes:
    """Read an upload in chunks, aborting the moment the configured byte
    limit is exceeded — memory stays bounded by ``limit`` (+ one chunk)
    instead of however large a body the client chooses to send."""
    parts: list[bytes] = []
    total = 0
    while chunk := await file.read(1024 * 1024):
        total += len(chunk)
        if total > limit:
            raise HTTPException(
                413,
                f"File too large. Maximum is {limit} bytes.",
            )
        parts.append(chunk)
    return b"".join(parts)


@app.post("/api/documents/upload")
async def upload_document(
    request: Request,
    file: UploadFile | None = File(None),
    session_id: str = Form(...),
    doc_type: str = Form("other"),
):
    session = require_session(request, session_id)
    if doc_type not in DOC_TYPES:
        raise HTTPException(400, f"doc_type must be one of {DOC_TYPES}")

    if file is None or not file.filename:
        raise HTTPException(400, "No file provided (send multipart 'file' or use /api/documents/text)")

    data = await _read_upload_bounded(file, max_upload_bytes())
    try:
        # Parsing is CPU-heavy; keep it off the event loop.
        parsed = await asyncio.to_thread(parse_upload, file.filename, data)
    except ParseError as e:
        raise HTTPException(422, str(e))

    return await asyncio.to_thread(_ingest, session, doc_type, file.filename, parsed, len(data))


@app.post("/api/documents/text")
async def upload_text_document(req: TextDocumentRequest, request: Request):
    session = require_session(request, req.session_id)
    if req.doc_type not in DOC_TYPES:
        raise HTTPException(400, f"doc_type must be one of {DOC_TYPES}")
    try:
        parsed = await asyncio.to_thread(parse_pasted_text, req.text)
    except ParseError as e:
        raise HTTPException(422, str(e))
    name = req.name or "pasted-text"
    if "." not in name:
        name += ".txt"
    return await asyncio.to_thread(
        _ingest,
        session,
        req.doc_type,
        name,
        parsed,
        len(req.text.encode("utf-8")),
    )


def _ingest(session: dict, doc_type: str, filename: str, parsed, size_bytes: int) -> dict:
    """Ingest parsed text into Chroma. Synchronous (embedding + disk I/O);
    callers run it via ``asyncio.to_thread`` off the event loop."""
    doc_limit = max_documents_per_session()
    if len(session.get("documents", [])) >= doc_limit:
        raise HTTPException(
            413,
            f"Document limit reached ({doc_limit} per session). Delete a document before uploading more.",
        )
    byte_limit = max_session_upload_bytes()
    total_bytes = sess.total_upload_bytes(session)
    if total_bytes + size_bytes > byte_limit:
        raise HTTPException(
            413,
            f"Session storage limit reached ({total_bytes + size_bytes} bytes). "
            f"Maximum is {byte_limit} bytes per session.",
        )

    store = VectorStore(session["session_id"])
    t0 = time.time()

    try:
        result = store.add_document(parsed.text, doc_type, filename)
    except ChunkLimitError as e:
        raise HTTPException(413, str(e)) from e

    doc_record = {
        "doc_id": result.doc_id,
        "name": filename,
        "doc_type": doc_type,
        "word_count": parsed.word_count,
        "chunk_count": result.chunk_count,
        "pages": parsed.pages,
        "parser": parsed.parser,
        "keywords": result.keywords[:20],
        "size_bytes": size_bytes,
        "created_at": time.time(),
    }
    sess.add_document(session, doc_record)

    log.info("ingested %s (%s, %d words, %d chunks) in %.2fs",
             filename, doc_type, parsed.word_count, result.chunk_count, time.time() - t0)

    return {
        "document": doc_record,
        "flags": sess.context_flags(session),
        "warning": parsed.warning,
        "store_stats": store.stats(),
    }


@app.get("/api/documents/{sid}")
async def list_documents(sid: str, request: Request):
    session = require_session(request, sid)
    return {"documents": session.get("documents", []), "flags": sess.context_flags(session)}


@app.delete("/api/documents/{sid}/{doc_id}")
async def delete_document(sid: str, doc_id: str, request: Request):
    session = require_session(request, sid)
    removed = sess.remove_document(session, doc_id)
    if removed is None:
        raise HTTPException(404, "Document not found")
    store = VectorStore(sid)
    removed_chunks = store.delete_document(doc_id)
    return {"deleted": True, "removed_chunks": removed_chunks, "flags": sess.context_flags(session)}


# =====================================================================
# Chat — run the LangGraph pipeline
# =====================================================================


@app.post("/api/chat")
async def chat(req: ChatRequest, request: Request):
    session = require_session(request, req.session_id)
    api_key = (req.api_key or "").strip()
    resolution = resolve_provider_info(req.provider, api_key=api_key or None)

    # Per-IP daily budget for server-funded turns: the per-session cap below
    # can be rotated away by starting a new session, this one cannot. BYOK
    # turns are exempt (the caller's provider pays) but remain subject to the
    # per-minute IP rate limits in the middleware.
    ip_daily_limit = guest_chat_ip_daily_limit()
    ip_key = client_ip(request)
    if not resolution.byok and ip_daily_limit > 0:
        ip_allowed, _ip_remaining, ip_retry_after = guest_ip_budget.peek(ip_key, ip_daily_limit)
        if not ip_allowed:
            observability.record_rate_limit("guest_ip_daily")
            raise HTTPException(
                429,
                "Daily free chat limit for your network has been reached. "
                "Add your own provider API key in the sidebar to keep chatting "
                "(your key is never stored); starting a new session does not "
                "reset this limit, which resets at midnight UTC.",
                headers={
                    "X-Guest-IP-Limit": str(ip_daily_limit),
                    "X-Guest-IP-Remaining": "0",
                    "Retry-After": str(max(1, math.ceil(ip_retry_after))),
                },
            )

    allowed, _remaining = sess.consume_chat_quota(
        session, guest_chat_limit(), byok=resolution.byok
    )
    if not resolution.byok and allowed and ip_daily_limit > 0:
        guest_ip_budget.record(ip_key)
    if not allowed:
        raise HTTPException(
            429,
            "Free guest chat limit reached. Add your own provider API key in the "
            "sidebar to keep chatting, or start a new session.",
            headers={
                "X-Guest-Limit": str(guest_chat_limit()),
                "X-Guest-Limit-Remaining": "0",
            },
        )

    mode = req.mode if req.mode in ("auto", *INTERVIEW_TYPES) else "auto"
    sess.update_interview(session, mode=mode)

    iv = session["interview"]
    state = {
        "session_id": session["session_id"],
        "user_message": req.message.strip(),
        "history": sess.history_excerpt(session),
        "selected_mode": mode,
        "provider": resolution.provider,
        "api_key": api_key if resolution.byok else "",
        "provider_requested": resolution.requested,
        "provider_used": resolution.provider,
        "fallback_used": resolution.fallback_used,
        "fallback_reason": resolution.fallback_reason,
        "pending_question": iv.get("pending_question", ""),
        "asked_questions": list(iv.get("asked_questions") or []),
        "interview_current_type": iv.get("current_type", ""),
        "turn_count": iv.get("turn_count", 0),
        "doc_types_present": [d.get("doc_type") for d in session.get("documents", [])],
    }

    t0 = time.time()
    try:
        # run the blocking LangGraph pipeline off the event loop
        result = await asyncio.to_thread(copilot_graph.invoke, state)
    except Exception as e:
        log.exception("pipeline failed")
        raise HTTPException(500, f"Pipeline error: {e}")

    elapsed = time.time() - t0

    provider_used = result.get("provider_used") or resolution.provider
    fallback_used = bool(result.get("fallback_used", resolution.fallback_used))
    fallback_reason = result.get("fallback_reason") or resolution.fallback_reason
    used_info = llm_info(provider_used, (api_key or None) if resolution.byok else None)
    byok_used = resolution.byok
    request.state.provider_used = provider_used
    request.state.fallback_used = fallback_used
    if fallback_used:
        observability.record_fallback(fallback_reason or "provider fallback")

    # ---- persist session updates ----
    sess.add_message(session, "user", req.message.strip())
    meta = {
        "intent": result.get("intent"),
        "interview_type": result.get("interview_type"),
        "sources": result.get("sources") or [],
        "pipeline": result.get("pipeline") or [],
        "provider": used_info.provider,
        "model": used_info.model,
        "provider_requested": resolution.requested,
        "provider_used": provider_used,
        "byok_used": byok_used,
        "fallback_used": fallback_used,
        "fallback_reason": fallback_reason,
        "evaluation": result.get("evaluation"),
        "usage": _usage_view(session),
        "elapsed_s": round(elapsed, 2),
    }
    sess.add_message(session, "assistant", result.get("response", ""), meta)

    sess.update_interview(
        session,
        current_type=result.get("new_interview_type", ""),
        pending_question=result.get("new_pending_question", ""),
        asked_questions=result.get("updated_asked_questions", iv.get("asked_questions") or []),
        turn_count=iv.get("turn_count", 0) + (result.get("turn_increment", 0) or 0),
    )
    if result.get("score_to_append"):
        iv["scores"].append(result["score_to_append"])
        sess.update_interview(session, scores=iv["scores"])

    return {
        "response": result.get("response", ""),
        "intent": result.get("intent", "general"),
        "interview_type": result.get("interview_type", ""),
        "evaluation": result.get("evaluation"),
        "sources": result.get("sources") or [],
        "pipeline": result.get("pipeline") or [],
        "provider": used_info.provider,
        "model": used_info.model,
        "provider_requested": resolution.requested,
        "provider_used": provider_used,
        "byok_used": byok_used,
        "fallback_used": fallback_used,
        "fallback_reason": fallback_reason,
        "flags": sess.context_flags(session),
        "usage": _usage_view(session),
        "elapsed_s": round(elapsed, 2),
    }
