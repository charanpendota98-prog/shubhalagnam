import assert from "node:assert/strict";
import test from "node:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { classify, inspect, summarise, verifyRecord } from "./gate-record-assert.mjs";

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

/* ---------------------------------------------------------------------------------------
 * THE PUSH-GATED CASE, which is the normal path and was invisible.
 *
 * The runs query carried event=pull_request, so a commit gated by a push on main - which is
 * how anything that lands without a PR is gated - returned zero runs and the check concluded
 * "this head has no gate at all". It fired on a7c2e0ef: gate-record-check 53196204197 failed at
 * 20:37:07Z while quality-gates 53194187846 was green on that sha at 20:20:27Z and had uploaded
 * gate-record-a7c2e0effd9b594cc720192c8f3151e8fb180e32.
 *
 * The fake below behaves like the real API: when the query asks for pull_request runs only, it
 * returns pull_request runs only. That is what makes the first test fail if the filter comes
 * back, rather than passing on a stub that ignores the query.
 * ------------------------------------------------------------------------------------- */

function apiThatFiltersByEvent(runs) {
  return (pathname) => {
    if (pathname.includes("/artifacts")) return { artifacts: [{ name: `gate-record-${SHA}` }] };
    const wantsPullRequestsOnly = /[?&]event=pull_request\b/.test(pathname);
    return { workflow_runs: wantsPullRequestsOnly ? runs.filter((run) => run.event === "pull_request") : runs };
  };
}

test("a commit gated by a PUSH on main reads as recorded, not as ungated", () => {
  const api = apiThatFiltersByEvent([gateRun({ event: "push" })]);
  const verdict = inspect({ sha: SHA, repo: "o/r", api });
  assert.equal(verdict.status, "recorded", `a push-gated main commit must read as recorded: ${verdict.detail}`);
  assert.equal(verdict.run_id, 900);
});

test("a pull_request-gated commit still reads as recorded", () => {
  const api = apiThatFiltersByEvent([gateRun({ event: "pull_request" })]);
  assert.equal(inspect({ sha: SHA, repo: "o/r", api }).status, "recorded");
});

test("a head nothing has gated still reads as ungated, whichever event is asked about", () => {
  assert.equal(inspect({ sha: SHA, repo: "o/r", api: apiThatFiltersByEvent([]) }).status, "ungated");
});

test("the runs query does not filter by event", () => {
  const seen = [];
  const api = (pathname) => {
    seen.push(pathname);
    if (pathname.includes("/artifacts")) return { artifacts: [{ name: `gate-record-${SHA}` }] };
    return { workflow_runs: [gateRun({ event: "push" })] };
  };
  inspect({ sha: SHA, repo: "o/r", api });
  const runsCall = seen.find((pathname) => pathname.includes("/actions/runs?"));
  assert.ok(runsCall, "the check must ask for runs");
  assert.ok(
    !runsCall.includes("event="),
    `the runs query filters by event (${runsCall}), so a push-gated main commit is invisible to this check`,
  );
  assert.ok(runsCall.includes(`head_sha=${SHA}`), "it must still match the head sha");
});

// THE THREE STATES WERE TWO. A head with no gate and a head whose gate is still running are
// opposite situations: one means start a gate, the other means wait. On 2027-01-01 against
// b07c4acb the quality-gates run existed from 13:49:49Z and had not concluded at 15:24:25Z,
// and the check said the head had no gate at all.

test("a gate that exists and has not finished is not called ungated", () => {
  const pending = classify({ status: "pending", detail: "quality-gates run 7 is in_progress" }, false);
  const absent = classify({ status: "ungated", detail: "no run" }, false);
  assert.equal(pending, "not-finished");
  assert.equal(absent, "ungated");
  assert.notEqual(pending, absent, "an in-flight gate and an absent gate must not share an outcome");
});

test("a fresh pull request still gets the soft outcome, so a new PR is not alarmed", () => {
  assert.equal(classify({ status: "pending", detail: "x" }, true), "soft");
  assert.equal(classify({ status: "ungated", detail: "x" }, true), "soft");
  assert.equal(classify({ status: "recorded", detail: "x" }, true), "recorded");
});

