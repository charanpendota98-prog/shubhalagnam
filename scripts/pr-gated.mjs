#!/usr/bin/env node
/**
 * Ungated PRs: a pull request nobody ran a gate on must not read as ready.
 *
 * WHY THIS EXISTS
 * ci.yml triggers on `pull_request: branches: [main]`, and for a pull_request event
 * that filter matches the BASE branch. A PR stacked on another branch therefore never
 * matches, no run ever starts, and GitHub reports it as `mergeable: clean` with no
 * failing check - because there is no check. Clean and never-gated is the most
 * dangerous shape a PR can have: every visible signal says fine.
 *
 * WHAT THIS CHECKS
 * For each open, non-draft PR: is there a run of THIS workflow (ci.yml) for its exact
 * head sha, and did that run reach a verdict?
 *
 *   no run at all                -> FAIL  (ungated)
 *   run that is queued/running   -> PENDING (listed, not a failure: a new PR is pending)
 *   run that concluded skipped/cancelled -> FAIL (no verdict)
 *   run concluded success/failure -> OK    (a failure is gated, and visibly red)
 *
 * A run of a different workflow does not count: it did not run the quality gates.
 *
 * WHAT IT CANNOT KNOW
 * It sees what the API reports. A PR that was gated on an older commit and pushed since
 * is caught because the head sha is queried exactly. A PR whose run was deleted is
 * indistinguishable from one that never had a run, and is reported as ungated, which is
 * the safe direction.
 *
 * READ-ONLY. The workflow that calls this holds contents:read, pull-requests:read and
 * actions:read and writes nothing but the step summary. It never comments on a PR.
 *
 *   node scripts/pr-gated.mjs --from fixtures.json     # offline, for tests
 *   GITHUB_TOKEN=... GITHUB_REPOSITORY=o/r node scripts/pr-gated.mjs
 */

const GATE_WORKFLOW_FILE = "ci.yml";

/** A run counts only if it is this workflow, for this head, and has a verdict. */
export function classifyRun(run, headSha) {
  if (!run) return "no-run";
  if (run.head_sha && run.head_sha !== headSha) return "no-run";
  const path = run.path || "";
  if (path && !path.endsWith(GATE_WORKFLOW_FILE)) return "no-run";
  if (run.status && run.status !== "completed") return "pending";
  const conclusion = run.conclusion || "";
  if (["skipped", "cancelled", "stale", "action_required"].includes(conclusion)) return "no-verdict";
  return "ok";
}

/**
 * Pure: takes the two API shapes and returns findings. No network, no clock, so the
 * test can pin every branch without a live repository.
 */
export function evaluate({ pullRequests = [], runs = [] }) {
  const byHead = new Map();
  for (const run of runs) {
    const list = byHead.get(run.head_sha) || [];
    list.push(run);
    byHead.set(run.head_sha, list);
  }
  const findings = [];
  const pending = [];
  for (const pr of pullRequests) {
    if (pr.state && pr.state !== "open") continue;
    if (pr.draft) continue;
    const headSha = pr.head?.sha || "";
    const candidates = (byHead.get(headSha) || []).filter(
      (r) => !r.path || r.path.endsWith(GATE_WORKFLOW_FILE),
    );
    // A queued run is not an ungated PR; take the most advanced one.
    let verdict = "no-run";
    for (const run of candidates) {
      const c = classifyRun(run, headSha);
      if (c === "ok") { verdict = "ok"; break; }
      if (c === "pending") verdict = verdict === "ok" ? verdict : "pending";
      if (c === "no-verdict" && verdict === "no-run") verdict = "no-verdict";
    }
    const row = {
      number: pr.number,
      title: pr.title || "",
      base: pr.base?.ref || "",
      head_sha: headSha,
      verdict,
    };
    if (verdict === "pending") pending.push(row);
    else if (verdict !== "ok") findings.push(row);
  }
  return { findings, pending };
}

export function summaryMarkdown({ findings, pending, repo, checked }) {
  const lines = [`### Ungated PRs${repo ? ` (${repo})` : ""}`, ""];
  if (!findings.length) {
    lines.push(`Every one of ${checked} open PR(s) has a quality-gates run for its head commit.`);
  } else {
    lines.push(`**${findings.length} of ${checked} open PR(s) have no gate run for their head commit.**`);
    lines.push("");
    lines.push("| PR | base | head | why |");
    lines.push("| --- | --- | --- | --- |");
    for (const f of findings) {
      lines.push(`| #${f.number} ${f.title.replace(/\|/g, "/")} | ${f.base} | \`${f.head_sha.slice(0, 8)}\` | ${f.verdict} |`);
    }
    lines.push("");
    lines.push("`mergeable: clean` with no run means NOT GATED. Retarget the PR at main, or rebase it, so a gate can run.");
  }
  if (pending.length) {
    lines.push("");
    lines.push(`Pending (a run is queued or running, not a failure): ${pending.map((p) => `#${p.number}`).join(", ")}`);
  }
  return lines.join("\n");
}

async function github(path, token) {
  const res = await fetch(`https://api.github.com${path}`, {
    headers: {
      authorization: `Bearer ${token}`,
      accept: "application/vnd.github+json",
      "user-agent": "pr-gated",
    },
  });
  if (!res.ok) throw new Error(`${path} -> ${res.status} ${await res.text()}`);
  return res.json();
}

async function live() {
  const token = process.env.GITHUB_TOKEN;
  const repo = process.env.GITHUB_REPOSITORY;
  if (!token || !repo) throw new Error("GITHUB_TOKEN and GITHUB_REPOSITORY are required without --from");
  const pullRequests = await github(`/repos/${repo}/pulls?state=open&per_page=100`, token);
  const runs = [];
  for (const pr of pullRequests) {
    const sha = pr.head?.sha;
    if (!sha) continue;
    const page = await github(
      `/repos/${repo}/actions/runs?head_sha=${sha}&per_page=20`,
      token,
    );
    runs.push(...(page.workflow_runs || []));
  }
  return { pullRequests, runs, repo };
}

async function main() {
  const args = process.argv.slice(2);
  const fromIdx = args.indexOf("--from");
  let data;
  if (fromIdx >= 0) {
    const raw = await import("node:fs").then((fs) => fs.readFileSync(args[fromIdx + 1], "utf8"));
    data = JSON.parse(raw);
  } else {
    data = await live();
  }
  const result = evaluate(data);
  const checked = (data.pullRequests || []).filter((p) => (p.state ? p.state === "open" : true) && !p.draft).length;
  const markdown = summaryMarkdown({ ...result, repo: data.repo, checked });
  const summaryPath = process.env.GITHUB_STEP_SUMMARY;
  if (summaryPath) {
    const fs = await import("node:fs");
    fs.appendFileSync(summaryPath, markdown + "\n");
  } else {
    console.log(markdown);
  }
  if (result.findings.length) {
    for (const f of result.findings) {
      console.error(`NOT GATED: #${f.number} (${f.verdict}) base=${f.base} head=${f.head_sha}`);
    }
    process.exitCode = 1;
  }
}

if (process.argv[1] && process.argv[1].endsWith("pr-gated.mjs")) {
  main().catch((err) => {
    console.error(`pr-gated: ${err.message}`);
    process.exitCode = 2;
  });
}
