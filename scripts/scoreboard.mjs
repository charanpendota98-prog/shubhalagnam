/**
 * The scoreboard, computed.
 *
 *   node scripts/scoreboard.mjs            print the row
 *   node scripts/scoreboard.mjs --write    write metrics/<date>.json and refresh the
 *                                          block in docs/agent-procedures/SCOREBOARD.md
 *
 * Why this file exists: a scoreboard with numbers nobody computed is a story. Every
 * figure below is read from the tree or from a check that ran here; a figure this script
 * cannot compute is written as UNKNOWN with the reason, and never guessed.
 *
 * The two figures the team actually wants, escaped bugs and first-try success, are not
 * in the tree: they are facts about how work went, and nothing records them yet. They are
 * reported UNKNOWN on purpose, with what would make them measurable, because inventing
 * them is the one thing this file must never do.
 */
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const METRICS_DIR = path.join(ROOT, "metrics");
const SCOREBOARD = path.join(ROOT, "docs", "agent-procedures", "SCOREBOARD.md");
const BEGIN = "<!-- scoreboard:begin -->";
const END = "<!-- scoreboard:end -->";

const run = (cmd, args, opts = {}) => {
  try {
    return execFileSync(cmd, args, { cwd: ROOT, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"], ...opts }).trim();
  } catch (error) {
    return null;
  }
};

const countFiles = (dir, test) => {
  const full = path.join(ROOT, dir);
  if (!fs.existsSync(full)) return 0;
  return fs.readdirSync(full, { withFileTypes: true }).filter((e) => e.isFile() && test(e.name)).length;
};

function gateParity() {
  const out = run("node", ["frontend/scripts/gate-parity.mjs"]);
  // "88 static test files, 198 browser specs and 52 guard scripts; 13 of those guards are
  //  executed by a gate, 5 test files and 41 guards listed with a reason"
  const m = out && out.match(/(\d+) static test files, (\d+) browser specs and (\d+) guard scripts; (\d+) of those guards are executed by a gate, (\d+) test files and (\d+) guards listed with a reason/);
  if (!m) return { ok: false, reason: "gate-parity did not report its counts (it fails, or it moved)" };
  return {
    ok: true,
    static_test_files: Number(m[1]),
    browser_specs: Number(m[2]),
    guard_scripts: Number(m[3]),
    guards_executed: Number(m[4]),
    test_files_listed: Number(m[5]),
    guards_listed: Number(m[6]),
  };
}

function procedures() {
  const file = path.join(ROOT, "docs", "agent-procedures", "027-verifying-what-the-site-does.md");
  if (!fs.existsSync(file)) return { ok: false, reason: "027 is missing" };
  const text = fs.readFileSync(file, "utf8");
  const entries = [...text.matchAll(/^## (\d+)\. /gm)].map((m) => Number(m[1]));
  // "Enforced by:" lines, split by whether they name a test rather than attention.
  const enforced = [...text.matchAll(/^\*\*Enforced by:\*\* (.+)$/gm)].map((m) => m[1].trim());
  const byTest = enforced.filter((line) => /test|guard|gate|script/i.test(line) && !/attention/i.test(line)).length;
  return {
    ok: true,
    entries: entries.length,
    highest: entries.length ? Math.max(...entries) : 0,
    enforced_by_a_check: byTest,
    enforced_by_attention: enforced.length - byTest,
  };
}

function routes() {
  const file = path.join(ROOT, "docs", "ROUTE_INVENTORY.md");
  if (!fs.existsSync(file)) return { ok: false, reason: "docs/ROUTE_INVENTORY.md is missing" };
  const m = fs.readFileSync(file, "utf8").match(/Backend: (\d+) method\+path registrations\. Frontend: (\d+) page routes\./);
  if (!m) return { ok: false, reason: "the route inventory header did not match" };
  return { ok: true, backend_routes: Number(m[1]), frontend_routes: Number(m[2]) };
}

function chatbotEval() {
  const out = run("python3", ["chatbot/evals/run_evals.py", "--json"]);
  if (!out) return { ok: false, reason: "the eval runner did not run (backend deps missing, or it failed)" };
  try {
    const data = JSON.parse(out);
    return { ok: true, accuracy: data.accuracy, hallucinations: data.hallucinations, known_gaps: data.known_gaps, scored: data.scored };
  } catch {
    return { ok: false, reason: "the eval runner did not print JSON" };
  }
}

function gitActivity() {
  const since = "--since=24 hours ago";
  const log = run("git", ["log", since, "--oneline"]);
  const commits = log ? log.split("\n").filter(Boolean) : [];
  return {
    ok: true,
    commits_24h: commits.length,
    merges_24h: commits.filter((line) => /^[0-9a-f]+ PR #\d+/.test(line)).length,
    reverts_24h: commits.filter((line) => /revert/i.test(line)).length,
  };
}

function build() {
  const parity = gateParity();
  const procs = procedures();
  const routeInfo = routes();
  const chatbot = chatbotEval();
  const git = gitActivity();
  return {
    // The owner's day, not UTC's: a row dated 20 Dec that was computed at 02:15 IST on
    // the 21st would put two days of work under one heading.
    date: new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" }),
    generated_at: new Date().toISOString(),
    commit: run("git", ["rev-parse", "--short", "HEAD"]) || "unknown",
    parity,
    procedures: procs,
    routes: routeInfo,
    chatbot,
    git,
    // The two figures this script cannot compute. Stated, not guessed.
    escaped_bugs: { value: "UNKNOWN", reason: "nothing records a defect found after a task was called done; the record would have to be a filed issue with the label escaped-bug" },
    first_try_success: { value: "UNKNOWN", reason: "nothing records rework rounds per task; the record would have to be PRs reopened or amended after review" },
    repeat_mistakes: { value: "UNKNOWN", reason: "a repeat is a judgement about two entries in 027; counting it needs a person, not a regex" },
  };
}

const cell = (v) => (v === undefined || v === null ? "UNKNOWN" : String(v));

function rowOf(s) {
  const p = s.parity.ok ? `${s.parity.guards_executed}/${s.parity.guard_scripts}` : "UNKNOWN";
  const procs = s.procedures.ok ? `${s.procedures.entries} entries, ${s.procedures.enforced_by_a_check} with a check` : "UNKNOWN";
  const chat = s.chatbot.ok ? `${(s.chatbot.accuracy * 100).toFixed(1)}%` : "UNKNOWN";
  const halluc = s.chatbot.ok ? s.chatbot.hallucinations : "UNKNOWN";
  return `| ${s.date} | ${cell(s.escaped_bugs.value)} | ${cell(s.first_try_success.value)} | ${cell(chat)} | ${cell(halluc)} | ${p} | ${procs} | ${cell(s.git.commits_24h)} |`;
}

function write(s) {
  fs.mkdirSync(METRICS_DIR, { recursive: true });
  const file = path.join(METRICS_DIR, `scoreboard-${s.date}.json`);
  fs.writeFileSync(file, JSON.stringify(s, null, 2) + "\n");

  if (!fs.existsSync(SCOREBOARD)) {
    console.error(`scoreboard: ${path.relative(ROOT, SCOREBOARD)} is missing; wrote ${path.relative(ROOT, file)} only`);
    return file;
  }
  const rows = fs
    .readdirSync(METRICS_DIR)
    .filter((name) => /^scoreboard-\d{4}-\d{2}-\d{2}\.json$/.test(name))
    .sort()
    .map((name) => JSON.parse(fs.readFileSync(path.join(METRICS_DIR, name), "utf8")))
    .map(rowOf);

  const table = [
    "| Date | Escaped bugs | First-try success | Chatbot eval accuracy | Chatbot hallucinations | Guards executed | Procedures | Commits (24h) |",
    "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ...rows,
  ].join("\n");

  const text = fs.readFileSync(SCOREBOARD, "utf8");
  const start = text.indexOf(BEGIN);
  const end = text.indexOf(END);
  if (start === -1 || end === -1 || end < start) {
    console.error(`scoreboard: ${path.relative(ROOT, SCOREBOARD)} has no ${BEGIN} / ${END} block; metrics written, table not`);
    return file;
  }
  const next = `${text.slice(0, start + BEGIN.length)}\n${table}\n${text.slice(end)}`;
  fs.writeFileSync(SCOREBOARD, next);
  return file;
}

const summary = build();
if (process.argv.includes("--write")) {
  const file = write(summary);
  console.log(`scoreboard: wrote ${path.relative(ROOT, file)}`);
  console.log(rowOf(summary));
} else {
  console.log(rowOf(summary));
  const unknowns = [summary.escaped_bugs, summary.first_try_success, summary.repeat_mistakes].map((u) => `UNKNOWN: ${u.reason}`);
  for (const reason of unknowns) console.log(`  ${reason}`);
  for (const [name, block] of [["parity", summary.parity], ["procedures", summary.procedures], ["routes", summary.routes], ["chatbot", summary.chatbot]]) {
    if (!block.ok) console.log(`  ${name}: ${block.reason}`);
  }
}
