/**
 * A test that is meant to fail is a guard only in the hand that wrote it.
 *
 * Twice today a branch carried a spec whose own comment said it existed to fail, and one of
 * those branches was the one everyone was waiting on: its run could never go green, and the
 * red looked like a real defect for two hours. The marker is not the problem; the marker on a
 * branch somebody might merge is.
 *
 * So this check fails when any test file under the test directories carries a deliberate
 * failure marker. A branch that genuinely needs one records it in gate-parity.json under
 * deliberateFailures with a reason, and the entry is the only way through.
 *
 * The markers are assembled from fragments so this file does not match itself.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const HERE = path.dirname(new URL(import.meta.url).pathname);
const ROOT = path.resolve(HERE, "..");

const MARKERS = [
  "RED" + " PROOF",
  "MEANT" + " TO FAIL",
  "fails" + " on purpose",
  "on purpose" + " so",
  "deliberately" + " failing",
];

const DIRS = ["tests", "scripts", path.join("..", "backend", "tests")];

function walk(dir, acc = []) {
  if (!fs.existsSync(dir)) return acc;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(full, acc);
    else if (/\.(ts|tsx|mjs|js|py)$/.test(entry.name)) acc.push(full);
  }
  return acc;
}

const parity = JSON.parse(fs.readFileSync(path.join(HERE, "gate-parity.json"), "utf8"));
const exemptions = parity.deliberateFailures ?? {};

const files = DIRS.flatMap((d) => walk(path.join(ROOT, d)))
  .filter((f) => path.basename(f) !== "deliberate-failure-guard.test.mjs");

test("no test file carries a deliberate-failure marker unless it is exempted with a reason", () => {
  const offenders = [];
  for (const file of files) {
    const text = fs.readFileSync(file, "utf8");
    const hit = MARKERS.find((m) => text.includes(m));
    if (!hit) continue;
    const rel = path.relative(ROOT, file).split(path.sep).join("/");
    const reason = exemptions[rel];
    if (reason && String(reason).trim()) continue;
    offenders.push(`${rel}: carries "${hit}" and has no deliberateFailures entry with a reason`);
  }
  assert.deepEqual(offenders, [], offenders.join("\n"));
});

test("every deliberateFailures entry names a file that exists and gives a reason", () => {
  const bad = [];
  for (const [rel, reason] of Object.entries(exemptions)) {
    if (!String(reason ?? "").trim()) bad.push(`${rel}: no reason given`);
    if (!fs.existsSync(path.join(ROOT, rel))) bad.push(`${rel}: exempted but the file does not exist`);
  }
  assert.deepEqual(bad, [], bad.join("\n"));
});
