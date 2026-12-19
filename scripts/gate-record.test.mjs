/**
 * Tests for the gate record's refusals and its verification.
 *
 * The point of these is not coverage. It is that the refusal is the feature: a record
 * for an ungated tree must be impossible to produce, and a record that has been edited
 * must not verify. Both are proven here against fixtures, so proving them does not
 * depend on a real run happening to fail in the right way.
 *
 *   node --test scripts/gate-record.test.mjs
 */

import test from "node:test";
import assert from "node:assert/strict";

import {
  gateVerdictWithTrees,
  canonicalDigest,
  verifyVerdict,
  gateJobs,
  runHeadCandidates,
} from "./gate-record.mjs";

const GATED_TREE = "35240e3d1e753b5783c4c8455e684782ee1f0683";
const OTHER_TREE = "c13c67738d83e153e74d3f3041887ce8cb214ce5";
const HEAD = "38c54bd88416a5368251df160900caf3bf21a1b8";
const SELF_JOB = "Gate record (tree identity)";

function aRun(overrides = {}) {
  return {
    id: 50411668212,
    name: "quality-gates",
    workflow_id: 388690553,
    event: "pull_request",
    head_branch: "gate/union-a11y-lang",
    head_sha: HEAD,
    run_attempt: 2,
    status: "completed",
    conclusion: "success",
    created_at: "2026-12-18T23:37:01Z",
    updated_at: "2026-12-19T00:16:24Z",
    html_url: "https://github.com/charanpendota98-prog/shubhalagnam/actions/runs/50411668212",
    pull_requests: [],
    ...overrides,
  };
}

function theJobs() {
  const names = [
    "Backend regression matrix",
    "Frontend lint, static gates, and production build",
    "Responsive viewport checks (shard 1 of 8)",
    "Responsive viewport checks (shard 2 of 8)",
    "Rendered WCAG and keyboard-focus checks",
    "Real-browser responsive and accessibility QA",
    "Hardened OCI container build and Compose contract",
    "Secret and dependency visibility checks",
    "Gate completeness (no silent skips)",
  ];
  const jobs = names.map((name) => ({ name, conclusion: "success" }));
  jobs.push({ name: SELF_JOB, conclusion: null });
  return jobs;
}

const TREES = { [HEAD]: GATED_TREE };

test("a green run on the same tree is recordable", () => {
  const v = gateVerdictWithTrees({
    commitTree: GATED_TREE,
    run: aRun(),
    jobs: theJobs(),
    selfJobName: SELF_JOB,
    trees: TREES,
  });
  assert.equal(v.ok, true, v.reasons.join("; "));
  assert.equal(v.matched.via, "run.head_sha");
});

