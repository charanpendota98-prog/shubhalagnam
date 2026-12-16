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
const PORT = Number(process.env.CONTROL_TEST_VERIFIER_PORT || 8077);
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


// Public pricing catalogue. src/lib/pricing-snapshot.mjs reads /api/plans
// server-side from BACKEND_URL, so a browser-level stub can never satisfy the
// pricing page; without this the page renders its "plan cards not available"
// alert and every pricing assertion measures that alert instead of plan cards.
// Shape mirrors backend/interest.py /api/plans (GET /api/plans in main.py).
//
// The numbers below are TEST DATA copied from the current backend catalogue so
// the page's own validation (a free plan plus paid plans) passes for the right
// reason. They are NOT a pricing decision, they do not settle what the real
// ladder should be, and a green pricing test must never be quoted as evidence
// that a price is correct.
const PLANS_RESPONSE = {
  currency: "INR",
  chatting: false,
  model: "Interest requests; contact sharing only after the profile owner accepts",
  free_first: 3,
  plans: [
    { code: "FREE", price: 0, profiles: 3, validity_days: 365, label: "Free Start",
      telugu: "\u0c2e\u0c4a\u0c26\u0c1f\u0c3f 3 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41 \u0c09\u0c1a\u0c3f\u0c24\u0c02",
      badge: "No payment required", per_profile: 0,
      perks: ["3 interest requests", "Profile card generation", "No payment required"],
      perksTe: ["3 \u0c09\u0c1a\u0c3f\u0c24 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41"] },
    { code: "S_99", price: 99, profiles: 5, validity_days: 30, label: "Sambandham",
      telugu: "\u20b999\u0c15\u0c41 5 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41",
      badge: "Entry", per_profile: 20,
      perks: ["5 interest requests", "30-day credit validity"],
      perksTe: ["5 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41"] },
    { code: "S_199", price: 199, profiles: 12, validity_days: 45, label: "Family",
      telugu: "\u20b9199\u0c15\u0c41 12 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41",
      badge: "", per_profile: 17,
      perks: ["12 interest requests", "45-day credit validity"],
      perksTe: ["12 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41"] },
    { code: "S_299", price: 299, profiles: 25, validity_days: 60, label: "Premium",
      telugu: "\u20b9299\u0c15\u0c41 25 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41",
      badge: "", per_profile: 12,
      perks: ["25 interest requests", "60-day credit validity"],
      perksTe: ["25 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41"] },
    { code: "S_499", price: 499, profiles: 50, validity_days: 90, label: "VIP",
      telugu: "\u20b9499\u0c15\u0c41 50 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41",
      badge: "VIP", per_profile: 10,
      perks: ["50 interest requests", "90-day credit validity"],
      perksTe: ["50 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41"] },
  ],
  addons: [],
  renewal: null,
  bureau: [],
  value_ladder: [],
};

// ---------------------------------------------------------------------------
// /api/match-count — the anonymous count the signed-out matches page and the
// community pages read SERVER-SIDE, which page.route cannot stub.
//
// src/app/(telugu)/matches/SignedOutMatchCount.tsx fetches this route during the
// server render, inside a Suspense boundary whose fallback is empty; the caste
// page does the same. With no real backend the fetch 404s here, the boundary
// renders nothing, and the page a viewport spec measures is not the page it thinks
// it is measuring. So the stand-in answers the route the way the real one does:
// 200 with {"count": <int>} and nothing else, which is the whole contract.
//
// The count is above the page's five-profile threshold so the number branch
// renders rather than the "some profiles" wording.
//
// FAILURE AND SLOWNESS ON DEMAND, so a spec can measure what the page does when
// this route fails or hangs instead of inventing a route of its own:
//
//   POST /__control-test-verifier/match-count   {"mode":"error"}
//   POST /__control-test-verifier/match-count   {"mode":"slow","delay_ms":5000}
//   POST /__control-test-verifier/match-count   {"mode":"ok","count":12}
//   GET  /__control-test-verifier/match-count   -> the current state
//
// "error" answers 500, "slow" waits delay_ms and then answers normally, "ok" is
// the default. State lives in this process only and resets when it restarts.
// ---------------------------------------------------------------------------
const MATCH_COUNT_DEFAULT = 12;
const matchCountState = { mode: "ok", count: MATCH_COUNT_DEFAULT, delay_ms: 0 };

