"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, KeyRound, PanelLeft, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  createSession,
  deleteSession,
  getHealth,
  getModels,
  getSession,
  isApiError,
  sendChat,
} from "@/lib/copilot-api";
import type {
  ChatMessage,
  ContextFlags,
  DocRecord,
  HealthInfo,
  ModelOption,
  Mode,
  UsageInfo,
} from "@/lib/types";
import { ChatArea } from "./ChatArea";
import { Sidebar } from "./Sidebar";

/** True when the bundle was built pointing at a hosted backend (vs local dev). */
const HOSTED_API = Boolean(process.env.NEXT_PUBLIC_API_BASE?.trim());

/**
 * Turn an API/network failure into a message that names the actual likely
 * cause instead of always implying the backend is down: 401/404 is the
 * session, 429 is rate/guest limiting, 5xx is a server/provider problem,
 * and a thrown fetch error is reachability (sleeping free-tier backend
 * when hosted, not running locally in dev).
 */
function friendlyErrorMessage(error: unknown): string {
  const detail = error instanceof Error ? error.message : String(error);
  if (isApiError(error)) {
    if (error.status === 401 || error.status === 404) {
      return `**Session expired** — the backend no longer recognizes this chat session (${detail}). Please start a new chat and I'll pick it up from there.`;
    }
    if (error.status === 429) {
      const wait =
        error.retryAfter && !/retry in/i.test(detail)
          ? ` Please wait about ${error.retryAfter}s and try again.`
          : "";
      return `**Too many requests** — ${detail.replace(/\.*\s*$/, "")}.${wait}`;
    }
    if (error.status >= 500) {
      return `**Backend error** — the server ran into a problem processing that message (it isn't your connection). Please try again in a moment. (${detail})`;
    }
    return `**Request failed (${error.status})** — ${detail}.`;
  }
  return HOSTED_API
    ? `**Couldn't reach the backend** — the hosted API didn't respond. On the free tier it may be waking from sleep (up to a minute): wait a moment and try again. (${detail})`
    : `**Couldn't reach the backend** — is it running locally on port 8000? Start it with \`cd backend && uv run uvicorn app.main:app --port 8000\`, then try again. (${detail})`;
}

const LS_SESSION = "pp_session_id";
const LS_MODE = "pp_mode";
const LS_PROVIDER = "pp_provider";
const LS_API_KEY = "pp_api_key";

