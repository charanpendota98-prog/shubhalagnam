/**
 * The scoreboard: four numbers about whether the team is getting better, each one computed
 * from a named source or printed as UNKNOWN with the reason it could not be computed.
 *
 * The rule that makes it worth having: a number here is never typed. Every value carries
 * the command, file or run id that produced it, and a row that cannot be computed says so
 * in the same cell. A row that stays UNKNOWN for three days is itself the finding.
 *
 *   node scripts/scoreboard.mjs [--runs <path>] [--json]
 *
 *   --runs  a JSON array of GitHub workflow runs (the /actions/workflows/<id>/runs shape).
 *           Without it, and without GITHUB_TOKEN, first-try is UNKNOWN.
 *
 * Rows:
 *   escaped-bugs      defects a merged, green PR shipped and a later verification found.
 *                     Source: docs/agent-procedures/escaped-bugs.json, one row per defect.
 *   test-coverage     what the gates actually measure. Source: a coverage artifact on disk.
 *   chatbot-accuracy  the eval's own result, tied to the question set it ran. Source:
 *                     metrics/support_bot_eval.json, whose set.sha256 must match the fixture.
 *                     When the file carries gate.floor, the floor is the enforced bar and the
 *                     target is aspirational; the row prints both and says which one it meets.
 *   first-try         of the PRs that ran the gate, the share whose FIRST run was green.
 *                     Source: workflow runs, grouped by head sha, earliest run per head.
 */

import fs from "node:fs";
import { createHash } from "node:crypto";
import path from "node:path";

export const REGISTER = "docs/agent-procedures/escaped-bugs.json";
export const METRICS_DIR = "metrics";
export const EVAL_METRIC = "metrics/support_bot_eval.json";
export const COVERAGE_CANDIDATES = [
  "frontend/coverage/coverage-summary.json",
  "backend/coverage.xml",
  "coverage/coverage-summary.json",
];

const unknown = (reason) => ({ value: "UNKNOWN", reason });
const computed = (value, source, note = null) => ({ value, source, note });

export function escapedBugs(root) {
  const file = path.join(root, REGISTER);
  if (!fs.existsSync(file)) {
    return unknown(
      `no register at ${REGISTER}: a row needs the PR that shipped it, the date it was found, who found it and the verification that caught it`,
    );
  }
  let rows;
  try {
    rows = JSON.parse(fs.readFileSync(file, "utf8"));
  } catch (error) {
    return unknown(`${REGISTER} does not parse: ${error.message}`);
  }
  if (!Array.isArray(rows)) return unknown(`${REGISTER} is not an array`);
  const since = Date.now() - 7 * 24 * 60 * 60 * 1000;
  const recent = rows.filter((row) => row.found_at && Date.parse(row.found_at) >= since);
  return computed(`${recent.length} in the last 7 days, ${rows.length} recorded`, `${REGISTER} (${rows.length} rows)`);
}

export function testCoverage(root) {
  for (const candidate of COVERAGE_CANDIDATES) {
    const file = path.join(root, candidate);
    if (!fs.existsSync(file)) continue;
    try {
      if (candidate.endsWith(".json")) {
        const data = JSON.parse(fs.readFileSync(file, "utf8"));
        const total = data.total || data;
        const lines = total.lines?.pct ?? total.lines;
        if (lines !== undefined) return computed(`${lines}% lines`, candidate);
      }
      return computed("artifact present", candidate, "format not parsed; the file exists but this script has no reader for it");
    } catch (error) {
      return unknown(`${candidate} exists but does not parse: ${error.message}`);
    }
  }
  return unknown(
    "no coverage artifact is produced by any gate: frontend/package.json has no coverage script and the backend runs no --cov, so there is nothing to read",
  );
}

export function metricFiles(root) {
  const dir = path.join(root, METRICS_DIR);
  if (!fs.existsSync(dir)) return [];
  const found = [];
  for (const name of fs.readdirSync(dir).sort()) {
    if (!name.endsWith(".json")) continue;
    const full = path.join(dir, name);
    try {
      const data = JSON.parse(fs.readFileSync(full, "utf8"));
      if (data && typeof data.metric === "string" && data.metric.startsWith("support_bot_eval")) {
        found.push({ path: full, rel: path.relative(root, full), data });
      }
    } catch {
      // a metric file that does not parse is reported below by the row that reads it
    }
  }
  return found;
}

