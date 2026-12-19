import Safety from "./page-client";
import { localeMetadata } from "@/lib/locale-metadata";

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
 * degrades to the old behaviour instead of to an empty page.
 */
export const metadata = localeMetadata("/safety", "te");

const BACKEND = process.env.BACKEND_URL || "http://localhost:8000";

async function loadSafetyTips() {
  try {
    const response = await fetch(`${BACKEND}/api/safety/tips`, {
      next: { revalidate: 300 },
      headers: { accept: "application/json" },
    });
    if (!response.ok) return [];
    const payload = await response.json();
    return Array.isArray(payload?.tips) ? payload.tips : [];
  } catch {
    return [];
  }
}

export default async function SafetyPage() {
  const tips = await loadSafetyTips();
  return <Safety initialTips={tips} />;
}
