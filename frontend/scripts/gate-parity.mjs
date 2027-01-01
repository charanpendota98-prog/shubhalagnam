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
import { analyseShell } from "./parity-interpreter-sites.mjs";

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
      // Same wrong-repair shape as the specs block below: "the file does not exist" reads as an
      // instruction to delete a declaration whose only fault is a missing prefix. Name the form.
      problems.push(
        `${file}: no file exists at ${file} under frontend/, so this declaration proves nothing. ` +
          "A declaration is the file's path relative to frontend/, scripts/<name>.test.mjs; " +
          "delete the entry only if the file itself is gone",
      );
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
      // The form is the spec's path relative to frontend/, because the path is what proves the file
      // exists; a bare name cannot, without a search. Saying only "the file does not exist" sends the
      // author to delete a declaration whose only fault is a missing prefix, so name the form here.
      problems.push(
        `${file}: no file exists at ${file} under frontend/, so this declaration proves nothing. ` +
          "A declaration is the spec's path relative to frontend/, tests/<name>.spec.ts; " +
          "delete the entry only if the spec itself is gone",
      );
    }
  }
  if (browserSpecs.length === 0) problems.push("browser specs: found no files at all, which means this check is blind");
}

/* ------------------------------------------------------------------ *
 * Guard scripts, not just tests
 *
 * The check above asks whether a TEST is executed. That is half the question:
 * frontend/scripts/copy-pins-gate.mjs and scripts/copy-string-sweep.py were both
 * executed by their own tests and by nothing else, so a green gate proved the
 * guard's test passed, over a scan that never ran on the product. Twice over:
 * the test was wired, the guard was not, and the report said nothing.
 *
 * So every non-test script under the guard directories is now accounted for, by
 * the same three-way rule: something the gate runs executes it, or it is listed
 * here with a reason someone can act on, or this check fails. A listed guard that
 * has since been wired fails too, so the list cannot outlive its own entries.
 *
 * "Executes it" is deliberately literal: the path is named in a command a gate
 * runs - a package.json script reachable from a gate root, or a `run:` block in a
 * workflow - or it is named in the text of a guard that is itself executed, which
 * is how scripts/copy-pins-gate.mjs carries scripts/copy-string-sweep.py.
 * A test importing a guard does NOT count. That is the illusion, not the fix.
 * ------------------------------------------------------------------ */
const REPO = path.resolve(ROOT, "..");
const posix = path.posix;

function listingRepo(dir, match) {
  const full = path.join(REPO, dir);
  if (!fs.existsSync(full)) return [];
  const out = [];
  const walk = (absolute, relative) => {
    for (const entry of fs.readdirSync(absolute, { withFileTypes: true })) {
      if (entry.name === "node_modules" || entry.name === ".git") continue;
      const nextAbsolute = path.join(absolute, entry.name);
      const nextRelative = `${relative}/${entry.name}`;
      if (entry.isDirectory()) walk(nextAbsolute, nextRelative);
      else if (match(entry.name)) out.push(nextRelative);
    }
  };
  walk(full, dir);
  return out.sort();
}

const GUARD_DIRS = [
  ["scripts", (name) => /\.(mjs|js|cjs|py|sh)$/.test(name) && !isTestLike(name)],
  ["frontend/scripts", (name) => /\.(mjs|js|cjs)$/.test(name) && !isTestLike(name)],
  ["backend/scripts", (name) => name.endsWith(".py")],
  ["deploy", (name) => name.endsWith(".sh")],
  ["ops", (name) => /\.(mjs|py|sh)$/.test(name)],
];
const guardFiles = GUARD_DIRS.flatMap(([dir, match]) => listingRepo(dir, match));

