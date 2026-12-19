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
const scriptText = Object.values(pkg.scripts).join("\n");

// The scripts name their files as paths: "node --test scripts/foo.test.mjs", "tests/bar.spec.ts".
// Matching must be by that whole path, not by substring. `scriptText.includes("motion.spec.ts")`
// is true when the list contains "tests/hero-wedding-motion.spec.ts", so a substring test called
// tests/motion.spec.ts wired for as long as it was never wired - the exact class of defect this
// guard exists to catch, one level up from where it was looking.
const scriptTokens = new Set(
  scriptText
    .split(/\s+/)
    .map((token) => token.replace(/^["'`]+|["'`]+$/g, "").replace(/^\.\//, ""))
    .filter(Boolean),
);

let exceptions;
try {
  exceptions = JSON.parse(fs.readFileSync(path.join(ROOT, "scripts", "gate-parity.json"), "utf8"));
} catch (error) {
  console.error(`::error title=Gate parity::scripts/gate-parity.json is missing or unreadable: ${error.message}`);
  process.exit(1);
}

const problems = [];

function listing(dir, suffix) {
  const full = path.join(ROOT, dir);
  if (!fs.existsSync(full)) return [];
  return fs
    .readdirSync(full)
    .filter((name) => name.endsWith(suffix))
    .map((name) => `${dir}/${name}`)
    .sort();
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
      problems.push(`${file}: no package.json script runs it and it is not listed in gate-parity.json`);
    }
    if (isWired && isListed) {
      problems.push(`${file}: it is wired now, so the gate-parity.json entry must be deleted`);
    }
  }
  if (files.length === 0) problems.push(`${label}: found no files at all, which means this check is blind`);
}

const staticGuards = listing("scripts", ".test.mjs");
check(staticGuards, exceptions.scripts, (file) => scriptTokens.has(file), "static guards");

const browserSpecs = listing("tests", ".spec.ts");
check(browserSpecs, exceptions.specs, (file) => scriptTokens.has(file), "browser specs");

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
