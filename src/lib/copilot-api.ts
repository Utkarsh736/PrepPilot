/**
 * Prep Pilot API client.
 *
 * Routing rules:
 * - Production on Vercel (explicit, build-time): set
 *   `NEXT_PUBLIC_API_BASE=https://<fastapi-host>` in the Vercel project's
 *   Environment Variables (Production, and Preview if used) and deploy.
 *   Next inlines `NEXT_PUBLIC_*` into the client bundle at build time, so
 *   the value must be present when `next build` runs — changing a runtime
 *   env var after deployment (or setting it only on the server) never
 *   reaches the browser, and a redeploy is required. The FastAPI backend
 *   itself runs on a separate host (any HTTPS host serving the backend on
 *   its usual port 8000); point this at its public base URL, bare origin,
 *   no trailing path. `next.config.ts` fails the Vercel production build
 *   when this is unset, because the fallback below does not exist there.
 * - Local dev (required): set NEXT_PUBLIC_API_BASE=http://localhost:8000 in
 *   `.env.local` (see `.env.example`) to hit the FastAPI backend directly.
 *   Without it, `next dev` has no gateway to proxy the request and every
 *   API call returns 404.
 * - Sandbox (default when unset): requests go through the Caddy gateway
 *   using the `XTransformPort=8000` query param (same-origin, no CORS
 *   needed). There is no such gateway on Vercel, which is why production
 *   must set the variable explicitly.
 *
 * Every request sends cookies (`credentials: "include"`) so the HttpOnly
 * session token is attached automatically. On the split Vercel/API hosts
 * that cookie is cross-site, so the backend must issue it as
 * `SameSite=None; Secure` in production (its default when
 * `APP_ENV=production`) — a `SameSite=Lax` cookie would be withheld from
 * these fetches and session-authenticated calls would return 401 even
 * with CORS configured. See "Deployment" in the README.
 */

const API_BASE = (process.env.NEXT_PUBLIC_API_BASE ?? "").trim().replace(/\/+$/, "");
const BACKEND_PORT = 8000;

function url(path: string): string {
  const clean = path.replace(/^\//, "");
  if (API_BASE) return `${API_BASE}/${clean}`;
  return `/${clean}?XTransformPort=${BACKEND_PORT}`;
}

/** HTTP error with the backend status so callers can react (e.g. 401). */
export class ApiError extends Error {
  readonly status: number;
  readonly retryAfter: number | null;

  constructor(message: string, status: number, retryAfter: number | null = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.retryAfter = retryAfter;
  }
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

async function jsonFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url(path), {
    ...init,
    credentials: "include",
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail ?? JSON.stringify(body);
    } catch {
      /* ignore */
    }
    const retryAfter = Number(res.headers.get("retry-after"));
    throw new ApiError(
      String(detail),
      res.status,
      Number.isFinite(retryAfter) && retryAfter > 0 ? retryAfter : null
    );
  }
  return res.json() as Promise<T>;
}

// ---------------------------------------------------------------- health

export function getHealth() {
  return jsonFetch<import("./types").HealthInfo>("api/health");
}

export function getModels() {
  return jsonFetch<{ default: string; models: import("./types").ModelOption[] }>("api/models");
}

// ---------------------------------------------------------------- sessions

export function createSession() {
  return jsonFetch<import("./types").SessionView>("api/sessions", { method: "POST" });
}

export function getSession(sessionId: string) {
  return jsonFetch<import("./types").SessionView>(`api/sessions/${sessionId}`);
}

export function deleteSession(sessionId: string) {
  return jsonFetch<{ deleted: boolean }>(`api/sessions/${sessionId}`, { method: "DELETE" });
}

// ---------------------------------------------------------------- documents

export function uploadDocument(file: File, sessionId: string, docType: string) {
  const form = new FormData();
  form.append("file", file);
  form.append("session_id", sessionId);
  form.append("doc_type", docType);
  return jsonFetch<import("./types").UploadResult>("api/documents/upload", {
    method: "POST",
    body: form,
  });
}

export function uploadTextDocument(
  sessionId: string,
  text: string,
  docType: string,
  name: string
) {
  return jsonFetch<import("./types").UploadResult>("api/documents/text", {
    method: "POST",
    body: JSON.stringify({ session_id: sessionId, text, doc_type: docType, name }),
  });
}

export function deleteDocument(sessionId: string, docId: string) {
  return jsonFetch<{ deleted: boolean; flags: import("./types").ContextFlags }>(
    `api/documents/${sessionId}/${docId}`,
    { method: "DELETE" }
  );
}

// ---------------------------------------------------------------- chat

export function sendChat(
  sessionId: string,
  message: string,
  mode: string,
  provider?: string,
  apiKey?: string
) {
  return jsonFetch<import("./types").ChatResponse>("api/chat", {
    method: "POST",
    body: JSON.stringify({
      session_id: sessionId,
      message,
      mode,
      ...(provider && provider !== "auto" ? { provider } : {}),
      ...(apiKey ? { api_key: apiKey } : {}),
    }),
  });
}

/** Backend reachable? Used for the connection indicator. */
export async function pingBackend(): Promise<boolean> {
  try {
    const h = await getHealth();
    return h.status === "ok";
  } catch {
    return false;
  }
}
