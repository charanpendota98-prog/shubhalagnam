/**
 * Tests for the ungated-PR check.
 *
 * The failure this guards against is invisible by construction: a PR with no run has
 * no failing check, so nothing goes red and GitHub says mergeable. The only way to
 * prove the check can see it is to hand it a PR that has no run and watch it fail.
 *
 * Every case below is a shape the API actually returns, not an invented one:
 *   - 679 stacked on fix/gender-review-hold: base != main, no run at all  -> must FAIL
 *   - a fresh PR with a run still queued                                   -> pending, not FAIL
 *   - a run that concluded "skipped" (the label-event shape)               -> must FAIL
 *   - a run of a DIFFERENT workflow for the same sha                       -> must FAIL
 *
 *   node --test scripts/pr-gated.test.mjs
 */

import test from "node:test";
import assert from "node:assert/strict";

import { evaluate, classifyRun, summaryMarkdown } from "./pr-gated.mjs";

const GATED = "1111111111111111111111111111111111111111";
const UNGATED = "2222222222222222222222222222222222222222";
const PENDING = "3333333333333333333333333333333333333333";
const SKIPPED = "4444444444444444444444444444444444444444";
const OTHER_WORKFLOW = "5555555555555555555555555555555555555555";

const run = (head_sha, conclusion, extra = {}) => ({
  head_sha,
  status: "completed",
  conclusion,
  path: ".github/workflows/ci.yml",
  ...extra,
});

const pr = (number, head_sha, base = "main") => ({
  number,
  title: `PR ${number}`,
  state: "open",
  draft: false,
  head: { sha: head_sha },
  base: { ref: base },
});

test("a PR stacked on another branch with no run is reported NOT GATED", () => {
  const { findings } = evaluate({
    pullRequests: [pr(679, UNGATED, "fix/gender-review-hold")],
    runs: [],
  });
  assert.equal(findings.length, 1);
  assert.equal(findings[0].number, 679);
  assert.equal(findings[0].verdict, "no-run");
});

test("a PR with a successful gate run is not reported", () => {
  const { findings, pending } = evaluate({
    pullRequests: [pr(700, GATED)],
    runs: [run(GATED, "success")],
  });
  assert.deepEqual(findings, []);
  assert.deepEqual(pending, []);
});

test("a PR whose gate run is still queued is pending, not ungated", () => {
  const { findings, pending } = evaluate({
    pullRequests: [pr(701, PENDING)],
    runs: [{ head_sha: PENDING, status: "queued", conclusion: null, path: ".github/workflows/ci.yml" }],
  });
  assert.deepEqual(findings, []);
  assert.equal(pending.length, 1);
});

test("a run that concluded skipped is not a verdict", () => {
  const { findings } = evaluate({
    pullRequests: [pr(702, SKIPPED)],
    runs: [run(SKIPPED, "skipped")],
  });
  assert.equal(findings.length, 1);
  assert.equal(findings[0].verdict, "no-verdict");
});

test("a run of a different workflow does not gate the PR", () => {
  const { findings } = evaluate({
    pullRequests: [pr(703, OTHER_WORKFLOW)],
    runs: [run(OTHER_WORKFLOW, "success", { path: ".github/workflows/nightly-live.yml" })],
  });
  assert.equal(findings.length, 1);
  assert.equal(findings[0].verdict, "no-run");
});

test("a failing gate run is gated, not ungated", () => {
  const { findings } = evaluate({
    pullRequests: [pr(704, GATED)],
    runs: [run(GATED, "failure")],
  });
  assert.deepEqual(findings, []);
});

test("a run for a different commit does not gate this head", () => {
  const { findings } = evaluate({
    pullRequests: [pr(705, UNGATED)],
    runs: [run(GATED, "success")],
  });
  assert.equal(findings.length, 1);
});

test("draft PRs are skipped", () => {
  const draft = { ...pr(706, UNGATED), draft: true };
  const { findings } = evaluate({ pullRequests: [draft], runs: [] });
  assert.deepEqual(findings, []);
});

test("the summary names the PR number and says clean-with-no-run means NOT GATED", () => {
  const md = summaryMarkdown({
    findings: [{ number: 679, title: "stacked", base: "fix/x", head_sha: UNGATED, verdict: "no-run" }],
    pending: [],
    repo: "o/r",
    checked: 1,
  });
  assert.match(md, /#679/);
  assert.match(md, /NOT GATED/);
});

test("classifyRun refuses a run with no conclusion", () => {
  assert.equal(classifyRun({ head_sha: GATED, status: "completed", conclusion: "" }, GATED), "ok");
  assert.equal(classifyRun(null, GATED), "no-run");
});
