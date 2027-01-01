/**
 * The browser spec set, discovered rather than listed.
 * ---------------------------------------------------------------
 * `test:visual` used to be one long line of filenames in package.json. Every
 * patch that added a spec appended to that line, so the second one to land in a
 * night always conflicted - four hand-resolutions in one evening, each followed
 * by a re-gate. Adding a spec file is now the whole act of wiring it.
 *
 * Discovery rules:
 *   • every tests/**\/*.spec.ts is a candidate, recursively;
 *   • a candidate listed in gate-parity.json's `specs` map is SKIPPED, and its
 *     reason must say what the gate cannot do ("needs: ...") or that it is
 *     failing today ("FAILING ...") - a bare to-do is not a reason;
 *   • a skip whose file no longer exists, or whose reason is missing, is an
 *     error rather than a silent omission;
 *   • anything not skipped runs, and the run list is printed so a spec that
 *     does not execute is visible rather than inferred.
 *
 * Usage: node scripts/visual-specs.mjs            # run the discovered set
 *        node scripts/visual-specs.mjs --list     # print the plan and exit
 */
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(scriptDir, "..");
const testsDir = path.join(frontendRoot, "tests");

function walk(dir, acc = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(full, acc);
    else if (entry.name.endsWith(".spec.ts")) acc.push(full);
  }
  return acc;
}

const discovered = walk(testsDir)
  .map((full) => path.relative(frontendRoot, full).split(path.sep).join("/"))
  .sort();

const gateParity = JSON.parse(fs.readFileSync(path.join(scriptDir, "gate-parity.json"), "utf8"));
const skips = gateParity.specs ?? {};

const problems = [];
for (const [file, reason] of Object.entries(skips)) {
  if (!discovered.includes(file)) problems.push(`${file}: skipped, but no such spec exists`);
  const text = String(reason ?? "").trim();
  if (!text) problems.push(`${file}: skipped with no reason`);
  else if (!/^(needs:|FAILING)/.test(text))
    problems.push(`${file}: reason must start with "needs:" or "FAILING", got "${text.slice(0, 60)}"`);
}
if (problems.length) {
  for (const p of problems) console.error(`::error title=Visual spec discovery::${p}`);
  process.exit(1);
}

const running = discovered.filter((f) => !(f in skips));
const skipped = discovered.filter((f) => f in skips);

if (process.argv.includes("--list-files")) {
  // The run set as a plain token list, for the CI step that needs to count the
  // same set the shards will execute.
  process.stdout.write(running.join(" "));
  process.exit(0);
}
console.log(
  `visual specs: ${discovered.length} discovered, ${running.length} running, ${skipped.length} skipped with a reason`,
);
for (const f of skipped) console.log(`  skip ${f} — ${String(skips[f]).slice(0, 80)}`);
if (running.length === 0) {
  console.error("::error title=Visual spec discovery::nothing to run, which means this check is blind");
  process.exit(1);
}

// `--plan` prints the discovery plan and exits. Every other argument is forwarded to
// run-playwright unchanged, EXCEPT --shard=N/M, which is answered here from the manifest
// rather than by Playwright.
//
// Playwright's own --shard splits by test count. That put 33m28s and more than 37m of work
// into single shards and the step timeout killed one of them with 578 tests listed and none
// reported, so the split is by measured duration instead (tests/visual-shards.json). The
// manifest is the source of truth: it is built over this same discovered run set, and
// scripts/visual-shards.test.mjs fails if a running spec is missing from it or appears
// twice, so a new spec cannot quietly stop being run.
if (process.argv.includes("--plan")) process.exit(0);

let forwarded = process.argv.slice(2);
const shardArg = forwarded.find((a) => a.startsWith("--shard="));
if (shardArg) {
  const [n, m] = shardArg.slice("--shard=".length).split("/").map(Number);
  const manifest = JSON.parse(fs.readFileSync(path.join(testsDir, "visual-shards.json"), "utf8"));
  if (!Number.isInteger(n) || !Number.isInteger(m) || m !== manifest.shards || n < 1 || n > m) {
    console.error(
      `::error title=Visual shard::--shard=${shardArg.slice(8)} does not match tests/visual-shards.json, which declares ${manifest.shards} shards`,
    );
    process.exit(1);
  }
  const bucket = new Set(manifest.buckets[String(n)] ?? []);
  const selected = running.filter((f) => bucket.has(f.replace(/^tests\//, "")));
  if (selected.length === 0) {
    console.error(`::error title=Visual shard::shard ${n} of ${m} selected no tests, which means the split is wrong`);
    process.exit(1);
  }
  console.log(`shard ${n} of ${m}: ${selected.length} of ${running.length} spec files, from tests/visual-shards.json`);
  forwarded = forwarded.filter((a) => a !== shardArg);
  const result = spawnSync(process.execPath, [path.join(scriptDir, "run-playwright.mjs"), ...selected, ...forwarded], {
    stdio: "inherit",
    cwd: frontendRoot,
  });
  process.exit(result.status ?? 1);
}

const result = spawnSync(process.execPath, [path.join(scriptDir, "run-playwright.mjs"), ...running, ...forwarded], {
  stdio: "inherit",
  cwd: frontendRoot,
});
process.exit(result.status ?? 1);
