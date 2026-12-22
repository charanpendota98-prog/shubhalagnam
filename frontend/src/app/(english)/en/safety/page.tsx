import Safety from "@/app/(telugu)/safety/page-client";
import { localeMetadata } from "@/lib/locale-metadata";
import { serverRead } from "@/lib/server-read.mjs";

/**
 * The English twin of /safety, and it must stay the twin.
 *
 * The six tips are static strings the backend already holds in both languages, so they belong
 * in the first HTML rather than in a fetch that starts after hydration. PR 499 gave the Telugu
 * route that server read and left this one rendering the client component bare, so an English
 * member on a slow phone still waited for six strings that never change: measured on live
 * 16792841, /en/safety served a document with the loading placeholder and no tip card, and the
 * six cards arrived 3.3s to 4.8s after navigation. The Telugu page had them in the first paint
 * on the same build.
 *
 * Same shape as the Telugu route on purpose - same fetch, same five-minute revalidate, same
 * fallback - because two files that are meant to be identical are easiest to keep identical
 * when they read the same way. If you change one, change the other: the failure mode is a
 * locale that silently serves less than the other, which is exactly what happened here.
 *
 * A failed or slow backend is not a blocker: the page renders and the client fetch still fills
 * the box, so a store or API blip degrades to the old behaviour instead of to an empty panel.
 * "Slow" includes a backend that accepts the connection and never answers: the read carries
 * the same deadline as the Telugu route (lib/server-read.mjs), so this page renders bounded
 * too and the client fills the tips.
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

export const metadata = localeMetadata("/safety", "en");

const BACKEND = process.env.BACKEND_URL || "http://localhost:8000";

/* One read serves both, and it now also carries the report categories: on live ba9a4b5e the
   served bytes contained the category select with zero options, so a visitor with JavaScript
   off saw an empty chooser. Seven categories on the payload as measured today. */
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