// Tokens that name a script, normalised to a repository-relative path. A package.json
// script runs with frontend/ as its working directory, so "scripts/x.mjs" there is
// frontend/scripts/x.mjs, and "../scripts/x.py" is scripts/x.py.
function scriptTokens(text, base) {
  const out = new Set();
  for (const raw of text.split(/[\s"'`()|;&,]+/)) {
    let token = raw.replace(/^\.\//, "");
    if (!token || token.startsWith("-")) continue;
    if (!/\.(mjs|js|cjs|py|sh)$/.test(token)) continue;
    const joined = posix.normalize(base ? posix.join(base, token) : token);
    // A workflow step runs with the job's working-directory, which is frontend/ for the
    // frontend job: "node scripts/pricing-browser.mjs" there is frontend/scripts/... .
    // Resolve by existence rather than by parsing defaults, so the check does not need
    // to model every job's cwd to be right.
    if (!fs.existsSync(path.join(REPO, joined)) && fs.existsSync(path.join(REPO, "frontend", joined))) {
      out.add(posix.join("frontend", joined));
    } else {
      out.add(joined);
    }
  }
  return out;
}

const commandTokens = new Set();
const elsewhereTokens = new Set();
for (const key of reachable) for (const token of scriptTokens(S[key], "frontend")) commandTokens.add(token);

for (const workflow of listingRepo(".github/workflows", (name) => name.endsWith(".yml"))) {
  const workflowText = fs.readFileSync(path.join(REPO, workflow), "utf8");
  // The gate is the workflow that carries the gate-completeness job. Everything else -
  // the nightly, the report-only triage - runs things too, and a guard that runs there
  // and not in the gate is still a guard the merge does not wait for. So its tokens are
  // collected separately and the message says which it is.
  const isGate = workflowText.includes("gate-completeness");
  const lines = workflowText.split("\n");
  let block = null;
  for (const line of lines) {
    const run = line.match(/^\s*run:\s*(.*)$/);
    if (run) {
      block = [run[1]];
      continue;
    }
    if (block) {
      if (/^\s*#/.test(line)) continue;
      if (line.trim() === "" || /^\s+\S/.test(line)) { block.push(line); continue; }
      block = null;
    }
  }
  // A second pass with the blocks collected, so a `run:` line is not lost to the
  // line that ends it.
  const collected = [];
  let current = null;
  for (const line of lines) {
    const run = line.match(/^\s*run:\s*(.*)$/);
    if (run) {
      if (current) collected.push(current.join("\n"));
      current = [run[1]];
      continue;
    }
    if (current && (/^\s*#/.test(line) || line.trim() === "" || /^\s+\S/.test(line))) current.push(line);
    else if (current) { collected.push(current.join("\n")); current = null; }
  }
  if (current) collected.push(current.join("\n"));

  for (const text of collected) {
    const cleaned = text
      .split("\n")
      .filter((line) => !/^\s*#/.test(line))
      .join("\n");
    for (const token of scriptTokens(cleaned, "")) (isGate ? commandTokens : elsewhereTokens).add(token);
    // `npm run <key>` in a workflow means that script's own command line, run from frontend/.
    for (const match of cleaned.matchAll(/npm run ([\w:-]+)/g)) {
      if (S[match[1]]) for (const token of scriptTokens(S[match[1]], "frontend")) commandTokens.add(token);
    }
  }
}

// Comments are stripped before asking whether one guard names another. Without
// this, a docstring that MENTIONS a guard marks that guard as carried by it: this
// file's own header names copy-pins-gate.mjs, which made the check blind to the
// one guard it was written for. A guard is carried when the code runs it.
//
// "Runs it" is decided by scripts/parity-interpreter-sites.mjs, which classifies every interpreter
// call in a shell guard. That module exists because this one used to look for the guard's file name
// after an interpreter, so a call through a variable (bash "$SCRIPT", with SCRIPT set above) was
// invisible and the guard under it was reported as executed by no gate. Resolution now follows the
// variable to its assignment in the same file, which is the same execution and does not need the
// code rewritten to be seen.
const rawText = (file) => {
  try {
    return fs.readFileSync(path.join(REPO, file), "utf8");
  } catch {
    return "";
  }
};
const shellAnalysis = new Map();
const analysisOf = (file) => {
  if (!shellAnalysis.has(file)) {
    shellAnalysis.set(file, analyseShell(file, rawText(file), { exists: (candidate) => fs.existsSync(path.join(REPO, candidate)) }));
  }
  return shellAnalysis.get(file);
};
const pathsRunBy = (file) => new Set(analysisOf(file).sites.filter((site) => site.outcome === "seen").map((site) => site.path));

const withoutComments = (text) =>
  text
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .split("\n")
    .filter((line) => !/^\s*(\/\/|#)/.test(line))
    .join("\n");

const executedGuards = new Set();
const guardText = new Map();
for (const file of guardFiles) {
  try {
    guardText.set(file, withoutComments(fs.readFileSync(path.join(REPO, file), "utf8")));
  } catch {
    guardText.set(file, "");
  }
}
let grew = true;
while (grew) {
  grew = false;
  for (const file of guardFiles) {
    if (executedGuards.has(file)) continue;
    if (commandTokens.has(file)) {
      executedGuards.add(file);
      grew = true;
      continue;
    }
    // Run by a guard that is itself executed: the wrapper carries the scan.
    //
    // This used to be a substring test - "the name appears anywhere in the text" - and that
    // counted a filename inside a printf fixture as coverage. On 2026-12-23 the backup script's
    // self-test writes `printf ... > "$root/x/hbin/mv-flip.sh"`, so mv-flip.sh, mv-restore.sh and
    // three others were reported as executed when nothing ran them. A coverage counter that
    // inflates is worse than one that misses: it removes the entry that would have said so.
    // Now the name has to appear where a shell would run it: after an interpreter, after
    // source/exec, or as a command of its own. A string, an echo or a redirection target does not
    // count, which is the point.
    const base = posix.basename(file);
    for (const running of executedGuards) {
      // A shell guard must RUN the file to cover it: printf, echo and redirection targets are
      // exactly how a filename ends up in a script without ever being executed. A JS or Python
      // guard keeps the looser mention test, because those build the path in a string and hand it
      // to spawn/exec one line later, and following that needs dataflow, not a regex.
      const covers = /\.(sh|bash)$/.test(running)
        ? pathsRunBy(running).has(file)
        : (guardText.get(running) ?? "").includes(base);
      if (covers) {
        executedGuards.add(file);
        grew = true;
        break;
      }
    }
  }
}

{
  const listed = exceptions.guards ?? {};
  for (const [file, reason] of Object.entries(listed)) {
    if (typeof reason !== "string" || reason.trim().length < 20) {
      problems.push(`${file}: the guards entry needs a reason someone can act on`);
    }
    if (!fs.existsSync(path.join(REPO, file))) {
      // This table is repository-relative, not frontend-relative like the two above, so the form it
      // expects is a different prefix. Saying only "the file does not exist" invites deleting a
      // declaration whose only fault is the wrong root, so name the form.
      problems.push(
        `${file}: no file exists at ${file} in the repository, so this declaration proves nothing. ` +
          "A guards entry is the guard's path from the repository root, such as frontend/scripts/<name>.mjs " +
          "or deploy/<name>.sh; delete the entry only if the guard itself is gone",
      );
    }
  }
  for (const file of guardFiles) {
    const isExecuted = executedGuards.has(file);
    const isListed = Object.prototype.hasOwnProperty.call(listed, file);
    if (!isExecuted && !isListed) {
      problems.push(
        elsewhereTokens.has(file)
          ? `${file}: a workflow runs it, but no merge gate does - list it in gate-parity.json with that reason, so the next reader knows a merge does not wait for it`
          : `${file}: no gate executes it - not a reachable package.json script, not a gate run block, not an executed guard - so its test proves its functions work and nothing proves it ran`,
      );
    }
    if (isExecuted && isListed) {
      problems.push(`${file}: a gate executes it now, so the gate-parity.json guards entry must be deleted`);
    }
  }
  if (guardFiles.length === 0) problems.push("guard scripts: found no files at all, which means this check is blind");
}


/* ------------------------------------------------------------------ *
 * Every interpreter call in an executed shell guard, classified
 *
 * Coverage above asks whether a guard runs the file it is meant to cover. This asks the wider
 * question about every call a gate actually executes: is the thing it runs a file in this
 * repository that the scan can name, or is it dynamic and covered by a rule whose conditions hold?
 * A dynamic call that no rule covers is NOT PROVEN and fails, naming the file and the line. There
 * is no flag, no skip and no gate-parity.json entry for it: the way past it is to resolve the target
 * in the file, or to state a rule about a class of call and check its conditions.
 * ------------------------------------------------------------------ */
{
  const allowed = [];
  const outOfScope = [];
  for (const file of [...executedGuards].sort()) {
    if (!/\.(sh|bash)$/.test(file)) continue;
    for (const site of analysisOf(file).sites) {
      if (site.outcome === "allowed") allowed.push(site);
      else if (site.outcome === "out-of-scope") outOfScope.push(site);
      else if (site.outcome === "not-proven") {
        problems.push(
          `${file}:${site.line}: NOT PROVEN - "${site.interpreter} ${site.target}" is not a repository file the scan can name, and no rule holds: ${site.why}. ` +
            "Resolve the target in the file, or state a rule about this class of call in scripts/parity-interpreter-sites.mjs and check its conditions there",
        );
      }
    }
  }
  // Printed on every run, green or red. A rule that lets a call through is named at the call with
  // the evidence that its conditions hold, because a rule that was true when written can quietly
  // stop being true. The out-of-scope count is printed for the same reason: a bucket that grows
  // without anyone seeing the number is how a fourth outcome becomes a hole.
  for (const site of allowed) {
    // One line per allowed call: the rule in its own words, the site, and the evidence that the
    // rule's conditions hold there. A paragraph per site is how a reader learns to skip the output.
    console.log(`gate parity: allowed by "${site.rule.name}" - ${site.file}:${site.line} ${site.interpreter} ${site.target} - ${site.why}`);
  }
  if (outOfScope.length) {
    const byReason = new Map();
    for (const site of outOfScope) {
      const key = site.why.replace(/\(.*\)$/, "").trim();
      byReason.set(key, (byReason.get(key) ?? 0) + 1);
    }
    console.log(
      `gate parity: ${outOfScope.length} interpreter call(s) out of scope, none of which can be a repository guard - ` +
        [...byReason.entries()].map(([why, count]) => `${count} ${why}`).join("; "),
    );
  }
  console.log(
    `gate parity: ${allowed.length} interpreter call(s) allowed by ${new Set(allowed.map((site) => site.rule.id)).size} rule(s), ` +
      `${outOfScope.length} out of scope, ${[...executedGuards].filter((file) => /\.(sh|bash)$/.test(file)).reduce((total, file) => total + analysisOf(file).sites.filter((site) => site.outcome === "seen").length, 0)} resolved to a repository path`,
  );
}

if (problems.length) {
  for (const problem of problems) console.error(`::error title=Gate parity::${problem}`);
  console.error(`gate parity: ${problems.length} problem(s) across ${staticGuards.length} static guards and ${browserSpecs.length} browser specs`);
  process.exit(1);
}

const explained = Object.keys(exceptions.specs ?? {}).length + Object.keys(exceptions.scripts ?? {}).length;
console.log(
  `gate parity: ${staticGuards.length} static test files, ${browserSpecs.length} browser specs and ` +
    `${guardFiles.length} guard scripts; ${executedGuards.size} of those guards are executed by a gate, ` +
    `${explained} test files and ${Object.keys(exceptions.guards ?? {}).length} guards listed with a reason`,
);
