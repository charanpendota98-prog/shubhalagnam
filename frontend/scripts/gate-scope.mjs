/**
 * Gate scope: which changed files a browser test can actually cover.
 *
 * The gate-completeness job uses this to decide whether a PR that skipped the
 * browser shards should fail. The rule it encodes: a file that renders belongs
 * under test; a file that runs at build time does not.
 *
 * Exemptions are declared, with a reason each, in gate-scope.json next to this
 * script. A silent skip is the thing this whole check exists to kill, so an
 * exemption has to be written down and reviewed in the diff like any other
 * decision.
 *
 * Usage:
 *   node scripts/gate-scope.mjs --files a.tsx b.mjs     # prints a report
 *   git diff --name-only BASE...HEAD | node scripts/gate-scope.mjs --stdin
 * Exit codes: 0 nothing covered, 1 covered files present, 2 bad input.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const scopeFile = path.join(here, "gate-scope.json");

const args = process.argv.slice(2);
let files = [];
if (args.includes("--stdin")) {
  files = fs.readFileSync(0, "utf8").split("\n");
} else {
  const at = args.indexOf("--files");
  files = at >= 0 ? args.slice(at + 1) : [];
}
files = files.map((f) => f.trim()).filter(Boolean);

if (!files.length) {
  console.error("no file list supplied; pass --files ... or pipe with --stdin");
  process.exit(2);
}

let scope;
try {
  scope = JSON.parse(fs.readFileSync(scopeFile, "utf8"));
} catch (error) {
  console.error(`::error title=Gate scope::${path.basename(scopeFile)} is missing or unreadable: ${error.message}`);
  process.exit(2);
}

const covered = scope.covered ?? [];
const exempt = scope.exempt ?? [];

for (const rule of exempt) {
  if (!rule.pattern || !rule.reason) {
    console.error(`::error title=Gate scope::every exemption needs a pattern and a reason: ${JSON.stringify(rule)}`);
    process.exit(2);
  }
}

function matches(file, pattern) {
  // Only the two forms the file uses: a directory prefix ("frontend/scripts/")
  // and a suffix ("*.mjs"). Anything fancier belongs in a code change with tests.
  if (pattern.endsWith("/")) return file.startsWith(pattern);
  if (pattern.startsWith("*.")) return file.endsWith(pattern.slice(1));
  return file === pattern;
}

const report = { covered: [], exempt: [], outside: [] };

for (const file of files) {
  if (!file.startsWith("frontend/")) {
    report.outside.push(file);
    continue;
  }
  const exemption = exempt.find((rule) => matches(file, rule.pattern));
  if (exemption) {
    report.exempt.push({ file, reason: exemption.reason });
    continue;
  }
  const isCovered = covered.some((pattern) => matches(file, pattern));
  if (isCovered) report.covered.push(file);
  else {
    // A frontend file that is neither declared covered nor declared exempt is a
    // gap in the declaration, not a pass. Fail loudly rather than guess.
    console.error(`::error title=Gate scope::${file} is frontend but is neither covered nor exempt; declare it in gate-scope.json`);
    process.exit(2);
  }
}

for (const entry of report.exempt) {
  console.log(`exempt: ${entry.file} - ${entry.reason}`);
}
for (const file of report.covered) {
  console.log(`covered: ${file}`);
}

if (!report.covered.length) {
  console.log(`no covered files in ${files.length} changed path(s); the browser gate is not required`);
  process.exit(0);
}

console.log(`::error title=Gate completeness::${report.covered.length} changed file(s) render and need the browser gate: ${report.covered.slice(0, 10).join(", ")}`);
process.exit(1);
