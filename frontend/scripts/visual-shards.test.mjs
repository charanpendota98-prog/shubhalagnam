/**
 * The visual shard manifest must cover the run set exactly once.
 *
 * tests/visual-shards.json decides which spec file runs in which shard, because
 * Playwright's own --shard splits by test count and that put 33 and 37+ minutes of work
 * into single shards. A manifest that drives the split can also quietly stop covering
 * things: a new spec that nobody adds to a bucket would never run, and no job would go
 * red, because every shard would still be full of other tests.
 *
 * So this asserts the three ways that goes wrong:
 *   - a running spec is in no bucket (it silently stops running),
 *   - a running spec is in two buckets (it runs twice and the counts lie),
 *   - a bucket is empty or names a spec the discovery skips (a shard runs nothing, or it
 *     re-enables something gate-parity deliberately left out),
 * and it pins the shard count to the workflow's matrix so the two cannot drift.
 */
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const frontendRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const testsDir = path.join(frontendRoot, "tests");

function discover(dir, acc = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) discover(full, acc);
    else if (entry.name.endsWith(".spec.ts")) acc.push(path.relative(frontendRoot, full).split(path.sep).join("/"));
  }
  return acc;
}

const discovered = discover(testsDir).sort();
const gateParity = JSON.parse(fs.readFileSync(path.join(frontendRoot, "scripts", "gate-parity.json"), "utf8"));
const skipped = new Set(Object.keys(gateParity.specs ?? {}));
const running = discovered.filter((f) => !skipped.has(f));
const manifest = JSON.parse(fs.readFileSync(path.join(testsDir, "visual-shards.json"), "utf8"));

