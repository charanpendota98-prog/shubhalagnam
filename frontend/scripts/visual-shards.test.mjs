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

function walk(dir, acc = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(full, acc);
    else acc.push(full);
  }
  return acc;
}

function discover(dir, acc = []) {
  for (const full of walk(dir)) {
    if (full.endsWith(".spec.ts")) acc.push(path.relative(frontendRoot, full).split(path.sep).join("/"));
  }
  return acc;
}

/**
 * WHAT COUNTS AS A BROWSER SPEC IS A RULE, NOT AN EXTENSION.
 *
 * `discover` above matches *.spec.ts, which is the glob the shard runner uses, so the
 * extension is load-bearing: a Playwright spec saved as `foo.test.ts` exists, never runs,
 * and every assertion in this file stays green, because nothing here ever looks at it. That
 * is worse than a spec with no bucket, which at least fails.
 *
 * So the rule is written down and does not read the name: a file under tests/ is a browser
 * spec when it imports the Playwright test runner AND declares at least one test.
 *
 * Why not "every file under tests/", or "every *.test.ts"?
 *   - tests/ holds helpers, fixtures and global-setup.ts that import @playwright/test for
 *     types and declare no test; a location rule would call them specs and fail on them.
 *   - frontend/scripts holds node tests (scripts/*.test.mjs) run from package.json that are
 *     not Playwright at all; an extension rule would call those specs too.
 * The conjunction of the import and a declaration separates exactly the files the shard
 * runner is meant to schedule.
 */
const PLAYWRIGHT_RUNNER = /(?:from\s*|require\(\s*)["']@playwright\/test["']/;
const DECLARES_TEST = /^[ \t]*test(?:\.(?:describe|skip|only|fixme|slow))?\s*\(/m;

function declaresBrowserTests(full) {
  const text = fs.readFileSync(full, "utf8");
  return PLAYWRIGHT_RUNNER.test(text) && DECLARES_TEST.test(text);
}

// Files the rule calls a browser spec that the name-based discovery did not pick up.
function specsTheNameMissed(dir, acc = []) {
  for (const full of walk(dir)) {
    if (full.endsWith(".spec.ts")) continue;
    if (declaresBrowserTests(full)) acc.push(path.relative(frontendRoot, full).split(path.sep).join("/"));
  }
  return acc;
}

const discovered = discover(testsDir).sort();
const gateParity = JSON.parse(fs.readFileSync(path.join(frontendRoot, "scripts", "gate-parity.json"), "utf8"));
const skipped = new Set(Object.keys(gateParity.specs ?? {}));
const running = discovered.filter((f) => !skipped.has(f));
const manifest = JSON.parse(fs.readFileSync(path.join(testsDir, "visual-shards.json"), "utf8"));

test("a browser spec is found by rule, not by the name it was saved under", () => {
  const invisible = specsTheNameMissed(testsDir).sort();
  assert.deepEqual(
    invisible,
    [],
    "files under frontend/tests that the rule catches as browser specs but the discovery misses, " +
      "so no shard runs them and nothing goes red. The rule: the file imports @playwright/test " +
      "and declares a test. Caught: " +
      invisible.join(", ") +
      " - rename to <name>.spec.ts (and add it to a bucket), or extend the discovery rule and the " +
      "shard runner together so the extension stops being the thing that decides",
  );
});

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
    assert.ok(
      Math.abs(sum - declared[shard]) <= files.length,
      `shard ${shard} declares ${declared[shard]}s but its files measure ${sum.toFixed(1)}s`,
    );
  }
  const values = Object.values(declared).map(Number);
  const ratio = Math.max(...values) / Math.min(...values);
  assert.ok(
    ratio <= 2,
    `one shard declares ${ratio.toFixed(2)}x the work of another, which is the skew the balance check fails on; ` +
      "rebalance the manifest from measured per-file durations rather than editing the check",
  );
});

test("every entry is either measured or named in the estimates list", () => {
  // The note above used to be the only record of which seconds were guesses, and a sentence
  // cannot be checked: register-accessible-names.spec.ts was added at 20.0 with the note still
  // claiming every entry was measured. So the guesses are data now, and the count has to agree
  // with the list. A file that gets measured later comes out of the list; forgetting to take it
  // out fails here, which is the same drift in the other direction.
  const seconds = manifest.file_seconds ?? {};
  const estimates = manifest.estimates;
  assert.ok(
    Array.isArray(estimates),
    "visual-shards.json must list the entries whose seconds are not measured in `estimates`, " +
      "because a claim in a sentence is not checked by anything",
  );
  const entries = Object.keys(seconds);
  for (const file of estimates) {
    assert.ok(file in seconds, `estimates names ${file}, which has no entry in file_seconds`);
    assert.ok(
      running.includes(`tests/${file}`),
      `estimates names ${file}, which is not a spec the discovery runs`,
    );
  }
  assert.equal(
    new Set(estimates).size,
    estimates.length,
    "estimates names the same file twice, so the count below cannot be trusted",
  );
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
