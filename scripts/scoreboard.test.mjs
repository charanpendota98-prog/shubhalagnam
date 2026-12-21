/**
 * Tests for scripts/scoreboard.mjs.
 *
 * Two halves, and the first one matters more than it looks.
 *
 * The baseline half pins the behaviour the scoreboard already had before 2026-12-21, when
 * the floor/target verdicts, the ratcheted note, the set-hash check and --runs were ported
 * onto it from PR 632. The golden string in the first test is the exact stdout of the
 * script as it stood at main 4314966, captured on 2026-12-21 at 08:28 IST by running
 * `node scripts/scoreboard.mjs` in a clone of that commit. A port that changes one byte of
 * that output is a port that changed the scoreboard rather than adding to it.
 *
 * The second half tests the additions. The one that carries the claim is the UNKNOWN path:
 * a number that cannot be computed from a named source must print UNKNOWN with the reason,
 * never a zero, never a stale value, never a NaN.
 */
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { firstTry, metricFiles, render, rowOf, scoreboard, write } from "./scoreboard.mjs";

const SCRIPT = path.join(path.dirname(fileURLToPath(import.meta.url)), "scoreboard.mjs");

const PARITY_LINE =
 "88 static test files, 198 browser specs and 54 guard scripts; 14 of those guards are executed by a gate, 5 test files and 42 guards listed with a reason";

// A tree with the files the scoreboard reads, so a test never depends on the real repo.
function tree({ entries = 40, enforced = 9, routes = true, metricFiles = {}, setFile = null, setBody = null } = {}) {
 const root = fs.mkdtempSync(path.join(os.tmpdir(), "scoreboard-"));
 fs.mkdirSync(path.join(root, "docs", "agent-procedures"), { recursive: true });
 fs.mkdirSync(path.join(root, "metrics"), { recursive: true });
 const lines = [];
 for (let i = 1; i <= entries; i += 1) {
 lines.push(`## ${i}. An entry`, "", `Body of entry ${i}.`, "");
 lines.push(i <= enforced ? "**Enforced by:** `scripts/some.test.mjs`" : "**Enforced by:** attention, every time.", "");
 }
 fs.writeFileSync(path.join(root, "docs", "agent-procedures", "027-verifying-what-the-site-does.md"), lines.join("\n"));
 if (routes) {
 fs.writeFileSync(
 path.join(root, "docs", "ROUTE_INVENTORY.md"),
 "Backend: 530 method+path registrations. Frontend: 132 page routes.\n",
 );
 }
 for (const [name, body] of Object.entries(metricFiles)) {
 fs.writeFileSync(path.join(root, "metrics", name), JSON.stringify(body, null, 2));
 }
 if (setFile && setBody !== null) {
 fs.mkdirSync(path.join(root, path.dirname(setFile)), { recursive: true });
 fs.writeFileSync(path.join(root, setFile), setBody);
 }
 return root;
}

const sha = (text) => createHash("sha256").update(text).digest("hex");

// The eval runner and git, faked: a test that needs the real ones is a test that cannot
// run where the scoreboard runs.
const fakeRun =
 ({ parity = PARITY_LINE, evalOut = null, gitLog = "abc1234 one commit" } = {}) =>
 (cmd, args) => {
 if (cmd === "node" && String(args[0]).includes("gate-parity")) return parity;
 if (cmd === "python3") return evalOut;
 if (cmd === "git" && args[0] === "log") return gitLog;
 if (cmd === "git" && args[0] === "rev-parse") return "abc1234";
 return null;
 };

const NOW = new Date("2026-12-21T02:58:00Z"); // 08:28 IST, the same day the baseline was captured

// ---------------------------------------------------------------------------
// The baseline: the scoreboard as it already was. These pass against main 4314966.
// ---------------------------------------------------------------------------

