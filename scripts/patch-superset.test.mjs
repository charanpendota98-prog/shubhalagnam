/**
 * Tests for the patch round-trip check.
 *
 * The point is the refusal: a re-cut that drops a hunk must fail, and it must fail even
 * when the returned patch is longer than the one that was sent, because length is the
 * thing that makes a dropped hunk look like a clean round trip.
 *
 *   node --test scripts/patch-superset.test.mjs
 */

import test from "node:test";
import assert from "node:assert/strict";

import { comparePatches } from "./patch-superset.mjs";

const SENT = [
  "diff --git a/docs/a.md b/docs/a.md",
  "--- a/docs/a.md",
  "+++ b/docs/a.md",
  "@@ -1,3 +1,5 @@",
  " one",
  "+two",
  " three",
  "@@ -10,3 +12,4 @@",
  " ten",
  "+eleven",
  " twelve",
  "diff --git a/scripts/b.mjs b/scripts/b.mjs",
  "--- a/scripts/b.mjs",
  "+++ b/scripts/b.mjs",
  "@@ -1,2 +1,3 @@",
  " a",
  "+b",
  "",
].join("\n");

test("the same patch back is a superset of itself", () => {
  const verdict = comparePatches(SENT, SENT);
  assert.equal(verdict.ok, true, verdict.problems.join("; "));
  assert.deepEqual(verdict.problems, []);
  assert.equal(verdict.files, 2);
});

test("a re-cut that drops a hunk fails, even when it is longer than the sent patch", () => {
  const recut = SENT.replace("+eleven", "+twelve-and-a-half, which the lane did not ask for");
  assert.ok(recut.length > SENT.length, "the fixture must be longer, or it does not test the length trap");
  const verdict = comparePatches(SENT, recut);
  assert.equal(verdict.ok, false);
  assert.match(verdict.problems.join(" "), /docs\/a\.md/);
  assert.match(verdict.problems.join(" "), /eleven/);
});

test("a re-cut that drops a whole file fails and names the file", () => {
  const recut = SENT.split("diff --git a/scripts/b.mjs")[0];
  const verdict = comparePatches(SENT, recut);
  assert.equal(verdict.ok, false);
  assert.match(verdict.problems.join(" "), /scripts\/b\.mjs: the file is missing/);
});

test("a returned patch that adds more than was sent passes", () => {
  const recut = SENT.replace("+two", "+two\n+two-and-a-half");
  const verdict = comparePatches(SENT, recut);
  assert.equal(verdict.ok, true, verdict.problems.join("; "));
});

test("a duplicate added line the sent patch asked for twice cannot come back once", () => {
  const twice = SENT.replace("+two", "+two\n+two");
  const once = SENT;
  const verdict = comparePatches(twice, once);
  assert.equal(verdict.ok, false);
  assert.match(verdict.problems.join(" "), /dropped added line "two"/);
});
