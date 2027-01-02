import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import {
  DEV_FALLBACK_ORIGIN,
  BackendOriginError,
  assertBackendOriginAtStartup,
  backendOrigin,
  backendPathFor,
  readBackendOrigin,
  resetBackendOriginForTests,
} from "../src/lib/backend-origin.mjs";

/**
 * The backend origin is a run-time fact.
 *
 * The defect these guard: next.config.mjs read BACKEND_URL at BUILD time and wrote it into
 * the /api, /docs, /openapi.json, /cards, /photos, /voice and /metrics rewrites compiled into
 * .next/routes-manifest.json. The release artefact is built on a CI runner against a backend
 * on the runner's own port, so every shipped artefact named a port that exists only on the
 * runner. Caddy terminating /api hid it; the front's own paths did not stop pointing at
 * nothing, and the next colour flip would have moved the real port out from under a
 * constant that could not follow.
 *
 * A guard that only checked the rewrites are gone would pass a config that stopped proxying
 * the paths at all, so these check both halves: nothing bakes the origin, and every family
 * is still proxied - now by a proxy that reads the origin per process.
 */

const config = fs.readFileSync(new URL("../next.config.mjs", import.meta.url), "utf8");
const proxy = fs.readFileSync(new URL("../src/proxy.ts", import.meta.url), "utf8");
const instrumentation = fs.readFileSync(new URL("../src/instrumentation.ts", import.meta.url), "utf8");

test("no rewrite in next.config.mjs carries a backend destination", () => {
  assert.doesNotMatch(
    config,
    /async\s+rewrites\s*\(/,
    "next.config.mjs declares rewrites() again. A rewrite's destination is fixed at build " +
      "time, and the artefact is built against a runner's backend port, so it ships a port " +
      "that exists nowhere else. Proxy these paths in src/proxy.ts, where BACKEND_URL is read " +
      "from the serving process (src/lib/backend-origin.mjs).",
  );
  assert.doesNotMatch(config, /\/api\/:path\*/, "a /api rewrite is back in next.config.mjs");
  assert.doesNotMatch(config, /\/metrics['"]\s*,/, "a /metrics rewrite is back in next.config.mjs");
});

test("the proxy resolves the origin per request and hands the request to Next's own proxy", () => {
  assert.match(proxy, /backendPathFor\(p\)/, "src/proxy.ts no longer maps the proxied paths");
  assert.match(proxy, /backendOrigin\(\)/, "src/proxy.ts does not read the run-time origin");
  assert.match(
    proxy,
    /NextResponse\.rewrite\(new URL\(/,
    "src/proxy.ts no longer rewrites to the resolved origin. It must not build the URL from " +
      "a module-level constant read at build time.",
  );
});

test("the process refuses to start without an origin, in its own words", () => {
  assert.match(instrumentation, /assertBackendOriginAtStartup/);
  assert.doesNotMatch(
    instrumentation,
    /process\.exit/,
    "instrumentation.ts must not call process.exit: the file is also compiled for the Edge " +
      "runtime, where it is unsupported and Turbopack warns on every build. Throwing rejects " +
      "the server's own startup, which is the same refusal without the warning.",
  );
  assert.match(instrumentation, /throw new Error/, "instrumentation.ts must fail the startup, not log and continue");
  assert.match(instrumentation, /NEXT_RUNTIME/, "instrumentation.ts must only act in the Node.js runtime");
});

test("every proxied family still maps, and its lookalikes do not", () => {
  const mapped = ["/api", "/api/health", "/api/search/abc", "/docs", "/openapi.json", "/cards/x.jpg", "/photos/p/1", "/voice/v.m4a", "/metrics"];
  for (const path of mapped) assert.equal(backendPathFor(path), path, `${path} must be proxied to the backend`);
  const notMapped = ["/", "/apix", "/apiary", "/docs-old", "/openapi.jsonx", "/metricss", "/cardsx", "/photos-old", "/voice-note", "/en/api", "/search/abc", "", "/ap"];
  for (const path of notMapped) assert.equal(backendPathFor(path), null, `${path} must be answered by the front`);
});

test("a set origin is used, a trailing slash is tolerated, other schemes are refused", () => {
  assert.deepEqual(readBackendOrigin({BACKEND_URL: "http://127.0.0.1:8038"}), {origin: "http://127.0.0.1:8038", problem: ""});
  assert.deepEqual(readBackendOrigin({BACKEND_URL: "  http://127.0.0.1:8038/  "}), {origin: "http://127.0.0.1:8038", problem: ""});
  assert.deepEqual(readBackendOrigin({BACKEND_URL: "https://api.example.com/base/"}), {origin: "https://api.example.com/base", problem: ""});
  assert.match(readBackendOrigin({}).problem, /BACKEND_URL is not set/);
  assert.match(readBackendOrigin({BACKEND_URL: "127.0.0.1:8038"}).problem, /not an absolute URL/);
  assert.match(readBackendOrigin({BACKEND_URL: "ftp://127.0.0.1:8038"}).problem, /must be http or https/);
});

test("a production process without an origin throws rather than guessing localhost", () => {
  resetBackendOriginForTests();
  assert.throws(
    () => backendOrigin({NODE_ENV: "production"}),
    (error) => error instanceof BackendOriginError && /BACKEND_URL/.test(error.message) && /CANNOT START/.test(error.message),
  );
  resetBackendOriginForTests();
});

test("a production process with an origin uses it, once", () => {
  resetBackendOriginForTests();
  assert.equal(backendOrigin({NODE_ENV: "production", BACKEND_URL: "http://127.0.0.1:8038"}), "http://127.0.0.1:8038");
  // Memoised: a second environment cannot move a process that is already serving.
  assert.equal(backendOrigin({NODE_ENV: "production", BACKEND_URL: "http://127.0.0.1:8018"}), "http://127.0.0.1:8038");
  resetBackendOriginForTests();
});

test("development keeps the local default it always had", () => {
  resetBackendOriginForTests();
  assert.equal(backendOrigin({NODE_ENV: "development"}), DEV_FALLBACK_ORIGIN);
  resetBackendOriginForTests();
  assert.deepEqual(assertBackendOriginAtStartup({NODE_ENV: "development"}), {origin: DEV_FALLBACK_ORIGIN, refused: false});
});

test("the startup check refuses production without an origin and accepts one with it", () => {
  const refused = assertBackendOriginAtStartup({NODE_ENV: "production"});
  assert.equal(refused.refused, true);
  assert.match(refused.problem, /BACKEND_URL is not set/);
  assert.deepEqual(assertBackendOriginAtStartup({NODE_ENV: "production", BACKEND_URL: "http://127.0.0.1:8038"}), {
    origin: "http://127.0.0.1:8038",
    refused: false,
  });
});
