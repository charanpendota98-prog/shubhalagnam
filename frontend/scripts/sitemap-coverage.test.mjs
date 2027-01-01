// The sitemap's public list is typed by hand in src/app/sitemap.ts, and the app's
// routes are whatever has a page.tsx under src/app. Nothing compared the two until
// this test, which is why /help, /contact, /data-deletion and /data-rights were live,
// indexable and absent from the sitemap: they were created on 16 Dec 2026 in da975862,
// registered in lib/locale-routes.json, and never added to the sitemap.
//
// WHAT THIS TEST CANNOT SEE, stated so nobody has to rediscover it:
//   - A path served without a page.tsx (a rewrite, the proxy) is invisible to the walk.
//   - An exclusion whose reason is plausible but wrong still passes. This test checks
//     that a reason exists, that its kind is from a fixed vocabulary, and that the route
//     exists. It cannot check that the reason is true. The nightly served check is the
//     place for that: fetch every non-excluded public route and assert it appears in the
//     served sitemap.
//
// Usage: node --test scripts/sitemap-coverage.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const APP = path.join(ROOT, "src/app");
const SITEMAP = path.join(ROOT, "src/app/sitemap.ts");
const DATES = path.join(ROOT, "src/lib/sitemap-dates.json");

// A fixed vocabulary, so a reviewer can scan the exclusions instead of reading them as
// prose. A new kind is a deliberate edit to this set, not a free-text reason.
const KINDS = new Set([
  "member-surface",
  "admin",
  "form-or-post-state",
  "parameterised",
  "artefact",
]);

// Routes the sitemap lists as a family rather than one URL each. These are COVERED, not
// excluded: the sitemap enumerates their instances from the data that defines them.
const DERIVED = [
  "/castes/[slug]",
  "/castes/p/[n]",
  "/channels/p/[n]",
  "/districts/p/[n]",
  "/blog/[slug]",
];

// Every route kept out of the sitemap, named one by one. No globs and no prefixes: a
// pattern here is where the next /help would hide.
const EXCLUDED = new Map([
  // Member surfaces.
  ["/login", { kind: "member-surface", reason: "the sign-in form; a search result should land on a page that sells the site, not on a password box" }],
  ["/matches", { kind: "member-surface", reason: "member search; the results are member data and the page declares noindex" }],
  ["/me", { kind: "member-surface", reason: "the member's own account shell; an anonymous request gets the signed-out prompt" }],
  ["/me/privacy", { kind: "member-surface", reason: "a member's own privacy settings" }],
  ["/requests", { kind: "member-surface", reason: "the member's interest-request dashboard" }],
  ["/saved-searches", { kind: "member-surface", reason: "a member's saved searches and alerts" }],
  ["/search", { kind: "member-surface", reason: "profile search; the results are member data" }],
  ["/search/[id]", { kind: "member-surface", reason: "one member profile; whether a profile may be indexed is the owner's decision, and it is noindex today" }],
  ["/shortlist", { kind: "member-surface", reason: "a member's shortlist and private notes" }],
  ["/public-preview", { kind: "member-surface", reason: "the consent page for a shared preview link, reached from the link rather than from a search" }],

  // Operator and admin surfaces, also disallowed in robots.txt.
  ["/admin", { kind: "admin", reason: "the admin console" }],
  ["/admin/erasures", { kind: "admin", reason: "the admin erasure queue" }],
  ["/admin/photos", { kind: "admin", reason: "the admin photo-review queue" }],
  ["/control", { kind: "admin", reason: "the operator control surface" }],
  ["/control/legacy", { kind: "admin", reason: "the operator control surface's legacy view" }],
  ["/control/login", { kind: "admin", reason: "operator sign-in" }],
  ["/control/workspace", { kind: "admin", reason: "the operator workspace" }],
  ["/growth", { kind: "admin", reason: "the operator growth surface" }],
  ["/owner", { kind: "admin", reason: "the operator owner surface" }],

  // Form results and post-states: a search result that lands a stranger here reads as a
  // broken site, which is worse than no result at all.
  ["/account-closed", { kind: "form-or-post-state", reason: "shown after an account is closed; a stranger who finds it by search is on a dead end" }],
  ["/contact/resolve", { kind: "form-or-post-state", reason: "the result of a contact form submission" }],
  ["/support/new", { kind: "form-or-post-state", reason: "the support ticket form" }],
  ["/support/ticket/[token]", { kind: "form-or-post-state", reason: "one support ticket, reached by its token" }],
  ["/vendors/campaign", { kind: "form-or-post-state", reason: "the vendor advertising campaign tool" }],
  ["/vendors/kit", { kind: "form-or-post-state", reason: "the vendor press kit" }],

  // Parameterised routes the sitemap does not enumerate. Each is an open question about
  // whether its instances belong in the sitemap, not a settled exclusion.
  ["/org/[slug]", { kind: "parameterised", reason: "parameterised organisation page the sitemap does not enumerate" }],
  ["/p/[slug]", { kind: "parameterised", reason: "parameterised public page the sitemap does not enumerate" }],
  ["/r/[code]", { kind: "parameterised", reason: "a referral code landing page, reached from a shared link" }],
  ["/review/[token]", { kind: "parameterised", reason: "a review page reached by its token" }],
  ["/vendors/[id]", { kind: "parameterised", reason: "parameterised vendor page the sitemap does not enumerate" }],

  // App-shell artefacts.
  ["/[...missing]", { kind: "artefact", reason: "the catch-all that renders the 404" }],
  ["/offline", { kind: "artefact", reason: "the offline shell the service worker serves" }],
]);

