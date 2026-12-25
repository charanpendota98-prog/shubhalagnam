/**
 * The totals command must fix the manifest's own sum and never the record of where the
 * numbers came from.
 *
 * The file carries two keys named total_seconds: the root one, which is the sum of every
 * entry in file_seconds, and measured.total_seconds, which records which run those durations
 * were measured in. The first version of this command replaced the FIRST match in the file, so
 * on this very file it rewrote the provenance number and left the sum it was written to fix -
 * and printed that it had succeeded. A command that reports success while editing the wrong
 * field is worse than one that fails.
 *
 * So the test builds a manifest with the two fields deliberately disagreeing, runs the writer,
 * and asserts the root moved while measured did not.
 */
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { execFileSync } from "node:child_process";
import { writeTotals, recompute, drift } from "./visual-shards-totals.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const MANIFEST = path.join(here, "..", "tests", "visual-shards.json");

// The order matters: measured comes FIRST in the real file, which is exactly why the first
// match was the wrong one.
const FIXTURE = `{
 "shards": 1,
 "measured": {
  "run": "51602447277",
  "total_seconds": 4171,
  "note": "a run record, not the manifest sum"
 },
 "declared_seconds": {
  "1": 3.0
 },
 "buckets": {
  "1": [
   "a.spec.ts"
  ]
 },
 "file_seconds": {
  "a.spec.ts": 5.0
 },
 "total_seconds": 99
}
`;

test("--write corrects the root total and leaves measured.total_seconds alone", () => {
  const manifest = JSON.parse(FIXTURE);
  const { declared, total } = recompute(manifest);
  const next = writeTotals(FIXTURE, { declared, total });
  const written = JSON.parse(next);

  assert.equal(written.total_seconds, 5, "the manifest's own sum must be corrected");
  assert.equal(written.measured.total_seconds, 4171, "measured.total_seconds records which run the durations came from and must not move");
  assert.equal(written.declared_seconds["1"], 5, "a shard's declared total must be its bucket's sum");

  // The change is confined to the two numbers it exists to fix: nothing else is re-serialised,
  // so a reviewer sees a two-line diff rather than the whole file.
  const changed = FIXTURE.split("\n").filter((line, i) => line !== next.split("\n")[i]);
  assert.equal(changed.length, 2, `expected two changed lines, got ${changed.length}`);
});

test("drift names the root total, not the measured one", () => {
  const manifest = JSON.parse(FIXTURE);
  const { out } = drift(manifest);
  const fields = out.map((row) => row.shard);
  assert.ok(fields.includes("total_seconds"), "drift must report the root total");
  assert.deepEqual(
    out.filter((row) => row.declared === 4171),
    [],
    "the run record was reported as drift, which is the same confusion one level down",
  );
});

test("the real manifest is already consistent, so running the command changes nothing", () => {
  const raw = fs.readFileSync(MANIFEST, "utf8");
  const manifest = JSON.parse(raw);
  const { declared, total } = recompute(manifest);
  const next = writeTotals(raw, { declared, total });
  assert.equal(next, raw, "the command would rewrite the real manifest; either the manifest or the writer is wrong");
  assert.equal(manifest.measured.total_seconds, 4171, "the run record on the real manifest moved");
});

test("the command runs as a command, and reports rather than writes by default", () => {
  // gate-parity wants a gate to EXECUTE this file, not merely import it: a function that works
  // in a test and a command that runs are different claims. This runs the CLI as a person would,
  // with no --write, and asserts it exits 0 and says the totals agree.
  const out = execFileSync(process.execPath, [path.join(here, "visual-shards-totals.mjs")], { encoding: "utf8" });
  assert.match(out, /totals agree with the buckets: \d+ shards, [0-9.]+s/);
});
