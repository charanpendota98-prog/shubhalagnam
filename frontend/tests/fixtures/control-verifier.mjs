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
      badge: "No payment required",
      perks: ["3 interest requests", "Profile card generation", "No payment required"],
      perksTe: ["3 \u0c09\u0c1a\u0c3f\u0c24 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41"] },
    { code: "S_99", price: 99, profiles: 5, validity_days: 30, label: "Sambandham",
      telugu: "\u20b999\u0c15\u0c41 5 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41",
      badge: "Entry",
      perks: ["5 interest requests", "30-day credit validity"],
      perksTe: ["5 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41"] },
    { code: "S_199", price: 199, profiles: 12, validity_days: 45, label: "Family",
      telugu: "\u20b9199\u0c15\u0c41 12 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41",
      badge: "",
      perks: ["12 interest requests", "45-day credit validity"],
      perksTe: ["12 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41"] },
    { code: "S_299", price: 299, profiles: 25, validity_days: 60, label: "Premium",
      telugu: "\u20b9299\u0c15\u0c41 25 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41",
      badge: "",
      perks: ["25 interest requests", "60-day credit validity"],
      perksTe: ["25 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41"] },
    { code: "S_499", price: 499, profiles: 50, validity_days: 90, label: "VIP",
      telugu: "\u20b9499\u0c15\u0c41 50 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41",
      badge: "VIP",
      perks: ["50 interest requests", "90-day credit validity"],
      perksTe: ["50 \u0c30\u0c3f\u0c15\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d‌\u0c32\u0c41"] },
  ],
  addons: [],
  renewal: null,
  bureau: [],
  value_ladder: [],
};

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
  // The count a caste hub prints. src/lib/community-snapshot.ts reads this path on the
  // SERVER, so a browser-level stub can never answer it: every hub page in every browser
  // shard rendered its "the current count is not available" fallback, and the positive
  // control in locale-restricted.spec.ts could not tell a hub with members from a hub
  // whose read had failed. That is the green this fixture exists to make impossible.
  //
  // The PATH is real: backend/main.py serves INTERNAL_SNAPSHOT_PATH, and the app reads it
  // in production. Only this payload is a fixture. A green hub here says the page renders
  // a count from a well-formed snapshot; it says nothing about the backend route, which is
  // covered by backend/test_internal_snapshot.py. Three members, because zero would print
  // the "no approved profile here" sentence and prove the opposite.
  if (path === "/internal/community-snapshot") {
    console.log(`[control-test-verifier] ${req.method} ${path} -> 200`);
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({
      total: 3,
      counts_published: true,
      preview: [
        {
          age: 29,
          marital_status: "Never married",
          district: "Hyderabad",
          state: "Telangana",
          has_photo: true,
          selfie_verified: true,
          id_verified: false,
        },
      ],
    }));
    return;
  }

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

  // THE INTERNAL ENTITY PROBE (#1043). src/proxy.ts asks this path instead of the public
  // /api/search/<id>, so the same five shapes have to be answerable here or the 404
  // contract stops being exercised by any test. It answers one word and never a status:
  // a miss is {"state":"missing"}, not a 404, because a 404 here would be indistinguishable
  // from the route not existing at all.
  // The id may contain hyphens: profile-not-found-status.spec.ts asks for MISSING-PROFILE-404,
  // and a [A-Za-z0-9]+ id would send it past this block to the generic 404 below, which the proxy
  // reads as "unknown" and renders 200. The shape decides, the id is anything a real id can be.
  const internalEntity = /^\/internal\/entity-exists\/profile\/(PRESENT|MISSING|BOOM|HANG|REFUSE)-[A-Za-z0-9-]+$/.exec(path);
  if (internalEntity) {
    // When this fixture is started with INTERNAL_SNAPSHOT_TOKEN set it demands the header,
    // exactly as backend/main.py does. That is what makes the token run meaningful: a
    // fixture that ignored the token would go green whether or not the proxy sent it.
    const requiredInternalToken = (process.env.INTERNAL_SNAPSHOT_TOKEN || "").trim();
    if (requiredInternalToken && (req.headers["x-internal-snapshot"] || "") !== requiredInternalToken) {
      console.log(`[control-test-verifier] ${req.method} ${path} -> 403 (internal token required)`);
      res.writeHead(403, { "content-type": "application/json" });
      res.end(JSON.stringify({ detail: "internal entity probe: credential required" }));
      return;
    }
    const shape = internalEntity[1];
    if (shape === "REFUSE") {
      console.log(`[control-test-verifier] ${req.method} ${path} -> socket destroyed`);
      req.destroy();
      return;
    }
    if (shape === "HANG") {
      console.log(`[control-test-verifier] ${req.method} ${path} -> hanging`);
      setTimeout(() => { try { res.writeHead(200, { "content-type": "application/json" }); res.end(JSON.stringify({ state: "present" })); } catch { /* client gone */ } }, 5000);
      return;
    }
    if (shape === "BOOM") {
      console.log(`[control-test-verifier] ${req.method} ${path} -> 500 (BOOM)`);
      res.writeHead(500, { "content-type": "application/json" });
      res.end(JSON.stringify({ detail: "internal error" }));
      return;
    }
    const state = shape === "PRESENT" ? "present" : "missing";
    console.log(`[control-test-verifier] ${req.method} ${path} -> 200 (${state})`);
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ state }));
    return;
  }

  // ENTITY PROBES for tests/entity-404.spec.ts. The proxy asks the backend whether a
  // vendor or a profile exists before it decides a 404, so a browser-level stub cannot
  // answer it: these three shapes are the only way to assert the rule that a backend
  // failure must never become "this does not exist".
  //   PRESENT-*  a real listing              -> 200
  //   MISSING-*  a listing the API says is gone -> 404
  //   BOOM-*     the API is broken           -> 500, which must NOT become a 404
  const entity = /^\/api\/(vendors|search)\/(PRESENT|MISSING|BOOM|HANG|REFUSE)-[A-Za-z0-9]+$/.exec(path);
  if (entity) {
    const [, family, shape] = entity;
    // HANG and REFUSE are the two shapes a live listener cannot fake: a backend that
    // accepts the connection and never answers, and one that drops it. Both must leave
    // the page rendering, and the probe's own timeout is what bounds the wait.
    if (shape === "REFUSE") {
      console.log(`[control-test-verifier] ${req.method} ${path} -> socket destroyed`);
      req.destroy();
      return;
    }
    if (shape === "HANG") {
      console.log(`[control-test-verifier] ${req.method} ${path} -> hanging`);
      setTimeout(() => { try { res.writeHead(200, { "content-type": "application/json" }); res.end(JSON.stringify({ success: true })); } catch { /* client gone */ } }, 5000);
      return;
    }
    const status = shape === "PRESENT" ? 200 : shape === "MISSING" ? 404 : 500;
    console.log(`[control-test-verifier] ${req.method} ${path} -> ${status} (${shape})`);
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify(
      status === 200
        ? family === "vendors"
          ? { success: true, vendor: { id: path.split("/").pop(), business_name: "Synthetic Vendor", category: "Catering" } }
          : { success: true, profile: { tsap_id: path.split("/").pop(), full_name: "Synthetic Profile" } }
        : status === 404
          ? { detail: family === "vendors" ? "Active vendor listing not found" : "Profile not found" }
          : { detail: "internal error" }
    ));
    return;
  }

  // THE HOME PAGE'S OWN DATA CALLS. Home fetches these six on mount, and until now this
  // fixture answered every one of them 404 - so in CI the home page has never had a
  // spotlight, daily matches, stories, a vendor strip or a support-bot config, and the two
  // specs that wait for networkidle on home were green on a page with none of it. On main
  // that was invisible: the baked origin had nothing listening, and a connection error
  // finishes a request. With the origin resolved per request (fix/runtime-backend-origin)
  // the 404s arrive as real responses instead, and a response whose body the page never
  // reads stays in flight, so networkidle never fires and those specs fail.
  //
  // These payloads are minimal and well formed - empty lists - so every section renders its
  // empty state and none pretends to have data. A spec that wants real data intercepts these
  // paths itself, and its own route wins over this fixture.
  //
  // support-bot/config answers enabled: true, not false. The component reads
  // `if (j && j.enabled !== true) setAvailable(false)`, so false would HIDE the launcher,
  // where the 404 it replaces left it visible; a fixture that quietly changes the header's
  // default state is the same kind of hidden variable this file exists to remove.
  const homeData = {
    "/api/spotlight/active": { items: [] },
    "/api/daily-matches": { success: true, featured_profiles: [] },
    "/api/stories": { success: true, stories: [] },
    "/api/vendors/packages": { success: true, packages: [] },
    "/api/vendors": { success: true, vendors: [], total: 0 },
    "/api/support-bot/config": { enabled: true },
  };
  if (homeData[path]) {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify(homeData[path]));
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
