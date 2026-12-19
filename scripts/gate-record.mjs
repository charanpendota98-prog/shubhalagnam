#!/usr/bin/env node
/**
 * Gate record: what was tested, by content, not by name.
 *
 * WHY THIS EXISTS
 * A gate run is keyed to a commit sha. A squash merge produces a NEW sha with the
 * SAME content. So the commit that lands on main never had a gate of its own, and a
 * file named gate-ok-<sha>.json for that commit could only ever be an assertion that
 * someone wrote - not evidence, and in the case this was written for, a false one.
 *
 * A git tree is content-addressed: two commits with identical trees have identical
 * tree object ids, whatever their commit shas. So the honest record is not "this sha
 * was gated" but "this CONTENT was gated, by that run", and it is checkable by anyone
 * holding the repository and an unauthenticated GitHub API call:
 *
 *     git rev-parse <release>^{tree}                      -> tree being shipped
 *     git rev-parse <gate run head>^{tree}                -> tree that was tested
 *     these two must be the same string.
 *
 * THE ONE DESIGN RULE
 * Every field in the emitted record is either (a) a hash recomputable from the repo,
 * or (b) a pointer to a record we do not control (a GitHub run id). Anything else is
 * commentary and lives under "notes", which no check reads.
 *
 * THE REFUSAL IS THE FEATURE
 * --emit writes nothing unless tree(commit) equals the tree the run actually tested
 * AND every job in that run concluded success. A record for an ungated tree cannot be
 * produced by this script, so the fabrication a sha-keyed file invites is mechanically
 * impossible rather than merely discouraged.
 *
 * SHELF LIFE, STATED IN THE FILE
 * The tree-equality half is permanent: it is derived from git objects, which are
 * content-addressed and immutable. The run half expires, because GitHub deletes
 * workflow runs and their logs on a retention clock. The record carries
 * "verifiable_until" and says so in plain words; --verify exits 3 (not 0) when the run
 * has expired, so an expired record is never reported as verified.
 *
 * READER
 * A future engineer or agent working in this repository. The file sits beside the code
 * and is read by whoever next has to answer "was this release tested, and how would I
 * know?". "purpose" is written in plain language anyway, so a reader outside the team
 * is not left guessing.
 *
 * USAGE
 *   node scripts/gate-record.mjs --emit <commit> <run-id> [--out FILE] [--self-job NAME]
 *   node scripts/gate-record.mjs --verify <record.json> [--live]
 *
 * EXIT CODES
 *   0  emitted / every check passed
 *   1  refused, or a check failed
 *   2  bad usage or an unreachable input (git object missing, API error)
 *   3  verify: the record is well formed and the tree half passes, but the GitHub run
 *      it points at no longer exists (expired), so the gate half cannot be re-checked
 *
 * No dependencies. Node 20+.
 */

import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const SCHEMA = 1;
const API = process.env.GITHUB_API_URL || "https://api.github.com";
const DEFAULT_RETENTION_DAYS = 90;

/* ------------------------------------------------------------------ pure logic */
/* These are the parts the tests exercise. They take plain data, touch no network and
 * no filesystem, so a refusal can be proven without staging a real failing run. */

/** The set of commits whose tree a run can legitimately claim to have tested. */
export function runHeadCandidates(run) {
  const out = [];
  if (run && run.head_sha) out.push({ via: "run.head_sha", sha: run.head_sha });
  for (const pr of (run && run.pull_requests) || []) {
    if (pr && pr.head && pr.head.sha) out.push({ via: `pull_requests[${pr.number ?? "?"}].head.sha`, sha: pr.head.sha });
  }
  return out;
}

/** Jobs that count as evidence: everything except the job that is writing this file. */
export function gateJobs(jobs, selfJobName) {
  return (jobs || []).filter((j) => j.name !== selfJobName);
}

/**
 * Decide whether a run may be recorded as gating a tree. Every reason is a sentence a
 * human can act on. The tree of each candidate commit is resolved by the caller (git in
 * the CLI, a fixture in the tests) and passed in as a map, so this stays pure.
 * trees: { [sha]: treeSha }
 */
