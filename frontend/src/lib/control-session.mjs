/**
 * The control session, read on the server, with THREE answers instead of two.
 *
 * WHAT THIS REPLACED, AND WHY IT MATTERED. `verifyControlCookie` returned a boolean: `res.ok`,
 * and `false` in the catch. So "the backend rejected this credential" (401/403), "there was no
 * credential", "the backend answered 500", "the backend did not answer before the 3s deadline"
 * and "the backend answered something that is not our JSON" were all the same value. Eight
 * dashboard pages and their English twins read that value through the gate in src/proxy.ts, and
 * two of them render a 404 or a login redirect for it. A signed-in owner whose backend was
 * having a bad minute was therefore told their own dashboard does not exist, or that they must
 * sign in again. The dashboard components already know the difference and say it well
 * (components/control/Dashboard.tsx:1300 renders a 401 differently from a failed read, and
 * :2615 says "could not be loaded. This is not an empty result."); the gate runs first, so none
 * of that copy was ever reachable. The failure was ordering, not carelessness.
 *
 * THE THREE ANSWERS:
 *   verified  the backend answered 2xx for this cookie.
 *   rejected  no cookie at all, or the backend answered 401/403. Nothing is being asserted
 *             about a member who never presented a credential.
 *   unknown   anything else: a throw, the timeout, a 5xx, a 429, a 404 from something that is
 *             not the control portal, an unreadable body. The server must not guess, and in
 *             particular it must not call this "not authorized".
 *
 * The reader takes its fetch and backend as options so the three states can be driven in a test
 * without a socket, and so the proxy and the page cannot disagree about what each status means.
 */
const CONTROL_COOKIE = process.env.CONTROL_COOKIE_NAME || "mv_control_session";

/** The only three values `state` takes. Exported so a caller cannot invent a fourth. */
/** @type {"verified"} */
export const CONTROL_VERIFIED = "verified";
/** @type {"rejected"} */
export const CONTROL_REJECTED = "rejected";
/** @type {"unknown"} */
export const CONTROL_UNKNOWN = "unknown";

export function controlCookieName() {
  return CONTROL_COOKIE;
}

/**
 * @param {string | undefined} session the cookie value, if the request carried one
 * @param {{ fetchImpl?: typeof fetch, backend?: string, timeoutMs?: number }} [options]
 * @returns {Promise<{ state: "verified" | "rejected" | "unknown" }>}
 */
export async function readControlSession(session, options = {}) {
  const {
    fetchImpl = fetch,
    backend = process.env.BACKEND_URL || "http://localhost:8000",
    timeoutMs = 3000,
  } = options;
  // No cookie is a fact about the request, not a guess: nothing presented a credential.
  if (!session) return { state: CONTROL_REJECTED };
  try {
    const res = await fetchImpl(`${backend}/api/control/me`, {
      headers: { cookie: `${CONTROL_COOKIE}=${session}` },
      cache: "no-store",
      // A stuck backend must answer "unknown" fast, not hold the page open.
      signal: AbortSignal.timeout(timeoutMs),
    });
    if (res.ok) return { state: CONTROL_VERIFIED };
    /* A credential that was presented and refused is a rejection. Every other status - 5xx, 429,
       404 from a proxy that is not the control portal - is the backend failing to answer the
       question, which is not the same thing and must not be shown as one. */
    if (res.status === 401 || res.status === 403) return { state: CONTROL_REJECTED };
    return { state: CONTROL_UNKNOWN };
  } catch {
    return { state: CONTROL_UNKNOWN };
  }
}

/**
 * The old boolean, for callers that only need "is this visitor verified".
 * Kept because a boolean is the right answer for a decision that must fail closed; the gate in
 * src/proxy.ts uses readControlSession instead, because its answer is shown to the visitor.
 *
 * @param {string | undefined} session
 * @param {{ fetchImpl?: typeof fetch, backend?: string, timeoutMs?: number }} [options]
 * @returns {Promise<boolean>}
 */
export async function verifyControlCookie(session, options = {}) {
  return (await readControlSession(session, options)).state === CONTROL_VERIFIED;
}