export function CopilotApp({ onExit }: { onExit: () => void }) {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [documents, setDocuments] = useState<DocRecord[]>([]);
  const [flags, setFlags] = useState<ContextFlags | null>(null);
  const [mode, setMode] = useState<Mode>("auto");
  const [provider, setProvider] = useState<string>("demo");
  const [models, setModels] = useState<ModelOption[]>([]);
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [apiKey, setApiKey] = useState("");
  const [usage, setUsage] = useState<UsageInfo | null>(null);
  const [thinking, setThinking] = useState(false);
  const [online, setOnline] = useState(true);
  const [bannerDismissed, setBannerDismissed] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const startedRef = useRef(false);

  // ---------------------------------------------------------------- init
  useEffect(() => {
    if (startedRef.current) return;
    startedRef.current = true;
    setApiKey(sessionStorage.getItem(LS_API_KEY) ?? "");
    (async () => {
      try {
        const [h, m] = await Promise.all([getHealth(), getModels()]);
        setHealth(h);
        setModels(m.models);
        const savedProvider = localStorage.getItem(LS_PROVIDER);
        const chosen =
          savedProvider && m.models.find((x) => x.id === savedProvider)?.available
            ? savedProvider
            : m.default;
        setProvider(chosen);
        setOnline(true);
      } catch {
        setOnline(false);
        return;
      }

      try {
        const savedMode = localStorage.getItem(LS_MODE) as Mode | null;
        if (savedMode) setMode(savedMode);

        const saved = localStorage.getItem(LS_SESSION);
        let view = saved
          ? await getSession(saved).catch(() => {
              // Expired/unknown session token (or a stale id) → start clean.
              localStorage.removeItem(LS_SESSION);
              return null;
            })
          : null;
        if (!view) {
          view = await createSession();
          localStorage.setItem(LS_SESSION, view.session_id);
        }
        applySession(view);
      } catch {
        /* surfaced via online flag */
      }
    })();
  }, []);

  function applySession(view: {
    session_id: string;
    messages: ChatMessage[];
    documents: DocRecord[];
    flags: ContextFlags;
    interview: { mode?: Mode };
    usage?: UsageInfo;
  }) {
    setSessionId(view.session_id);
    setMessages(view.messages ?? []);
    setDocuments(view.documents ?? []);
    setFlags(view.flags ?? null);
    setUsage(view.usage ?? null);
    if (view.interview?.mode) setMode(view.interview.mode);
  }

  // ---------------------------------------------------------------- actions
  const handleModeChange = (m: Mode) => {
    setMode(m);
    localStorage.setItem(LS_MODE, m);
  };

  const handleProviderChange = (p: string) => {
    setProvider(p);
    localStorage.setItem(LS_PROVIDER, p);
  };

  const handleApiKeyChange = (key: string) => {
    setApiKey(key);
    if (key.trim()) sessionStorage.setItem(LS_API_KEY, key);
    else sessionStorage.removeItem(LS_API_KEY);
  };

  const handleNewChat = async () => {
    try {
      // Delete the previous session's stored data (chat + documents) instead
      // of leaving it to age out under the retention policy.
      if (sessionId) {
        try {
          await deleteSession(sessionId);
        } catch {
          /* stale session already gone — starting fresh anyway */
        }
      }
      const view = await createSession();
      localStorage.setItem(LS_SESSION, view.session_id);
      applySession(view);
      setBannerDismissed(false);
    } catch {
      setOnline(false);
    }
  };

  const handleSend = useCallback(
    async (text: string) => {
      if (!sessionId || thinking) return;
      const userMsg: ChatMessage = {
        id: `u-${Date.now()}`,
        role: "user",
        content: text,
        ts: Date.now(),
      };
      setMessages((prev) => [...prev, userMsg]);
      setThinking(true);
      try {
        let activeSessionId = sessionId;
        let res: Awaited<ReturnType<typeof sendChat>>;
        try {
          res = await sendChat(activeSessionId, text, mode, provider, apiKey);
        } catch (error) {
          // The cookie may have expired or the session may have been cleared.
          // Recover once with a fresh session, then retry the same message.
          if (!isApiError(error) || error.status !== 401) throw error;
          const view = await createSession();
          localStorage.setItem(LS_SESSION, view.session_id);
          activeSessionId = view.session_id;
          setSessionId(view.session_id);
          setDocuments(view.documents ?? []);
          setFlags(view.flags ?? null);
          res = await sendChat(activeSessionId, text, mode, provider, apiKey);
        }
        const assistantMsg: ChatMessage = {
          id: `new-${Date.now()}`,
          role: "assistant",
          content: res.response,
          ts: Date.now(),
          meta: {
            intent: res.intent,
            interview_type: res.interview_type || undefined,
            sources: res.sources,
            pipeline: res.pipeline,
            provider: res.provider,
            model: res.model,
            provider_requested: res.provider_requested,
            provider_used: res.provider_used,
            fallback_used: res.fallback_used,
            fallback_reason: res.fallback_reason,
            evaluation: res.evaluation,
            elapsed_s: res.elapsed_s,
          },
        };
        setMessages((prev) => [...prev, assistantMsg]);
        setFlags(res.flags);
        if (res.usage) setUsage(res.usage);
        setOnline(true);
      } catch (e) {
        setMessages((prev) => [
          ...prev,
          {
            id: `err-${Date.now()}`,
            role: "assistant",
            content: `⚠️ ${friendlyErrorMessage(e)}`,
            ts: Date.now(),
          },
        ]);
      } finally {
        setThinking(false);
      }
    },
    [sessionId, thinking, mode, provider, apiKey]
  );

  const demoBanner =
    !bannerDismissed && health && !health.any_key_configured && online;
  const guestWarning = usage && usage.remaining <= 5 && !apiKey.trim();

  return (
    <div className="flex h-screen overflow-hidden bg-background text-foreground">
      {/* sidebar (desktop) */}
      <div className="hidden w-80 shrink-0 lg:block">
        <Sidebar
          sessionId={sessionId}
          mode={mode}
          onModeChange={handleModeChange}
          provider={provider}
          models={models}
          onProviderChange={handleProviderChange}
          apiKey={apiKey}
          onApiKeyChange={handleApiKeyChange}
          documents={documents}
          flags={flags}
          onUploaded={(doc, f) => {
            setDocuments((prev) => [...prev, doc]);
            setFlags(f);
          }}
          onDeleted={(docId, f) => {
            setDocuments((prev) => prev.filter((d) => d.doc_id !== docId));
            setFlags(f);
          }}
          onNewChat={handleNewChat}
          onExit={onExit}
          online={online}
        />
      </div>

      {/* sidebar (mobile drawer) */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="absolute inset-0 bg-foreground/30"
            onClick={() => setSidebarOpen(false)}
            aria-hidden
          />
          <div className="absolute inset-y-0 left-0 w-[85%] max-w-xs shadow-xl">
            <Sidebar
              sessionId={sessionId}
              mode={mode}
              onModeChange={(m) => {
                handleModeChange(m);
              }}
              provider={provider}
              models={models}
              onProviderChange={handleProviderChange}
              apiKey={apiKey}
              onApiKeyChange={handleApiKeyChange}
              documents={documents}
              flags={flags}
              onUploaded={(doc, f) => {
                setDocuments((prev) => [...prev, doc]);
                setFlags(f);
              }}
              onDeleted={(docId, f) => {
                setDocuments((prev) => prev.filter((d) => d.doc_id !== docId));
                setFlags(f);
              }}
              onNewChat={() => {
                handleNewChat();
                setSidebarOpen(false);
              }}
              onExit={onExit}
              online={online}
            />
          </div>
        </div>
      )}

      {/* main */}
      <main className="flex min-w-0 flex-1 flex-col">
        {/* header — cockpit status strip */}
        <header className="flex items-center gap-3 border-b bg-background px-4 py-2.5">
          <Button
            size="icon"
            variant="ghost"
            className="h-8 w-8 text-muted-foreground lg:hidden"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open sidebar"
          >
            <PanelLeft className="h-4 w-4" />
          </Button>
          <div className="flex min-w-0 flex-1 items-center gap-3">
            <span className="inline-flex items-center gap-1.5 rounded border border-border bg-card px-2 py-1">
              <span className="h-1.5 w-1.5 rounded-full bg-primary" />
              <span className="pp-label">
                {mode === "auto" ? "auto route" : `${MODE_LABEL[mode]} round`}
              </span>
            </span>
            <span className="hidden items-center gap-3 sm:flex">
              <span className="flex items-center gap-1.5">
                <ContextDot ok={!!flags?.has_profile} />
                <span className="pp-label">profile</span>
              </span>
              <span className="flex items-center gap-1.5">
                <ContextDot ok={!!flags?.has_jd} />
                <span className="pp-label">job</span>
              </span>
            </span>
          </div>
          <span
            className="truncate rounded border border-border bg-card px-2 py-1 font-mono text-[10px] text-muted-foreground"
            title="Active model"
          >
            {models.find((m) => m.id === provider)?.model ?? provider}
          </span>
        </header>

        {/* guest quota banner */}
        {guestWarning && (
          <div className="flex items-start gap-2.5 border-b border-amber-200 bg-amber-50 px-4 py-2.5 text-xs leading-relaxed text-amber-900">
            <KeyRound className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            <p className="min-w-0 flex-1">
              <span className="font-semibold">
                {usage?.remaining} free guest {usage?.remaining === 1 ? "turn" : "turns"} left
              </span>{" "}
              — paste your own provider API key in the sidebar to remove the
              limit, or start a new session.
            </p>
          </div>
        )}

        {/* demo banner */}
        {demoBanner && (
          <div className="flex items-start gap-2.5 border-b border-amber-200 bg-amber-50 px-4 py-2.5 text-xs leading-relaxed text-amber-900">
            <KeyRound className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            <p className="min-w-0 flex-1">
              <span className="font-semibold">Demo mode</span> — replies are
              template-based with real heuristic scoring. For full AI coaching,
              add a free{" "}
              <code className="rounded bg-amber-100 px-1 font-mono">GOOGLE_API_KEY</code>{" "}
              (recommended),{" "}
              <code className="rounded bg-amber-100 px-1 font-mono">GROQ_API_KEY</code> or{" "}
              <code className="rounded bg-amber-100 px-1 font-mono">OPENROUTER_API_KEY</code>{" "}
              {HOSTED_API ? (
                <>
                  to the backend host&apos;s environment (e.g. Render → Environment),
                  which redeploys it.
                </>
              ) : (
                <>
                  to <code className="rounded bg-amber-100 px-1 font-mono">backend/.env</code>{" "}
                  and restart the backend.
                </>
              )}
            </p>
            <button
              onClick={() => setBannerDismissed(true)}
              aria-label="Dismiss"
              className="rounded p-0.5 text-amber-600/70 transition-colors hover:text-amber-800"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {!online && (
          <div className="flex items-start gap-2.5 border-b border-red-200 bg-red-50 px-4 py-2.5 text-xs leading-relaxed text-red-900">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
            <p className="min-w-0 flex-1">
              {HOSTED_API ? (
                <>
                  Can&apos;t reach the hosted backend right now. On the free tier it
                  may be waking from sleep — wait up to a minute, then reload. If it
                  stays down, check the backend service in your Render dashboard.
                </>
              ) : (
                <>
                  Can&apos;t reach the Python backend on port 8000. Start it with{" "}
                  <code className="rounded bg-red-100 px-1 font-mono">
                    cd backend && uv run uvicorn app.main:app --port 8000
                  </code>
                </>
              )}
            </p>
          </div>
        )}

        <div className="min-h-0 flex-1">
          <ChatArea
            messages={messages}
            thinking={thinking}
            onSend={handleSend}
            hasDocs={(flags?.doc_count ?? 0) > 0}
          />
        </div>
      </main>
    </div>
  );
}

function ContextDot({ ok }: { ok: boolean }) {
  return ok ? (
    <svg viewBox="0 0 12 12" className="h-3 w-3 text-primary" aria-hidden="true">
      <path
        d="M2 6.5 4.8 9.2 10 3.2"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  ) : (
    <span className="h-3 w-3 rounded-[2px] border border-dashed border-muted-foreground/60" />
  );
}

const MODE_LABEL: Record<string, string> = {
  hr: "HR",
  technical: "Technical",
  coding: "Coding",
  culture_fit: "Culture-fit",
};
