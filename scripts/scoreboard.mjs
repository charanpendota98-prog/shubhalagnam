/**
 * The scoreboard, computed.
 *
 * node scripts/scoreboard.mjs print the row
 * node scripts/scoreboard.mjs --write write metrics/.json and refresh the
 * block in docs/agent-procedures/SCOREBOARD.md
 *
 * Why this file exists: a scoreboard with numbers nobody computed is a story. Every
 * figure below is read from the tree or from a check that ran here; a figure this script
 * cannot compute is written as UNKNOWN with the reason, and never guessed.
 *
 * The two figures the team actually wants, escaped bugs and first-try success, are not
 * in the tree: they are facts about how work went, and nothing records them yet. They are
 * reported UNKNOWN on purpose, with what would make them measurable, because inventing
 * them is the one thing this file must never do.
 *
 * Added 2026-12-21, ported from PR 632 onto this file rather than replacing it. Four
 * additions, and every one of them leaves the output above unchanged when its source is
 * absent:
 * - metrics/support_bot_eval.json, when it exists, is the eval's own result and is read
 * instead of running the eval again. The number carries the question set it was measured
 * against (set.file, set.sha256); if the hash in the file and the hash of the set in the
 * tree disagree, the row is UNKNOWN, because a score from a different question set is not
 * a score.
 * - gate.floor and gate.target, when the file carries them, print in the same cell as the
 * number, and the cell says which of the two the number meets. The floor is the enforced
 * bar; the target is what the team is aiming at.
 * - a metric file written with ratcheted: false is named beneath the row and never
 * counted as the measure: a coverage set is not a quality measure.
 * - --runs <file> a JSON array of workflow runs (the /actions/workflows/runs shape, or an
 * object with workflow_runs) makes first-try success computable: the earliest run per head
 * sha, and the share of those whose first run was green. Without it the row stays UNKNOWN.
 *
 * Every addition is tested in scripts/scoreboard.test.mjs, including the tests that pin
 * the behaviour this file already had before the port.
 */
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const METRICS_DIR = path.join(ROOT, "metrics");
const SCOREBOARD = path.join(ROOT, "docs", "agent-procedures", "SCOREBOARD.md");
const BEGIN = "<!-- scoreboard:begin -->";
const END = "<!-- scoreboard:end -->";

// The eval's own result, and the only metric file this row treats as the measure.
export const EVAL_METRIC = "metrics/support_bot_eval.json";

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