test("a red gate is still the loud case, not a wait", () => {
  assert.equal(classify({ status: "red", detail: "concluded cancelled" }, false), "ungated");
});

test("the step summary names the sha that was checked, not the branch the workflow ran from", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "gate-record-summary-"));
  const file = path.join(dir, "summary.md");
  const sha = "c".repeat(40);
  summarise(sha, { status: "pending", detail: "quality-gates run 7 is in_progress" }, "not-finished", file);
  const text = fs.readFileSync(file, "utf8");
  assert.match(text, new RegExp(sha), "the summary must carry the full sha it looked at");
  assert.match(text, /not-finished/);
});

test("no summary file means no crash and no change of verdict", () => {
  summarise("d".repeat(40), { status: "recorded", detail: "run 1" }, "recorded", "");
});

// A SUPERSEDED SIBLING IS NOT A VERDICT ABOUT THIS SHA. On 2027-01-01 b07c4acb carried a green
// run (53147477602, created 13:49:49Z, success at 15:32:39Z) and a newer cancelled one
// (53147929723); the check took the newest and called the head red at 15:24:25Z.

const artifactsPath = (id) => `repos/o/r/actions/runs/${id}/artifacts?per_page=100`;
const recordArtifact = (id) => ({ artifacts: [{ name: `gate-record-${SHA}`, id: id * 10 }] });

test("a sha with a failed run and nothing else still reads red, whatever else it carries", () => {
  const api = apiFrom([
    [runsPath, { workflow_runs: [gateRun({ id: 501, status: "completed", conclusion: "failure" })] }],
  ]);
  const verdict = inspect({ sha: SHA, repo: "o/r", api });
  assert.equal(verdict.status, "red", "a sha whose only run failed must not be rescued by anything");
  assert.match(verdict.detail, /501/);
});

test("a cancelled sibling does not mask the green run for the same sha, and the verdict names the run it relies on", () => {
  const green = gateRun({ id: 53147477602, status: "completed", conclusion: "success", created_at: "2027-01-01T13:49:49Z" });
  const cancelled = gateRun({ id: 53147929723, status: "completed", conclusion: "cancelled", created_at: "2027-01-01T13:52:10Z" });
  const api = apiFrom([
    [runsPath, { workflow_runs: [green, cancelled] }],
    [artifactsPath(53147477602), recordArtifact(53147477602)],
  ]);
  const verdict = inspect({ sha: SHA, repo: "o/r", api });
  assert.equal(verdict.status, "recorded", `the green run for this sha is the evidence: ${verdict.detail}`);
  assert.equal(verdict.run_id, 53147477602);
  assert.match(verdict.detail, /53147477602/, "the verdict names the run it relies on");
  assert.match(verdict.detail, /53147929723/, "and says which superseded run it did not use");
  assert.match(verdict.detail, /cancelled/);
});

test("a failure and a success for the same sha reads recorded on the success", () => {
  const failed = gateRun({ id: 700, status: "completed", conclusion: "failure", created_at: "2027-01-01T10:00:00Z" });
  const green = gateRun({ id: 701, status: "completed", conclusion: "success", created_at: "2027-01-01T11:00:00Z" });
  const api = apiFrom([
    [runsPath, { workflow_runs: [failed, green] }],
    [artifactsPath(701), recordArtifact(701)],
  ]);
  const verdict = inspect({ sha: SHA, repo: "o/r", api });
  assert.equal(verdict.status, "recorded");
  assert.equal(verdict.run_id, 701);
});

test("a sha whose only run is still going is pending, not rescued and not red", () => {
  const api = apiFrom([
    [runsPath, { workflow_runs: [gateRun({ id: 800, status: "in_progress", conclusion: null })] }],
  ]);
  const verdict = inspect({ sha: SHA, repo: "o/r", api });
  assert.equal(verdict.status, "pending");
  assert.equal(classify(verdict, false), "not-finished");
});
