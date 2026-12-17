import type { NextConfig } from "next";
import { PHASE_PRODUCTION_BUILD } from "next/constants";

/**
 * The Vercel-to-API path must be explicit. The browser bundle can only reach
 * the separately hosted FastAPI backend through NEXT_PUBLIC_API_BASE, which
 * Next inlines at build time. Without it the client falls back to the
 * sandbox same-origin gateway (?XTransformPort=8000), which does not exist
 * on Vercel — every API call would 404 against the frontend itself. Fail
 * Vercel production builds rather than ship that silently; local dev,
 * Docker, and the sandbox gateway are unaffected (they set the variable or
 * are not on Vercel).
 */
function checkApiBase(phase: string) {
  const apiBase = process.env.NEXT_PUBLIC_API_BASE?.trim();
  const vercelEnv = process.env.VERCEL_ENV?.toLowerCase();
  const onVercel = Boolean(process.env.VERCEL) || Boolean(vercelEnv);
  if (!onVercel) return;

  if (!apiBase) {
    const message =
      "[preppilot] NEXT_PUBLIC_API_BASE is not set for this Vercel build. " +
      "Set it in Vercel Project Settings > Environment Variables to the public " +
      "base URL of the FastAPI backend (e.g. https://your-api-host) for the " +
      "Production environment, then redeploy. Next inlines NEXT_PUBLIC_* at " +
      "build time, so the value must exist before `next build` runs; without " +
      "it the frontend falls back to a same-origin gateway that Vercel does " +
      "not provide and every API call returns 404. See the Deployment section " +
      "in README.md.";
    if (phase === PHASE_PRODUCTION_BUILD) {
      throw new Error(message);
    }
    console.warn(message);
    return;
  }

  const isLocalhost = /^https?:\/\/(localhost|127\.0\.0\.1)([:/]|$)/i.test(apiBase);
  if (/^http:\/\//i.test(apiBase) && !isLocalhost) {
    console.warn(
      "[preppilot] NEXT_PUBLIC_API_BASE uses http://. The Vercel frontend is " +
        "served over https, so browsers will block http:// API calls as mixed " +
        "content, and the production session cookie (SameSite=None) requires " +
        "Secure. Point NEXT_PUBLIC_API_BASE at the https:// public URL of " +
        "the FastAPI backend."
    );
  }
  if (isLocalhost && vercelEnv === "production") {
    console.warn(
      "[preppilot] NEXT_PUBLIC_API_BASE points at localhost, which is each " +
        "visitor's own machine — production API calls will not reach the " +
        "backend. Set it to the public https:// URL of the FastAPI host and redeploy."
    );
  }
}

export default function config(phase: string): NextConfig {
  checkApiBase(phase);

  const nextConfig: NextConfig = {
    output: "standalone",
    reactStrictMode: false,
  };

  return nextConfig;
}
