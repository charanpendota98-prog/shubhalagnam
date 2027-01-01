/**
 * The caste hub's member count must survive the search endpoint's burst budget.
 *
 * Measured on the live site: /api/search answers in ~1.0s at p50 and ~1.1s at worst under
 * 16 concurrent requests, well inside the hub's 4s timeout, but a signed-out caller only
 * gets 20 requests a minute per IP (backend/hardening.py SEARCH_READ_LIMITS). A crawl of
 * the hub set therefore meets 429, and the page used to render "count not available" for
 * every page after the budget ran out.
 *
 * These tests pin the behaviour: a 429 is waited out once and the zero state is the normal
 * answer; the fallback is only reached when the endpoint genuinely fails or keeps refusing.
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import ts from "typescript";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const libPath = path.join(here, "..", "src", "lib", "community-snapshot.ts");
const source = fs.readFileSync(libPath, "utf8");
const compiled = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
}).outputText;
const mod = await import(`data:text/javascript;base64,${Buffer.from(compiled).toString("base64")}`);

const noSleep = async () => {};

// The count is cached per community for reuse across renders, so every test starts clean.
test.beforeEach(() => mod.clearCommunitySnapshotCache());

function stubResponse(status, body) {
  return {
    status,
    ok: status >= 200 && status < 300,
    json: async () => body,
  };
}

test("the zero state is the normal answer for a community with no members yet", async () => {
  const calls = [];
  const fetchImpl = async (url) => {
    calls.push(String(url));
    return stubResponse(200, { total: 0, preview: [], counts_published: true });
  };
  const snapshot = await mod.loadCommunitySnapshot("Kapu", "bride", "Hyderabad", {
    backend: "https://backend.test",
    fetchImpl,
    sleep: noSleep,
  });
  assert.equal(snapshot.total, 0, "a zero count must be reported as zero, not as unavailable");
  assert.deepEqual(snapshot.preview, []);
  assert.equal(calls.length, 1, "a healthy endpoint is called once");
  assert.match(calls[0], /caste=Kapu/, "the caste the page is about must be the caste asked for");
  assert.match(calls[0], /\/internal\/community-snapshot\?/, "the count must come from the server-side snapshot");
  assert.doesNotMatch(calls[0], /\/api\/search/, "the count must not travel over the public anonymous surface");
  assert.match(calls[0], /gender=Bride/, "a bride hub counts brides");
  assert.match(calls[0], /district=Hyderabad/, "the district in the slug must reach the query");
});

test("a 429 is waited out and the count still arrives (the regression this fixes)", async () => {
  const calls = [];
  const sleeps = [];
  const fetchImpl = async (url) => {
    calls.push(String(url));
    if (calls.length === 1) return stubResponse(429, { retry_after: 1, message_telugu: "x" });
    return stubResponse(200, { total: 37, preview: [], counts_published: true });
  };
  const snapshot = await mod.loadCommunitySnapshot("Reddy", "groom", undefined, {
    backend: "https://backend.test",
    fetchImpl,
    sleep: async (ms) => { sleeps.push(ms); },
  });
  assert.equal(snapshot.total, 37, "the count must be shown, not the fallback, once the budget frees up");
  assert.equal(calls.length, 2, "a 429 must be retried exactly once");
  assert.deepEqual(sleeps, [1000], "the retry must wait the delay the limiter itself asks for");
});

test("the fallback is reached only when the endpoint keeps refusing", async () => {
  const calls = [];
  const fetchImpl = async (url) => {
    calls.push(String(url));
    return stubResponse(429, { retry_after: 2 });
  };
  const snapshot = await mod.loadCommunitySnapshot("Velama", "bride", undefined, {
    backend: "https://backend.test",
    fetchImpl,
    sleep: noSleep,
  });
  assert.equal(snapshot.state, "unavailable", "a permanently limited endpoint must yield no count, never a made-up one");
  assert.equal(calls.length, 2, "it must not loop; one retry then the fallback");
});

test("a failing backend yields no count and no retry storm", async () => {
  let calls = 0;
  const snapshot = await mod.loadCommunitySnapshot("Brahmin", "groom", undefined, {
    backend: "https://backend.test",
    fetchImpl: async () => { calls += 1; return stubResponse(500, {}); },
    sleep: noSleep,
  });
  assert.equal(snapshot.state, "unavailable");
  assert.equal(calls, 1, "a 500 is not retried");
});

test("a hung backend is abandoned at the timeout, not awaited forever", async () => {
  const snapshot = await mod.loadCommunitySnapshot("Rajaka", "bride", undefined, {
    backend: "https://backend.test",
    fetchImpl: async () => { throw new DOMException("timed out", "TimeoutError"); },
    sleep: noSleep,
  });
  assert.equal(snapshot.state, "unavailable");
});

test("a payload without a usable total is not rendered as a count", async () => {
  for (const body of [{}, { total: "many" }, { total: -1 }, null]) {
    const snapshot = await mod.loadCommunitySnapshot("Kapu", "bride", undefined, {
      backend: "https://backend.test",
      fetchImpl: async () => stubResponse(200, body),
      sleep: noSleep,
    });
    assert.equal(snapshot.state, "unavailable", `body ${JSON.stringify(body)} must not become a count`);
  }
});

test("the hub route actually uses this helper", () => {
  const page = fs.readFileSync(
    path.join(here, "..", "src", "app", "(telugu)", "castes", "[slug]", "page.tsx"),
    "utf8"
  );
  assert.match(page, /@\/lib\/community-snapshot/, "the hub must import the retrying loader");
  assert.doesNotMatch(
    page,
    /AbortSignal\.timeout\(\s*4000\s*\)/,
    "the route must not carry its own one-shot fetch again - that is the defect this guard exists for"
  );
});

test("a crawl of one community spends one request, not one per render", async () => {
  let calls = 0;
  const fetchImpl = async () => { calls += 1; return stubResponse(200, { total: 12, preview: [], counts_published: true }); };
  const load = () =>
    mod.loadCommunitySnapshot("Kapu", "bride", "Hyderabad", { backend: "https://backend.test", fetchImpl, sleep: noSleep });

  const together = await Promise.all(Array.from({ length: 8 }, load));
  assert.deepEqual(together.map((s) => s.total), [12, 12, 12, 12, 12, 12, 12, 12]);
  assert.equal(calls, 1, "eight renders arriving together must share one request (single flight)");

  const later = await load();
  assert.equal(later.total, 12);
  assert.equal(calls, 1, "a render inside the TTL must not spend another budget unit");

  mod.clearCommunitySnapshotCache();
  await load();
  assert.equal(calls, 2, "after the TTL the count is fetched again");
});

test("a community with no members is cached as zero, not as unavailable", async () => {
  let calls = 0;
  const fetchImpl = async () => { calls += 1; return stubResponse(200, { total: 0, preview: [], counts_published: true }); };
  const first = await mod.loadCommunitySnapshot("Dasari", "groom", undefined, { backend: "https://backend.test", fetchImpl, sleep: noSleep });
  const second = await mod.loadCommunitySnapshot("Dasari", "groom", undefined, { backend: "https://backend.test", fetchImpl, sleep: noSleep });
  assert.equal(first.total, 0);
  assert.equal(second.total, 0, "a cached zero must stay a zero, never become the fallback");
  assert.equal(calls, 1);
});

test("a failed fetch is not cached as if it were a real answer for long", async () => {
  let calls = 0;
  const fetchImpl = async () => { calls += 1; return stubResponse(500, {}); };
  const load = () => mod.loadCommunitySnapshot("Rajaka", "groom", undefined, { backend: "https://backend.test", fetchImpl, sleep: noSleep });
  assert.equal((await load()).state, "unavailable");
  assert.equal((await load()).state, "unavailable");
  assert.equal(calls, 1, "a failing backend must not be hammered once per render");
});

test("the snapshot path is one the public edge does not forward", () => {
  const config = fs.readFileSync(path.join(here, "..", "next.config.mjs"), "utf8");
  const rewrites = config.split("async rewrites()")[1].split("async redirects()")[0];
  const sources = [...rewrites.matchAll(/source:\s*'([^']+)'/g)].map((m) => m[1]);
  assert.ok(sources.length > 0, "rewrites() must declare its sources");
  for (const target of ["/internal/community-snapshot", "/internal/probe"]) {
  for (const source of sources) {
    const matched = source.endsWith("/:path*")
      ? target.startsWith(source.slice(0, -":path*".length))
      : target === source || target.startsWith(source.replace(/\/$/, "") + "/");
    assert.equal(matched, false, `${target} would be forwarded to the backend by ${source}`);
  }
  }
});

// The three sentences the hub can render, and which one each state must get:
//   zero                -> the zero sentence ("no approved profile is recorded here")
//   above zero, closed  -> the fallback ("the current count is not available")
//   above zero, open    -> the count
test("a zero count renders the zero sentence even while the policy withholds totals", async () => {
  const snap = await mod.loadCommunitySnapshot("Kapu", "bride", undefined, {
    backend: "https://backend.test",
    fetchImpl: async () => stubResponse(200, { total: 0, preview: [], counts_published: false }),
    sleep: noSleep,
  });
  assert.equal(snap.state, "ok", "a genuine zero must never be turned into the fallback");
  assert.equal(snap.total, 0);
  assert.deepEqual(snap.preview, []);
});

test("a count above zero is withheld while the policy is closed, and the number never comes through", async () => {
  const snap = await mod.loadCommunitySnapshot("Kapu", "bride", undefined, {
    backend: "https://backend.test",
    fetchImpl: async () => stubResponse(200, { total: 7, preview: [], counts_published: false }),
    sleep: noSleep,
  });
  assert.equal(snap.state, "closed", "a withheld count is a policy answer, not a failure and not a number");
  assert.equal("total" in snap, false, "a withheld count must never carry the number");
});

test("a count above zero is shown once the policy is open", async () => {
  const snap = await mod.loadCommunitySnapshot("Kapu", "bride", undefined, {
    backend: "https://backend.test",
    fetchImpl: async () => stubResponse(200, {
      total: 7, counts_published: true,
      preview: [{ age: 29, marital_status: "Never Married", district: "Hyderabad", state: "Telangana", has_photo: false, selfie_verified: false, id_verified: false }],
    }),
    sleep: noSleep,
  });
  assert.equal(snap.total, 7);
  assert.equal(snap.preview.length, 1);
});

test("the fallback never renders while the true count is zero, under either policy", async () => {
  for (const counts_published of [true, false]) {
    for (const body of [{ total: 0, preview: [], counts_published }, { total: 0, counts_published }]) {
      mod.clearCommunitySnapshotCache();
      const snap = await mod.loadCommunitySnapshot("Velama", "groom", undefined, {
        backend: "https://backend.test",
        fetchImpl: async () => stubResponse(200, body),
        sleep: noSleep,
      });
      assert.equal(snap.state, "ok", `a zero count with counts_published=${counts_published} rendered the fallback`);
      assert.equal(snap.total, 0);
    }
  }
});