export function gateVerdictWithTrees({ commitTree, run, jobs, selfJobName, trees, insideRun = false }) {
  const reasons = [];
  if (!run) return { ok: false, reasons: ["no run payload"], matched: null, counted: [] };

  // When this job is itself part of the run it is describing, the run cannot be
  // "completed" and its conclusion is not final: the run finishes after this job does.
  // A record emitted from inside the run therefore asserts the thing that is actually
  // checkable - that every other job concluded success - and records the aggregate
  // conclusion as it stood at emit time. Requiring a final conclusion here would refuse
  // every record the gate ever writes about itself.
  if (insideRun) {
    if (run.conclusion !== null && run.conclusion !== undefined && run.conclusion !== "success") {
      reasons.push(`run conclusion is already ${run.conclusion}`);
    }
  } else {
    if (run.status !== "completed") reasons.push(`run is ${run.status ?? "unknown"}, not completed`);
    if (run.conclusion !== "success") reasons.push(`run conclusion is ${run.conclusion ?? "unknown"}, not success`);
  }

  const counted = gateJobs(jobs, selfJobName);
  if (counted.length === 0) reasons.push("run reports no jobs to check");
  for (const j of counted) {
    if (j.conclusion !== "success") reasons.push(`job "${j.name}" concluded ${j.conclusion ?? "unknown"}`);
  }

  const candidates = runHeadCandidates(run);
  const matched = candidates.find((c) => trees[c.sha] && trees[c.sha] === commitTree) || null;
  if (!matched) {
    const seen = candidates.map((c) => `${c.sha} (${c.via}) -> ${trees[c.sha] ?? "tree unknown"}`).join(", ") || "none";
    reasons.push(`commit tree ${commitTree} matches none of the run's head trees: ${seen}`);
  }
  return { ok: reasons.length === 0, reasons, matched, counted };
}

/**
 * A stable digest of the run half of the record.
 *
 * Not a hash of GitHub's raw JSON: that changes shape without changing meaning, and a
 * digest that breaks on a key reorder would cry wolf. This is a hash of the projection
 * the record actually asserts, with jobs sorted, so it is stable across responses and
 * still detects an edited record.
 */
export function canonicalDigest(run, jobs, selfJobName) {
  const counted = gateJobs(jobs, selfJobName)
    .map((j) => ({ name: j.name, conclusion: j.conclusion }))
    .sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
  // Deliberately NOT the run's aggregate conclusion: at emit time it is not final, and
  // the evidence is the job list. Including it would make every record fail its own
  // verification the moment the run finished.
  const projection = {
    run_id: run.id,
    run_attempt: run.run_attempt,
    head_sha: run.head_sha,
    jobs: counted,
  };
  return "sha256:" + createHash("sha256").update(JSON.stringify(projection)).digest("hex");
}

/**
 * Verify a record against freshly derived facts.
 * facts: { commitTree, run (or null if expired), jobs, trees }
 * Returns {ok, expired, lines[]} where each line is {check, pass, detail}.
 */
export function verifyVerdict({ record, commitTree, run, jobs, trees }) {
  const lines = [];
  const selfJobName = record.gate && record.gate.excluded_job;
  const push = (check, pass, detail) => lines.push({ check, pass, detail });

  push(
    "release tree is recomputable from the commit",
    !!commitTree && commitTree === record.release.tree,
    `git says ${commitTree}, record says ${record.release.tree}`
  );

  if (!run) {
    // An expired record is never a pass: the tree half may still hold, but the gate
    // half cannot be re-checked, and reporting that as "verified" would be the same
    // lie as a fabricated gate-ok file. The caller maps this to exit code 3.
    return {
      ok: false,
      expired: true,
      lines: lines.concat([
        { check: "gate run is still retrievable", pass: false, detail: "the run is gone; the tree half above still holds" },
      ]),
    };
  }

  push("run id matches the record", run.id === record.gate.run_id, `api says ${run.id}, record says ${record.gate.run_id}`);
  push(
    "run attempt matches the record",
    (run.run_attempt ?? 1) === (record.gate.run_attempt ?? 1),
    `api says ${run.run_attempt ?? 1}, record says ${record.gate.run_attempt ?? 1}`
  );
  push("run concluded success", run.conclusion === "success", `api says ${run.conclusion}`);

  const digest = canonicalDigest(run, jobs, selfJobName);
  push("recorded digest matches the live run", digest === record.gate.digest, `recomputed ${digest}`);

  const verdict = gateVerdictWithTrees({ commitTree: record.release.tree, run, jobs, selfJobName, trees });
  push(
    "every counted job concluded success",
    verdict.counted.length > 0 && verdict.counted.every((j) => j.conclusion === "success"),
    `${verdict.counted.filter((j) => j.conclusion === "success").length}/${verdict.counted.length} jobs success`
  );
  push(
    "the run tested the same tree being shipped",
    !!verdict.matched,
    verdict.matched ? `matched via ${verdict.matched.via} (${verdict.matched.sha})` : verdict.reasons.join("; ")
  );

  return { ok: lines.every((l) => l.pass), expired: false, lines };
}

