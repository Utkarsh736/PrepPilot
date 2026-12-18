"""ChromaDB-backed personal knowledge base with embeddings.

Design
------
* One Chroma **collection per session** (namespace isolation between users).
* Embeddings: Google `text-embedding-004` when a Gemini key exists (free
  tier), otherwise ChromaDB's built-in MiniLM ONNX model (no key needed,
  ~80 MB one-time download, cached on disk).
* Every document is tagged with a `doc_type` (resume / job_description /
  work_experience / education / other) so retrieval can prefer the right
  slice of the knowledge base for each agent.
* Document metadata + extracted keywords are ALSO mirrored into the session
  JSON store, so the UI can list documents even without touching Chroma.
"""

from __future__ import annotations

import re
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from app.config import max_chunks_per_document, settings

# Chroma/langchain imports happen lazily inside VectorStore/_get_splitter:
# importing this module (health checks, demo chat with no documents) must not
# drag chromadb into RAM on small free-tier instances.
_splitter = None


def _get_splitter():
    global _splitter
    if _splitter is None:
        from langchain_text_splitters import RecursiveCharacterTextSplitter

        _splitter = RecursiveCharacterTextSplitter(
            chunk_size=900,
            chunk_overlap=120,
            separators=["\n\n", "\n", "• ", "- ", "|", ". ", " ", ""],
        )
    return _splitter


# ---------------------------------------------------------------------------
# Embeddings
# ---------------------------------------------------------------------------

_embedding_fn = None
_embedding_name = ""
_embedding_kind = ""
_embedding_initialized = False
_embedding_status = "not_loaded"
_embedding_error = ""
_embedding_init_lock = threading.Lock()
_warm_lock = threading.Lock()
_warm_started = False


class _LocalMiniLMEmbeddings:
    """LangChain adapter around one shared, process-wide MiniLM instance.

    Chroma's ONNX embedding function downloads lazily on first call. Language
    model warmup and the first upload can race, so every call goes through the
    same instance and the same lock.
    """

    def __init__(self, embedding_function):
        self._fn = embedding_function
        self._lock = threading.Lock()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        global _embedding_status, _embedding_error
        with self._lock:
            try:
                embeddings = self._fn(list(texts))
            except Exception as exc:
                _embedding_status = "error"
                _embedding_error = str(exc)[:300]
                raise
            _embedding_status = "ready"
            _embedding_error = ""
            return [list(map(float, embedding)) for embedding in embeddings]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


def _local_model_cache_present() -> bool:
    try:
        from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

        folder = Path(ONNXMiniLM_L6_V2.DOWNLOAD_PATH) / ONNXMiniLM_L6_V2.EXTRACTED_FOLDER_NAME
        return (folder / "model.onnx").is_file() and (folder / "tokenizer.json").is_file()
    except Exception:
        return False


def _get_embedding_function():
    """Gemini embeddings if a key exists, else one shared local MiniLM."""
    global _embedding_fn, _embedding_name, _embedding_kind, _embedding_initialized
    if _embedding_initialized:
        return _embedding_fn, _embedding_name

    with _embedding_init_lock:
        if _embedding_initialized:
            return _embedding_fn, _embedding_name

        use_gemini = settings.embedding_provider == "gemini" and settings.google_key
        if use_gemini:
            try:
                from langchain_google_genai import GoogleGenerativeAIEmbeddings

                _embedding_fn = GoogleGenerativeAIEmbeddings(
                    model="models/text-embedding-004"
                )
                _embedding_name = "gemini:text-embedding-004"
                _embedding_kind = "gemini"
                _embedding_initialized = True
                return _embedding_fn, _embedding_name
            except Exception:
                pass

        try:
            from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

            local = ONNXMiniLM_L6_V2()
            _embedding_fn = _LocalMiniLMEmbeddings(local)
            _embedding_name = "local:all-MiniLM-L6-v2 (chromadb onnx)"
            _embedding_kind = "local"
        except Exception as exc:
            # Let langchain-chroma use its own default as a last resort.
            _embedding_fn = None
            _embedding_name = "local:all-MiniLM-L6-v2 (chromadb default)"
            _embedding_kind = "local"
            _embedding_error = str(exc)[:300]

        _embedding_initialized = True
        return _embedding_fn, _embedding_name


def embedding_info() -> dict:
    _, name = _get_embedding_function()
    return {
        "provider": name,
        "kind": _embedding_kind or "local",
        "status": _embedding_status,
        "cache_present": _local_model_cache_present() if _embedding_kind == "local" else True,
        "error": _embedding_error,
    }


