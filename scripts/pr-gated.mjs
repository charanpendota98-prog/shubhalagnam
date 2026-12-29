#!/usr/bin/env node
/**
 * Is this pull request gated?
 *
 * The gate runs on pull_request events that target main, so a PR based on
 * another branch has no run at all. A PR in conflict has no run either. And a
 * PR whose diff against main is empty looks exactly like a PR that passed - in
 * the list, in the merge button, in the words "looks clean". All three have
 * been read as green and two of them nearly merged.
 *
 * So this reads the fields instead of the appearance:
 *
 *   GATED      base is main, the merge is not in conflict, a quality-gates run
 *              has COMPLETED for the head commit, and that run's conclusion is
 *              success.
 *   RUN FAILED the structure is fine and the gate ran, but it did not pass.
 *              Printed with the conclusion. This is a separate word from
 *              NOT GATED because "GATED" beside conclusion=failure reads as
 *              ready, and a green word on a red thing is the defect this file
 *              exists to stop.
 *   NOT GATED  stacked          - base is not main, so no gate could have run
 *              conflicting      - mergeable_state is dirty
 *              uncomputed       - mergeable_state is unknown; GitHub has not
 *                                 looked yet, so nothing is known
 *              empty diff       - the PR changes nothing against its base
 *              no run           - no quality-gates run exists for the head
 *              no completed run - runs exist, none has finished
 *
 * It does not decide GREEN. A GATED PR can still be red; the merge procedure
 * in docs/agent-procedures/028-merging-only-on-a-run-you-read.md decides that
 * from the run's own conclusion and its job count.
 *
 * mergeable_state "blocked" is NOT treated as ungated, deliberately. GitHub
 * reports "blocked" for a PR whose required checks have not passed, which is
 * the normal state of every PR waiting in this queue - including ones whose
 * quality-gates run already succeeded. Treating "blocked" as ungated would
 * mark the whole queue ungated and the check would be noise. The run evidence
 * decides; the state is printed beside it.
 *
 * Usage:
 *   GITHUB_TOKEN=... node scripts/pr-gated.mjs           every open PR
 *   GITHUB_TOKEN=... node scripts/pr-gated.mjs 737       one PR, exit 1 if NOT GATED
 *   GITHUB_TOKEN=... node scripts/pr-gated.mjs --json    machine-readable
 */

const GATED = "GATED";
const RUN_FAILED = "RUN FAILED";
const NOT_GATED = "NOT GATED";

const CONFLICT_STATES = new Set(["dirty"]);
const UNCOMPUTED_STATES = new Set(["unknown", ""]);

/**
 * Decide one pull request from its API fields and its quality-gates runs.
 * Pure: no network, so the rule can be tested without a token.
 */
export function verdictOf(pr, runsForHead) {
  const number = pr.number;
  const base = (pr.base && pr.base.ref) || "";
  const state = pr.mergeable_state == null ? "unknown" : pr.mergeable_state;
  const changedFiles = typeof pr.changed_files === "number" ? pr.changed_files : null;
  const all = Array.isArray(runsForHead) ? runsForHead : [];
  const gateRuns = all.filter((r) => r.name === "quality-gates");
  const completed = gateRuns.filter((r) => r.status === "completed");
  const finished = completed
    .slice()
    .sort((a, b) => String(b.updated_at || "").localeCompare(String(a.updated_at || "")))[0];

  const reasons = [];
  if (base !== "main") reasons.push("stacked");
  if (CONFLICT_STATES.has(state)) reasons.push("conflicting");
  if (UNCOMPUTED_STATES.has(state)) reasons.push("uncomputed");
  if (changedFiles === 0) reasons.push("empty diff");
  if (gateRuns.length === 0) reasons.push("no run");
  else if (completed.length === 0) reasons.push("no completed run");

  const conclusion = finished ? finished.conclusion : null;

  // Three states, not two. A completed run that did not pass is its own word:
  // calling it GATED puts a green label on a red thing, and calling it NOT
  // GATED hides that the gate ran and what it said.
  let verdict = NOT_GATED;
  if (reasons.length === 0) verdict = conclusion === "success" ? GATED : RUN_FAILED;

  return {
    number,
    base,
    state,
    changedFiles,
    runCount: gateRuns.length,
    completedCount: completed.length,
    conclusion,
    verdict,
    reason: reasons.join(", "),
  };
}

/** One line per PR, in the vocabulary the queue lane already uses. */
export function line(v) {
  const bits = [
    `#${v.number}`,
    `base=${v.base || "?"}`,
    `state=${v.state}`,
    `runs=${v.runCount}`,
    `completed=${v.completedCount}`,
    `conclusion=${v.conclusion || "-"}`,
    v.verdict,
  ];
  if (v.verdict === NOT_GATED) bits.push(`(${v.reason})`);
  return bits.join(" ");
}

const API = "https://api.github.com";

function required(name) {
  const value = process.env[name];
  if (!value) {
    console.error(`${name} is not set; this reads the live pull requests and their runs`);
    process.exit(2);
  }
  return value;
}

async function getJson(token, url) {
  const response = await fetch(url, {
    headers: {
      authorization: `token ${token}`,
      accept: "application/vnd.github+json",
      "user-agent": "manavivaha-pr-gated",
    },
  });
  if (!response.ok) {
    throw new Error(`${url} -> ${response.status} ${await response.text()}`);
  }
  return response.json();
}

async function main(argv) {
  const asJson = argv.includes("--json");
  const numbers = argv.filter((a) => /^\d+$/.test(a)).map(Number);
  const token = required("GITHUB_TOKEN");
  const repo = process.env.GITHUB_REPOSITORY || "charanpendota98-prog/shubhalagnam";

  let targets = numbers;
  if (targets.length === 0) {
    const open = await getJson(token, `${API}/repos/${repo}/pulls?state=open&per_page=100`);
    targets = open.map((p) => p.number);
  }

  const results = [];
  for (const number of targets) {
    const pr = await getJson(token, `${API}/repos/${repo}/pulls/${number}`);
    const runs = await getJson(
      token,
      `${API}/repos/${repo}/actions/runs?head_sha=${pr.head.sha}&per_page=100`,
    );
    results.push(verdictOf(pr, runs.workflow_runs || []));
  }

  if (asJson) {
    console.log(JSON.stringify(results, null, 2));
  } else {
    for (const v of results) console.log(line(v));
  }

  // Asked about specific PRs: the exit code is the answer, so it can gate a
  // merge - and in front of a merge, RUN FAILED and NOT GATED are the same
  // answer. Asked about all of them: it is a report, and not every open PR is
  // expected to be gated.
  if (numbers.length > 0) {
    return results.every((v) => v.verdict === GATED) ? 0 : 1;
  }
  return 0;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  main(process.argv.slice(2)).then(
    (code) => process.exit(code),
    (error) => {
      console.error(String(error && error.message ? error.message : error));
      process.exit(2);
    },
  );
}
