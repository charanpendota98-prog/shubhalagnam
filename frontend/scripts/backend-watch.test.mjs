/**
 * Guards the backend watch's decision, without a browser.
 *
 * The Playwright half (tests/fixtures/api-watch.ts) only wires page events into
 * this function, so the cases that matter - what counts as the app's API, what
 * counts as a dead proxy, and what a declaration does and does not excuse - are
 * decided here and can be run in a second.
 */
import test from "node:test";
import assert from "node:assert/strict";

import {
  PROXY_FAILURE_STATUS,
  appApiPath,
  matchesDeclaration,
  summarise,
} from "../tests/fixtures/backend-watch.mjs";

const APP = "http://127.0.0.1:3100";

test("only same-origin /api paths are the app's API", () => {
  assert.deepEqual(appApiPath(`${APP}/api/vendors?limit=12`, APP), {
    pathname: "/api/vendors",
    pathAndSearch: "/api/vendors?limit=12",
  });
  assert.equal(appApiPath("https://api.example.com/api/vendors", APP), null, "another origin is not the app");
  assert.equal(appApiPath(`${APP}/vendors`, APP), null, "a page is not an API call");
  assert.equal(appApiPath(`${APP}/apiary`, APP), null, "/apiary is not under /api/");
  assert.equal(appApiPath("not a url", APP), null);
});

test("a 500 on the app's own API is the proxy failing, and nothing else is", () => {
  const records = [
    { url: `${APP}/api/vendors?limit=12`, status: PROXY_FAILURE_STATUS },
    { url: `${APP}/api/plans`, status: 200 },
    { url: `${APP}/api/health`, status: 404 },
    { url: `${APP}/api/saved`, status: 503 },
    { url: "https://api.example.com/api/vendors", status: 500 },
    { url: `${APP}/vendors`, status: 500 },
  ];
  const verdict = summarise(records, { appOrigin: APP });

  assert.deepEqual(verdict.unexpected, ["/api/vendors?limit=12"]);
  assert.equal(verdict.calls, 4, "four same-origin API calls were seen");
  assert.equal(verdict.failures.length, 1);
  assert.match(verdict.summary, /calls=4 proxy-failures=1 declared=0 unexpected=1/);
});

test("a declaration covers exactly the path it names, and the same path twice is one failure", () => {
  const records = [
    { url: `${APP}/api/vendors?limit=12`, status: 500 },
    { url: `${APP}/api/vendors?limit=12`, status: 500 },
    { url: `${APP}/api/meta/home-stats`, status: 500 },
  ];
  const verdict = summarise(records, { appOrigin: APP, declared: ["/api/vendors"] });

  assert.deepEqual(verdict.degraded, ["/api/vendors?limit=12"], "the pathname declaration covers any query");
  assert.deepEqual(verdict.unexpected, ["/api/meta/home-stats"]);
  assert.deepEqual(verdict.unusedDeclarations, []);
});

test("a query in the declaration must match the query", () => {
  const declared = "/api/vendors?limit=12";
  assert.equal(matchesDeclaration({ pathname: "/api/vendors", pathAndSearch: "/api/vendors?limit=12" }, declared), true);
  assert.equal(matchesDeclaration({ pathname: "/api/vendors", pathAndSearch: "/api/vendors?limit=3" }, declared), false);
});

test("a prefix declaration covers the subtree and nothing beside it", () => {
  const declared = "/api/owner/*";
  assert.equal(matchesDeclaration({ pathname: "/api/owner/summary", pathAndSearch: "/api/owner/summary" }, declared), true);
  assert.equal(matchesDeclaration({ pathname: "/api/ownerx", pathAndSearch: "/api/ownerx" }, declared), false);
});

test("a declaration that covers nothing fails, because a stale exemption is not a pass", () => {
  const verdict = summarise([{ url: `${APP}/api/plans`, status: 200 }], {
    appOrigin: APP,
    declared: ["/api/vendors", "/api/ads"],
  });

  assert.deepEqual(verdict.unusedDeclarations, ["/api/vendors", "/api/ads"]);
  assert.match(verdict.message, /stale exemption/);
});

test("a clean run says so in one line, and says nothing else", () => {
  const verdict = summarise([{ url: `${APP}/api/plans`, status: 200 }], { appOrigin: APP });

  assert.equal(verdict.unexpected.length, 0);
  assert.equal(verdict.message, "", "a clean test gets no failure text");
  assert.equal(verdict.summary, "app-api calls=1 proxy-failures=0 declared=0 unexpected=0");
});

test("no records at all is clean, not suspicious", () => {
  const verdict = summarise([], { appOrigin: APP });
  assert.equal(verdict.unexpected.length, 0);
  assert.equal(verdict.calls, 0);
});
