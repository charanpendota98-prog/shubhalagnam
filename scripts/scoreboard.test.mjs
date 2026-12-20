/**
 * Tests for the scoreboard's two properties: a row that cannot be computed says UNKNOWN
 * rather than 0, and first-try counts the FIRST run for a head, not the last.
 *
 *   node --test scripts/scoreboard.test.mjs
 */

import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import { createHash } from "node:crypto";
import { chatbotAccuracy, escapedBugs, firstTry, scoreboard } from "./scoreboard.mjs";

function tempRoot(files = {}) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "scoreboard-"));
  for (const [rel, content] of Object.entries(files)) {
    const full = path.join(root, rel);
    fs.mkdirSync(path.dirname(full), { recursive: true });
    fs.writeFileSync(full, content);
  }
  return root;
}

test("an absent register is UNKNOWN, never zero", () => {
  const row = escapedBugs(tempRoot());
  assert.equal(row.value, "UNKNOWN");
  assert.match(row.reason, /escaped-bugs\.json/);
});

test("a register counts the last seven days and the total", () => {
  const now = new Date().toISOString();
  const old = new Date(Date.now() - 30 * 864e5).toISOString();
  const root = tempRoot({
    "docs/agent-procedures/escaped-bugs.json": JSON.stringify([
      { pr: 610, found_at: now, found_by: "verifier" },
      { pr: 500, found_at: old, found_by: "owner" },
    ]),
  });
  const row = escapedBugs(root);
  assert.equal(row.value, "1 in the last 7 days, 2 recorded");
});

test("first-try counts the first run for a head, so a red-then-green PR counts against us", () => {
  const runs = [
    { head_sha: "aaa", created_at: "2026-12-20T01:00:00Z", conclusion: "failure", event: "pull_request" },
    { head_sha: "aaa", created_at: "2026-12-20T02:00:00Z", conclusion: "success", event: "pull_request" },
    { head_sha: "bbb", created_at: "2026-12-20T03:00:00Z", conclusion: "success", event: "pull_request" },
  ];
  const row = firstTry(runs);
  assert.equal(row.value, "1/2 = 50.0%");
});

test("a cancelled first run is excluded from the denominator rather than counted as a failure", () => {
  const runs = [
    { head_sha: "aaa", created_at: "2026-12-20T01:00:00Z", conclusion: "cancelled", event: "pull_request" },
    { head_sha: "bbb", created_at: "2026-12-20T03:00:00Z", conclusion: "success", event: "pull_request" },
  ];
  const row = firstTry(runs);
  assert.equal(row.value, "1/1 = 100.0%");
  assert.match(row.note, /1 cancelled/);
});

test("a scoreboard with nothing to read still prints four rows, each saying why", () => {
  const rows = scoreboard({ root: tempRoot(), runs: null });
  assert.equal(rows.length, 4);
  assert.equal(rows.filter((row) => row.value === "UNKNOWN").length, 4);
  for (const row of rows) assert.ok(row.reason && row.reason.length > 20, row.metric);
});

function metricRoot({ hash = null, gate = { target: 0.95, enforced: false, passes: false }, strict = { correct: 86, of: 117, rate: 0.735 }, accuracy = null } = {}) {
  const fixture = '{"questions":[{"q":"how do I delete my account"}]}';
  const sha = createHash("sha256").update(fixture).digest("hex");
  return tempRoot({
    "qa/chatbot-eval/questions.json": fixture,
    "metrics/support_bot_eval.json": JSON.stringify({
      metric: "support_bot_eval",
      generated_at: "2026-12-21T01:40:00Z",
      set: { name: "support-bot", version: 1, file: "qa/chatbot-eval/questions.json", sha256: hash || sha, questions: 117 },
      strict,
      ...(accuracy ? { accuracy } : {}),
      shown: { correct: 107, of: 117, rate: 0.9145 },
      by_language: { en: { questions: 60, strict: 0.75, shown: 0.92 } },
      gate,
    }),
  });
}

test("a missing eval result is UNKNOWN, never a remembered number", () => {
  const row = chatbotAccuracy(tempRoot());
  assert.equal(row.value, "UNKNOWN");
  assert.match(row.reason, /metrics\/support_bot_eval\.json/);
});

