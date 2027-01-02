/**
 * A page that exists is not a page that answers.
 *
 * frontend/src/proxy.ts ends with: if a path is not in src/lib/locale-routes.json, and it
 * is not a service resource or a static file, answer it with NextResponse.next({status:404}).
 * That rule is a whitelist that fails closed, so a page can be prerendered, built, listed
 * in the route table and still be served 404 to every visitor until someone remembers to
 * add its route to that JSON file. It happened to three public routes at once: /support/new,
 * /support/ticket/[token] and /account-closed. The status looks like a routing bug and the
 * page itself looks fine, so nothing caught it.
 *
 * This test is the missing reminder: every page under src/app must be in the list, or be
 * named here as deliberately unreachable.
 */
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const appDir = join(here, "..", "src", "app");
const listFile = join(here, "..", "src", "lib", "locale-routes.json");

/**
 * Pages that are deliberately absent from locale-routes.json, and so deliberately 404.
 * Add a route here only when a 404 is the intended answer, with the reason beside it.
 */
const DELIBERATELY_404 = new Set([
  // The catch-all that renders the localized not-found document. It must not be reachable
  // as a page, and the proxy 404s everything it is not told about anyway.
  "/[...missing]",
  // Excluded from the release fix on purpose: /admin/* is a control-gated route in the same
  // proxy, and a staff route answering 404 to everyone may be the intended fail-closed
  // behaviour. It is not made public by listing it, and it is not this fix's business.
  "/admin/erasures",
]);

function pages(dir, segs = []) {
  const out = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (!entry.isDirectory()) continue;
    // Route groups "(telugu)" and parallel slots "@modal" are not part of the URL.
    if (/^\(.*\)$/.test(entry.name) || entry.name.startsWith("@")) {
      out.push(...pages(join(dir, entry.name), segs));
      continue;
    }
    const next = [...segs, entry.name];
    const full = join(dir, entry.name);
    if (readdirSync(full).some((f) => f === "page.tsx" || f === "page.ts")) out.push("/" + next.join("/"));
    out.push(...pages(full, next));
  }
  return out;
}

/** The list holds base (Telugu) routes; the /en twin is derived by hasEnglishRoute. */
function base(route) {
  return route === "/en" ? "/" : route.startsWith("/en/") ? route.slice(3) : route;
}

test("every page under src/app is in locale-routes.json", () => {
  const listed = new Set(JSON.parse(readFileSync(listFile, "utf8")));
  const missing = [...new Set(pages(appDir).map(base))]
    .filter((route) => !DELIBERATELY_404.has(route) && !listed.has(route))
    .sort();
  assert.deepEqual(
    missing,
    [],
    "these pages exist but are missing from src/lib/locale-routes.json, so frontend/src/proxy.ts " +
      "serves them with a 404 to every visitor: " + missing.join(", ")
  );
});

test("a route with a dynamic segment is listed as its pattern", () => {
  const listed = JSON.parse(readFileSync(listFile, "utf8"));
  for (const route of listed) assert.ok(!route.includes("*"), `${route}: use [param], not *`);
  assert.ok(listed.includes("/support/ticket/[token]"), "/support/ticket/[token] is the answer link the ticket form sends members to");
});
