# Prep Pilot ✈️

**Practice the interview before it happens.**

Prep Pilot is an AI interview coach and resume tailor. Upload your resumes, work experience, education, and target job descriptions. It builds a private knowledge base, then runs realistic interview rounds and rewrites your resume against the role — grounded in *your* documents via a RAG agentic pipeline.

Works with or without uploaded context: with documents every answer is grounded in your experience; without them, agents fall back to high-quality general coaching (and a full Demo Mode that needs no API keys).





https://github.com/user-attachments/assets/c5050419-9d15-4a02-9bb9-96215a6b67b8





---

## Features

- **Interview practice** — four round types: HR / behavioral, Technical, Coding, Culture-Fit. One question at a time, scored feedback on every answer (relevance, structure, depth, communication + STAR analysis).
- **Resume tailoring** — keyword mirroring and ATS-oriented rewrites optimized against a target job description.
- **Resume critique** — rubric + rewritten bullets for any draft you paste.
- **Agent pipeline trace** — see which agent ran and which documents grounded the reply.
- **Demo Mode** — template coaching + real heuristic scoring (STAR detection, keyword overlap) with zero API keys.
- **Switchable free-tier LLMs** — Google Gemini (recommended), Groq, or OpenRouter.

---

## Architecture

```
┌────────────────────────── Next.js 16 frontend (port 3000)
│   Landing + workspace: chat, document upload, mode/model selectors,
│   scorecards, agent pipeline trace
│                    │  fetch /api/*  (or NEXT_PUBLIC_API_BASE)
▼
┌────────────────────────── FastAPI backend (port 8000, uv-managed)
│
│   LangGraph pipeline:
│
│            ┌────────┐     ┌─────────┐   ┌─────────────────────┐
│   message →│ router │ →   │ context │ → │ interview coach     │
│            │ (DSPy) │     │ (RAG)   │   │  hr|tech|coding|fit │
│            └────────┘     └─────────┘   ├─────────────────────┤
│                                       │ resume tailor       │
│                                       ├─────────────────────┤
│                                       │ resume critic       │
│                                       ├─────────────────────┤
│                                       │ general assistant   │
│                                       └─────────────────────┘
│
│   • ChromaDB vector store (one collection per session)
│   • Gemini / Groq / OpenRouter (LangChain) — switchable
│   • DSPy for structured intent routing + answer scoring
│   • pypdf + python-docx document parsing
│   • Demo Mode: heuristic STAR/keyword analysis, no key needed
└──────────────────────────────────────────────────────────────
```

**Key paths**

| Path | Purpose |
|------|---------|
| `backend/app/agents/` | LangGraph graph, nodes, prompts, fallbacks, state |
| `backend/app/rag/` | PDF/DOCX/TXT parser, ChromaDB store, sessions |
| `backend/app/llm/` | LangChain LLM factory + DSPy config |
| `backend/app/eval/` | Heuristic STAR / keyword scoring |
| `src/components/copilot/` | Chat UI, sidebar, scorecards, pipeline trace |
| `src/components/landing/` | Landing page |

---

## Quick start

### Prerequisites

