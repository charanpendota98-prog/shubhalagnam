#!/usr/bin/env node
/**
 * Does this pull request have a gate record, and is that record about this tree?
 *
 * THE QUESTION THIS ANSWERS IS NOT "DID SOMETHING RUN", IT IS "DID THE GATE RUN, AND DID IT
 * SAY YES ABOUT THESE BYTES". The difference matters because a workflow that asserts about
 * its own run proves only that it started: it cannot tell a gated pull request from an
 * ungated one, and an ungated one is silent by construction - no red appears, because there
 * is no run to be red.
 *
 * So this reads the RECORD the gate workflow writes, and only that:
 *   - a quality-gates run must exist for this head sha;
 *   - it must have concluded, and concluded success;
 *   - it must have uploaded gate-record-<sha>, which scripts/gate-record.mjs refuses to emit
 *     unless every job above it passed and the tree it tested is the tree of that commit;
 *   - the record's tree must equal this commit's tree;
 *   - and the record's run must not be this run.
 *
 * ADVISORY, NOT A REQUIRED CHECK. It is a separate workflow, deliberately not in the gate's
 * needs list and not in branch protection. It can go red without blocking a merge; its job is
 * to make an ungated pull request loud rather than invisible.
 */
import { execFileSync } from "node:child_process";
import fs from "node:fs";

const QUALITY_GATE_WORKFLOW = "quality-gates";

/** The GitHub API, through gh, so this needs no token plumbing of its own. */
export function ghApi(pathname) {
  const out = execFileSync("gh", ["api", "-H", "Accept: application/vnd.github+json", pathname], {
    encoding: "utf8",
    stdio: ["ignore", "pipe", "pipe"],
  });
  return JSON.parse(out);
}

/**
 * Decide what the gate record says about `sha`.
 * Returns {status, detail} where status is one of:
 *   recorded      the gate passed on this tree and left a record for it
 *   ungated       no quality-gates run exists for this head at all
 *   pending       the gate run has not concluded
 *   red           the gate concluded something other than success
 *   no-record     the gate succeeded but uploaded no record for this sha
 */
export function inspect({ sha, repo, api = ghApi }) {
  /* NO EVENT FILTER. It used to say event=pull_request, and a commit gated by a push on main
     returns nothing under that filter - so every direct-to-main commit read as "this head has no
     gate at all" while its gate was green and its record artifact existed (a7c2e0ef, gate
     53194187846 green, gate-record-check 53196204197 failing on exactly that). The provenance
     this check exists for is unaffected: it still matches the head sha, still requires a
     concluded success, still requires the record artifact, and still compares the record's tree
     to this commit's tree. What changes is only which runs are visible. */
  const runs = api(`repos/${repo}/actions/runs?head_sha=${sha}&per_page=50`);
  const gates = (runs.workflow_runs ?? []).filter((run) => run.name === QUALITY_GATE_WORKFLOW);
  if (gates.length === 0) {
    return {
      status: "ungated",
      detail: `no ${QUALITY_GATE_WORKFLOW} run exists for ${sha.slice(0, 8)}: this head has no gate at all`,
    };
  }
  /* A CONCLUDED SUCCESS WINS OVER A NEWER NON-SUCCESS FOR THE SAME SHA, and the sha is the
     whole reason. A run for this exact sha that concluded success is evidence that this tree
     passed; a superseded sibling's verdict describes a tree nobody is merging, or a tree that
     is the same one. Measured 2027-01-01 on b07c4acb: the newest run was a cancelled one, the
     green run 53147477602 for the same sha was created 13:49:49Z and concluded success at
     15:32:39Z, and this check failed at 15:24:25Z saying the gate had concluded cancelled.
     The workflow's own trigger already assumes a success - it only fires on a successful gate.
     Nothing is loosened: a sha whose ONLY runs failed still has no success to prefer and reads
     red, and a sha whose gate is still running has no success yet and reads pending. */
  const byNewest = (list) => [...list].sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)))[0];
  const successes = gates.filter((run) => run.status === "completed" && run.conclusion === "success");
  const superseded = successes.length > 0 ? byNewest(gates.filter((run) => !successes.includes(run))) : undefined;
  const latest = successes.length > 0 ? byNewest(successes) : byNewest(gates);
  if (latest.status !== "completed") {
    return { status: "pending", detail: `${QUALITY_GATE_WORKFLOW} run ${latest.id} is ${latest.status}` };
  }
  if (latest.conclusion !== "success") {
    return {
      status: "red",
      detail: `${QUALITY_GATE_WORKFLOW} run ${latest.id} concluded ${latest.conclusion}; a record is only written for a passing gate`,
    };
  }
  // Which run this verdict rests on, so a reader can see that a superseded sibling exists and
  // that the check chose the one that is evidence about this sha.
  const reliedOn = superseded
    ? `${QUALITY_GATE_WORKFLOW} run ${latest.id} (success; run ${superseded.id} for the same sha concluded ${superseded.conclusion ?? superseded.status})`
    : `${QUALITY_GATE_WORKFLOW} run ${latest.id}`;
  const artifacts = api(`repos/${repo}/actions/runs/${latest.id}/artifacts?per_page=100`);
  const wanted = `gate-record-${sha}`;
  const artifact = (artifacts.artifacts ?? []).find((item) => item.name === wanted);
  if (!artifact) {
    return {
      status: "no-record",
      detail: `${QUALITY_GATE_WORKFLOW} run ${latest.id} passed but uploaded no ${wanted}`,
    };
  }
  return { status: "recorded", detail: reliedOn, run_id: latest.id, artifact };
}

