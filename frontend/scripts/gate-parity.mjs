/**
 * Gate parity: every guard file is executed by something, or is listed with a reason.
 *
 * The repo has two runner surfaces: `node --test` files under scripts/ (chained
 * into `test:static` through package.json scripts) and Playwright specs under
 * tests/ (listed in `test:visual` or `test:axe`). A file that is in neither is a
 * guard nobody runs: it looks like coverage, it catches nothing, and it is how
 * three static guards and thirty-three browser specs came to sit unexecuted.
 *
 * The exception list is scripts/gate-parity.json. It is checked in both
 * directions: an entry without a reason fails, an entry whose file is wired now
 * fails (delete it), and an entry whose file is gone fails. That is the part
 * that stops the list rotting the way the orphans did.
 *
 * Usage: node scripts/gate-parity.mjs
 * Exit codes: 0 every guard is executed or explained, 1 something is not.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const pkg = JSON.parse(fs.readFileSync(path.join(ROOT, "package.json"), "utf8"));
const S = pkg.scripts;

// A file is gated only if a gate reaches it. The union of every package.json
// script is not the same thing: a test wired into a key nothing invokes passes a
// union check and runs nowhere, which is the defect this file exists to catch
// arriving through the front door. Reachability is transitive through
// "npm run <key>", so a gate may reach a guard through a helper script.
const GATE_ROOTS = ["lint", "test:static", "test:security", "test:visual", "test:axe", "check:links", "gate:parity"];
const reachable = new Set();
const queue = [...GATE_ROOTS];
while (queue.length) {
  const key = queue.pop();
  if (!S[key] || reachable.has(key)) continue;
  reachable.add(key);
  for (const match of S[key].matchAll(/npm run ([\w:-]+)/g)) queue.push(match[1]);
}

const tokensOf = (keys) => {
  const out = new Map();
  for (const key of keys) {
    for (const token of S[key].split(/\s+/)) {
      const clean = token.replace(/^["'`]+|["'`]+$/g, "").replace(/^\.\//, "");
      if (!clean) continue;
      if (!out.has(clean)) out.set(clean, []);
      out.get(clean).push(key);
    }
  }
  return out;
};
const gateTokens = tokensOf(reachable);
const allTokens = tokensOf(Object.keys(S));

let exceptions;
try {
  exceptions = JSON.parse(fs.readFileSync(path.join(ROOT, "scripts", "gate-parity.json"), "utf8"));
} catch (error) {
  console.error(`::error title=Gate parity::scripts/gate-parity.json is missing or unreadable: ${error.message}`);
  process.exit(1);
}

const problems = [];

const TEST_SUFFIXES = [".test.mjs", ".test.js", ".test.cjs", ".spec.mjs"];
const isTestLike = (name) => TEST_SUFFIXES.some((suffix) => name.endsWith(suffix));

// Recursive: a guard in a subdirectory is still a guard, and a top-level-only
// walk stops seeing it the day someone organises the folder.
function listing(dir, match) {
  const full = path.join(ROOT, dir);
  if (!fs.existsSync(full)) return [];
  const out = [];
  const walk = (absolute, relative) => {
    for (const entry of fs.readdirSync(absolute, { withFileTypes: true })) {
      if (entry.name === "node_modules") continue;
      const nextAbsolute = path.join(absolute, entry.name);
      const nextRelative = `${relative}/${entry.name}`;
      if (entry.isDirectory()) walk(nextAbsolute, nextRelative);
      else if (match(entry.name)) out.push(nextRelative);
    }
  };
  walk(full, dir);
  return out.sort();
}

function check(files, table, wired, label) {
  const listed = table ?? {};
  for (const [file, reason] of Object.entries(listed)) {
    if (typeof reason !== "string" || reason.trim().length < 20) {
      problems.push(`${file}: the exception needs a reason someone can act on`);
    }
    if (!fs.existsSync(path.join(ROOT, file))) {
      problems.push(`${file}: listed as not gating, but the file does not exist; delete the entry`);
    }
  }
  for (const file of files) {
    const isWired = wired(file);
    const isListed = Object.prototype.hasOwnProperty.call(listed, file);
    if (!isWired && !isListed) {
      const deadKeys = allTokens.get(file) ?? [];
      problems.push(
        deadKeys.length
          ? `${file}: named only in ${deadKeys.map((k) => `"${k}"`).join(", ")}, which no gate runs; add it to a gate or list it in gate-parity.json`
          : `${file}: no package.json script runs it and it is not listed in gate-parity.json`,
      );
    }
    if (isWired && isListed) {
      problems.push(`${file}: it is wired now, so the gate-parity.json entry must be deleted`);
    }
  }
  if (files.length === 0) problems.push(`${label}: found no files at all, which means this check is blind`);
}

const staticGuards = listing("scripts", isTestLike);
check(staticGuards, exceptions.scripts, (file) => gateTokens.has(file), "static guards");

const browserSpecs = listing("tests", (name) => name.endsWith(".spec.ts"));
// Browser specs are discovered by scripts/visual-specs.mjs: every tests/**/*.spec.ts
// runs unless it is in gate-parity.json's `specs` map with a reason. So the two
// questions this file asks about a spec are different from a static guard's:
//   • a listed spec must have a reason someone can act on, and the file must exist;
//   • a spec that is NOT listed is wired by discovery, so there is nothing to check.
// The "named in a package.json token" question no longer applies, which is why this
// does not call check() - its wired-by-token branch would fail every discovered spec.
{
  const listed = exceptions.specs ?? {};
  for (const [file, reason] of Object.entries(listed)) {
    if (typeof reason !== "string" || reason.trim().length < 20) {
      problems.push(`${file}: the exception needs a reason someone can act on`);
    }
    if (!fs.existsSync(path.join(ROOT, file))) {
      problems.push(`${file}: listed as not gating, but the file does not exist; delete the entry`);
    }
  }
  if (browserSpecs.length === 0) problems.push("browser specs: found no files at all, which means this check is blind");
}

if (problems.length) {
  for (const problem of problems) console.error(`::error title=Gate parity::${problem}`);
  console.error(`gate parity: ${problems.length} problem(s) across ${staticGuards.length} static guards and ${browserSpecs.length} browser specs`);
  process.exit(1);
}

const explained = Object.keys(exceptions.specs ?? {}).length + Object.keys(exceptions.scripts ?? {}).length;
console.log(
  `gate parity: ${staticGuards.length} static guards and ${browserSpecs.length} browser specs, ` +
    `${explained} listed as not gating with a reason`,
);
