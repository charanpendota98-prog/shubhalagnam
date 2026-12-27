import Safety from "./page-client";
import { localeMetadata } from "@/lib/locale-metadata";
import { loadSafetyContent } from "@/lib/safety-content.mjs";
import { readMemberSession } from "@/lib/member-session";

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


/* The same payload also carries the report categories, which the form renders as its chooser.
   Measured on live ba9a4b5e: the served bytes of /safety contained the select and ZERO options -
   the categories arrived only from the browser fetch, so a visitor with JavaScript off, and a
   crawler, saw a chooser with nothing in it. Seven categories on the payload as measured today.
   One read serves both. A failed read is now labelled as one (lib/safety-content.mjs): the page
   says it could not load the tips and the chooser, instead of rendering an empty list that reads
   as "this site has no safety categories". */
export default async function SafetyPage() {
  // The band's frame follows the member's own declared community, and the session cookie is
  // only visible here, so the verdict is read before the first byte rather than swapped in
  // after hydration. A guest, an undeclared member and a backend that cannot answer all get
  // this page's neutral still.
  const [content, session] = await Promise.all([
    loadSafetyContent(),
    // Only for the frame: a hung backend must not hold this page open for 2s.
    readMemberSession({ timeoutMs: 400 }),
  ]);
  const { tips, categories, readState } = content;
  return (
    <Safety
      initialTips={tips}
      initialCategories={categories}
      initialReadState={readState}
      faith={session.state === "signed-in" ? session.faith : ""}
    />
  );
}