test("prints the same row and the same reason lines the scoreboard printed before the port", () => {
 // Captured from `node scripts/scoreboard.mjs` at main 4314966 on 2026-12-21 08:28 IST,
 // where the eval could not run and metrics/ held no eval result.
 const golden = [
 "| 2026-12-21 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 14/54 | 40 entries, 9 with a check | 1 |",
 "  UNKNOWN: nothing records a defect found after a task was called done; the record would have to be a filed issue with the label escaped-bug",
 "  UNKNOWN: nothing records rework rounds per task; the record would have to be PRs reopened or amended after review",
 "  UNKNOWN: a repeat is a judgement about two entries in 027; counting it needs a person, not a regex",
 "  chatbot: the eval runner did not run (backend deps missing, or it failed)",
 ].join("\n");
 const summary = scoreboard({ root: tree(), runCmd: fakeRun(), now: NOW });
 assert.equal(render(summary), golden);
});

test("a computed eval still renders as a percentage and a hallucination count", () => {
 const evalOut = JSON.stringify({ accuracy: 1, hallucinations: 0, known_gaps: 2, scored: 31 });
 const row = rowOf(scoreboard({ root: tree(), runCmd: fakeRun({ evalOut }), now: NOW }));
 assert.match(row, /\| 100\.0% \| 0 \| 14\/54 \|/);
});

test("a block that ran but produced no number is UNKNOWN, not NaN", () => {
 const evalOut = JSON.stringify({ hallucinations: 0, known_gaps: 2, scored: 31 });
 const row = rowOf(scoreboard({ root: tree(), runCmd: fakeRun({ evalOut }), now: NOW }));
 assert.match(row, /\| UNKNOWN \| 0 \| 14\/54 \|/);
 assert.doesNotMatch(row, /NaN/);
});

test("gate-parity that does not report its counts leaves the guards column UNKNOWN with the reason", () => {
 const summary = scoreboard({ root: tree(), runCmd: fakeRun({ parity: "boom" }), now: NOW });
 assert.match(rowOf(summary), /\| UNKNOWN \| 40 entries/);
 assert.match(render(summary), /  parity: gate-parity did not report its counts/);
});

test("--write writes the day's JSON and refreshes the block with the same header", () => {
 const root = tree();
 const doc = path.join(root, "docs", "agent-procedures", "SCOREBOARD.md");
 fs.writeFileSync(doc, "# Scoreboard\n\n<!-- scoreboard:begin -->\nold table\n<!-- scoreboard:end -->\n");
 const summary = scoreboard({ root, runCmd: fakeRun(), now: NOW });
 const file = write(summary, { root });
 assert.ok(fs.existsSync(file), "the metrics file is written");
 assert.equal(path.basename(file), "scoreboard-2026-12-21.json");
 assert.deepEqual(JSON.parse(fs.readFileSync(file, "utf8")).date, "2026-12-21");
 const text = fs.readFileSync(doc, "utf8");
 assert.match(text, /\| Date \| Escaped bugs \| First-try success \| Chatbot eval accuracy \| Chatbot hallucinations \| Guards executed \| Procedures \| Commits \(24h\) \|/);
 assert.doesNotMatch(text, /old table/);
});

// ---------------------------------------------------------------------------
// The port: what it adds, and what it refuses to print.
// ---------------------------------------------------------------------------

test("an eval result is read from the file, not by running the eval again", () => {
 const body = "q1\nq2\nq3\n";
 const root = tree({
 setFile: "chatbot/evals/eval-set.jsonl",
 setBody: body,
 metricFiles: {
 "support_bot_eval.json": {
 metric: "support_bot_eval",
 generated_at: "2026-12-21T02:00:00Z",
 set: { file: "chatbot/evals/eval-set.jsonl", sha256: sha(body), questions: 3 },
 accuracy: { rate: 0.667, correct: 2, of: 3 },
 strict: { rate: 0.667, correct: 2, of: 3 },
 shown: { rate: 1, correct: 3, of: 3 },
 hallucinations: 0,
 },
 },
 });
 // The eval runner would answer 100% if it were consulted; the file says 66.7%.
 const runCmd = fakeRun({ evalOut: JSON.stringify({ accuracy: 1, hallucinations: 0 }) });
 const summary = scoreboard({ root, runCmd, now: NOW });
 assert.match(rowOf(summary), /\| 66\.7% \| 0 \|/);
 assert.equal(summary.chatbot.source, "metrics/support_bot_eval.json");
});