test("the manifest covers every running spec exactly once", () => {
  const seen = new Map();
  for (const [shard, files] of Object.entries(manifest.buckets)) {
    for (const file of files) seen.set(file, [...(seen.get(file) ?? []), shard]);
  }
  const missing = running.filter((f) => !seen.has(f.replace(/^tests\//, "")));
  // A spec lands here for two different reasons and only one of them is a missing bucket: a
  // declaration in gate-parity.json written as a bare name does not match the discovered path, so
  // the spec reads as "running" and as "in no bucket" at once. Naming the form when that is the
  // cause keeps the message from describing the opposite fault.
  const misdeclared = missing.filter((f) => skipped.has(f.replace(/^tests\//, "")));
  assert.deepEqual(
    missing,
    [],
    "specs that run today but appear in no shard bucket, so they would stop running" +
      (misdeclared.length
        ? `; ${misdeclared.map((f) => f.replace(/^tests\//, "")).join(", ")} is declared in gate-parity.json as a bare name, ` +
          "but a declaration is the spec's path relative to frontend/, tests/<name>.spec.ts"
        : ""),
  );
  const twice = [...seen.entries()].filter(([, shards]) => shards.length > 1);
  assert.deepEqual(twice, [], "specs in more than one bucket, which run twice and make the counts lie");
});

test("no bucket names a spec the discovery skips, and none is empty", () => {
  const offenders = [];
  for (const [shard, files] of Object.entries(manifest.buckets)) {
    if (files.length === 0) offenders.push(`shard ${shard} has no files`);
    for (const file of files) {
      if (skipped.has(`tests/${file}`)) offenders.push(`shard ${shard} runs tests/${file}, which gate-parity skips with a reason`);
    }
  }
  assert.deepEqual(offenders, []);
});

test("the shard count matches the workflow's matrix", () => {
  const workflow = fs.readFileSync(path.join(frontendRoot, "..", ".github", "workflows", "ci.yml"), "utf8");
  const matrix = workflow.match(/shard:\s*\[([0-9,\s]+)\]/);
  assert.ok(matrix, "ci.yml no longer declares a shard matrix");
  const declared = matrix[1].split(",").map((n) => Number(n.trim())).filter(Number.isInteger);
  assert.equal(manifest.shards, declared.length, `ci.yml runs ${declared.length} shards but the manifest declares ${manifest.shards}`);
  assert.deepEqual(
    Object.keys(manifest.buckets).map(Number).sort((a, b) => a - b),
    declared,
    "the manifest's buckets and the workflow's shard numbers must be the same set",
  );
});

test("the declared per-shard seconds match their buckets and are balanced", () => {
  const seconds = manifest.file_seconds ?? {};
  const declared = manifest.declared_seconds ?? {};
  assert.deepEqual(
    Object.keys(declared).map(Number).sort((a, b) => a - b),
    Object.keys(manifest.buckets).map(Number).sort((a, b) => a - b),
    "every bucket must declare its seconds, because the browser-qa balance check reads them",
  );
  for (const [shard, files] of Object.entries(manifest.buckets)) {
    const sum = files.reduce((total, file) => total + (seconds[file] ?? NaN), 0);
    assert.ok(Number.isFinite(sum), `shard ${shard} has a file with no measured seconds, so the split has an estimate in it`);
    // Exact, not approximate. declared_seconds is a second copy of a number file_seconds already
    // holds, and a copy allowed to drift by "a few seconds" is a copy nobody can trust: the
    // tolerance is what let a hand-written total disagree with its own bucket while the guard
    // stayed green. Recompute instead of editing - scripts/visual-shards-totals.mjs --write.
    assert.ok(
      Math.abs(sum - declared[shard]) < 1e-9,
      `shard ${shard} declares ${declared[shard]}s but its files sum to ${sum.toFixed(1)}s. ` +
        "declared_seconds must be the exact sum of its bucket: run " +
        "`node scripts/visual-shards-totals.mjs --write` rather than editing the total by hand",
    );
  }
  const total = manifest.total_seconds;
  assert.equal(typeof total, "number", "visual-shards.json must carry total_seconds");
  const summed = Object.values(seconds).reduce((sum, value) => sum + value, 0);
  assert.ok(
    Math.abs(summed - total) < 1e-9,
    `total_seconds says ${total}s but file_seconds sums to ${summed.toFixed(1)}s - the same copy ` +
      "of a number, so the same rule: recompute it with scripts/visual-shards-totals.mjs --write",
  );
  const values = Object.values(declared).map(Number);
  const ratio = Math.max(...values) / Math.min(...values);
  assert.ok(
    ratio <= 2,
    `one shard declares ${ratio.toFixed(2)}x the work of another, which is the skew the balance check fails on; ` +
      "rebalance the manifest from measured per-file durations rather than editing the check",
  );
});

test("every entry is either measured or named in the estimates list, and an estimate names the number it borrowed", () => {
  // The note above used to be the only record of which seconds were guesses, and a sentence cannot
  // be checked: register-accessible-names.spec.ts was added at 20.0 while the note still claimed
  // every entry was measured. So the guesses are data now.
  //
  // WHAT THIS TEST USED TO BE. Its body was an arithmetic identity -
  // measured.files_measured + estimates.length === the number of file_seconds entries - while its
  // name promised membership: that every entry is either measured or named. Nothing looked at an
  // entry and asked. A spec could be added at a borrowed second and pass by moving
  // files_measured instead of naming the file, which records a measurement nobody made, and the
  // guard certifies it. An estimate now carries the neighbour its number came from, so a borrowed
  // number has to name evidence that exists.
  const seconds = manifest.file_seconds ?? {};
  const estimates = manifest.estimates;
  assert.ok(
    Array.isArray(estimates),
    "visual-shards.json must list the entries whose seconds are not measured in `estimates`, " +
      "because a claim in a sentence is not checked by anything",
  );
  const entries = Object.keys(seconds);
  const named = new Set();
  for (const entry of estimates) {
    assert.equal(
      typeof entry,
      "object",
      `estimates must carry {file, seconds, borrowed_from} objects, not bare filenames: ${JSON.stringify(entry)}`,
    );
    const {file, borrowed_from: borrowedFrom} = entry;
    assert.ok(file in seconds, `estimates names ${file}, which has no entry in file_seconds`);
    assert.ok(running.includes(`tests/${file}`), `estimates names ${file}, which is not a spec the discovery runs`);
    assert.ok(!named.has(file), `estimates names ${file} twice, so the count below cannot be trusted`);
    named.add(file);
    assert.equal(
      entry.seconds,
      seconds[file],
      `${file} records ${entry.seconds}s but its file_seconds entry is ${seconds[file]}s`,
    );
    assert.ok(
      typeof borrowedFrom === "string" && borrowedFrom in seconds,
      `${file} declares ${seconds[file]}s and says it borrowed that from ${borrowedFrom}, ` +
        "which has no measured seconds - an estimate has to name the neighbour it came from",
    );
    assert.ok(
      running.includes(`tests/${borrowedFrom}`),
      `${file} borrowed from ${borrowedFrom}, which is not a spec the discovery runs`,
    );
    // Checked at the moment the guard runs, not once when it was written: when the neighbour is
    // re-measured the borrower has to move with it, or fail here. A frozen copy would be a record
    // that a green guard keeps certifying after it has stopped being true.
    assert.equal(
      seconds[file],
      seconds[borrowedFrom],
      `${file} declares ${seconds[file]}s and says it borrowed that from ${borrowedFrom}, which ` +
        `measures ${seconds[borrowedFrom]}s. An estimate's number has to be one a neighbour actually ` +
        "measures: recompute the estimate from the neighbour, or borrow from one that matches",
    );
  }
  const borrowedFroms = new Set(estimates.map((entry) => entry && entry.borrowed_from));
  for (const file of named) {
    assert.ok(
      !borrowedFroms.has(file),
      `${file} is itself an estimate, so another estimate cannot borrow from it: a number can only ` +
        "be borrowed from something that was measured",
    );
  }
  const measured = manifest.measured?.files_measured;
  assert.equal(typeof measured, "number", "measured.files_measured must be a number");
  assert.equal(
    measured + estimates.length,
    entries.length,
    `the manifest has ${entries.length} entries, ${measured} measured and ${estimates.length} ` +
      "estimates, which do not add up: an entry added without being measured must be named in " +
      "estimates, and one measured since must come out of it",
  );
});