function pageFiles(dir, out = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) pageFiles(p, out);
    else if (e.name === "page.tsx") out.push(p);
  }
  return out;
}

/** A page file to the route it serves, with the locale group removed. */
function routeOf(file) {
  let r = path.relative(APP, file).replace(/\/?page\.tsx$/, "");
  r = r.replace(/^\(telugu\)\/?/, "").replace(/^\(english\)\/en\/?/, "");
  return "/" + r.replace(/\/$/, "");
}

/** Routes the app serves, from both locale groups, as one te-shaped set. */
function appRoutes() {
  const routes = new Set();
  for (const f of pageFiles(APP)) routes.add(routeOf(f));
  return routes;
}

/** Paths typed into the sitemap's static table. */
function sitemapPaths() {
  const source = fs.readFileSync(SITEMAP, "utf8");
  return [...source.matchAll(/\{\s*path:\s*"([^"]+)"/g)].map((m) => m[1]);
}

const ROUTES = appRoutes();
const LISTED = sitemapPaths();

test("every app route is listed in the sitemap, derived by it, or excluded with a reason", () => {
  const unaccounted = [...ROUTES].filter(
    (r) => !LISTED.includes(r) && !DERIVED.includes(r) && !EXCLUDED.has(r),
  );
  assert.deepEqual(
    unaccounted,
    [],
    "these routes are served by the app and are neither in the sitemap nor excluded: " +
      unaccounted.join(", ") +
      " (a public page here is a page a search engine is never offered)",
  );
});

test("every excluded route still exists, so the exclusion list cannot rot", () => {
  const stale = [...EXCLUDED.keys()].filter((r) => !ROUTES.has(r));
  assert.deepEqual(
    stale,
    [],
    "these are excluded but the app no longer serves them: " + stale.join(", "),
  );
});

test("every exclusion names a kind from the fixed vocabulary", () => {
  const bad = [...EXCLUDED].filter(([, v]) => !KINDS.has(v.kind)).map(([r, v]) => `${r} (${v.kind})`);
  assert.deepEqual(bad, [], "these exclusions use a kind that is not in KINDS: " + bad.join(", "));
  const noReason = [...EXCLUDED].filter(([, v]) => !v.reason || !v.reason.trim()).map(([r]) => r);
  assert.deepEqual(noReason, [], "these exclusions have no reason: " + noReason.join(", "));
});

test("no route is both listed in the sitemap and excluded from it", () => {
  const both = LISTED.filter((r) => EXCLUDED.has(r));
  assert.deepEqual(both, [], "these are both listed and excluded: " + both.join(", "));
});

test("every static sitemap path is a route the app actually serves", () => {
  const ghosts = LISTED.filter((r) => !ROUTES.has(r));
  assert.deepEqual(ghosts, [], "the sitemap lists paths the app does not serve: " + ghosts.join(", "));
});

test("every static sitemap path has a date that parses, because a missing key throws", () => {
  const dates = JSON.parse(fs.readFileSync(DATES, "utf8")).dates;
  const missing = LISTED.filter((r) => typeof dates[r] !== "string");
  assert.deepEqual(
    missing,
    [],
    "these paths have no key in src/lib/sitemap-dates.json: " +
      missing.join(", ") +
      " (revision() would build a Date from undefined, and toISOString throws RangeError)",
  );
  const invalid = LISTED.filter((r) => Number.isNaN(new Date(dates[r] + "T00:00:00.000Z").getTime()));
  assert.deepEqual(invalid, [], "these paths have a date that does not parse: " + invalid.join(", "));
});