export function chatbotAccuracy(root) {
  const files = metricFiles(root);
  if (files.length === 0) {
    return unknown(
      `no eval result at ${EVAL_METRIC}: the eval writes it on every run, and this row reads it rather than accepting a number from a message`,
    );
  }
  // The ratcheted file is the measure; a coverage set written with the answers in view is not.
  const ordered = [...files].sort((a, b) => Number(a.data.ratcheted === false) - Number(b.data.ratcheted === false));
  const main = ordered.find((file) => file.rel === EVAL_METRIC) || ordered[0];
  const data = main.data;
  const set = data.set || {};
  if (!set.file || !set.sha256) {
    return unknown(`${main.rel} does not name its question set (set.file, set.sha256), so the number cannot be tied to a measurement`);
  }
  const fixture = path.join(root, set.file);
  if (!fs.existsSync(fixture)) {
    return unknown(`${main.rel} names ${set.file}, which is not in the tree`);
  }
  const actual = createHash("sha256").update(fs.readFileSync(fixture)).digest("hex");
  if (actual !== set.sha256) {
    return unknown(
      `the result was measured against a different question set: ${main.rel} says ${String(set.sha256).slice(0, 12)}, ${set.file} hashes to ${actual.slice(0, 12)}; re-run the eval`,
    );
  }
  const strict = data.strict || {};
  const shown = data.shown || {};
  if (typeof strict.rate !== "number" || typeof shown.rate !== "number") {
    return unknown(`${main.rel} has no numeric strict.rate and shown.rate`);
  }
  const questions = set.questions ?? strict.of;
  // The floor and the target apply to accuracy when the file carries it; strict and shown are
  // the sub-measures beside it. Without accuracy, the strict rate is the headline.
  const accuracy = data.accuracy && typeof data.accuracy.rate === "number" ? data.accuracy : null;
  const headline = accuracy ? accuracy.rate : strict.rate;
  const headlineText = accuracy
    ? `accuracy ${accuracy.rate} (${accuracy.correct}/${accuracy.of}), strict ${strict.rate} (${strict.correct}/${strict.of}), shown ${shown.rate} (${shown.correct}/${shown.of})`
    : `strict ${strict.rate} (${strict.correct}/${strict.of}), shown ${shown.rate} (${shown.correct}/${shown.of})`;
  const gate = data.gate || {};
  const target = typeof gate.target === "number" ? gate.target : null;
  const floor = typeof gate.floor === "number" ? gate.floor : null;
  let bar = "";
  if (floor !== null && target !== null) {
    const verdict =
      headline >= floor
        ? headline >= target
          ? "passes the floor and the target"
          : "passes the floor, below target"
        : "below the floor";
    bar = `, against a floor of ${floor} and a target of ${target}: ${verdict}`;
  } else if (target !== null) {
    bar = `, target ${target}, ${gate.passes ? "passes" : "does not pass"}${gate.enforced ? " (enforced)" : " (not enforced)"}`;
  }
  const unratcheted = data.ratcheted === false ? ", not ratcheted: a coverage set, not a quality measure" : "";
  const others = files
    .filter((file) => file.rel !== main.rel)
    .map((file) => `${file.rel}${file.data.ratcheted === false ? " (ratcheted false, a coverage set rather than a measure)" : ""} is a second file and is not the number above`);
  return {
    ...computed(
      `${headlineText} over ${questions} questions${bar}${unratcheted}`,
      `${main.rel} (${data.generated_at || "undated"})`,
    ),
    ...(others.length ? { note: others.join("; ") } : {}),
  };
}

export function firstTry(runs) {
  if (!Array.isArray(runs) || runs.length === 0) {
    return unknown(
      "no workflow runs supplied: pass --runs <path to a runs JSON export> or set GITHUB_TOKEN; the run id this number came from belongs in the report",
    );
  }
  const first = new Map();
  for (const run of runs) {
    if (run.event && run.event !== "pull_request") continue;
    if (!run.head_sha || !run.created_at) continue;
    const seen = first.get(run.head_sha);
    if (!seen || Date.parse(run.created_at) < Date.parse(seen.created_at)) first.set(run.head_sha, run);
  }
  const heads = [...first.values()];
  const success = heads.filter((run) => run.conclusion === "success").length;
  const failure = heads.filter((run) => run.conclusion === "failure").length;
  const cancelled = heads.filter((run) => run.conclusion === "cancelled").length;
  const running = heads.filter((run) => !run.conclusion).length;
  const concluded = success + failure;
  if (concluded === 0) return unknown("no concluded first runs in the supplied data");
  const pct = ((success / concluded) * 100).toFixed(1);
  const span = `${heads.map((r) => r.created_at).sort()[0]} to ${heads.map((r) => r.created_at).sort().at(-1)}`;
  return computed(
    `${success}/${concluded} = ${pct}%`,
    `workflow runs, earliest run per head sha (${heads.length} heads, ${span})`,
    `${cancelled} cancelled and ${running} still running, excluded from the denominator`,
  );
}

export function scoreboard({ root = process.cwd(), runs = null } = {}) {
  return [
    { metric: "escaped-bugs", ...escapedBugs(root) },
    { metric: "test-coverage", ...testCoverage(root) },
    { metric: "chatbot-accuracy", ...chatbotAccuracy(root) },
    { metric: "first-try", ...firstTry(runs) },
  ];
}

function table(rows) {
  const lines = ["| Metric | Value | Source |", "| --- | --- | --- |"];
  for (const row of rows) {
    const source = row.value === "UNKNOWN" ? `UNKNOWN: ${row.reason}` : row.source;
    const note = row.note ? ` (${row.note})` : "";
    lines.push(`| ${row.metric} | ${row.value}${note} | ${source} |`);
  }
  return lines.join("\n");
}

function mainCli() {
  const argv = process.argv.slice(2);
  const runsIndex = argv.indexOf("--runs");
  const runsPath = runsIndex === -1 ? null : argv[runsIndex + 1];
  const json = argv.includes("--json");
  const runs = runsPath ? JSON.parse(fs.readFileSync(runsPath, "utf8")) : null;
  const rows = scoreboard({ runs: Array.isArray(runs) ? runs : runs?.workflow_runs ?? null });
  if (json) console.log(JSON.stringify(rows, null, 2));
  else console.log(table(rows));
}

if (import.meta.url === `file://${process.argv[1]}`) mainCli();
