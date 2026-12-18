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
│                    │  fetch NEXT_PUBLIC_API_BASE/api/* (build-time; see Deployment)
▼
┌────────────────────────── FastAPI backend (port 8000 internally, uv-managed;
│                            its own public https:// host in production)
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
| `APP_ENV` | `development` | `production` requires explicit CORS, marks cookies `Secure`, and defaults the session cookie to `SameSite=None` (cross-site Vercel → API) |
| `SESSION_COOKIE_SAMESITE` | `lax` dev / `none` prod | Session-cookie `SameSite`: `lax`, `strict`, or `none`; `none` always forces `Secure`. Set `lax` only for same-origin production |
| `NEXT_PUBLIC_API_BASE` (frontend, build-time) | — | Public base URL of the FastAPI backend baked into the browser bundle; required for local dev and Vercel production (see Deployment) |
| `LOG_FORMAT` | `text` | `json` emits structured request logs |
| `TRUST_PROXY` | `false` | Trust `X-Forwarded-For` only behind a known proxy (else every visitor shares the proxy's IP bucket) |
| `TRUSTED_PROXY_HOPS` | `1` | Trusted proxies in front of the app; the client IP is taken that many entries from the end of `X-Forwarded-For` |
| `CORS_ORIGINS` | local dev origins | Comma-separated origins; never `*` in production |
| `MAX_UPLOAD_BYTES` | `8388608` | Per-file upload limit (enforced while streaming the body in) |
| `MAX_DOCUMENTS_PER_SESSION` | `20` | Documents allowed per session |
| `MAX_SESSION_UPLOAD_BYTES` | `33554432` | Total uploaded bytes per session |
| `MAX_DOCUMENT_PAGES` | `100` | Maximum PDF pages examined per document |
| `MAX_PARSED_TEXT_CHARS` | `1000000` | Maximum extracted text per document |
| `MAX_CHUNKS_PER_DOCUMENT` | `1000` | Maximum embedding chunks per document |
| `SESSION_RETENTION_DAYS` | `7` | Delete idle sessions (JSON + Chroma) after this many days; `0` disables |
| `GUEST_CHAT_LIMIT` | `30` | Free chat turns per session before a visitor must supply a key (a demo guardrail — rotating sessions resets it) |
| `GUEST_CHAT_IP_DAILY_LIMIT` | `100` | Server-funded (non-BYOK) chat turns per client IP per UTC day, shared across that IP's sessions; `0` disables |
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
(`SameSite=Lax` in development; `SameSite=None; Secure` by default in
production, configurable via `SESSION_COOKIE_SAMESITE` — the production default
is what lets the cookie accompany cross-site fetches from a separately hosted
frontend such as Vercel to this API; see Deployment). Only a SHA-256 hash of the random
token is written to the session JSON. Browser clients send the cookie
automatically; scripts can use `Authorization: Bearer <token>` instead. Every
session-owned endpoint (`/api/sessions/{sid}`, `/api/documents/*`, `/api/chat`)
returns `401` for a missing/invalid token and `404` for an unknown session.

Free guest sessions include `GUEST_CHAT_LIMIT` chat turns. That per-session
cap is a demo guardrail, not an abuse boundary — a guest can start a new
session — so server-funded (non-BYOK) turns additionally draw on
`GUEST_CHAT_IP_DAILY_LIMIT` per client IP per day, shared across that IP's
sessions. Visitors can paste their own provider key in the sidebar; the key
is forwarded with the chat request (never stored server-side), removes both
guest caps by design (their provider pays), and remains subject to the
per-minute IP rate limits. Demo Mode remains the zero-key fallback, so the
whole product still works with a dummy/no API key.

### Abuse control and CORS

Requests are token-bucket limited per client IP (global + chat/upload/session
creation) and return `429` with `Retry-After` and `X-RateLimit-*` headers.
The buckets (like the daily guest budget) are process-local: they reset on
restart and are not shared between instances, so the supported deployment
shape is a single instance — see Deployment.
Uploads also enforce per-session document count and total byte quotas. In
development CORS defaults to `http://localhost:3000` and
`http://127.0.0.1:3000`; production refuses to start unless `CORS_ORIGINS` is
explicit and does not contain `*`. Credentials are enabled only for explicit
origins.

Open the app at `http://localhost:3000`. If you use `127.0.0.1` instead, use it
for `NEXT_PUBLIC_API_BASE` too — in development the session cookie is
`SameSite=Lax`, so mixing `127.0.0.1` and `localhost` drops the cookie and
session-authenticated requests return 401. Next's LAN URL
(`http://192.168.x.x:3000`) is not in the default allowlist; add it to
`CORS_ORIGINS` in `backend/.env` if you need it.

CORS alone does not authenticate anything: the browser still has to *send*
the session cookie, and `SameSite` decides whether it may. `Lax` cookies are
withheld from cross-site requests (they only ride along on same-site requests
and top-level GET navigations), so a frontend on one host fetching an API on
another — the default Vercel + separate-API-host shape — gets `401` on every
session-owned endpoint even with the origin allowlisted and
`credentials: "include"`… unless the cookie is `SameSite=None; Secure`, which
is the production default here. See Deployment below.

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

## Deployment: Vercel frontend + separately hosted FastAPI backend

The frontend and the API are different hosts in production, and both halves
of that path must be configured explicitly:

| Piece | Runs where | Public URL |
|-------|------------|------------|
| Frontend (Next.js) | Vercel — `next build`, no gateway in front of it | `https://<your-app>.vercel.app` |
| Backend (FastAPI) | Any host/container that serves `backend/` on port 8000 (`backend/Dockerfile`, or `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000`) behind HTTPS, with a persistent `DATA_DIR` volume for sessions/Chroma | `https://<your-api-host>` |

### Recipe at a glance

1. **Deploy the backend** (§1 below) and note its exact public `https://` URL.
2. **Verify it directly** (health, readiness, cookie — commands below).
3. **Set the backend environment** (§1): `APP_ENV=production` and
   `CORS_ORIGINS=https://<your-app>.vercel.app` are required; the proxy/IP
   and retention settings in the table below are the deployment defaults.
4. **Set the frontend build variable** (§2): `NEXT_PUBLIC_API_BASE` in Vercel
   for **both Production and Preview** scopes (env vars are per-environment;
   a Production-only variable fails every preview build by design).
5. **Redeploy the frontend** — the variable is baked in at build time.
6. **Smoke-test in a browser**: chat turn + document upload on the deployed
   site, watching for `401` (cookie) or CORS errors in DevTools → Network.

| Side | Variable | Required value / notes |
|------|----------|------------------------|
| Backend | `APP_ENV` | `production` (explicit CORS required, `Secure` + `SameSite=None` session cookie) |
| Backend | `CORS_ORIGINS` | Exact frontend origin `https://<your-app>.vercel.app`, no trailing slash; add preview origins explicitly if previews should call it |
| Backend | `TRUST_PROXY` / `TRUSTED_PROXY_HOPS` | `true` / `1` behind a single-proxy host (Render blueprint default); count your proxies elsewhere |
| Backend | `GUEST_CHAT_IP_DAILY_LIMIT` | Daily server-funded chat budget per IP (default `100`) |
| Backend | `SESSION_RETENTION_DAYS` | Idle-session lifetime before sweep deletion (default `7`) |
| Backend | `DATA_DIR` | Where sessions/Chroma persist; mount a persistent volume here if data must survive restarts |
| Backend | `GOOGLE_API_KEY` (or Groq/OpenRouter) | Optional secret — backend host only; without one the API runs in Demo Mode |
| Frontend (Vercel) | `NEXT_PUBLIC_API_BASE` | `https://<your-api-host>` — public by design, build-time only; set for Production **and** Preview |

Health, readiness, and cookie checks against the deployed backend:

```bash
curl -f https://<your-api-host>/api/health    # liveness: status/provider/embeddings snapshot
curl -f https://<your-api-host>/api/ready     # readiness: storage/Chroma/embeddings (add ?deep=true for a live provider call)
# Session cookie must be SameSite=none + Secure in production, or browsers
# will withhold it from cross-site calls and chat/uploads return 401:
curl -si -X POST https://<your-api-host>/api/sessions \
  -H "Origin: https://<your-app>.vercel.app" | grep -i set-cookie
# → set-cookie: pp_session=…; HttpOnly; Path=/; SameSite=none; Secure
#   plus access-control-allow-origin echoing your exact Vercel origin
```

### 1. Deploy the backend first and note its public URL

Deploy `backend/` wherever you like (Render, Railway, Fly.io, a VPS, …) and
confirm `https://<your-api-host>/api/health` returns `{"status": "ok", …}`.

**On Render (free, blueprint included):** this repo ships a `render.yaml`
Blueprint for a free Docker web service (`backend/Dockerfile`, health check
`/api/health`). In the Render dashboard choose **New + → Blueprint**, select
this repo, and Render prompts for the one value it cannot guess:

| Render env var | Value | Notes |
|---------------|-------|-------|
| `APP_ENV` | `production` | Set by the blueprint. Makes the session cookie `SameSite=None; Secure` and requires explicit CORS |
| `CORS_ORIGINS` | `https://<your-app>.vercel.app` | **The only value you must supply** — copy your exact Vercel domain from the Vercel dashboard; scheme + host, no trailing slash. The blueprint prompts for it (`sync: false`) |
| `GOOGLE_API_KEY` | *(optional)* | Add later under the service's **Environment** tab. One provider key is enough for live AI (Gemini recommended — it also powers embeddings, keeping uploads off the local model on the free plan's small RAM); without any key the service runs in Demo Mode |

Do **not** set `PORT` (Render injects it; the Dockerfile listens on
`${PORT:-8000}`), `DATA_DIR`, or `SESSION_COOKIE_SAMESITE` (defaults are
correct for this host). The first build takes several minutes (large image,
embedding model baked in). The service gets a URL like
`https://preppilot-api.onrender.com` — use the exact URL shown in the Render
dashboard (the name may differ if `preppilot-api` was taken). Free-plan
behaviour to expect: it spins down when idle (first request after idle takes
~a minute to wake) and its filesystem is ephemeral, so sessions and uploads
reset on restart/redeploy — fine for demo use; a persistent disk, a paid
plan, or another host removes both limits with no code changes.

In the backend's environment generally (`backend/.env`, see
`backend/.env.example`) set:

```dotenv
APP_ENV=production
CORS_ORIGINS=https://<your-app>.vercel.app
# No SESSION_COOKIE_SAMESITE needed: production defaults to `none`.
```

- `CORS_ORIGINS` is the exact Vercel origin — scheme + host, no trailing
  slash or path, never `*` in production. Add preview deployment origins
  explicitly if you want previews to call this backend.
- The session cookie is the other half. A page on `*.vercel.app` fetching
  `https://<your-api-host>` is a **cross-site** request, and browsers withhold
  `SameSite=Lax` cookies from cross-site fetches. With `Lax`, session creation
  would appear to work but `GET /api/sessions/{id}`, uploads, and chat would
  then return `401` — even though CORS allows the origin. Production
  therefore defaults to `SameSite=None` via `SESSION_COOKIE_SAMESITE`, with
  `Secure` forced (browsers reject `None` without it). That is why the API
  must be on **HTTPS**: an `http://` API URL would be blocked as mixed
  content from the https page and could not carry the `Secure` cookie.
  (`SameSite=None` gives up the browser's built-in CSRF protection that
  `Lax` provides; set `SESSION_COOKIE_SAMESITE=lax` explicitly only if you
  proxy the API same-origin behind the frontend host instead.)

### Storage, client IPs, and abuse limits — the single-instance choice

Sessions and Chroma data live under `DATA_DIR` on local disk, and the rate
limiter + daily guest budget are process-local counters. That combination is
a deliberate choice for the topology above: **one backend instance**, with
`DATA_DIR` on a persistent volume if you want data to survive restarts (on
Render that means a paid plan with a disk mounted at `/app/data`; the free
plan's filesystem is ephemeral and sessions/uploads reset when the service
restarts or redeploys). In production the backend logs a warning saying
exactly this at startup. Stored guest data has a bounded lifetime either
way: sessions idle longer than `SESSION_RETENTION_DAYS` (default 7) are
deleted — session JSON and Chroma collection — by a periodic sweep, and
starting a new chat in the UI deletes the previous session immediately.
Running multiple instances is **not** supported
with this storage: each would see only its own sessions, documents, and
counters. Scaling out means moving sessions/Chroma to shared storage and
the limiters to a shared store (e.g. Redis) — neither is needed at demo scale.

Client IPs behind a proxy need one explicit decision. With
`TRUST_PROXY=false` every visitor appears as the proxy's IP and shares a
single rate-limit bucket; with it on, the client is taken
`TRUSTED_PROXY_HOPS` entries from the end of `X-Forwarded-For` (each trusted
proxy appends the address it saw; earlier entries are unverified claims a
client could spoof). The Render blueprint sets `TRUST_PROXY=true` with
`TRUSTED_PROXY_HOPS=1` for Render's single proxy layer — sanity-check it by
creating sessions rapidly from two different networks (e.g. Wi-Fi and phone
hotspot): if the second network is throttled by the first's traffic, the hop
count doesn't match your host's proxy chain and buckets are being shared.
On other hosts, set the hop count to however many trusted proxies front the
app, and never enable `TRUST_PROXY` when the app is directly internet-facing.

Abuse posture in one paragraph: per-minute per-IP buckets limit burst rate
for everyone (including BYOK); the per-session guest cap is only a demo
guardrail; and `GUEST_CHAT_IP_DAILY_LIMIT` caps what the deployment itself
funds per IP per day across all of its sessions. Before exposing
server-funded provider keys to broad traffic, lower that daily limit, set
spending caps on the provider side as the durable boundary, and revisit the
single-instance limits above.

### Operations: stale sessions and Chroma cleanup

The retention sweep (above) runs automatically at startup and then hourly,
deleting expired session JSON files *and* their `sess-*` Chroma collections,
plus any orphan `sess-*` collections whose session file is already gone
(leftovers from manual file deletions or failed cleanups). To run it on
demand against a checkout/container where `backend/data` lives, and see
what it did:

```bash
cd backend
uv run python -m app.rag.retention
# → {"expired": N, "deleted": N, "orphans_deleted": N, "errors": N}
# Shorten the window for one run only:
SESSION_RETENTION_DAYS=1 uv run python -m app.rag.retention
```

Inventory checks before/after:

```bash
ls backend/data/sessions/*.json 2>/dev/null | wc -l   # live session files
du -sh backend/data/chroma                            # vector store size
```

To delete one session immediately (rather than waiting for the sweep):
the UI's **New chat** deletes the previous session server-side; via the API,
`DELETE /api/sessions/{id}` with the session cookie (browser) or
`Authorization: Bearer <token>` removes both its JSON and its Chroma
collection. If you delete session files by hand, don't stop there — the
next sweep's orphan pass removes the matching `sess-*` collection, or run
the sweep command above right away.

### 2. Point the Vercel build at that URL — at build time

In the Vercel project: **Settings → Environment Variables**, add the variable
scoped to **Production and Preview** (tick both environments on the same
variable — scopes are per-environment, so a Production-only variable fails
every preview build with the error in the troubleshooting table):

```dotenv
NEXT_PUBLIC_API_BASE=https://<your-api-host>
```

Bare origin, no trailing slash or path. Two consequences of how Next works:

- **Build-time, not runtime.** `NEXT_PUBLIC_*` values are inlined into the
  browser bundle when `next build` runs. Setting the variable after a deploy,
  or changing it without redeploying, has no effect on the live site — always
  **redeploy** after changing it (clearing the build cache if in doubt).
- **Missing means broken, so the build fails.** Without the variable the
  client falls back to the sandbox same-origin gateway
  (`?XTransformPort=8000`), which does not exist on Vercel — every API call
  would 404 against Vercel itself. `next.config.ts` therefore fails the
  Vercel production build when `NEXT_PUBLIC_API_BASE` is unset, and warns if
  it is an `http://` or `localhost` URL a visitor's browser cannot use. (A
  self-hosted Docker frontend gets the same rule via
  `--build-arg NEXT_PUBLIC_API_BASE=https://<your-api-host>`; see the
  `Dockerfile`.)

### Troubleshooting the split-host path

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| Build fails with “NEXT_PUBLIC_API_BASE is not set” | Variable missing for that Vercel environment scope (Production-only variables don't cover Preview builds) | Add the Preview scope to the same variable and redeploy |
| API calls 404 from the deployed site | Stale bundle built before the variable was set, or wrong host | Redeploy after setting the variable; check `…/api/health` on that exact host |
| Browser CORS error naming your Vercel origin | Origin not in the backend's `CORS_ORIGINS` | Add the exact `https://<your-app>.vercel.app` origin, restart backend |
| Session created, then `401` on chat/uploads | Cookie not sent cross-site: backend not in production mode (`SameSite=Lax`), or API served over `http://` so the `Secure; SameSite=None` cookie is rejected | `APP_ENV=production` on the backend and an `https://` API URL in `NEXT_PUBLIC_API_BASE` |
| Works on `localhost`, fails deployed | `NEXT_PUBLIC_API_BASE` still `http://localhost:8000` in the build | Set the public `https://` API URL in Vercel and redeploy |
| Backend slow to wake / sessions vanish on render.com | Free plan spun the service down and its disk is ephemeral | Expected on the free plan; upgrade/persistent disk or another host if it matters — no code change needed |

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
