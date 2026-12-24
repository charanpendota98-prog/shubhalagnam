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
  assert.deepEqual(missing, [], "specs that run today but appear in no shard bucket, so they would stop running");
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