function readJsonBody(req) {
  return new Promise((resolve) => {
    let raw = "";
    req.on("data", (chunk) => { raw += chunk; if (raw.length > 4096) raw = raw.slice(0, 4096); });
    req.on("end", () => {
      try { resolve(JSON.parse(raw || "{}")); } catch { resolve({}); }
    });
  });
}

const server = http.createServer(async (req, res) => {
  const path = new URL(req.url || "/", `http://${HOST}:${PORT}`).pathname;

  if (path === `${READY_PATH}/match-count`) {
    if (req.method === "POST") {
      const body = await readJsonBody(req);
      const mode = ["ok", "error", "slow"].includes(body.mode) ? body.mode : "ok";
      matchCountState.mode = mode;
      if (Number.isFinite(Number(body.count)) && Number(body.count) >= 0) matchCountState.count = Number(body.count);
      matchCountState.delay_ms = mode === "slow" ? Math.max(0, Number(body.delay_ms) || 5000) : 0;
      console.log(`[control-test-verifier] match-count mode -> ${JSON.stringify(matchCountState)}`);
    }
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify(matchCountState));
    return;
  }

  if (path === "/api/match-count") {
    if (matchCountState.mode === "error") {
      console.log(`[control-test-verifier] ${req.method} /api/match-count -> 500 (fixture error mode)`);
      res.writeHead(500, { "content-type": "application/json" });
      res.end(JSON.stringify({ detail: "The match count is unavailable right now." }));
      return;
    }
    if (matchCountState.mode === "slow" && matchCountState.delay_ms > 0) {
      await new Promise((resolve) => setTimeout(resolve, matchCountState.delay_ms));
    }
    console.log(`[control-test-verifier] ${req.method} /api/match-count -> 200 (${matchCountState.count})`);
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ count: matchCountState.count }));
    return;
  }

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

  if (path === "/api/plans") {
    console.log(`[control-test-verifier] ${req.method} /api/plans -> 200`);
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify(PLANS_RESPONSE));
    return;
  }

  // Every other path answers the way a live backend answers a path it does not
  // serve: a plain 404. It used to destroy the socket, which made Next's rewrite
  // turn a missing reserved resource into a 500 ("Failed to proxy ... socket hang
  // up") and hid the real status from locale-not-found.spec.ts. A 404 here is both
  // closer to production and a stable thing to assert on.
  // A profile id the backend would answer "not found" for: the one shape that
  // makes /search/[id] return a 404 status. Everything else keeps the generic
  // answer, because those ids belong to specs that render a profile in the
  // browser and must not be turned into 404s by a missing local backend.
  // CMS custom pages: every slug answers a published page, except MISSING-*,
  // which is the shape that makes /p/[slug] return a real 404 status.
  if (path === "/api/cms/pages") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ success: true, pages: [{ slug: "fictional-guide", title_en: "Fictional Guide", title_te: "కల్పిత మార్గదర్శిని", body_en: "Fictional body.", body_te: "కల్పిత వివరణ.", photos: [], tags: [] }] }));
    return;
  }
  if (path.startsWith("/api/cms/pages/")) {
    const slug = decodeURIComponent(path.slice("/api/cms/pages/".length));
    if (slug.startsWith("MISSING-")) {
      console.log(`[control-test-verifier] ${req.method} ${path} -> 404 (cms page not found)`);
      res.writeHead(404, { "content-type": "application/json" });
      res.end(JSON.stringify({ detail: "Page not found" }));
      return;
    }
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ success: true, page: { slug, title_en: `Fictional ${slug}`, title_te: "కల్పిత పేజీ", body_en: "Fictional body for the test fixture.", body_te: "పరీక్ష కోసం కల్పిత వివరణ.", photos: [], tags: [], updated_at: "2026-01-01T00:00:00Z" } }));
    return;
  }

  // The caste detail page is server-rendered from a /api/search query; an empty
  // result lets it render its static copy instead of the not-found boundary.
  if (path === "/api/search") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ success: true, results: [], profiles: [], total: 0, count: 0 }));
    return;
  }

  if (path.startsWith("/api/search/MISSING-")) {
    console.log(`[control-test-verifier] ${req.method} ${path} -> 404 (profile not found)`);
    res.writeHead(404, { "content-type": "application/json" });
    res.end(JSON.stringify({ detail: "Approved active profile not found" }));
    return;
  }

  console.log(`[control-test-verifier] ${req.method} ${path} -> 404`);
  res.writeHead(404, { "content-type": "application/json" });
  res.end(JSON.stringify({ success: false, detail: "Not Found" }));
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
