import {test,expect} from './fixtures/api-stub-guard';

/**
 * A vendor or a profile that does not exist must answer 404 WITH the app's own document.
 *
 * Why this spec exists rather than a source guard: in this app a thrown notFound() serves
 * the framework's bare error document - no lang attribute, no header, no nav, no panel -
 * so the status alone proves nothing. Four mechanisms for a rendered not-found boundary
 * were measured and all four failed; the one that works is the proxy answering the status
 * while an ordinary page renders. These assertions pin that: the status, the document,
 * and the rule that a broken backend is never reported as a missing entity.
 *
 * The backend here is tests/fixtures/control-verifier.mjs, which playwright.config.ts
 * starts and points BACKEND_URL at, and which answers PRESENT, MISSING, BOOM, HANG and
 * REFUSE ids on demand.
 */

for (const [family, path] of [["vendors", "/vendors"], ["search", "/search"]] as const) {
  test(`${family}: a missing id answers 404 with the app's own document`, async ({request}) => {
    const res = await request.get(`${path}/MISSING-0001`);
    expect(res.status(), `${path}/MISSING-0001 status`).toBe(404);
    // The header on the wire, not the config: a miss must not be shareable. A public
    // rule here let a CDN answer "this does not exist" for ten minutes after it did.
    expect(res.headers()["cache-control"] || "", `${path}/MISSING-0001 cache-control`)
      .toContain("no-store");
    const raw = await res.text();
    expect(raw, "the document must carry a lang attribute").toMatch(/<html[^>]*lang="(te|en)-IN"/);
    expect(raw, "the document must carry the app header, not a bare shell").toMatch(/<header|<nav/);
    expect(raw, "a framework error document is not a page").not.toContain("__next_error__");
  });

  test(`${family}: a broken backend is NOT reported as a missing id`, async ({request}) => {
    const res = await request.get(`${path}/BOOM-0001`);
    expect(res.status(), `${path}/BOOM-0001 must not become a 404 because the backend is down`).toBe(200);
    const raw = await res.text();
    expect(raw).not.toContain("__next_error__");
  });

  test(`${family}: a real id still answers 200`, async ({request}) => {
    const res = await request.get(`${path}/PRESENT-0001`);
    expect(res.status()).toBe(200);
    // A real id still serves, and it is NOT shareable: this route has a dynamic segment, so
    // it can answer 404 for an id it cannot resolve, and a public rule on it would let a CDN
    // keep answering "this does not exist" for ten minutes after the listing went live.
    // The cost is deliberate: these 22 entity routes gave up CDN caching so that a miss
    // cannot be cached. The alternative was middleware rewriting the header on a 404, which
    // is a hop on every request for every visitor. Measured on this branch, a hit answers
    // `private, no-store, max-age=0, must-revalidate`. Getting the cache back needs a cache
    // design that can tell a hit from a miss, not this header.
    const header = res.headers()["cache-control"] || "";
    expect(header, `${path}/PRESENT-0001 cache-control`).toContain("no-store");
    expect(header, `${path}/PRESENT-0001 must not be share-cached`).not.toContain("s-maxage");
  });
}

test("the English locale gets the same 404 document, in English", async ({request}) => {
  const res = await request.get("/en/vendors/MISSING-0001");
  expect(res.status()).toBe(404);
  const raw = await res.text();
  expect(raw).toMatch(/<html[^>]*lang="en-IN"/);
  expect(raw).not.toContain("__next_error__");
});

test("an unmatched path still gets a rendered 404, so the fix did not narrow the catch-all", async ({request}) => {
  const res = await request.get("/this-page-does-not-exist-xyz");
  expect(res.status()).toBe(404);
  const raw = await res.text();
  expect(raw).toMatch(/<html[^>]*lang="te-IN"/);
  expect(raw).toMatch(/<header|<nav/);
  expect(raw).not.toContain("__next_error__");
});

test("a real page under the same segment is never probed as an entity", async ({request}) => {
  const res = await request.get("/vendors/register");
  expect(res.status()).toBe(200);
});

test("a hanging backend does not hold the page: the probe times out and the page renders", async ({request}) => {
  const started = Date.now();
  const res = await request.get("/vendors/HANG-0001");
  const elapsed = Date.now() - started;
  expect(res.status(), "a backend that never answers must not become a 404").toBe(200);
  // The probe gives up after PROBE_TIMEOUT_MS (400ms). The page's own backend fetch is
  // still unbounded and dominates this wait, which is a separate defect and not one this
  // patch created; what is asserted here is that the request finishes and the status is
  // right, and that a path the probe never touches stays fast while the backend hangs.
  expect(elapsed, `the page took ${elapsed}ms with the backend hanging`).toBeLessThan(12000);
  const otherStarted = Date.now();
  const other = await request.get("/vendors/register");
  const otherElapsed = Date.now() - otherStarted;
  expect(other.status()).toBe(200);
  expect(otherElapsed, `a page the probe never touches took ${otherElapsed}ms while the backend hung`).toBeLessThan(4000);
});

test("a refused connection is not a missing vendor", async ({request}) => {
  const res = await request.get("/vendors/REFUSE-0001");
  expect(res.status()).toBe(200);
  const raw = await res.text();
  expect(raw).not.toContain("__next_error__");
});