/* ------------------------------------------------------------------- git + api */

function git(args, cwd) {
  return execFileSync("git", args, { cwd, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }).trim();
}

export function treeOfCommit(commit, cwd) {
  try {
    return git(["rev-parse", `${commit}^{tree}`], cwd);
  } catch {
    try {
      git(["fetch", "--no-tags", "--quiet", "--depth=50", "origin", commit], cwd);
    } catch {
      /* fall through to the error below */
    }
    try {
      return git(["rev-parse", `${commit}^{tree}`], cwd);
    } catch {
      throw new UsageError(`cannot resolve commit ${commit} in this clone; fetch it first`);
    }
  }
}

function repoSlug(cwd) {
  const url = git(["remote", "get-url", "origin"], cwd);
  const m = url.match(/github\.com[:/]([^/]+)\/([^/]+?)(?:\.git)?$/);
  if (!m) throw new UsageError(`cannot read an owner/repo from origin: ${url}`);
  return `${m[1]}/${m[2]}`;
}

async function gh(path) {
  const token = process.env.GITHUB_TOKEN || process.env.GH_TOKEN;
  const res = await fetch(`${API}${path}`, {
    headers: {
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  });
  if (res.status === 404) return null;
  if (!res.ok) throw new UsageError(`GitHub GET ${path} -> ${res.status} ${res.statusText}`);
  return res.json();
}

async function fetchRun(slug, runId) {
  const run = await gh(`/repos/${slug}/actions/runs/${runId}`);
  if (!run) return { run: null, jobs: [] };
  const attempt = run.run_attempt ?? 1;
  const jobsPath =
    attempt > 1
      ? `/repos/${slug}/actions/runs/${runId}/attempts/${attempt}/jobs?per_page=100`
      : `/repos/${slug}/actions/runs/${runId}/jobs?per_page=100`;
  const jobsPayload = await gh(jobsPath);
  return { run, jobs: (jobsPayload && jobsPayload.jobs) || [] };
}

class UsageError extends Error {}

/* ------------------------------------------------------------------------ CLI */

function parseArgs(argv) {
  const [mode, ...rest] = argv;
  const positional = [];
  const flags = {};
  for (let i = 0; i < rest.length; i += 1) {
    const a = rest[i];
    if (a.startsWith("--")) {
      const key = a.slice(2);
      const next = rest[i + 1];
      if (next !== undefined && !next.startsWith("--")) {
        flags[key] = next;
        i += 1;
      } else {
        flags[key] = true;
      }
    } else {
      positional.push(a);
    }
  }
  return { mode, positional, flags };
}

function plusDays(iso, days) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString();
}