def embedding_status_info() -> dict:
    """Cheap health snapshot — never initializes the embedding backend."""
    kind = _embedding_kind or settings.embedding_provider
    return {
        "provider": _embedding_name or f"{settings.embedding_provider} (not loaded)",
        "kind": kind,
        "status": _embedding_status,
        "cache_present": _local_model_cache_present() if kind == "local" else True,
        "error": _embedding_error,
    }


# ---------------------------------------------------------------------------
# Keyword extraction (used for demo-mode grounding & UI chips)
# ---------------------------------------------------------------------------

_STOPWORDS = {
    "the", "and", "for", "with", "you", "your", "our", "are", "will", "have",
    "has", "was", "were", "this", "that", "from", "they", "their", "who",
    "whom", "what", "when", "where", "why", "how", "all", "any", "can",
    "may", "should", "must", "not", "but", "also", "into", "over", "than",
    "then", "them", "there", "these", "those", "been", "being", "each",
    "which", "while", "about", "such", "some", "more", "most", "other",
    "using", "use", "used", "work", "working", "team", "teams", "role",
    "roles", "job", "jobs", "years", "year", "experience", "experiences",
    "including", "include", "includes", "etc", "new", "one", "two", "three",
    "strong", "good", "great", "plus", "required", "preferred", "responsibilities",
    "requirements", "qualifications", "candidate", "candidates", "company",
    "ability", "skills", "skill", "knowledge", "related", "least", "well",
    "within", "across", "ensure", "support", "help", "looking", "join",
}

_SKILL_HINTS = {
    "python", "java", "javascript", "typescript", "react", "node", "nodejs",
    "sql", "nosql", "mongodb", "postgresql", "mysql", "aws", "gcp", "azure",
    "docker", "kubernetes", "git", "rest", "graphql", "api", "apis",
    "machine", "learning", "deep", "neural", "pandas", "numpy", "tensorflow",
    "pytorch", "scikit", "spark", "hadoop", "kafka", "redis", "linux",
    "c++", "c#", "go", "rust", "ruby", "php", "swift", "kotlin", "scala",
    "html", "css", "tailwind", "nextjs", "django", "flask", "fastapi",
    "spring", "microservices", "ci", "cd", "terraform", "jenkins",
    "agile", "scrum", "leadership", "communication", "mentorship",
}


