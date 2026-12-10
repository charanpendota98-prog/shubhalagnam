/**
 * ISOLATED TEST FIXTURE — browser QA only. Not application code.
 *
 * The internal dashboards (/control, /owner, /growth, /admin/photos) check a
 * control session on the server: src/lib/control-page.ts reads the HttpOnly
 * cookie and verifies it against `${BACKEND_URL}/api/control/me`. Browser-level
 * request interception cannot answer that check, and the CI job has no backend,
 * so every dashboard spec used to measure the login or 404 shell instead of its
 * page.
 *
 * This file is the stand-in verifier for that one server-side call. It is
 * started only by playwright.config.ts, binds loopback only, and is never
 * imported by, bundled into, or reachable from the application:
 *
 *   - it lives under tests/ (outside src/app), so the Next build never sees it;
 *   - it refuses to start unless CONTROL_TEST_VERIFIER=1 is set explicitly;
 *   - scripts/control-session-fixture.test.mjs asserts no src/ file references
 *     this file or the token, and that the production build output is free of
 *     the token.
 *
 * The page gate, the cookie name, the session format and every secret stay
 * exactly as they are. This only decides whether one synthetic, non-secret,
 * test-only token is accepted by a verifier that exists inside the test runner.
 */

import http from "node:http";

const HOST = "127.0.0.1";
const PORT = Number(process.env.CONTROL_TEST_VERIFIER_PORT || 8000);
const READY_PATH = "/__control-test-verifier";

// Deliberately non-secret and greppable: its absence from the production build
// is one of the checks that keeps this fixture out of anything shipped.
export const SYNTHETIC_CONTROL_SESSION = "synthetic-control-session-not-a-credential";

if (process.env.CONTROL_TEST_VERIFIER !== "1") {
  console.error(
    "[control-test-verifier] refusing to start: set CONTROL_TEST_VERIFIER=1. " +
      "This verifier exists only for the browser QA suite and must never run as part of the app."
  );
  process.exit(1);
}

function presentsSyntheticSession(cookieHeader) {
  for (const part of cookieHeader.split(";")) {
    const eq = part.indexOf("=");
    if (eq === -1) continue;
    if (part.slice(eq + 1).trim() === SYNTHETIC_CONTROL_SESSION) return true;
  }
  return false;
}

const server = http.createServer((req, res) => {
  const path = new URL(req.url || "/", `http://${HOST}:${PORT}`).pathname;

  if (path === READY_PATH) {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ready: true }));
    return;
  }

  if (path === "/api/control/me") {
    const ok = presentsSyntheticSession(req.headers.cookie || "");
    console.log(`[control-test-verifier] ${req.method} /api/control/me -> ${ok ? 200 : 401}`);
    res.writeHead(ok ? 200 : 401, { "content-type": "application/json" });
    res.end(
      JSON.stringify(
        ok
          ? { success: true, role: "owner", username: "synthetic-test-owner" }
          : { success: false, detail: "Unauthorized" }
      )
    );
    return;
  }

  // Every other path behaves like the absent CI backend: the connection dies,
  // so server-side reads keep failing the way they do without a backend.
  req.socket.destroy();
});

server.listen(PORT, HOST, () => {
  console.log(`[control-test-verifier] listening on http://${HOST}:${PORT}`);
});

for (const signal of ["SIGINT", "SIGTERM"]) {
  process.on(signal, () => {
    server.close(() => process.exit(0));
    setTimeout(() => process.exit(0), 1_000).unref();
  });
}
