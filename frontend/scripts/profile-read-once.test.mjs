import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { createProfileReader } from "../src/app/(telugu)/search/[id]/profile-read-cache.mjs";
import { profileOutcome } from "../src/app/(telugu)/search/[id]/profile-outcome.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const pageSource = fs.readFileSync(
  new URL("../src/app/(telugu)/search/[id]/page.tsx", import.meta.url),
  "utf8",
);

function countingReader() {
  const reads = [];
  const read = async (id) => {
    reads.push(id);
    return { state: "found", profile: { tsap_id: id } };
  };
  return { reads, read };
}

test("one profile page view reads the profile ONCE, not three times", async () => {
  // The three call sites a single /search/{id} view reaches: the telugu layout's
  // generateMetadata, the telugu layout's render, and the page's own generateMetadata.
  const { reads, read } = countingReader();
  const request = {}; // next/headers hands out one object per request
  const readProfile = createProfileReader({ scope: async () => request, read });

  await readProfile("TSAP-1"); // layout generateMetadata -> profileState
  await readProfile("TSAP-1"); // layout render           -> profileState
  await readProfile("TSAP-1"); // page generateMetadata   -> fetchProfile

  assert.equal(reads.length, 1, `expected one backend read per view, got ${reads.length}`);
});

test("two visitors are two requests and each gets its own read", async () => {
  const { reads, read } = countingReader();
  let scope = { visitor: "A" };
  const readProfile = createProfileReader({ scope: async () => scope, read });

  await readProfile("TSAP-1");
  await readProfile("TSAP-1");
  scope = { visitor: "B" }; // a second request: a fresh Headers instance
  await readProfile("TSAP-1");

  assert.equal(reads.length, 2, "a second request must not be served the first one's read");
});

test("different ids in one request are not conflated", async () => {
  const { reads, read } = countingReader();
  const request = {};
  const readProfile = createProfileReader({ scope: async () => request, read });

  await readProfile("TSAP-1");
  await readProfile("TSAP-2");

  assert.deepEqual(reads, ["TSAP-1", "TSAP-2"]);
});

test("with no request scope it reads every time rather than caching forever", async () => {
  const { reads, read } = countingReader();
  const readProfile = createProfileReader({ scope: async () => null, read });

  await readProfile("TSAP-1");
  await readProfile("TSAP-1");

  assert.equal(reads.length, 2, "an unscoped read must not become a permanent cache");
});

test("the page has exactly one backend read, and every caller goes through it", () => {
  const reads = pageSource.match(/serverReadNoStore\(/g) || [];
  assert.equal(reads.length, 1, "the page must issue one backend read, shared by all callers");
  // Both entry points the layouts and the page use resolve through the shared reader.
  assert.match(pageSource, /const readProfile = createProfileReader\(/);
  assert.match(pageSource, /async function fetchProfile\(id: string\) \{\s*return \(await readProfile\(id\)\)\.profile;/);
  assert.match(pageSource, /export async function profileState\(id: string\)[^}]*return \(await readProfile\(id\)\)\.state;/);
  // The cache stores the parsed outcome: the body is read once, at the read.
  assert.match(pageSource, /const text = await r\.text\(\);\s*return profileOutcome\(r\.status, text\);/);
});

test("the three states survive the collapse, including through the shared cache", async () => {
  // A cached body can only be read once, so the outcome is computed at the read. These
  // are the states that must not flatten into each other: "unknown" turning into
  // "missing" would tell a visitor a real member does not exist.
  assert.deepEqual(profileOutcome(200, JSON.stringify({ tsap_id: "TSAP-1", full_name: "Asha" })),
    { state: "found", profile: { tsap_id: "TSAP-1", full_name: "Asha" } });
  assert.deepEqual(profileOutcome(200, JSON.stringify({ profile: { tsap_id: "TSAP-1" } })),
    { state: "found", profile: { tsap_id: "TSAP-1" } });
  assert.equal(profileOutcome(404, JSON.stringify({ detail: "Approved active profile not found" })).state, "missing");
  assert.equal(profileOutcome(404, "<html>not here</html>").state, "unknown");
  assert.equal(profileOutcome(404, JSON.stringify({ detail: "no route here" })).state, "unknown");
  assert.equal(profileOutcome(500, "").state, "unknown");
  assert.equal(profileOutcome(502, JSON.stringify({ detail: "profile not found" })).state, "unknown");
  // A 2xx stays "found" even with an unreadable body, which is what the page said before.
  assert.deepEqual(profileOutcome(200, "not json"), { state: "found", profile: null });

  // And the same outcomes through the shared reader, cached across the three callers.
  const outcomes = {
    found: async () => profileOutcome(200, JSON.stringify({ tsap_id: "TSAP-1" })),
    missing: async () => profileOutcome(404, JSON.stringify({ detail: "Approved active profile not found" })),
    unknown: async () => profileOutcome(500, ""),
  };
  for (const [name, read] of Object.entries(outcomes)) {
    const readProfile = createProfileReader({ scope: async () => ({}), read });
    const first = await readProfile("TSAP-1");
    const second = await readProfile("TSAP-1");
    assert.equal(first.state, name);
    assert.deepEqual(second, first, `${name} must survive the cache unchanged`);
  }
});