def extract_keywords(text: str, limit: int = 25) -> list[str]:
    """Simple TF-based keyword extraction (demo grounding + match chips)."""
    words = re.findall(r"[A-Za-z][A-Za-z+#.]{1,24}", text.lower())
    counts: dict[str, int] = {}
    for w in words:
        if w in _STOPWORDS or len(w) < 3:
            continue
        counts[w] = counts.get(w, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [w for w, _ in ranked[:limit]]


# ---------------------------------------------------------------------------
# Store
# ---------------------------------------------------------------------------


class ChunkLimitError(ValueError):
    """A document would produce more embedding chunks than allowed."""


@dataclass
class StoredChunk:
    doc_id: str
    text: str
    doc_type: str
    doc_name: str


@dataclass
class AddResult:
    doc_id: str
    chunk_count: int
    keywords: list[str] = field(default_factory=list)


class VectorStore:
    """Thin wrapper around a per-session Chroma collection."""

    def __init__(self, session_id: str):
        from langchain_chroma import Chroma

        safe = re.sub(r"[^a-zA-Z0-9_-]", "-", session_id)[:60]
        self.collection_name = f"sess-{safe}"
        emb, _name = _get_embedding_function()
        self.db = Chroma(
            collection_name=self.collection_name,
            embedding_function=emb,  # None → chromadb default MiniLM
            persist_directory=str(settings.data_dir / "chroma"),
            collection_metadata={"hnsw:space": "cosine"},
        )

    # ------------------------------------------------------------------
    def add_document(
        self,
        text: str,
        doc_type: str,
        doc_name: str,
        doc_id: str | None = None,
    ) -> AddResult:
        doc_id = doc_id or uuid.uuid4().hex[:12]
        chunks = _get_splitter().split_text(text)
        if not chunks:
            chunks = [text[:900]]
        chunk_limit = max_chunks_per_document()
        if len(chunks) > chunk_limit:
            raise ChunkLimitError(
                f"This document would create {len(chunks)} knowledge-base chunks; "
                f"the maximum is {chunk_limit}. Upload a shorter excerpt."
            )

        metadatas = [
            {
                "doc_id": doc_id,
                "doc_type": doc_type,
                "doc_name": doc_name,
                "chunk_index": i,
            }
            for i in range(len(chunks))
        ]
        self.db.add_texts(texts=chunks, metadatas=metadatas, ids=[f"{doc_id}-{i}" for i in range(len(chunks))])
        return AddResult(
            doc_id=doc_id,
            chunk_count=len(chunks),
            keywords=extract_keywords(text),
        )

    # ------------------------------------------------------------------
    def delete_collection(self) -> bool:
        """Drop the whole session collection (session deletion)."""
        try:
            self.db.delete_collection()
            return True
        except Exception:
            return False

    # ------------------------------------------------------------------
    def delete_document(self, doc_id: str) -> int:
        """Remove all chunks of a document. Returns removed chunk count."""
        try:
            got = self.db.get(where={"doc_id": doc_id}, include=["metadatas"])
            ids = got.get("ids") or []
            if ids:
                self.db.delete(ids=ids)
            return len(ids)
        except Exception:
            return 0

    # ------------------------------------------------------------------
    def retrieve(
        self,
        query: str,
        doc_types: list[str] | None = None,
        top_k: int | None = None,
    ) -> list[StoredChunk]:
        """Semantic search with optional doc-type filter."""
        k = top_k or settings.rag_top_k
        # fetch a bit more when filtering, then trim
        fetch_k = k * 2 if doc_types else k
        try:
            if doc_types:
                results = self.db.similarity_search_with_relevance_scores(
                    query, k=fetch_k, filter={"doc_type": {"$in": doc_types}}
                )
            else:
                results = self.db.similarity_search_with_relevance_scores(query, k=fetch_k)
        except Exception:
            return []

        seen: set[str] = set()
        out: list[StoredChunk] = []
        for doc, score in results:
            meta = doc.metadata or {}
            key = f"{meta.get('doc_id')}:{hash(doc.page_content)}"
            if key in seen:
                continue
            seen.add(key)
            out.append(
                StoredChunk(
                    doc_id=str(meta.get("doc_id", "")),
                    text=doc.page_content,
                    doc_type=str(meta.get("doc_type", "other")),
                    doc_name=str(meta.get("doc_name", "document")),
                )
            )
            if len(out) >= k:
                break
        return out

    # ------------------------------------------------------------------
    def count(self) -> int:
        try:
            return self.db._collection.count()
        except Exception:
            return 0

    def stats(self) -> dict:
        """Aggregated counts per doc_type — powers the context badges."""
        try:
            got = self.db.get(include=["metadatas"])
        except Exception:
            return {"total": 0, "by_type": {}}
        by_type: dict[str, int] = {}
        for meta in got.get("metadatas") or []:
            t = str((meta or {}).get("doc_type", "other"))
            by_type[t] = by_type.get(t, 0) + 1
        return {"total": len(got.get("ids") or []), "by_type": by_type}


# ---------------------------------------------------------------------------
# Pre-warm the local embedding model so the first upload isn't slow
# ---------------------------------------------------------------------------


def _warm_embeddings() -> None:
    global _embedding_status, _embedding_error
    try:
        fn, _ = _get_embedding_function()
        if _embedding_kind != "local" or fn is None:
            return
        _embedding_status = "warming"
        fn.embed_query("warmup")
        _embedding_status = "ready"
        _embedding_error = ""
    except Exception as exc:
        _embedding_status = "error"
        _embedding_error = str(exc)[:300]


def prewarm_local_embeddings() -> None:
    """Warm the local MiniLM model according to EMBEDDING_PREWARM.

    * off    — never warm at startup.
    * auto   — warm only when the model cache is already present.
    * always — warm even when that means downloading the model first.

    Warmup is synchronous on purpose: the backend should not accept uploads
    while the embedding model is still loading, and a daemon thread can race
    with interpreter shutdown. Chat with no documents never calls this path,
    so a bare demo session stays instant and does not need the model at all.
    """
    global _warm_started

    mode = (settings.embedding_prewarm or "auto").lower()
    if mode not in ("auto", "always", "off"):
        mode = "auto"
    if mode == "off":
        return

    fn, _ = _get_embedding_function()
    if _embedding_kind != "local" or fn is None:
        return
    if mode == "auto" and not _local_model_cache_present():
        if settings.embedding_ready_required:
            raise RuntimeError(
                "EMBEDDING_READY_REQUIRED is set but the local embedding model "
                "is not cached; run with EMBEDDING_PREWARM=always to download it"
            )
        return

    with _warm_lock:
        if _warm_started:
            return
        _warm_started = True

    _warm_embeddings()

    if settings.embedding_ready_required and _embedding_status != "ready":
        raise RuntimeError(
            f"Embedding model is not ready: {_embedding_error or _embedding_status}"
        )
