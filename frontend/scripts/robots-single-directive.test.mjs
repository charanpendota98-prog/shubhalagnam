// A document must not carry two robots directives that disagree.
//
// Three separate 404s shipped "noindex" next to "index, follow" before this test
// existed, each found by a person reading tags by eye. Reading them by eye does not
// scale and fixing three does not stop a fourth.
//
// Usage: node --test scripts/robots-single-directive.test.mjs
// Needs a running server: set BASE_URL (default http://localhost:3100).
import { test } from "node:test";
import assert from "node:assert/strict";

const BASE = process.env.BASE_URL || "http://localhost:3100";
const ROUTES = (process.env.ROBOTS_ROUTES || "/,/safety,/p/TSAP999999,/org/000000,/r/ZZZZZZZZ,/review/ZZZZZZZZZZ,/this-route-does-not-exist").split(",");

async function robotsOf(route) {
  const res = await fetch(`${BASE}${route}`, { headers: { "user-agent": "robots-single-directive-test" } });
  const html = await res.text();
  return [...html.matchAll(/<meta[^>]+name=["']robots["'][^>]*content=["']([^"']*)["']/gi)].map((m) => m[1]);
}

for (const route of ROUTES) {
  test(`${route}: robots directives do not disagree`, async () => {
    const directives = await robotsOf(route);
    if (directives.length < 2) return; // one or none cannot disagree
    const indexing = directives.map((d) => !/\bnoindex\b/i.test(d));
    assert.equal(new Set(indexing).size, 1,
      `${route} served ${directives.length} robots directives that disagree: ${JSON.stringify(directives)}`);
  });
}