test("a score measured against a different question set is UNKNOWN, with both hashes named", () => {
 const body = "q1\nq2\nq3\n";
 const root = tree({
 setFile: "chatbot/evals/eval-set.jsonl",
 setBody: body,
 metricFiles: {
 "support_bot_eval.json": {
 set: { file: "chatbot/evals/eval-set.jsonl", sha256: sha("a different set\n") },
 accuracy: { rate: 0.818, correct: 382, of: 467 },
 hallucinations: 0,
 },
 },
 });
 const summary = scoreboard({ root, runCmd: fakeRun(), now: NOW });
 assert.match(rowOf(summary), /\| UNKNOWN \| UNKNOWN \| 14\/54 \|/);
 assert.match(render(summary), /chatbot: the result was measured against a different question set: metrics\/support_bot_eval\.json says [0-9a-f]{12}, chatbot\/evals\/eval-set\.jsonl hashes to [0-9a-f]{12}; re-run the eval/);
});

test("a result that names no question set, or names one that is not in the tree, is UNKNOWN", () => {
 const unnamed = tree({
 metricFiles: { "support_bot_eval.json": { accuracy: { rate: 0.9, correct: 9, of: 10 }, hallucinations: 0 } },
 });
 assert.match(render(scoreboard({ root: unnamed, runCmd: fakeRun(), now: NOW })), /does not name its question set \(set\.file, set\.sha256\)/);

 const absent = tree({
 metricFiles: {
 "support_bot_eval.json": { set: { file: "chatbot/evals/missing.jsonl", sha256: sha("x") }, accuracy: { rate: 0.9, correct: 9, of: 10 } },
 },
 });
 assert.match(render(scoreboard({ root: absent, runCmd: fakeRun(), now: NOW })), /names chatbot\/evals\/missing\.jsonl, which is not in the tree/);
});

test("the floor and the target print beside the number, and the cell says which one it meets", () => {
 const body = "q\n";
 const cases = [
 [0.96, "passes the floor and the target"],
 [0.9, "passes the floor, below the target"],
 [0.5, "below the floor"],
 ];
 for (const [rate, verdict] of cases) {
 const root = tree({
 setFile: "chatbot/evals/eval-set.jsonl",
 setBody: body,
 metricFiles: {
 "support_bot_eval.json": {
 set: { file: "chatbot/evals/eval-set.jsonl", sha256: sha(body), questions: 1 },
 accuracy: { rate, correct: 1, of: 1 },
 strict: { rate, correct: 1, of: 1 },
 shown: { rate, correct: 1, of: 1 },
 gate: { floor: 0.818, target: 0.95 },
 hallucinations: 0,
 },
 },
 });
 const row = rowOf(scoreboard({ root, runCmd: fakeRun(), now: NOW }));
 assert.match(row, new RegExp(`against a floor of 0\\.818 and a target of 0\\.95: ${verdict}`));
 assert.doesNotMatch(row, /\| UNKNOWN \| 0 \|/);
 }
});

test("a target without a floor prints whether the gate enforces it", () => {
 const body = "q\n";
 const root = tree({
 setFile: "chatbot/evals/eval-set.jsonl",
 setBody: body,
 metricFiles: {
 "support_bot_eval.json": {
 set: { file: "chatbot/evals/eval-set.jsonl", sha256: sha(body) },
 strict: { rate: 0.9, correct: 9, of: 10 },
 gate: { target: 0.95, enforced: false },
 hallucinations: 0,
 },
 },
 });
 assert.match(rowOf(scoreboard({ root, runCmd: fakeRun(), now: NOW })), /90\.0% against a target of 0\.95: does not pass \(not enforced\)/);
});

test("a coverage set is named beneath the row and is not the measure", () => {
 const body = "q\n";
 const root = tree({
 setFile: "chatbot/evals/eval-set.jsonl",
 setBody: body,
 metricFiles: {
 "support_bot_eval_coverage.json": {
 set: { file: "chatbot/evals/eval-set.jsonl", sha256: sha(body) },
 accuracy: { rate: 0.7, correct: 7, of: 10 },
 ratcheted: false,
 hallucinations: 0,
 },
 },
 });
 const summary = scoreboard({ root, runCmd: fakeRun(), now: NOW });
 assert.match(render(summary), /note: metrics\/support_bot_eval_coverage\.json is not ratcheted \(ratcheted: false\): a coverage set, not a quality measure/);
});