export function gateParity(runCmd = run) {
 const out = runCmd("node", ["frontend/scripts/gate-parity.mjs"]);
 // "88 static test files, 198 browser specs and 52 guard scripts; 13 of those guards are
 // executed by a gate, 5 test files and 41 guards listed with a reason"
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

export function procedures(root = ROOT) {
 const file = path.join(root, "docs", "agent-procedures", "027-verifying-what-the-site-does.md");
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

export function routes(root = ROOT) {
 const file = path.join(root, "docs", "ROUTE_INVENTORY.md");
 if (!fs.existsSync(file)) return { ok: false, reason: "docs/ROUTE_INVENTORY.md is missing" };
 const m = fs.readFileSync(file, "utf8").match(/Backend: (\d+) method\+path registrations\. Frontend: (\d+) page routes\./);
 if (!m) return { ok: false, reason: "the route inventory header did not match" };
 return { ok: true, backend_routes: Number(m[1]), frontend_routes: Number(m[2]) };
}

// Metric files the eval writes. A file that does not parse is carried as a parse failure
// rather than dropped, because a dropped file reads as "no result" and that is a different
// claim from "the result cannot be read".
export function metricFiles(root = ROOT) {
 const dir = path.join(root, "metrics");
 if (!fs.existsSync(dir)) return [];
 const found = [];
 for (const name of fs.readdirSync(dir).sort()) {
 if (!name.endsWith(".json")) continue;
 if (!/support_bot_eval/.test(name)) continue;
 const full = path.join(dir, name);
 try {
 found.push({ rel: path.relative(root, full), data: JSON.parse(fs.readFileSync(full, "utf8")) });
 } catch (error) {
 found.push({ rel: path.relative(root, full), data: null, parse_error: error.message });
 }
 }
 return found;
}

// The eval's result as the file records it, tied to the question set in the tree.
export function chatbotFromMetrics(root, files) {
 if (!files.length) return { ok: false, reason: `no eval result at ${EVAL_METRIC}` };
 // The ratcheted file is the measure; a coverage set written with the answers in view is not.
 const ordered = [...files].sort((a, b) => Number(a.data?.ratcheted === false) - Number(b.data?.ratcheted === false));
 const main = ordered.find((file) => file.rel === EVAL_METRIC) || ordered[0];
 const notes = [];
 if (!main.data) return { ok: false, reason: `${main.rel} does not parse: ${main.parse_error}` };
 const data = main.data;
 const set = data.set || {};
 if (!set.file || !set.sha256) {
 return { ok: false, reason: `${main.rel} does not name its question set (set.file, set.sha256), so the number cannot be tied to a measurement` };
 }
 const fixture = path.join(root, set.file);
 if (!fs.existsSync(fixture)) {
 return { ok: false, reason: `${main.rel} names ${set.file}, which is not in the tree` };
 }
 const actual = createHash("sha256").update(fs.readFileSync(fixture)).digest("hex");
 if (actual !== set.sha256) {
 return {
 ok: false,
 reason: `the result was measured against a different question set: ${main.rel} says ${String(set.sha256).slice(0, 12)}, ${set.file} hashes to ${actual.slice(0, 12)}; re-run the eval`,
 };
 }
 const strict = data.strict || {};
 const shown = data.shown || {};
 const accuracy = data.accuracy && typeof data.accuracy.rate === "number" ? data.accuracy : null;
 const headline = accuracy ? accuracy.rate : typeof strict.rate === "number" ? strict.rate : null;
 if (headline === null) return { ok: false, reason: `${main.rel} has no numeric accuracy.rate and no numeric strict.rate` };
 const questions = set.questions ?? accuracy?.of ?? strict.of;
 const gate = data.gate || {};
 const floor = typeof gate.floor === "number" ? gate.floor : null;
 const target = typeof gate.target === "number" ? gate.target : null;
 const pct = `${(headline * 100).toFixed(1)}%`;
 // The bar prints in the same cell as the number. A number beside a bar it is measured
 // against, and the verdict, is the whole claim; a bare percentage invites a comparison
 // the reader cannot make.
 let cell = pct;
 if (floor !== null && target !== null) {
 const verdict =
 headline >= floor
 ? headline >= target
 ? "passes the floor and the target"
 : "passes the floor, below the target"
 : "below the floor";
 cell = `${pct} against a floor of ${floor} and a target of ${target}: ${verdict}`;
 } else if (target !== null) {
 cell = `${pct} against a target of ${target}: ${headline >= target ? "passes" : "does not pass"}${gate.enforced ? " (enforced)" : " (not enforced)"}`;
 }
 if (accuracy && typeof strict.rate === "number" && typeof shown.rate === "number") {
 notes.push(
 `accuracy ${accuracy.rate} (${accuracy.correct}/${accuracy.of}), strict ${strict.rate} (${strict.correct}/${strict.of}), shown ${shown.rate} (${shown.correct}/${shown.of}) over ${questions} questions`,
 );
 }
 if (data.ratcheted === false) notes.push(`${main.rel} is not ratcheted (ratcheted: false): a coverage set, not a quality measure`);
 for (const other of ordered) {
 if (other.rel === main.rel) continue;
 notes.push(`${other.rel} is a second file and is not the number above${other.data?.ratcheted === false ? " (ratcheted: false)" : ""}`);
 }
 return {
 ok: true,
 accuracy: headline,
 hallucinations: typeof data.hallucinations === "number" ? data.hallucinations : undefined,
 known_gaps: data.known_gaps,
 scored: data.scored,
 cell,
 source: main.rel,
 notes,
 };
}

export function chatbotEval(root = ROOT, runCmd = run) {
 // The file, when the eval has written one, is the eval's own result; running the eval
 // again here would measure a different run and quietly replace what the file says.
 const files = metricFiles(root);
 if (files.length) return chatbotFromMetrics(root, files);
 const out = runCmd("python3", ["chatbot/evals/run_evals.py", "--json"]);
 if (!out) return { ok: false, reason: "the eval runner did not run (backend deps missing, or it failed)" };
 try {
 const data = JSON.parse(out);
 return { ok: true, accuracy: data.accuracy, hallucinations: data.hallucinations, known_gaps: data.known_gaps, scored: data.scored };
 } catch {
 return { ok: false, reason: "the eval runner did not print JSON" };
 }
}

// First-try success: of the PRs that ran the gate, the share whose FIRST run on that head
// was green. Grouped by head sha, earliest run per head; a cancelled or still-running first
// run is not a failure and is not a success, so it leaves the denominator.
export function firstTry(runs) {
 if (!Array.isArray(runs)) {
 return { value: "UNKNOWN", reason: "nothing records rework rounds per task; the record would have to be PRs reopened or amended after review" };
 }
 const first = new Map();
 for (const run of runs) {
 if (run.event && run.event !== "pull_request") continue;
 if (!run.head_sha || !run.created_at) continue;
 const seen = first.get(run.head_sha);
 if (!seen || Date.parse(run.created_at) < Date.parse(seen.created_at)) first.set(run.head_sha, run);
 }
 const heads = [...first.values()];
 const success = heads.filter((r) => r.conclusion === "success").length;
 const failure = heads.filter((r) => r.conclusion === "failure").length;
 const cancelled = heads.filter((r) => r.conclusion === "cancelled").length;
 const running = heads.filter((r) => !r.conclusion).length;
 const concluded = success + failure;
 if (concluded === 0) return { value: "UNKNOWN", reason: "no concluded first runs in the supplied data" };
 const pct = ((success / concluded) * 100).toFixed(1);
 const times = heads.map((r) => r.created_at).sort();
 return {
 value: `${success}/${concluded} = ${pct}%`,
 source: `workflow runs, earliest run per head sha (${heads.length} heads, ${times[0]} to ${times[times.length - 1]})`,
 note: `${cancelled} cancelled and ${running} still running, excluded from the denominator`,
 };
}

export function gitActivity(runCmd = run) {
 const since = "--since=24 hours ago";
 const log = runCmd("git", ["log", since, "--oneline"]);
 const commits = log ? log.split("\n").filter(Boolean) : [];
 return {
 ok: true,
 commits_24h: commits.length,
 merges_24h: commits.filter((line) => /^[0-9a-f]+ PR #\d+/.test(line)).length,
 reverts_24h: commits.filter((line) => /revert/i.test(line)).length,
 };
}

export function scoreboard({ root = ROOT, runCmd = run, runs = null, now = new Date() } = {}) {
 const parity = gateParity(runCmd);
 const procs = procedures(root);
 const routeInfo = routes(root);
 const chatbot = chatbotEval(root, runCmd);
 const git = gitActivity(runCmd);
 const first = firstTry(runs);
 return {
 // The owner's day, not UTC's: a row dated 20 Dec that was computed at 02:15 IST on
 // the 21st would put two days of work under one heading.
 date: now.toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" }),
 generated_at: now.toISOString(),
 commit: runCmd("git", ["rev-parse", "--short", "HEAD"]) || "unknown",
 parity,
 procedures: procs,
 routes: routeInfo,
 chatbot,
 git,
 // The two figures this script cannot compute. Stated, not guessed.
 escaped_bugs: { value: "UNKNOWN", reason: "nothing records a defect found after a task was called done; the record would have to be a filed issue with the label escaped-bug" },
 first_try_success: first,
 repeat_mistakes: { value: "UNKNOWN", reason: "a repeat is a judgement about two entries in 027; counting it needs a person, not a regex" },
 notes: chatbot.notes || [],
 };
}

const cell = (v) => (v === undefined || v === null ? "UNKNOWN" : String(v));

export function rowOf(s) {
 const p = s.parity.ok ? `${s.parity.guards_executed}/${s.parity.guard_scripts}` : "UNKNOWN";
 const procs = s.procedures.ok ? `${s.procedures.entries} entries, ${s.procedures.enforced_by_a_check} with a check` : "UNKNOWN";
 // A block that ran but produced no number is UNKNOWN, never a NaN in a cell.
 const chat = s.chatbot.cell !== undefined ? s.chatbot.cell : s.chatbot.ok && typeof s.chatbot.accuracy === "number" ? `${(s.chatbot.accuracy * 100).toFixed(1)}%` : "UNKNOWN";
 const halluc = s.chatbot.ok && s.chatbot.hallucinations !== undefined ? s.chatbot.hallucinations : "UNKNOWN";
 return `| ${s.date} | ${cell(s.escaped_bugs.value)} | ${cell(s.first_try_success.value)} | ${cell(chat)} | ${cell(halluc)} | ${p} | ${procs} | ${cell(s.git.commits_24h)} |`;
}

// Everything the CLI prints, in one place so a test can pin it byte for byte.
export function render(s) {
 const lines = [rowOf(s)];
 for (const unknown of [s.escaped_bugs, s.first_try_success, s.repeat_mistakes]) {
 if (unknown.value === "UNKNOWN") lines.push(`  UNKNOWN: ${unknown.reason}`);
 }
 for (const [name, block] of [["parity", s.parity], ["procedures", s.procedures], ["routes", s.routes], ["chatbot", s.chatbot]]) {
 if (!block.ok) lines.push(`  ${name}: ${block.reason}`);
 }
 for (const note of s.notes || []) lines.push(`  note: ${note}`);
 return lines.join("\n");
}

export function write(s, { root = ROOT } = {}) {
 const metricsDir = path.join(root, "metrics");
 const scoreboardFile = path.join(root, "docs", "agent-procedures", "SCOREBOARD.md");
 fs.mkdirSync(metricsDir, { recursive: true });
 const file = path.join(metricsDir, `scoreboard-${s.date}.json`);
 fs.writeFileSync(file, JSON.stringify(s, null, 2) + "\n");

 if (!fs.existsSync(scoreboardFile)) {
 console.error(`scoreboard: ${path.relative(root, scoreboardFile)} is missing; wrote ${path.relative(root, file)} only`);
 return file;
 }
 const rows = fs
 .readdirSync(metricsDir)
 .filter((name) => /^scoreboard-\d{4}-\d{2}-\d{2}\.json$/.test(name))
 .sort()
 .map((name) => JSON.parse(fs.readFileSync(path.join(metricsDir, name), "utf8")))
 .map(rowOf);

 const table = [
 "| Date | Escaped bugs | First-try success | Chatbot eval accuracy | Chatbot hallucinations | Guards executed | Procedures | Commits (24h) |",
 "| --- | --- | --- | --- | --- | --- | --- | --- |",
 ...rows,
 ].join("\n");

 const text = fs.readFileSync(scoreboardFile, "utf8");
 const start = text.indexOf(BEGIN);
 const end = text.indexOf(END);
 if (start === -1 || end === -1 || end < start) {
 console.error(`scoreboard: ${path.relative(root, scoreboardFile)} has no ${BEGIN} / ${END} block; metrics written, table not`);
 return file;
 }
 const next = `${text.slice(0, start + BEGIN.length)}\n${table}\n${text.slice(end)}`;
 fs.writeFileSync(scoreboardFile, next);
 return file;
}

function mainCli() {
 const argv = process.argv.slice(2);
 const runsIndex = argv.indexOf("--runs");
 const runsPath = runsIndex === -1 ? null : argv[runsIndex + 1];
 let runs = null;
 if (runsPath) {
 const parsed = JSON.parse(fs.readFileSync(runsPath, "utf8"));
 runs = Array.isArray(parsed) ? parsed : parsed.workflow_runs ?? null;
 }
 const summary = scoreboard({ runs });
 if (process.argv.includes("--write")) {
 const file = write(summary);
 console.log(`scoreboard: wrote ${path.relative(ROOT, file)}`);
 console.log(rowOf(summary));
 } else {
 console.log(render(summary));
 }
}

if (import.meta.url === `file://${process.argv[1]}`) mainCli();
