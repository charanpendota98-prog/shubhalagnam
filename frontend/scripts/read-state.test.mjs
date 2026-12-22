import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { snapshotState, vendorsEmptyState, stateAttrs, readStateAttrs, READ_STATE_DEGRADED } from "../src/lib/read-state.mjs";

test("a failed community read is degraded, a real zero is not", () => {
  assert.equal(snapshotState(null), "degraded");
  assert.equal(snapshotState(undefined), "degraded");
  assert.equal(snapshotState({ total: 0 }), "empty");
  assert.equal(snapshotState({ total: 7 }), "ok");
});

test("a shape we cannot read is degraded, never empty", () => {
  assert.equal(snapshotState({}), "degraded");
  assert.equal(snapshotState({ total: "not a number" }), "degraded");
  assert.equal(snapshotState({ total: -1 }), "degraded");
});

test("the vendor section's first paint: null is the only degraded answer", () => {
  assert.equal(vendorsEmptyState(null), "degraded");
  assert.equal(vendorsEmptyState(undefined), "degraded");
  assert.equal(vendorsEmptyState(true), "empty");
  assert.equal(vendorsEmptyState(false), "ok");
});

test("degraded carries the marker and names its surface", () => {
  assert.deepEqual(readStateAttrs("community-count"), {
    "data-read-state": READ_STATE_DEGRADED,
    "data-read-surface": "community-count",
  });
  assert.equal(readStateAttrs("x")["data-read-state"], "degraded");
  assert.equal(readStateAttrs("")["data-read-surface"], "unknown");
});

test("a real empty answer renders with NO marker at all", () => {
  assert.deepEqual(stateAttrs("empty", "community-count"), {});
  assert.deepEqual(stateAttrs("ok", "home-vendors"), {});
  assert.equal(stateAttrs("degraded", "home-vendors")["data-read-state"], "degraded");
});

test("the two directory surfaces use the marker, so it cannot be dropped silently", () => {
  const caste = readFileSync(new URL("../src/app/(telugu)/castes/[slug]/caste-client.tsx", import.meta.url), "utf8");
  assert.match(caste, /snapshotState\(snapshot\) === "degraded" \? readStateAttrs\("community-count"\)/);
  const home = readFileSync(new URL("../src/components/HomeVendorsShowcase.tsx", import.meta.url), "utf8");
  assert.match(home, /readStateAttrs\("home-vendors"\)/);
  // #749 made the served bytes independent of the backend, so the marker must follow the
  // BROWSER's answer: set on a failed fetch, cleared on a successful one, never baked in.
  assert.match(home, /if \(!controller\.signal\.aborted\) setServerDegraded\(true\)/);
  assert.match(home, /setVendors\(data\.vendors\);\s*\n\s*setServerDegraded\(false\)/);
});

test("the profile surfaces mark a failed read and not a real 404", () => {
  const read = (p) => readFileSync(new URL(p, import.meta.url), "utf8");
  const profile = read("../src/app/(telugu)/search/[id]/ProfileView.tsx");
  assert.match(profile, /errDegraded \? readStateAttrs\("profile"\)/);
  assert.match(profile, /setErrDegraded\(status !== 404\)/);
  const vendor = read("../src/app/(telugu)/vendors/[id]/page.tsx");
  assert.match(vendor, /errDegraded \? readStateAttrs\("vendor"\)/);
  assert.match(vendor, /status === 404\) \{ setErrDegraded\(false\)/);
  const cms = read("../src/app/(telugu)/p/[slug]/page.tsx");
  assert.match(cms, /readStateAttrs\("cms-page"\)/);
  assert.match(cms, /loadState === "failed"/);
});