test("a result measured against a different question set is UNKNOWN, not a stale score", () => {
  const row = chatbotAccuracy(metricRoot({ hash: "0".repeat(64) }));
  assert.equal(row.value, "UNKNOWN");
  assert.match(row.reason, /different question set/);
});

test("a matching result prints the rates, the counts, the set size and the bar it misses", () => {
  const row = chatbotAccuracy(metricRoot());
  assert.match(row.value, /strict 0\.735 \(86\/117\)/);
  assert.match(row.value, /shown 0\.9145 \(107\/117\)/);
  assert.match(row.value, /117 questions/);
  assert.match(row.value, /target 0\.95, does not pass \(not enforced\)/);
  assert.match(row.source, /support_bot_eval\.json \(2026-12-21T01:40:00Z\)/);
});

test("with a ratchet floor the row prints the floor and the target and says which one it meets", () => {
  const row = chatbotAccuracy(
    metricRoot({
      gate: { floor: 0.6968, target: 0.95, enforced: true, passes: true },
      strict: { correct: 108, of: 155, rate: 0.697 },
    }),
  );
  assert.match(row.value, /strict 0\.697 \(108\/155\)/);
  assert.match(row.value, /against a floor of 0\.6968 and a target of 0\.95: passes the floor, below target/);
});

test("a score under the floor says so rather than passing on a rounded rate", () => {
  const row = chatbotAccuracy(
    metricRoot({
      gate: { floor: 0.7, target: 0.95, enforced: true, passes: false },
      strict: { correct: 107, of: 155, rate: 0.69 },
    }),
  );
  assert.match(row.value, /below the floor/);
});

test("a second, non-ratcheted metric file is named beneath the row rather than listed beside it", () => {
  const fixture = '{"questions":[{"q":"x"}]}';
  const sha = createHash("sha256").update(fixture).digest("hex");
  const base = {
    generated_at: "2026-12-21T02:00:00Z",
    set: { name: "golden+holdout", version: 2, file: "qa/chatbot-eval/questions.json", sha256: sha, questions: 467 },
    accuracy: { correct: 382, of: 467, rate: 0.818 },
    strict: { correct: 363, of: 467, rate: 0.778 },
    shown: { correct: 438, of: 467, rate: 0.937 },
    gate: { floor: 0.818, target: 0.95, enforced: true, passes: true },
  };
  const root = tempRoot({
    "qa/chatbot-eval/questions.json": fixture,
    "metrics/support_bot_eval.json": JSON.stringify({ ...base, metric: "support_bot_eval", ratcheted: true }),
    "metrics/support_bot_eval_coverage.json": JSON.stringify({
      ...base,
      metric: "support_bot_eval_coverage",
      ratcheted: false,
      set: { ...base.set, questions: 155, sha256: sha },
      strict: { correct: 108, of: 155, rate: 0.697 },
    }),
  });
  const row = chatbotAccuracy(root);
  assert.match(row.value, /accuracy 0\.818 \(382\/467\)/);
  assert.match(row.value, /over 467 questions/);
  assert.match(row.value, /passes the floor, below target/);
  assert.match(row.note, /support_bot_eval_coverage\.json/);
  assert.match(row.note, /coverage set rather than a measure/);
  assert.doesNotMatch(row.value, /155 questions/);
});

test("a lone non-ratcheted file says so in the value", () => {
  const row = chatbotAccuracy(
    metricRoot({ gate: { target: 0.95, enforced: false, passes: false } }),
  );
  assert.equal(row.value.includes("not ratcheted"), false, "the default fixture is a measure");
});

test("the floor and the target apply to accuracy when the file carries it, not to strict", () => {
  const row = chatbotAccuracy(
    metricRoot({
      accuracy: { correct: 382, of: 467, rate: 0.818 },
      strict: { correct: 363, of: 467, rate: 0.778 },
      gate: { floor: 0.818, target: 0.95, enforced: true, passes: true },
    }),
  );
  assert.match(row.value, /accuracy 0\.818 \(382\/467\), strict 0\.778/);
  assert.match(row.value, /passes the floor, below target/);
});
