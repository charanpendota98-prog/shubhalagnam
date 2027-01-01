/**
 * Entity existence, decided before render.
 *
 * WHY THIS EXISTS. In this app a thrown notFound() cannot produce a document with a
 * body. Measured on Next 16.4.6, production builds, fresh servers, both locales:
 * a group-level not-found, a segment-level not-found, experimental global-not-found
 * and a shared root layout were each tried and each still served the bare framework
 * error document (html id="__next_error__", no lang attribute, no header, no nav, no
 * panel) for a matched route whose page called notFound(). The only mechanism that
 * produces a real 404 document is the one that does not throw: the proxy answers with
 * the status and an ordinary page renders. That is what the catch-all already does,
 * and it is why /vendors/{id} and /search/{id} are decided here.
 *
 * TWO RULES THAT ARE NOT NEGOTIABLE, and both are guarded in
 * scripts/entity-miss.test.mjs:
 *   1. Only a definitive "this does not exist" answer may become a 404. A 500, a 502,
 *      a 503, a 429 or a timeout is "unknown" and passes through: a backend hiccup must
 *      never tell a visitor or a crawler that a real vendor or profile does not exist.
 *   2. A negative is cached, and the cache is short and stated. A vendor who exists and
 *      is 404 for ten minutes is worse than one extra lookup.
 */

/**
 * How long the proxy waits for an existence answer before it gives up and passes the
 * request through. This probe sits on the request path of every /vendors/{id} and
 * /search/{id} request, so a slow backend must cost a page a few hundred milliseconds
 * at worst, never a stall: a timeout, a refused connection or a DNS failure is "unknown"
 * and the page renders as it did before this existed.
 *
 * Deliberately far below the page's own backend timeouts (12s in lib/api.ts, 4s in
 * lib/community-snapshot.ts): the probe protects the request path, it must not become
 * the slow part of it. Guarded in scripts/entity-miss.test.mjs.
 */
export const PROBE_TIMEOUT_MS = 400;

/** How long a "does not exist" answer is remembered. Short on purpose: a listing that
 *  goes live must not stay invisible, and a cache that outlives a deploy is how a real
 *  page stays missing after the fix. */
export const ENTITY_MISS_TTL_MS = 60_000;

/** The backend's own wording for a vendor that does not exist. Measured on the live API:
 *  GET /api/vendors/<unknown> answers 404 {"detail":"Active vendor listing not found"}, and
 *  GET /api/search/<unknown> answers 404 {"detail":"Approved active profile not found"}.
 *
 *  A 404 whose body does not name the entity is NOT proof it does not exist - a proxy page,
 *  a CDN error, a backend that does not serve the path all answer 404 with something else -
 *  so it stays "unknown" and the page renders, exactly as the search page already ruled. */
export const VENDOR_NOT_FOUND = /vendor[^.]*not found/i;

/** The same rule for a profile: the live API answers {"detail":"Approved active profile not
 *  found"} for an unknown id. Moved here from src/proxy.ts so both families are decided by
 *  one exported pair rather than one regex in the proxy and one in a page. */
export const PROFILE_NOT_FOUND = /profile[^.]*not found/i;

/** Routes under a dynamic segment that are real pages, not entity ids. */
const RESERVED = new Set(["register", "campaign", "kit", "p"]);

/**
 * The backend path the PROFILE probe uses, kept here so the proxy can recognise it and the
 * test can hold it still.
 *
 * A profile probe is a server-side read of the backend, and it used to be a read of
 * /api/search/<id> - the public anonymous surface, which carries a per-IP budget. Because
 * the probe is issued by the Next server, every visitor's page view spent from ONE bucket:
 * twenty reads a minute for the whole site, two reads per view, so about ten profile views
 * in a minute and every page after them rendered without its metadata.
 *
 * This route is outside every prefix next.config.mjs rewrites (/api, /docs, /openapi.json,
 * /cards, /photos, /voice, /metrics), so the edge never forwards it to the backend, and the
 * backend listener is loopback-only. It answers one word - present, missing, unknown - for
 * an id the caller already holds, so it is not a second way to read a profile.
 */
export const INTERNAL_ENTITY_PREFIX = "/internal/entity-exists/";

/**
 * The backend probe path for a request path, or null when this path is not an entity
 * route.
 *
 * @param {string} pathname
 * @returns {string|null} Only the two families whose existence is a backend fact are listed; blog and
 * caste slugs and page numbers are local data and belong to the proxy rule that owns
 * them, not here.
 */
export function entityProbePath(pathname) {
  const p = String(pathname || "");
  const rest = p.startsWith("/en/") ? p.slice(3) : p;
  const m = /^\/(vendors|search)\/([^/]+)$/.exec(rest);
  if (!m) return null;
  const [, family, id] = m;
  if (!id || RESERVED.has(id)) return null;
  if (family === "vendors") return `/api/vendors/${encodeURIComponent(id)}`;
  return `${INTERNAL_ENTITY_PREFIX}profile/${encodeURIComponent(id.toUpperCase())}`;
}

/**
 * Classify a probe answer.
 *   present - the entity exists.
 *   missing - the backend said, definitively, that it does not.
 *   unknown - anything else, including every failure. Never treated as missing.
 *
 * @param {number} status
 * @param {string} [body]
 * @param {RegExp|null} [notFoundDetail]
 * @returns {"present"|"missing"|"unknown"}
 *
 * `notFoundDetail` mirrors the rule the search page already uses: a 404 whose body does
 * not name a missing profile is not proof that the profile is missing, so it stays
 * unknown rather than turning some other 404 into "this member does not exist".
 */
export function classifyEntityStatus(status, body = "", notFoundDetail = null) {
  const code = Number(status);
  if (code >= 200 && code < 300) return "present";
  if (code !== 404) return "unknown";
  if (!notFoundDetail) return "missing";
  return notFoundDetail.test(String(body || "")) ? "missing" : "unknown";
}
