/**
 * The nightly's alert has to have a guard, or it is the same shape as every
 * uninvoked guard this repository has already found: a step that looks like it
 * reports, and nothing that notices when it stops.
 *
 * Two halves:
 *   1. what scripts/nightly-alert.mjs decides in each state, with no network;
 *   2. that nightly-live.yml still has the alert job that calls it, still needs
 *      both checks, and still holds issues: write and nothing more.
 *
 * The second half is the one that matters. The alert lives in YAML, so deleting it
 * is a two-line edit that no other test would notice: the nightly would go on
 * failing into a log nobody opens, and the tree would still claim a nightly.
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { decide, parseArgs, phoneVerificationLine } from "../../scripts/nightly-alert.mjs";

const WORKFLOW = fs.readFileSync(
  path.resolve(import.meta.dirname, "..", "..", ".github", "workflows", "nightly-live.yml"),
  "utf8",
);

test("a green night with nothing open does nothing, and a green night closes what was open", () => {
  assert.deepEqual(decide({ served: "success", repo: "success" }), { action: "none" });
  const closing = decide({ served: "success", repo: "success", openIssue: 42 });
  assert.equal(closing.action, "close");
  assert.equal(closing.number, 42);
});

test("a failing night opens one issue when none is open, and updates it when one is", () => {
  const opened = decide({ served: "failure", repo: "success", runUrl: "https://example.invalid/run/1" });
  assert.equal(opened.action, "open");
  assert.deepEqual(opened.labels, ["nightly"]);
  assert.match(opened.title, /nightly-live/);
  assert.match(opened.body, /served=failure/);
  assert.match(opened.body, /https:\/\/example\.invalid\/run\/1/);

  const updated = decide({ served: "failure", repo: "success", openIssue: 7 });
  assert.equal(updated.action, "update");
  assert.equal(updated.number, 7, "one issue per failure, not one per night");
});

test("both jobs failing is named as both, and a cancelled job counts as a failure", () => {
  const both = decide({ served: "failure", repo: "failure" });
  assert.match(both.body, /served=failure/);
  assert.match(both.body, /repo=failure/);
  const cancelled = decide({ served: "success", repo: "cancelled" });
  assert.equal(cancelled.action, "open");
  assert.match(cancelled.body, /repo=cancelled/);
});

test("the workflow still carries the alert job, with both checks and issues: write", () => {
  assert.match(WORKFLOW, /^ {2}alert:$/m, "the alert job is gone: the nightly would fail into a log nobody opens");
  assert.match(WORKFLOW, /needs: \[served, repo\]/, "the alert must wait for both checks");
  assert.match(WORKFLOW, /issues: write/, "the alert cannot open an issue without it");
  assert.doesNotMatch(WORKFLOW, /write-all/, "the alert does not need write-all");
  assert.match(
    WORKFLOW,
    /node scripts\/nightly-alert\.mjs --served "\$\{SERVED:-missing\}" --repo "\$\{REPO_JOB:-missing\}"/,
    "the alert job must call the script, with a value for a job that never ran",
  );
  // A job that reports has to run even when the thing it reports failed.
  assert.match(WORKFLOW, /if: \$\{\{ always\(\) \}\}/, "the alert must run when a check fails");
});

test("the two checks the nightly exists for are still in it", () => {
  assert.match(WORKFLOW, /legal-clocks-served\.py https:\/\/manavivaha\.in/);
  assert.match(WORKFLOW, /check-served-copy\.mjs https:\/\/manavivaha\.in/);
  assert.match(WORKFLOW, /sitemap-dates\.mjs --check/);
  // Read-only: no method other than GET is used against the site, and nothing logs in.
  assert.doesNotMatch(WORKFLOW, /curl\s+-[A-Za-z]*X\s*(POST|PUT|PATCH|DELETE)/i);
});

test("parseArgs refuses a flag with no value instead of sending 'undefined' to GitHub", () => {
  assert.throws(() => parseArgs(["--served"]), /needs a value/);
  assert.deepEqual(parseArgs(["--served", "failure", "--repo", "success"]), { served: "failure", repo: "success" });
});

test("the phone-verification line fires only when members cannot verify", () => {
  assert.equal(phoneVerificationLine({ phone_verification: { capability: "off" } }), "success");
  assert.equal(phoneVerificationLine({ phone_verification: { capability: "on", alert: { fire: false } } }), "success");
  assert.equal(phoneVerificationLine({ phone_verification: { capability: "on", alert: { fire: true } } }), "fail");
  assert.equal(phoneVerificationLine(null), "unknown");
  assert.equal(phoneVerificationLine({}), "unknown");
});

test("a failing phone line opens the same one issue, and a quiet night still does nothing", () => {
  assert.deepEqual(decide({ served: "success", repo: "success", phone: "success" }), { action: "none" });
  const opened = decide({ served: "success", repo: "success", phone: "fail" });
  assert.equal(opened.action, "open");
  assert.match(opened.body, /phone-verify=fail/);
  const updated = decide({ served: "success", repo: "success", phone: "fail", openIssue: 42 });
  assert.equal(updated.action, "update");
  assert.equal(updated.number, 42);
  assert.deepEqual(decide({ served: "success", repo: "success" }), { action: "none" });
});
