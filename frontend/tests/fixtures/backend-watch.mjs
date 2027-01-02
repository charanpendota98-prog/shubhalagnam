/**
 * The decision behind the backend watch: was this API call answered by the app,
 * or did it die on a proxy pointing at a backend that is not there?
 *
 * WHY THIS EXISTS
 * The browser gate is written for an app with NO backend. The build bakes its
 * `/api` rewrite to http://127.0.0.1:8000 (next.config.mjs), nothing listens
 * there, and the only backend-shaped server in the run is the control verifier
 * on 8077, which answers six shapes and 404s everything else on purpose. So a
 * client-side `/api/...` call in this gate reaches a dead proxy and comes back
 * as a 500. That is the environment working as designed.
 *
 * The defect it hid is different: a spec that makes such a call and never stubs
 * it gets a page built from the failure state, and if its assertions are about
 * the page as a whole it passes anyway. shard 5 of run 53020971376 is the
 * measurement - 313 passed while /api/vendors?limit=12, /api/meta/home-stats,
 * /api/ads and /api/auth/verify were refused for the whole run.
 *
 * WHAT COUNTS AS A FAILURE HERE
 * A response on the app's own origin, under /api/, with status exactly 500.
 * That number is not a guess about backends in general: 500 is what Next's
 * rewrite proxy answers with when its target refuses the connection, and in
 * this gate nothing else produces a 500 on /api/*. Specs that stub a failure
 * stub the status they are testing (503, 502, 429) and are unaffected; a spec
 * that stubs a 500 declares it, because otherwise "this test is about the
 * broken path" and "this test needs a stub and nobody wrote one" would look
 * the same from here.
 *
 * A `requestfailed` event is deliberately NOT a failure. Every one of them in
 * this suite is a route the spec aborted on purpose (`route.abort('failed')`,
 * about sixty files), and a real connection failure to the app itself would
 * fail the whole page, not one API call.
 *
 * WHY IT IS PLAIN JAVASCRIPT
 * So scripts/backend-watch.test.mjs can run the decision under `node --test`
 * with no browser, the same way scripts/visual-shards.test.mjs guards the
 * shard split and scripts/control-session-fixture.test.mjs guards the verifier.
 * The Playwright half is tests/fixtures/api-watch.ts.
 */

/** Requests to the app's own origin under this prefix are the app's API calls. */
export const APP_API_PREFIX = "/api/";

/** The status Next's rewrite proxy answers with when its target refuses the connection. */
export const PROXY_FAILURE_STATUS = 500;

/**
 * The app-API path a request URL names, or null when the request is not one.
 * Only same-origin requests count: a third-party call cannot be the app's API.
 */
export function appApiPath(url, appOrigin) {
  let parsed;
  try {
    parsed = new URL(String(url));
  } catch {
    return null;
  }
  if (!appOrigin || parsed.origin !== appOrigin) return null;
  if (!parsed.pathname.startsWith(APP_API_PREFIX)) return null;
  return { pathname: parsed.pathname, pathAndSearch: parsed.pathname + parsed.search };
}

/**
 * Does one declaration cover this path?
 *   "/api/vendors"        the pathname, with any query
 *   "/api/vendors?limit=12"  the pathname and that exact query
 *   "/api/owner/*"        any pathname and query starting with "/api/owner/"
 */
export function matchesDeclaration(target, pattern) {
  const declared = String(pattern || "").trim();
  if (!declared) return false;
  if (declared.endsWith("*")) return target.pathAndSearch.startsWith(declared.slice(0, -1));
  if (declared.includes("?")) return target.pathAndSearch === declared;
  return target.pathname === declared;
}

/**
 * Judge one test's recorded responses.
 *
 * Returns the numbers a person can read (calls, failures, declared, unexpected)
 * plus a message that names the URLs, and flags declarations that matched
 * nothing: a declaration is a claim, and a claim that no longer covers anything
 * is a stale exemption that should fail rather than sit there looking careful.
 */
/**
 * @param {Array<{url?: string, status?: number}>} records
 * @param {{ appOrigin?: string, declared?: string[] }} [options]
 */
export function summarise(records, { appOrigin, declared = [] } = {}) {
  const calls = [];
  const failures = [];

  for (const record of records || []) {
    const target = appApiPath(record?.url, appOrigin);
    if (!target) continue;
    calls.push(target.pathAndSearch);
    if (Number(record?.status) === PROXY_FAILURE_STATUS) failures.push(target);
  }

  const uniqueFailures = [];
  const seen = new Set();
  for (const failure of failures) {
    if (seen.has(failure.pathAndSearch)) continue;
    seen.add(failure.pathAndSearch);
    uniqueFailures.push(failure);
  }

  const degraded = [];
  const unexpected = [];
  const usedDeclarations = new Set();

  for (const failure of uniqueFailures) {
    const match = (declared || []).find((pattern) => matchesDeclaration(failure, pattern));
    if (match) {
      usedDeclarations.add(String(match).trim());
      degraded.push(failure.pathAndSearch);
    } else {
      unexpected.push(failure.pathAndSearch);
    }
  }

  const unusedDeclarations = (declared || [])
    .map((pattern) => String(pattern).trim())
    .filter((pattern) => pattern && !usedDeclarations.has(pattern));

  const summary =
    `app-api calls=${calls.length} proxy-failures=${uniqueFailures.length} ` +
    `declared=${degraded.length} unexpected=${unexpected.length}`;

  const lines = [];
  if (unexpected.length) {
    lines.push(
      `The app answered ${unexpected.length} of its own /api calls with a ${PROXY_FAILURE_STATUS}, ` +
        `which in this gate means the request went to the rewrite proxy and nothing was listening on the other end:`
    );
    for (const path of unexpected) lines.push(`  ${path}`);
    lines.push(
      `This test measured a page built from that failure. Either stub the call the page needs ` +
        `(page.route("**/api/**", ...)), or - only when the broken path is what the test is about - ` +
        `declare it with test.use({ degradedBackend: ["<path>"] }) and say in the test why.`
    );
  }
  if (unusedDeclarations.length) {
    lines.push(
      `degradedBackend declares ${unusedDeclarations.length} path(s) that failed nowhere in this test: ` +
        `${unusedDeclarations.join(", ")}. A declaration that covers nothing is a stale exemption; ` +
        `remove it, or fix the path so it names what actually fails.`
    );
  }

  return {
    calls: calls.length,
    failures: uniqueFailures.map((failure) => failure.pathAndSearch),
    degraded,
    unexpected,
    unusedDeclarations,
    summary,
    message: lines.join("\n"),
  };
}
