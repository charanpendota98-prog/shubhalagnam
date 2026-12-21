/**
 * Tests for the report-freshness check.
 *
 * The point is the three severities: a stale tree reported honestly is a warning, and a
 * stale tree reported as current is a failure. A single severity would either red on every
 * honest PR report or pass the false claim that cost four reports tonight.
 *
 *   node --test scripts/report-freshness.test.mjs
 */

import test from "node:test";
import assert from "node:assert/strict";

import { checkReport } from "./report-freshness.mjs";

const MAIN = "5e70ede0a7e96d040bd5d2e967db23b0ec7b1b6e";
const OLD = "1ace23afbe381c06b5fec38fa06cf14920f29e5e";

const output = ["Ran the suite:", "", "```", "$ node --test scripts/x.test.mjs", "# pass 5", "```"].join("\n");

test("command output with no tree and no timestamp is refused", () => {
  const verdict = checkReport(output, { main: MAIN });
  assert.equal(verdict.ok, false);
  assert.match(verdict.findings.map((f) => f.code).join(","), /presence/);
});

test("a run timestamp is enough for presence, even with no sha", () => {
  const verdict = checkReport(`${output}\n\nrun at 2026-12-21T01:40:00Z`, { main: MAIN });
  assert.equal(verdict.ok, true, JSON.stringify(verdict.findings));
});

test("a report about an older tree is a warning naming both trees, not a failure", () => {
  const verdict = checkReport(`${output}\n\ntree: ${OLD}`, { main: MAIN });
  assert.equal(verdict.ok, true);
  assert.equal(verdict.findings.length, 1);
  assert.equal(verdict.findings[0].severity, "WARN");
  assert.match(verdict.findings[0].message, new RegExp(`${OLD.slice(0, 7)}`));
  assert.match(verdict.findings[0].message, new RegExp(`${MAIN.slice(0, 7)}`));
});

test("a currency claim about an older tree is a failure", () => {
  const verdict = checkReport(`${output}\n\nThis is now on main at ${OLD}.`, { main: MAIN });
  assert.equal(verdict.ok, false);
  assert.match(verdict.findings.map((f) => f.code).join(","), /currency-stale/);
});

test("a currency claim about the current tree passes", () => {
  const verdict = checkReport(`${output}\n\nmain is ${MAIN}.`, { main: MAIN });
  assert.equal(verdict.ok, true, JSON.stringify(verdict.findings));
});

test("a currency claim with no tree at all is a failure, not a silence", () => {
  const verdict = checkReport("The fix is deployed.", { main: MAIN });
  assert.equal(verdict.ok, false);
  assert.match(verdict.findings.map((f) => f.code).join(","), /currency-without-tree/);
});

test("a quoted claim can be exempted on its own line", () => {
  const text = `${output}\n\nI said "main is ${OLD}" and that was wrong. report-freshness: ignore\n\ntree: ${MAIN}`;
  const verdict = checkReport(text, { main: MAIN });
  assert.equal(verdict.ok, true, JSON.stringify(verdict.findings));
  assert.equal(verdict.findings.length, 0);
});

test("a report whose tree cannot be resolved warns rather than passing silently", () => {
  const verdict = checkReport(`${output}\n\ntree: ${OLD}`, { main: null });
  assert.equal(verdict.ok, true);
  assert.equal(verdict.findings[0].code, "no-main");
});