test("when the ratcheted and the coverage file both exist, the measure is read and the other is named beneath", () => {
 const body = "q\n";
 const set = { file: "chatbot/evals/eval-set.jsonl", sha256: sha(body) };
 const root = tree({
 setFile: "chatbot/evals/eval-set.jsonl",
 setBody: body,
 metricFiles: {
 "support_bot_eval.json": { set, accuracy: { rate: 0.818, correct: 382, of: 467 }, ratcheted: true, hallucinations: 0 },
 "support_bot_eval_coverage.json": { set, accuracy: { rate: 0.99, correct: 99, of: 100 }, ratcheted: false, hallucinations: 0 },
 },
 });
 const summary = scoreboard({ root, runCmd: fakeRun(), now: NOW });
 assert.match(rowOf(summary), /\| 81\.8% \| 0 \|/);
 assert.match(render(summary), /note: metrics\/support_bot_eval_coverage\.json is a second file and is not the number above \(ratcheted: false\)/);
});

test("first-try success is computed from the earliest run per head sha", () => {
 const runs = [
 { head_sha: "a", created_at: "2026-12-21T01:00:00Z", conclusion: "failure", event: "pull_request" },
 { head_sha: "a", created_at: "2026-12-21T01:20:00Z", conclusion: "success", event: "pull_request" },
 { head_sha: "b", created_at: "2026-12-21T02:00:00Z", conclusion: "success", event: "pull_request" },
 { head_sha: "c", created_at: "2026-12-21T03:00:00Z", conclusion: "cancelled", event: "pull_request" },
 { head_sha: "d", created_at: "2026-12-21T04:00:00Z", conclusion: null, event: "pull_request" },
 { head_sha: "e", created_at: "2026-12-21T05:00:00Z", conclusion: "success", event: "push" },
 ];
 const result = firstTry(runs);
 assert.equal(result.value, "1/2 = 50.0%");
 assert.match(result.source, /earliest run per head sha \(4 heads, 2026-12-21T01:00:00Z to 2026-12-21T04:00:00Z\)/);
 assert.match(result.note, /1 cancelled and 1 still running, excluded from the denominator/);
});

test("without runs, first-try stays UNKNOWN for the reason it always gave", () => {
 const result = firstTry(null);
 assert.equal(result.value, "UNKNOWN");
 assert.equal(result.reason, "nothing records rework rounds per task; the record would have to be PRs reopened or amended after review");
});

test("runs with nothing concluded leave first-try UNKNOWN rather than dividing by zero", () => {
 const result = firstTry([{ head_sha: "a", created_at: "2026-12-21T01:00:00Z", conclusion: "cancelled" }]);
 assert.equal(result.value, "UNKNOWN");
 assert.match(result.reason, /no concluded first runs/);
});

test("the scoreboard's own metric files are not mistaken for eval results", () => {
 const root = tree({ metricFiles: { "scoreboard-2026-12-21.json": { date: "2026-12-21", chatbot: { ok: true, accuracy: 1 } } } });
 assert.deepEqual(metricFiles(root), []);
});

test("the CLI refuses nothing it should accept: --runs makes the first-try cell a number", () => {
 const root = tree();
 const runsFile = path.join(root, "runs.json");
 fs.writeFileSync(
 runsFile,
 JSON.stringify({
 workflow_runs: [
 { head_sha: "a", created_at: "2026-12-21T01:00:00Z", conclusion: "success", event: "pull_request" },
 { head_sha: "b", created_at: "2026-12-21T02:00:00Z", conclusion: "failure", event: "pull_request" },
 ],
 }),
 );
 // Run the real script in the real tree: the CLI path, not the imported functions.
 const out = execFileSync("node", [SCRIPT, "--runs", runsFile], { encoding: "utf8", cwd: path.dirname(path.dirname(SCRIPT)) });
 assert.match(out, /\| 1\/2 = 50\.0% \|/);
 assert.doesNotMatch(out, /UNKNOWN: nothing records rework rounds/);
});
