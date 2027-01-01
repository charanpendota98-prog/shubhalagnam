import assert from "node:assert/strict";
import test from "node:test";
import { inspect, verifyRecord } from "./gate-record-assert.mjs";

const SHA = "a".repeat(40);
const TREE = "b".repeat(40);

function apiFrom(table) {
  return (pathname) => {
    for (const [prefix, value] of table) if (pathname.startsWith(prefix)) return value;
    throw new Error(`unexpected api call ${pathname}`);
  };
}

const runsPath = `repos/o/r/actions/runs?head_sha=${SHA}`;
const gateRun = (over = {}) => ({
  id: 900,
  name: "quality-gates",
  status: "completed",
  conclusion: "success",
  created_at: "2027-01-01T10:00:00Z",
  ...over,
});

test("an ungated head is named as ungated, not as a pass", () => {
  const verdict = inspect({ sha: SHA, repo: "o/r", api: apiFrom([[runsPath, { workflow_runs: [] }]]) });
  assert.equal(verdict.status, "ungated");
  assert.match(verdict.detail, /no quality-gates run exists/);
});

test("another workflow's run is not a gate", () => {
  const api = apiFrom([[runsPath, { workflow_runs: [gateRun({ name: "backend-triage" })] }]]);
  assert.equal(inspect({ sha: SHA, repo: "o/r", api }).status, "ungated");
});

test("a gate that has not concluded is pending, not a pass", () => {
  const api = apiFrom([[runsPath, { workflow_runs: [gateRun({ status: "in_progress", conclusion: null })] }]]);
  assert.equal(inspect({ sha: SHA, repo: "o/r", api }).status, "pending");
});

test("a red gate is reported as red with its conclusion", () => {
  const api = apiFrom([[runsPath, { workflow_runs: [gateRun({ conclusion: "failure" })] }]]);
  const verdict = inspect({ sha: SHA, repo: "o/r", api });
  assert.equal(verdict.status, "red");
  assert.match(verdict.detail, /failure/);
});

test("a green gate with no record for this sha is not a record", () => {
  const api = apiFrom([
    [runsPath, { workflow_runs: [gateRun()] }],
    ["repos/o/r/actions/runs/900/artifacts", { artifacts: [{ name: "something-else" }] }],
  ]);
  assert.equal(inspect({ sha: SHA, repo: "o/r", api }).status, "no-record");
});

test("a record for another sha does not count for this one", () => {
  const api = apiFrom([
    [runsPath, { workflow_runs: [gateRun()] }],
    ["repos/o/r/actions/runs/900/artifacts", { artifacts: [{ name: `gate-record-${"c".repeat(40)}` }] }],
  ]);
  assert.equal(inspect({ sha: SHA, repo: "o/r", api }).status, "no-record");
});

test("the newest gate run is the one that decides", () => {
  const api = apiFrom([
    [
      runsPath,
      {
        workflow_runs: [
          gateRun({ id: 900, conclusion: "failure", created_at: "2027-01-01T10:00:00Z" }),
          gateRun({ id: 901, created_at: "2027-01-01T11:00:00Z" }),
        ],
      },
    ],
    ["repos/o/r/actions/runs/901/artifacts", { artifacts: [{ name: `gate-record-${SHA}` }] }],
  ]);
  const verdict = inspect({ sha: SHA, repo: "o/r", api });
  assert.equal(verdict.status, "recorded");
  assert.equal(verdict.run_id, 901);
});

test("a record about the right tree and the right run has no problems", () => {
  const record = { release: { tree: TREE }, gate: { workflow: "quality-gates", run_id: 900 } };
  assert.deepEqual(verifyRecord({ record, headTree: TREE, runId: 900, thisRunId: 12345 }), []);
});

test("a record about another tree is refused", () => {
  const record = { release: { tree: "d".repeat(40) }, gate: { workflow: "quality-gates", run_id: 900 } };
  const problems = verifyRecord({ record, headTree: TREE, runId: 900, thisRunId: 12345 });
  assert.equal(problems.length, 1);
  assert.match(problems[0], /gated tree/);
});

test("a record that names this run is refused as self-assertion", () => {
  const record = { release: { tree: TREE }, gate: { workflow: "quality-gates", run_id: 12345 } };
  const problems = verifyRecord({ record, headTree: TREE, runId: 12345, thisRunId: 12345 });
  assert.equal(problems.length, 1);
  assert.match(problems[0], /asserts about itself/);
});

test("a record with no tree or no run id is refused rather than assumed", () => {
  const problems = verifyRecord({ record: {}, headTree: TREE, runId: 900, thisRunId: 1 });
  assert.equal(problems.length, 2);
});

test("a record written by another workflow is refused", () => {
  const record = { release: { tree: TREE }, gate: { workflow: "backend-triage", run_id: 900 } };
  const problems = verifyRecord({ record, headTree: TREE, runId: 900, thisRunId: 1 });
  assert.equal(problems.length, 1);
  assert.match(problems[0], /written by backend-triage/);
});
