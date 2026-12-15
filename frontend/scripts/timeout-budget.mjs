/**
 * Per-test timeout budget.
 *
 * A single Playwright test that hangs is invisible from outside a running job:
 * GitHub will not serve a running job's log, so a stalled shard looks like a
 * shard that is still working. This check makes the ceiling explicit and keeps
 * it low enough that a stall is minutes, not tens of minutes.
 *
 * Rules:
 *   - playwright.config.ts must set a per-test `timeout` at or below MAX_MS.
 *   - no spec may raise its own ceiling above MAX_MS with test.setTimeout(n).
 *
 * Run: node scripts/timeout-budget.mjs
 */
import fs from "node:fs";
import path from "node:path";

const MAX_MS = 90_000;
const CONFIG = "playwright.config.ts";
const TEST_DIR = "tests";

const problems = [];

if (!fs.existsSync(CONFIG)) {
  problems.push(`${CONFIG} is missing, so the per-test ceiling cannot be read`);
} else {
  const config = fs.readFileSync(CONFIG, "utf8");
  // Only the defineConfig block: the webServer objects above it carry their own
  // startup timeouts, and reading those would measure the wrong thing.
  const configBody = config.slice(config.indexOf("defineConfig("));
  const match = configBody.match(/\btimeout:\s*([0-9_]+)/);
  if (!match) {
    problems.push(`${CONFIG} sets no per-test timeout, so a hung test runs until the job ceiling`);
  } else {
    const value = Number(match[1].replaceAll("_", ""));
    if (!Number.isFinite(value) || value <= 0) {
      problems.push(`${CONFIG} per-test timeout is not a positive number: ${match[1]}`);
    } else if (value > MAX_MS) {
      problems.push(`${CONFIG} per-test timeout ${value}ms exceeds the ${MAX_MS}ms budget`);
    }
  }
}

function specFiles(dir) {
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) return specFiles(full);
    return entry.name.endsWith(".spec.ts") ? [full] : [];
  });
}

let overrides = 0;
for (const file of specFiles(TEST_DIR)) {
  const source = fs.readFileSync(file, "utf8");
  for (const match of source.matchAll(/test\.setTimeout\(\s*([0-9_]+)\s*\)/g)) {
    overrides += 1;
    const value = Number(match[1].replaceAll("_", ""));
    if (value > MAX_MS) {
      problems.push(`${file} raises its own timeout to ${value}ms, above the ${MAX_MS}ms budget`);
    }
  }
}

if (problems.length) {
  for (const problem of problems) console.error(`::error title=Per-test timeout budget::${problem}`);
  process.exit(1);
}

console.log(`per-test ceiling within budget: config <= ${MAX_MS}ms, ${overrides} spec override(s) all <= ${MAX_MS}ms`);