async function emit(positional, flags) {
  const [commit, runId] = positional;
  if (!commit || !runId) throw new UsageError("--emit needs a commit and a run id");
  const cwd = process.cwd();
  const slug = repoSlug(cwd);
  const commitTree = treeOfCommit(commit, cwd);

  const { run, jobs } = await fetchRun(slug, runId);
  if (!run) throw new UsageError(`run ${runId} does not exist in ${slug}`);

  // Resolve the tree of every commit the run could claim, so the comparison is against
  // git objects rather than against a string the API handed us.
  const trees = {};
  for (const c of runHeadCandidates(run)) {
    try {
      trees[c.sha] = treeOfCommit(c.sha, cwd);
    } catch {
      trees[c.sha] = null;
    }
  }

  const selfJobName = flags["self-job"] && flags["self-job"] !== true ? String(flags["self-job"]) : null;
  const insideRun = String(process.env.GITHUB_RUN_ID || "") === String(run.id);
  const verdict = gateVerdictWithTrees({ commitTree, run, jobs, selfJobName, trees, insideRun });

  if (!verdict.ok) {
    process.stderr.write("REFUSED: no gate record was written.\n");
    for (const reason of verdict.reasons) process.stderr.write(`  - ${reason}\n`);
    process.exit(1);
  }

  const retentionDays = Number(flags["retention-days"] || DEFAULT_RETENTION_DAYS);
  const completedAt = run.updated_at || run.created_at;
  const record = {
    schema: SCHEMA,
    purpose:
      "This file says which CONTENT the quality gate tested and which release shipped that same content. " +
      "It is checkable without trusting its author: the two tree hashes below are recomputable from the repository " +
      "with `git rev-parse <commit>^{tree}`, and the run id points at a GitHub Actions run you can read yourself. " +
      "The tree comparison is permanent. The run it points at expires (see verifiable_until), after which the gate " +
      "half can no longer be re-checked - only the tree half can.",
    reader: "a future engineer or agent working in this repository",
    repo: slug,
    release: {
      commit,
      tree: commitTree,
    },
    gate: {
      provider: "github-actions",
      workflow: run.name || null,
      workflow_id: run.workflow_id ?? null,
      run_id: run.id,
      run_attempt: run.run_attempt ?? 1,
      event: run.event ?? null,
      ref: run.head_branch ?? null,
      head_sha: run.head_sha,
      head_tree: trees[run.head_sha] ?? null,
      matched_via: verdict.matched ? verdict.matched.via : null,
      matched_sha: verdict.matched ? verdict.matched.sha : null,
      run_status_at_emit: run.status,
      run_conclusion_at_emit: run.conclusion ?? null,
      emitted_from_inside_run: insideRun,
      jobs: { total: verdict.counted.length, success: verdict.counted.filter((j) => j.conclusion === "success").length },
      excluded_job: selfJobName,
      started_at: run.created_at ?? null,
      completed_at: completedAt ?? null,
      url: run.html_url ?? null,
      digest: canonicalDigest(run, jobs, selfJobName),
      verifiable_until: plusDays(completedAt, retentionDays),
    },
    shelf_life:
      `The run half of this record is checkable at GitHub until about ${plusDays(completedAt, retentionDays)} ` +
      `(${retentionDays} days of run retention from ${completedAt}). After that, re-checking the gate needs a copy ` +
      "of the run that was archived elsewhere; the tree equality above needs nothing but the repository and is " +
      "true forever.",
    notes: "Human commentary. No check reads this field.",
  };

  // A record written after the fact, from a run that already happened, is weaker than
  // one the gate wrote itself: it exists because someone chose to write it. It is
  // still useful, and it is still checkable, but it must say so on its face rather
  // than be held up later as the design working.
  if (flags.backfill) {
    record.backfill = true;
    record.notes =
      "BACKFILL: written by hand after the release, from a gate run that had already finished. " +
      "This is not the gate producing its own record, and should not be cited as evidence that it does. " +
      "The tree equality it states is still checkable by the commands in purpose.";
  }

  const out = flags.out && flags.out !== true ? String(flags.out) : null;
  const body = JSON.stringify(record, null, 2) + "\n";
  if (out) writeFileSync(out, body);
  else process.stdout.write(body);
  process.stderr.write(
    `recorded: tree ${commitTree} gated by run ${run.id} attempt ${run.run_attempt ?? 1} ` +
      `(matched via ${verdict.matched.via}), ${verdict.counted.length} jobs, all success\n`
  );
}

async function verify(positional) {
  const [file] = positional;
  if (!file) throw new UsageError("--verify needs a record file");
  const cwd = process.cwd();
  const record = JSON.parse(readFileSync(resolve(cwd, file), "utf8"));
  const slug = record.repo || repoSlug(cwd);

  // Everything below is re-derived: git for the tree, the API for the run. The file is
  // only the list of claims being checked. Nothing is read back out of it as proof.
  const commitTree = treeOfCommit(record.release.commit, cwd);
  const { run, jobs } = await fetchRun(slug, record.gate.run_id);
  const trees = {};
  for (const c of runHeadCandidates(run)) {
    try {
      trees[c.sha] = treeOfCommit(c.sha, cwd);
    } catch {
      trees[c.sha] = null;
    }
  }

  const result = verifyVerdict({ record, commitTree, run, jobs, trees });
  for (const line of result.lines) {
    process.stdout.write(`${line.pass ? "PASS" : "FAIL"}  ${line.check}  (${line.detail})\n`);
  }
  if (result.expired) {
    process.stdout.write(
      `EXPIRED  the GitHub run ${record.gate.run_id} is gone; the tree half still passes, the gate half cannot be re-checked\n`
    );
    process.exit(3);
  }
  process.exit(result.ok ? 0 : 1);
}

async function main() {
  const { mode, positional, flags } = parseArgs(process.argv.slice(2));
  if (mode === "--emit") return emit(positional, flags);
  if (mode === "--verify") return verify(positional, flags);
  process.stderr.write(
    "usage:\n" +
      "  node scripts/gate-record.mjs --emit <commit> <run-id> [--out FILE] [--self-job NAME]\n" +
      "  node scripts/gate-record.mjs --verify <record.json>\n"
  );
  process.exit(2);
}

if (process.argv[1] && resolve(process.argv[1]) === resolve(fileURLToPath(import.meta.url))) {
  main().catch((err) => {
    process.stderr.write(`${err instanceof UsageError ? "usage: " : "error: "}${err.message}\n`);
    process.exit(2);
  });
}
