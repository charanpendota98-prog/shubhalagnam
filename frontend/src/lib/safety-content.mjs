/**
 * The /safety payload, read once at render time, together with the answer's own state.
 *
 * WHY THIS FILE EXISTS. Both /safety routes used to return `{ tips: [], categories: [] }`
 * for every failure - a non-200, a thrown socket, a payload with the wrong shape - so a
 * backend hiccup served the trust page with no tips and a report chooser holding zero
 * options, indistinguishable from a site that has no safety categories at all. The client
 * fetch below could still fill the box, but the page had already made a statement, and with
 * JavaScript off (or a crawler) that statement was the whole page.
 *
 * THREE ANSWERS, BECAUSE TWO WOULD FORCE A LIE. The read returns a state with the content:
 *   ok        the backend answered, and the arrays it sent are the answer - including an
 *             empty one, which is a real "none" and is rendered as such;
 *   degraded  we could not read it: non-200, a throw, or a 200 whose payload does not carry
 *             both arrays. An unreadable payload is not evidence that there are none, which
 *             is why a missing array is degraded rather than empty.
 *
 * The page renders a visible message for "degraded" and carries data-read-state="degraded"
 * on the surface, so the served bytes say which of the two happened. A real empty answer
 * carries no marker, the same asymmetry src/lib/read-state.mjs (fix/degraded-read-state)
 * uses for the other surfaces.
 *
 * The read itself still carries the render deadline (lib/server-read.mjs): a backend that
 * accepts the connection and never answers costs this page its content on a deadline, not
 * its render.
 */
import { serverRead } from "./server-read.mjs";

/** The only two values `readState` takes. Exported so a caller cannot invent a third. */
/** @type {"ok"} */
export const SAFETY_READ_OK = "ok";
/** @type {"degraded"} */
export const SAFETY_READ_DEGRADED = "degraded";

/** @returns {{tips: any[], categories: any[], readState: "degraded"}} */
function degraded() {
  return { tips: [], categories: [], readState: SAFETY_READ_DEGRADED };
}

/**
 * @param {typeof fetch} [read] the read, injected so a test can answer without a socket
 * @param {string} [backend]
 * @returns {Promise<{tips: any[], categories: any[], readState: "ok" | "degraded"}>}
 */
export async function loadSafetyContent(
  read = serverRead,
  backend = process.env.BACKEND_URL || "http://localhost:8000",
) {
  try {
    const response = await read(`${backend}/api/safety/tips`, {
      headers: { accept: "application/json" },
    });
    if (!response.ok) return degraded();
    /* A 200 whose body is not JSON, or is JSON without both arrays, is a read we could not
       understand. Treating it as an empty answer is the defect this file exists to remove. */
    const payload = await response.json().catch(() => null);
    if (!Array.isArray(payload?.tips) || !Array.isArray(payload?.report_categories)) return degraded();
    return {
      tips: payload.tips,
      categories: payload.report_categories,
      readState: SAFETY_READ_OK,
    };
  } catch {
    return degraded();
  }
}
