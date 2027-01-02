/**
 * WHERE THE BACKEND IS, DECIDED WHEN THE PROCESS STARTS.
 *
 * The artefact used to carry the answer. next.config.mjs read BACKEND_URL at BUILD time and
 * wrote it into the /api, /docs, /openapi.json, /cards, /photos, /voice and /metrics rewrites
 * that Next compiles into .next/routes-manifest.json. The release artefact is built on a CI
 * runner against a backend on that runner's own port (.github/workflows/release-artifact.yml,
 * BACKEND_PORT 8018), so the shipped artefact named a port that exists only on the runner.
 * On the box every one of those rewrites answered ECONNREFUSED 127.0.0.1:8018, and Caddy
 * started terminating /api itself, which hides the fault rather than fixing it: the front's
 * own server-side paths still pointed at nothing, and the next thing to route /api through
 * the front would have inherited a dead port.
 *
 * Pointing the build at the live port is not a fix either. The backend moves with the colour
 * (8018/8038 today, whatever pair tomorrow), so a build-time constant is wrong the first time
 * the colours flip - the exact failure deploy/host/mv-caddy-install.sh refuses for its own
 * ports. The only version that cannot go stale is an origin read from the environment of the
 * process that is actually serving, which is what this module provides.
 *
 * WHAT THIS DOES NOT CHANGE: how a request is attributed for rate limiting. The proxy hands
 * an /api request to Next's own proxy - the same code path the build-time rewrite used - so
 * the backend receives the same headers it received before. backend/hardening.py's
 * server_side_request() still classifies a request as our own server only when the peer is
 * loopback AND no X-Forwarded-For arrived; that is the shape of a render issued by this
 * process, and it stays the shape of one. A forwarded visitor still arrives with the edge's
 * X-Forwarded-For, which is what keeps them in the visitor class.
 *
 * Guileless by design: one parse, one decision, no I/O, so the hot path costs a string read.
 */

/** What `next dev` and an unconfigured local run keep using, exactly as before. */
export const DEV_FALLBACK_ORIGIN = "http://localhost:8000";

/**
 * The paths the front proxies to the backend. Kept as data so the proxy, the tests and the
 * build guard all read one list: /api carries the JSON API, /docs and /openapi.json the
 * API docs, /cards /photos /voice the media the backend serves, /metrics the operator
 * scrape (which stays behind the backend's own token gate).
 */
export const BACKEND_PROXIED_EXACT_PATHS = ["/docs", "/openapi.json", "/metrics"];
export const BACKEND_PROXIED_PREFIXES = ["/api", "/cards", "/photos", "/voice"];

/**
 * The backend path an incoming request path maps to, or null when the front should answer
 * it itself. Exact matches only for the three exact paths: /docs-something is a page
 * namespace question, not the API docs.
 * @param {string} pathname
 * @returns {string|null}
 */
export function backendPathFor(pathname) {
  if (typeof pathname !== "string" || !pathname.startsWith("/")) return null;
  if (BACKEND_PROXIED_EXACT_PATHS.includes(pathname)) return pathname;
  for (const prefix of BACKEND_PROXIED_PREFIXES) {
    if (pathname === prefix || pathname.startsWith(prefix + "/")) return pathname;
  }
  return null;
}

/**
 * What the environment says, and whether it is usable. Pure: no caching, no throwing, so a
 * test can ask what a given environment would do without touching the real one.
 *
 * A trailing slash is tolerated because it was tolerated before (`${backend}/api/...` read
 * the same either way). A value with a path is accepted and kept: a deployment behind a
 * path-prefixed proxy is a real shape, and refusing it would break one to guard against a
 * mistake nobody makes. Anything that is not http(s) is refused - a backend reached over
 * another scheme is not something this front can proxy to, and silently rewriting it would
 * turn a configuration error into a per-request failure with no name.
 *
 * @param {Record<string, string|undefined>} [env]
 * @returns {{origin: string, problem: string}}
 */