/**
 * Which of the four outcomes a verdict is, so the caller does not have to re-derive it.
 *
 * THREE STATES WERE TWO, AND THE TWO IT COLLAPSED WERE OPPOSITES. A head with no gate and a
 * head whose gate is still running both left this script as "Ungated pull request" with exit
 * 1, so a gate in flight read as an absent gate. Measured 2027-01-01 on b07c4acb: the
 * quality-gates run existed from 13:49:49Z and had not concluded at 15:24:25Z, and the check
 * printed an error about a missing gate. A reader cannot act on that: one case means start a
 * gate, the other means wait, and they looked the same.
 *
 *   recorded      carry on and verify the record
 *   soft          not concluded and the event allows it (a fresh pull request has no gate yet)
 *   not-finished  a run exists for this head and has not concluded: wait, do not alarm
 *   ungated       nothing has gated this head: that is the loud case
 */
export function classify(verdict, allowUnstarted = false) {
  if (verdict.status === "recorded") return "recorded";
  if (allowUnstarted && (verdict.status === "pending" || verdict.status === "ungated")) return "soft";
  if (verdict.status === "pending") return "not-finished";
  return "ungated";
}

/**
 * Read the record off disk and check the three things the record itself claims: the tree it
 * gated, the run that wrote it, and that it is not this run.
 */
export function verifyRecord({ record, headTree, runId, thisRunId }) {
  const problems = [];
  // The record's own shape: release.tree is the tree it gated, gate.run_id the run that wrote it.
  const tree = record?.release?.tree;
  const gateRun = record?.gate?.run_id;
  const gateWorkflow = record?.gate?.workflow;
  if (!tree) {
    problems.push("the record carries no release.tree, so it does not say which content it gated");
  } else if (tree !== headTree) {
    problems.push(`the record gated tree ${tree} but this head is tree ${headTree}`);
  }
  if (!gateRun) {
    problems.push("the record carries no gate.run_id, so it does not say which run wrote it");
  } else if (String(gateRun) !== String(runId)) {
    problems.push(`the record names run ${gateRun}, not the gate run ${runId}`);
  }
  if (gateRun && String(gateRun) === String(thisRunId)) {
    problems.push("the record names THIS run, so it asserts about itself");
  }
  if (gateWorkflow && gateWorkflow !== QUALITY_GATE_WORKFLOW) {
    problems.push(`the record was written by ${gateWorkflow}, not ${QUALITY_GATE_WORKFLOW}`);
  }
  return problems;
}

/**
 * Name the sha this check actually looked at.
 *
 * The workflow runs from the default branch's copy, so every run is labelled "main" whatever
 * head it checked, and a reader who sees a red gate-record-check next to "main" concludes main
 * is red. It is not: the sha in this summary is the head that was checked.
 */
export function summarise(sha, verdict, outcome, summaryPath = process.env.GITHUB_STEP_SUMMARY) {
  const path = summaryPath;
  if (!path) return;
  try {
    fs.appendFileSync(path, `gate-record-check looked at \`${sha}\` (${outcome}): ${verdict.detail}\n`);
  } catch {
    // A summary that cannot be written is not a reason to change the verdict.
  }
}

function main() {
  const sha = process.env.HEAD_SHA;
  const repo = process.env.GITHUB_REPOSITORY;
  const thisRunId = process.env.THIS_RUN_ID;
  const dir = process.env.RECORD_DIR || "gate-record-download";
  if (!sha || !repo) {
    console.error("::error title=Gate record::HEAD_SHA and GITHUB_REPOSITORY are required");
    process.exit(2);
  }
  const verdict = inspect({ sha, repo });
  const outcome = classify(verdict, process.env.ALLOW_UNSTARTED === "1");
  summarise(sha, verdict, outcome);
  if (outcome !== "recorded") {
    // Three severities, because the three moments need three different actions. On a
    // pull_request event the gate may simply not have had a machine yet, and a red there
    // would cry wolf on every new PR. A run that EXISTS and has not concluded is a wait, not
    // an alarm, and it exits with its own code so nobody reads it as an ungated head. Once
    // the gate has CONCLUDED (workflow_run), a missing record is the loud case: the gate
    // finished and left no proof of what it gated.
    if (outcome === "soft") {
      console.log(`::notice title=Gate record not yet written::${verdict.detail}`);
      console.log("The gate has not concluded for this head. This check will be re-run when it does.");
      return;
    }
    if (outcome === "not-finished") {
      console.log(`::notice title=Gate has not finished yet::${verdict.detail}`);
      console.log(`This head HAS a gate: ${verdict.detail}. It has not concluded, so there is nothing to verify yet. This is not an ungated head, and the next workflow_run for it re-runs this check.`);
      process.exit(3);
    }
    console.error(`::error title=Ungated pull request::${verdict.detail}`);
    console.error("A pull request with no gate record has not been gated. Nothing is blocking it, and that is the problem.");
    process.exit(1);
  }
  execFileSync("gh", ["run", "download", String(verdict.run_id), "-n", `gate-record-${sha}`, "-D", dir], {
    stdio: "inherit",
  });
  const file = `${dir}/gate-record.json`;
  const record = JSON.parse(execFileSync("cat", [file], { encoding: "utf8" }));
  const headTree = execFileSync("git", ["rev-parse", `${sha}^{tree}`], { encoding: "utf8" }).trim();
  const problems = verifyRecord({ record, headTree, runId: verdict.run_id, thisRunId });
  if (problems.length > 0) {
    for (const problem of problems) console.error(`::error title=Gate record does not describe this tree::${problem}`);
    process.exit(1);
  }
  console.log(`gate record verified: run ${verdict.run_id} gated tree ${headTree}, and this run is ${thisRunId}`);
}

if (process.argv[1] && process.argv[1].endsWith("gate-record-assert.mjs")) main();
