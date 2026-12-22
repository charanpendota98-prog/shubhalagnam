/**
 * One server-side read with a deadline.
 *
 * fetch has no default timeout. A backend that accepts the connection and then never
 * answers holds the render open until the platform gives up, so a page that reads one
 * entry at render time waits on that socket for as long as the socket lives. Three of
 * the callers here sit in layouts, which makes it worse than one slow page: a hung
 * backend stalls every page under that layout, and a crawler that arrives during it
 * gets nothing at all.
 *
 * The deadline is not a parameter and cannot be switched off. Every call gets it, so a
 * new call site cannot arrive without one by forgetting an option - which is how the
 * reads this replaces were written. The cache dial is the caller's, because it is a
 * different decision: 300s is the site's five-minute staleness for public copy, the
 * portal routes keep the 60s they already had, and the profile reads below must not be
 * cached at all. Only the deadline is fixed.
 *
 * Two shapes, one deadline. serverRead caches on a revalidate dial; serverReadNoStore
 * caches nothing, for a read whose answer has to be this render's answer (a profile that
 * may have just been deleted). Splitting them keeps the difference visible at the call
 * site instead of hiding it in a boolean, and both take the same constant.
 *
 * 800ms is the number for this class: every one of these reads is a loopback call to a
 * small JSON endpoint on the same box that answers in single-digit milliseconds, so
 * 800ms is around a hundred times the normal answer and still a delay a visitor would
 * not notice on the rare page that pays it. It is looser than the proxy's 400ms probe
 * (that one runs on every navigation and has nothing to fall back to) and tighter than
 * the 1500ms the vendor directory allows itself (that one falls back to a client fetch
 * which then shows real listings, so waiting longer there buys content rather than
 * nothing).
 *
 * A timeout rejects with the same kind of error a refused connection throws, so every
 * caller's existing catch keeps the answer it already had: "we could not read this",
 * never "there are none" and never "this page does not exist". This collapses a hang
 * onto the failure path that is already there. It does not add an outcome.
 */
export const SERVER_READ_DEADLINE_MS = 800;
export const SERVER_READ_REVALIDATE_S = 300;

/**
 * TypeScript infers a JavaScript destructured parameter from the properties that carry a
 * default, and only those - so with `revalidate` defaulted and `headers` not, the inferred
 * option type was `{ revalidate?: number }` and every call passing headers was rejected with
 * TS2353 at the call site (both /safety routes). The declaration below is the type, written
 * out: it changes nothing at runtime and it is the only reason the call sites typecheck.
 *
 * @param {string} url
 * @param {{ revalidate?: number, headers?: Record<string, string> }} [options]
 */
export function serverRead(url, { revalidate = SERVER_READ_REVALIDATE_S, headers } = {}) {
  return fetch(url, {
    ...(headers ? { headers } : {}),
    next: { revalidate },
    signal: AbortSignal.timeout(SERVER_READ_DEADLINE_MS),
  });
}

/** The same deadline, with no cache: for a read whose answer must be this render's. */
export function serverReadNoStore(url, { headers } = {}) {
  return fetch(url, {
    ...(headers ? { headers } : {}),
    cache: "no-store",
    signal: AbortSignal.timeout(SERVER_READ_DEADLINE_MS),
  });
}
