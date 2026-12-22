import Safety from "./page-client";
import { localeMetadata } from "@/lib/locale-metadata";
import { serverRead } from "@/lib/server-read.mjs";

/**
 * The six safety tips are static strings the backend already holds, so they belong in the
 * first HTML rather than in a fetch that starts after hydration. Measured on the live build
 * at 390 and 1280 in both languages: the document reached DOMContentLoaded and then the page
 * asked /api/safety/tips for content it could have been served, so the tips arrived 0.5s to
 * 2s after everything else - on the one page a worried member opens. A slow or failing API
 * left that box saying "Loading..." indefinitely.
 *
 * Server-rendered here with the same five-minute revalidate the caste pages use: the strings
 * change when a deploy changes them, not per request. If the backend cannot be reached the
 * page still renders and the client fetch below still fills the box, so a store or API blip
 * degrades to the old behaviour instead of to an empty page. A backend that never answers is
 * that same blip on a deadline (lib/server-read.mjs): the tips are absent from the first
 * bytes and the client fills them, rather than the render waiting on the socket.
 */
/* Rendered on demand, not at build time.
   ------------------------------------------------------------------
   The six tips and the seven report categories come from the backend on every request. That
   keeps ONE source of truth, keeps them in the first HTML for a no-JS visitor and a crawler,
   and leaves the build nothing to bake: this route has no entry in the prerender manifest, so
   a slow or failed backend cannot change a byte of the release artefact. The cost is a server
   render per request on a low-traffic trust page, which is cheaper than the alternative - a
   repo copy of the text with a guard that only notices drift after a mismatch has shipped. */
export const dynamic = "force-dynamic";

export const metadata = localeMetadata("/safety", "te");

const BACKEND = process.env.BACKEND_URL || "http://localhost:8000";

/* The same payload also carries the report categories, which the form renders as its chooser.
   Measured on live ba9a4b5e: the served bytes of /safety contained the select and ZERO options -
   the categories arrived only from the browser fetch, so a visitor with JavaScript off, and a
   crawler, saw a chooser with nothing in it. Seven categories on the payload as measured today.
   One read serves both, and an unreachable backend degrades to the client fetch as before. */
async function loadSafetyContent() {
  try {
    const response = await serverRead(`${BACKEND}/api/safety/tips`, {
      headers: { accept: "application/json" },
    });
    if (!response.ok) return { tips: [], categories: [] };
    const payload = await response.json();
    return {
      tips: Array.isArray(payload?.tips) ? payload.tips : [],
      categories: Array.isArray(payload?.report_categories) ? payload.report_categories : [],
    };
  } catch {
    return { tips: [], categories: [] };
  }
}

export default async function SafetyPage() {
  const { tips, categories } = await loadSafetyContent();
  return <Safety initialTips={tips} initialCategories={categories} />;
}