test("REFUSES when the commit's tree is not the tree the run tested", () => {
  const v = gateVerdictWithTrees({
    commitTree: OTHER_TREE,
    run: aRun(),
    jobs: theJobs(),
    selfJobName: SELF_JOB,
    trees: TREES,
  });
  assert.equal(v.ok, false);
  assert.match(v.reasons.join(" "), /matches none of the run's head trees/);
});

test("REFUSES when any job did not conclude success", () => {
  const jobs = theJobs().map((j) =>
    j.name === "Responsive viewport checks (shard 2 of 8)" ? { ...j, conclusion: "failure" } : j
  );
  const v = gateVerdictWithTrees({ commitTree: GATED_TREE, run: aRun(), jobs, selfJobName: SELF_JOB, trees: TREES });
  assert.equal(v.ok, false);
  assert.match(v.reasons.join(" "), /shard 2 of 8\)" concluded failure/);
});

test("REFUSES a skipped job, because a skip is not a pass", () => {
  const jobs = theJobs().map((j) =>
    j.name === "Hardened OCI container build and Compose contract" ? { ...j, conclusion: "skipped" } : j
  );
  const v = gateVerdictWithTrees({ commitTree: GATED_TREE, run: aRun(), jobs, selfJobName: SELF_JOB, trees: TREES });
  assert.equal(v.ok, false);
});

test("REFUSES when the run itself is not green", () => {
  const v = gateVerdictWithTrees({
    commitTree: GATED_TREE,
    run: aRun({ conclusion: "failure" }),
    jobs: theJobs(),
    selfJobName: SELF_JOB,
    trees: TREES,
  });
  assert.equal(v.ok, false);
  assert.match(v.reasons.join(" "), /conclusion is failure/);
});

test("REFUSES when the run has not completed", () => {
  const v = gateVerdictWithTrees({
    commitTree: GATED_TREE,
    run: aRun({ status: "in_progress", conclusion: null }),
    jobs: theJobs(),
    selfJobName: SELF_JOB,
    trees: TREES,
  });
  assert.equal(v.ok, false);
});

test("the job writing the record is excluded, and only that job", () => {
  const counted = gateJobs(theJobs(), SELF_JOB);
  assert.equal(counted.length, 9);
  assert.equal(counted.some((j) => j.name === SELF_JOB), false);
  // Excluding nothing must not silently pass a run with a null-conclusion job.
  const v = gateVerdictWithTrees({
    commitTree: GATED_TREE,
    run: aRun(),
    jobs: theJobs(),
    selfJobName: null,
    trees: TREES,
  });
  assert.equal(v.ok, false);
});

test("a pull request's own head is accepted as the tested commit", () => {
  const run = aRun({
    head_sha: "ffffffffffffffffffffffffffffffffffffffff",
    pull_requests: [{ number: 494, head: { sha: HEAD } }],
  });
  const v = gateVerdictWithTrees({
    commitTree: GATED_TREE,
    run,
    jobs: theJobs(),
    selfJobName: SELF_JOB,
    trees: { ...TREES, ffffffffffffffffffffffffffffffffffffffff: OTHER_TREE },
  });
  assert.equal(v.ok, true, v.reasons.join("; "));
  assert.equal(v.matched.via, "pull_requests[494].head.sha");
});

test("the digest ignores job order and ignores the excluded job", () => {
  const a = canonicalDigest(aRun(), theJobs(), SELF_JOB);
  const shuffled = theJobs().reverse();
  const b = canonicalDigest(aRun(), shuffled, SELF_JOB);
  assert.equal(a, b);
  const withSelfChanged = theJobs().map((j) => (j.name === SELF_JOB ? { ...j, conclusion: "failure" } : j));
  assert.equal(canonicalDigest(aRun(), withSelfChanged, SELF_JOB), a);
});

function aRecord() {
  const run = aRun();
  const jobs = theJobs();
  return {
    schema: 1,
    repo: "charanpendota98-prog/shubhalagnam",
    release: { commit: "3ae71bc7782a6a25d89e5a544b35b991df726ed0", tree: GATED_TREE },
    gate: {
      run_id: run.id,
      run_attempt: run.run_attempt,
      head_sha: HEAD,
      head_tree: GATED_TREE,
      conclusion: run.conclusion,
      excluded_job: SELF_JOB,
      digest: canonicalDigest(run, jobs, SELF_JOB),
    },
  };
}

test("verify passes when the facts still say what the record says", () => {
  const r = verifyVerdict({
    record: aRecord(),
    commitTree: GATED_TREE,
    run: aRun(),
    jobs: theJobs(),
    trees: TREES,
  });
  assert.equal(r.ok, true, r.lines.filter((l) => !l.pass).map((l) => l.check).join("; "));
  assert.equal(r.expired, false);
});

test("verify FAILS when the record's tree was edited", () => {
  const record = aRecord();
  record.release.tree = OTHER_TREE;
  const r = verifyVerdict({ record, commitTree: GATED_TREE, run: aRun(), jobs: theJobs(), trees: TREES });
  assert.equal(r.ok, false);
  assert.match(r.lines.find((l) => !l.pass).check, /release tree/);
});

test("verify FAILS when the run's job set changed under the record", () => {
  const jobs = theJobs().map((j) =>
    j.name === "Backend regression matrix" ? { ...j, conclusion: "failure" } : j
  );
  const r = verifyVerdict({ record: aRecord(), commitTree: GATED_TREE, run: aRun(), jobs, trees: TREES });
  assert.equal(r.ok, false);
  assert.ok(r.lines.some((l) => !l.pass && /digest|job/.test(l.check)));
});

test("verify reports EXPIRY rather than passing when the run is gone", () => {
  const r = verifyVerdict({ record: aRecord(), commitTree: GATED_TREE, run: null, jobs: [], trees: {} });
  assert.equal(r.expired, true);
  assert.equal(r.ok, false);
  assert.ok(r.lines.some((l) => l.check === "gate run is still retrievable" && !l.pass));
});

test("runHeadCandidates never invents a candidate", () => {
  assert.deepEqual(runHeadCandidates({ head_sha: HEAD }), [{ via: "run.head_sha", sha: HEAD }]);
  assert.deepEqual(runHeadCandidates({}), []);
  assert.deepEqual(runHeadCandidates(null), []);
});

/* --- the case that only exists in CI: the record is written by a job inside the run
 * it describes, so the run is still in progress and its aggregate conclusion is not
 * final. The first draft of this script refused every such record, which is every
 * record the gate would ever write about itself. */

test("a record emitted from inside its own run is recordable while the run is in progress", () => {
  const v = gateVerdictWithTrees({
    commitTree: GATED_TREE,
    run: aRun({ status: "in_progress", conclusion: null }),
    jobs: theJobs(),
    selfJobName: SELF_JOB,
    trees: TREES,
    insideRun: true,
  });
  assert.equal(v.ok, true, v.reasons.join("; "));
});

test("inside a run, a failing sibling job still refuses", () => {
  const jobs = theJobs().map((j) =>
    j.name === "Backend regression matrix" ? { ...j, conclusion: "failure" } : j
  );
  const v = gateVerdictWithTrees({
    commitTree: GATED_TREE,
    run: aRun({ status: "in_progress", conclusion: null }),
    jobs,
    selfJobName: SELF_JOB,
    trees: TREES,
    insideRun: true,
  });
  assert.equal(v.ok, false);
  assert.match(v.reasons.join(" "), /Backend regression matrix/);
});

test("inside a run, an aggregate that has already failed refuses", () => {
  const v = gateVerdictWithTrees({
    commitTree: GATED_TREE,
    run: aRun({ status: "in_progress", conclusion: "failure" }),
    jobs: theJobs(),
    selfJobName: SELF_JOB,
    trees: TREES,
    insideRun: true,
  });
  assert.equal(v.ok, false);
});

test("the digest does not move when the run's aggregate conclusion changes", () => {
  const jobs = theJobs();
  const inProgress = canonicalDigest(aRun({ status: "in_progress", conclusion: null }), jobs, SELF_JOB);
  const finished = canonicalDigest(aRun({ status: "completed", conclusion: "success" }), jobs, SELF_JOB);
  assert.equal(inProgress, finished);
});