export function readBackendOrigin(env = process.env) {
  const raw = String((env && env.BACKEND_URL) || "").trim();
  if (!raw) {
    return {
      origin: "",
      problem:
        "BACKEND_URL is not set. The front proxies /api, /docs, /openapi.json, /cards, /photos, /voice and /metrics to it, so without it there is no origin to proxy to.",
    };
  }
  let parsed;
  try {
    parsed = new URL(raw);
  } catch {
    return {origin: "", problem: `BACKEND_URL is not an absolute URL: ${JSON.stringify(raw)}`};
  }
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    return {
      origin: "",
      problem: `BACKEND_URL must be http or https, not ${parsed.protocol}: ${JSON.stringify(raw)}`,
    };
  }
  const origin = raw.replace(/\/+$/, "");
  return {origin, problem: ""};
}

let cached;

/**
 * The origin this process proxies to. Read once, at first use - which for a serving process
 * is startup, because src/instrumentation.ts asks for it before the server accepts traffic.
 *
 * A production process with no usable BACKEND_URL throws rather than falling back to
 * localhost: the fallback is what turned a missing variable into a site whose every API call
 * failed with a connection error nobody could attribute. `next dev` and a local run keep the
 * local default they always had.
 *
 * @param {Record<string, string|undefined>} [env]
 * @returns {string}
 */
export function backendOrigin(env = process.env) {
  if (cached !== undefined) return cached;
  const {origin, problem} = readBackendOrigin(env);
  if (origin) {
    cached = origin;
    return cached;
  }
  const production = String((env && env.NODE_ENV) || "") === "production";
  if (!production) {
    cached = DEV_FALLBACK_ORIGIN;
    return cached;
  }
  throw new BackendOriginError(problem);
}

/** A production process was asked for the backend origin and has no usable one. */
export class BackendOriginError extends Error {
  /** @param {string} problem */
  constructor(problem) {
    super(
      [
        "",
        "THE FRONT CANNOT START: no backend origin.",
        "",
        problem,
        "",
        "This process proxies /api, /docs, /openapi.json, /cards, /photos, /voice and /metrics",
        "to the backend named by BACKEND_URL, and resolves that name when it starts rather than",
        "when it was built, so the artefact can be started against any colour. Set it in the",
        "process environment, for example:",
        "  BACKEND_URL=http://127.0.0.1:8038",
        "",
      ].join("\n"),
    );
    this.name = "BackendOriginError";
    this.problem = problem;
  }
}

/**
 * Startup check. Called once by src/instrumentation.ts, which Next runs when the server
 * process boots.
 *
 * REFUSING TO START IS THE DELIBERATE CHOICE, and the reason is what each failure costs.
 * A front that starts without the origin serves a site whose every API call fails: pages
 * render, members see a shell, and nothing in the box's own checks says why - the shape of
 * failure this change exists to end. A front that refuses to start fails the flip before
 * traffic moves, so the previous colour keeps serving and the deploy stops with a named
 * cause. The deploy path already treats this as a stop rather than a warning
 * (deploy/host/mv-preflight-flip.sh refuses a front with no BACKEND_URL in its environment),
 * so the process agreeing with it is the consistent answer, not a new policy.
 *
 * @param {Record<string, string|undefined>} [env]
 * @returns {{origin: string, refused: false}|{origin: "", refused: true, problem: string}}
 */
export function assertBackendOriginAtStartup(env = process.env) {
  const {origin, problem} = readBackendOrigin(env);
  const production = String((env && env.NODE_ENV) || "") === "production";
  if (origin) return {origin, refused: false};
  if (!production) return {origin: DEV_FALLBACK_ORIGIN, refused: false};
  return {origin: "", refused: true, problem};
}

/** Tests only: forget the memoised origin. */
export function resetBackendOriginForTests() {
  cached = undefined;
}