- **Node.js 20+** (or Bun)
- **Python 3.13** — `uv` installs it from `backend/.python-version` if needed
- **[uv](https://docs.astral.sh/uv/)** (Python package manager)

### 1. Backend

```bash
cd backend
cp .env.example .env          # add at least one API key for full AI mode
uv sync
bash run.sh                   # or: uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Backend listens on **http://localhost:8000**.

### 2. Frontend

```bash
# from repo root
bun install                   # or: npm install / pnpm install
# required for local dev: point the browser at FastAPI
echo 'NEXT_PUBLIC_API_BASE=http://localhost:8000' > .env.local
bun run dev                   # or: npm run dev — http://localhost:3000
```

`NEXT_PUBLIC_API_BASE` is **required** for local development. Without it the
client falls back to the sandbox-style same-origin gateway
(`?XTransformPort=8000`), which only exists behind that gateway. `next dev` has
no such proxy, so API calls return 404. Restart `next dev` after changing
`.env.local` — Next reads the value when the dev server starts.

### 3. API keys (free tiers)

Edit `backend/.env` — you only need **one**:

| Provider | Get key | Env var | Notes |
|----------|---------|---------|-------|
| **Google Gemini** ⭐ | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) | `GOOGLE_API_KEY` | Most generous free tier; also powers embeddings |
| Groq | [console.groq.com/keys](https://console.groq.com/keys) | `GROQ_API_KEY` | Very fast free inference |
| OpenRouter | [openrouter.ai/keys](https://openrouter.ai/keys) | `OPENROUTER_API_KEY` | Use models ending in `:free` |

No key? The app runs in **Demo Mode**. Switch providers anytime from the sidebar; `MODEL_PROVIDER` sets the default.

### Configuration

All settings are environment variables (see `backend/.env.example`):

| Variable | Default | Purpose |
|----------|---------|---------|
| `MODEL_PROVIDER` | `gemini` | Default provider: `gemini`, `groq`, `openrouter`, or `demo` |
| `LLM_TEMPERATURE` | `0.7` | Sampling temperature for chat models |
| `RAG_TOP_K` | `8` | Chunks retrieved per knowledge base query |
| `DATA_DIR` | `backend/data` | Session JSON + Chroma persistence directory |
| `APP_ENV` | `development` | `production` requires explicit CORS and marks cookies `Secure` |
| `LOG_FORMAT` | `text` | `json` emits structured request logs |
| `TRUST_PROXY` | `false` | Trust `X-Forwarded-For` only behind a known proxy |
| `CORS_ORIGINS` | local dev origins | Comma-separated origins; never `*` in production |
| `MAX_UPLOAD_BYTES` | `8388608` | Per-file upload limit |
| `MAX_DOCUMENTS_PER_SESSION` | `20` | Documents allowed per session |
| `MAX_SESSION_UPLOAD_BYTES` | `33554432` | Total uploaded bytes per session |
| `GUEST_CHAT_LIMIT` | `30` | Free chat turns before a visitor must supply a key |
| `RATE_LIMIT_*_PER_MIN` | see `.env.example` | Per-IP limits for global, chat, upload and session creation |
| `EMBEDDING_PROVIDER` | `gemini` | `gemini` uses `text-embedding-004` when a key exists |
| `EMBEDDING_PREWARM` | `auto` | `auto` warms when cached, `always` downloads at startup, `off` stays lazy |
| `EMBEDDING_READY_REQUIRED` | `false` | Fail readiness/startup when the local embedding model is not ready |

The local MiniLM model is baked into the Docker image and cached under
`/app/.cache/chroma`, so uploads never pay the one-time download in production.
Chat with no documents never loads the embedding model at all. Warmup is
reported in `GET /api/health` and `GET /api/ready`.

### Sessions, guest limits, and bring-your-own-key

`POST /api/sessions` creates a session and sets an HttpOnly `pp_session` cookie
(`SameSite=Lax`, `Secure` in production). Only a SHA-256 hash of the random
token is written to the session JSON. Browser clients send the cookie
automatically; scripts can use `Authorization: Bearer <token>` instead. Every
session-owned endpoint (`/api/sessions/{sid}`, `/api/documents/*`, `/api/chat`)
returns `401` for a missing/invalid token and `404` for an unknown session.

Free guest sessions include `GUEST_CHAT_LIMIT` chat turns. Visitors can paste
their own provider key in the sidebar; the key is forwarded with the chat
request (never stored server-side) and removes the guest cap. Demo Mode remains
the zero-key fallback, so the whole product still works with a dummy/no API key.

### Abuse control and CORS

Requests are token-bucket limited per client IP (global + chat/upload/session
creation) and return `429` with `Retry-After` and `X-RateLimit-*` headers.
Uploads also enforce per-session document count and total byte quotas. In
development CORS defaults to `http://localhost:3000` and
`http://127.0.0.1:3000`; production refuses to start unless `CORS_ORIGINS` is
explicit and does not contain `*`. Credentials are enabled only for explicit
origins.

Open the app at `http://localhost:3000`. If you use `127.0.0.1` instead, use it
for `NEXT_PUBLIC_API_BASE` too — the session cookie is `SameSite=Lax`, so
mixing `127.0.0.1` and `localhost` drops the cookie and session-authenticated
requests return 401. Next's LAN URL (`http://192.168.x.x:3000`) is not in the
default allowlist; add it to `CORS_ORIGINS` in `backend/.env` if you need it.

### Observability

| Endpoint | Purpose |
|----------|---------|
| `GET /api/health` | Cheap liveness check (status, default provider, embedding snapshot) |
| `GET /api/ready` | Storage/Chroma/embedding readiness; `?deep=true` adds a live provider call |
| `GET /api/metrics` | Request, latency, provider, token, cost and fallback counters |

Every response carries `X-Request-ID` (supplied or generated) and error bodies
include it. With `LOG_FORMAT=json`, requests log one JSON object per line with
route, status, latency, session hash, provider and fallback fields. Prompt
context is wrapped in explicit `<untrusted_*>` blocks and closing delimiters
inside uploaded content are escaped, so documents cannot end a context block
and inject instructions.

---

## Using it

1. Open the app → a session is created automatically.
2. **Upload context** (sidebar → Knowledge base): resume PDFs/DOCX/TXT, job descriptions, work experience, education — files or pasted text. Badges show what’s loaded.
3. **Pick a mode** (Auto / HR / Technical / Coding / Culture) and chat:
   - *“Start an HR round”* → question → answer → scorecard
   - *“Tailor my resume for this job”* → Resume Tailor (needs profile + JD)
   - Paste a resume draft → *“review my resume”* → rubric + rewritten bullets
   - *“How do I negotiate salary?”* → grounded career assistant
4. Every assistant message shows the **agent pipeline trace** and which documents grounded it.

---

## Scripts

| Script | Purpose |
|--------|---------|
| `backend/run.sh` | Install deps (if needed) and start FastAPI with reload |
| `scripts/test_backend.sh` | Curl-based smoke tests against a running backend |
| `scripts/make_test_pdfs.py` | Generate sample PDFs for manual testing |

---

## Tech stack

**Frontend:** Next.js 16 · TypeScript · Tailwind CSS 4 · shadcn/ui · Framer Motion · Fraunces / Geist typography  

**Backend:** FastAPI · uv · LangGraph · LangChain · DSPy · ChromaDB · pypdf · python-docx  

**LLMs:** Gemini / Groq / OpenRouter free tiers  

**Design:** Quiet-cockpit UI — warm paper background, clearance-green accent, attitude-indicator brand mark, restrained aviation motifs.

---

## License

MIT (or your preferred license — update as needed).

---

Built for job seekers who want realistic practice, not generic chat.


---

## Development & quality gates

### Demo Mode (zero keys)

Every backend endpoint and the full LangGraph pipeline run without API keys.
Unit tests, the eval smoke suite, and `docker compose up` all default to Demo Mode.

### Tests

```bash
cd backend
uv sync --group dev
uv run pytest -q
uv run python evals_runner.py --smoke   # router + state machine + heuristic agreement
```

### Docker

```bash
docker compose up --build
# frontend http://localhost:3000  ·  backend http://localhost:8000
```

### CI

GitHub Actions (`.github/workflows/ci.yml`) runs on every push:
- backend: ruff, pytest (demo mode), eval smoke gate
- frontend: install, lint, typecheck, production build

No secrets required for the default gate, and every step is blocking.

### Development status

Active development happens on `main`; pushes and pull requests there run the
full CI gate (lint, typecheck, tests, eval smoke, and a production build).
Packaging, observability, and hardening have landed — see the configuration and
observability sections above for the current runtime surface.
