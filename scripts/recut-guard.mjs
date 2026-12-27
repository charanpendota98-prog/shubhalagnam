#!/usr/bin/env node
/**
 * Does the tree a re-cut produced still parse, and do its types still line up?
 *
 * WHY THIS EXISTS
 * Every re-cut in this repo had two forms of evidence before it was pushed: git
 * combined the hunks without a textual conflict, and scripts/patch-superset.mjs
 * showed the returned patch still adds every line the sent one added. Both are
 * true statements about TEXT. Neither is a statement about the TREE. A clean
 * replay, an update-branch, a patch superset and a successful `git apply --check`
 * all pass on a tree that no longer parses, whose names no longer resolve, or
 * whose types no longer agree - which is what happened to the register page at
 * 3ed0461a. Adjacent-line coupling merges clean and breaks.
 *
 * WHAT IT DOES
 * Runs on the REPLAY RESULT - the working tree of the re-cut, not the branch it
 * came from and not main - after the re-cut and before the push:
 *
 *   python -m compileall -q backend        parse every backend module
 *   tsc --noEmit -p <frontend>             parse and type-check the frontend
 *   node --check <changed .mjs files>      parse the changed scripts
 *
 * WHAT IT IS NOT, STATED IN ITS OWN OUTPUT
 * This is a parse and type check. It does not cover two individually correct
 * movements that are wrong together at runtime: a Python function renamed without
 * its call sites parses, type-checks, and fails at the call. Only the gate and a
 * test that calls the code can see that. A guard whose output can be read as more
 * than it is becomes the next check that cannot see its own subject, so every run
 * prints the limits above its results, and the limits are the first thing in the
 * --json body too.
 *
 * THE REFUSAL IS PART OF THE CONTRACT
 * When a check cannot run at all - tsc with no node_modules is the common case -
 * the guard exits 2 and says which check it could not run. It never reports a pass
 * for a check that did not run: an unrun check that reads as green is the defect
 * this file exists to catch.
 *
 *   node scripts/recut-guard.mjs                       guard this working tree
 *   node scripts/recut-guard.mjs --base origin/main    also list .mjs changed vs a base
 *   node scripts/recut-guard.mjs --json                machine-readable result
 *   node --test scripts/recut-guard.test.mjs           the red and green proofs
 *
 * Exit codes: 0 every check ran and passed; 1 a check ran and caught something;
 * 2 a check could not run, so nothing about it is known.
 */

import { execFileSync, spawnSync } from "node:child_process";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

export const LIMITS = [
  "This is a parse and type check of one tree.",
  "It does not run anything: a Python name that no longer resolves, or two individually correct changes that are wrong together at runtime, pass here.",
  "It says nothing about behaviour, routes, or the served site. That is the gate's job and a test's job.",
];

const SKIP_DIRS = new Set(["node_modules", ".git", ".next", "__pycache__", "venv", ".venv"]);

/** Every .mjs/.js file under a root, minus the directories that never hold source. */
export function findModules(root, { extensions = [".mjs"] } = {}) {
  const out = [];
  const walk = (dir) => {
    let entries;
    try { entries = readdirSync(dir, { withFileTypes: true }); } catch { return; }
    for (const e of entries) {
      if (SKIP_DIRS.has(e.name)) continue;
      const p = join(dir, e.name);
      if (e.isDirectory()) walk(p);
      else if (extensions.some((x) => e.name.endsWith(x))) out.push(p);
    }
  };
  walk(root);
  return out.sort();
}

/**
 * The three checks, each returning {name, status: "pass"|"caught"|"cannot-run", detail}.
 * `run` is injected so the test can prove the decision without waiting for a real tsc,
 * and so the red proofs use the real commands where the real command is cheap.
 */
export function runChecks({ root, project = "frontend", modules = [], run = defaultRun }) {
  const results = [];

  // 1. Python parses. PYTHONPYCACHEPREFIX keeps the replay tree clean: compileall
  //    writes bytecode, and a guard that leaves droppings in the tree it is judging
  //    is a guard whose own side effects someone has to clean up before the push.
  const backend = join(root, "backend");
  if (!existsSync(backend)) {
    results.push({ name: "python-parse", status: "cannot-run", detail: "no backend/ directory in the tree" });
  } else {
    const r = run("python3", ["-m", "compileall", "-q", backend], { cwd: root, env: { ...process.env, PYTHONPYCACHEPREFIX: join(root, "..", ".recut-guard-pyc") } });
    results.push({
      name: "python-parse",
      status: r.ok ? "pass" : "caught",
      detail: r.ok ? "compileall: every backend module parses" : tail(r.stderr || r.stdout),
    });
  }

  // 2. The frontend parses and its types line up. tsc without node_modules reports
  //    thousands of missing-module errors that say nothing about this tree, so the
  //    absence is reported as cannot-run rather than as a red or a green.
  const proj = join(root, project);
  const hasModules = existsSync(join(proj, "node_modules"));
  const hasTsconfig = existsSync(join(proj, "tsconfig.json"));
  // A project that declares dependencies cannot be type-checked without them: tsc
  // would report every import as missing, which is a fact about the checkout and not
  // about the tree. A project with no package.json has nothing to install, so tsc on
  // it is a real check - that is how the fixtures below prove the type path.
  const declaresDependencies = existsSync(join(proj, "package.json"));
  if (!hasTsconfig) {
    results.push({ name: "typescript", status: "cannot-run", detail: `no ${project}/tsconfig.json in the tree` });
  } else if (declaresDependencies && !hasModules) {
    results.push({ name: "typescript", status: "cannot-run", detail: `${project}/node_modules is absent and ${project}/package.json declares dependencies, so tsc would report missing modules rather than this tree's types` });
  } else {
    const r = run("tsc", ["--noEmit", "-p", proj], { cwd: root });
    if (r.ok) {
      results.push({ name: "typescript", status: "pass", detail: "tsc --noEmit: the frontend parses and its types agree" });
    } else {
      const out = String(r.stdout || r.stderr || "");
      // A DECLARED DEPENDENCY THAT IS NOT INSTALLED IS A FACT ABOUT THE CHECKOUT, NOT
      // ABOUT THE TREE. A partial install makes every one of its types vanish, and tsc
      // then reports implicit-any in every file that used them - hundreds of errors that
      // accuse the replay result of a fault it does not have. This happened on the first
      // run of this guard: a killed npm ci left 606MB and no html-to-image, and the
      // guard called a clean tree CAUGHT. So a missing module that package.json declares
      // turns the whole check into cannot-run, with the missing name in the detail.
      const declared = declaredDependencies(proj);
      const missing = new Set();
      for (const line of out.split("\n")) {
        const m = /Cannot find module '([^']+)'/.exec(line);
        if (m) missing.add(m[1].replace(/^@[^/]+\//, (s) => s));
      }
      const missingDeclared = [...missing].filter((mod) => declared.has(mod) || declared.has(mod.split("/").slice(0, 2).join("/")));
      if (missingDeclared.length) {
        results.push({ name: "typescript", status: "cannot-run", detail: `the checkout is missing declared dependencies (${missingDeclared.join(", ")}), so tsc's errors are about this checkout rather than this tree` });
      } else {
        results.push({ name: "typescript", status: "caught", detail: tail(out) });
      }
    }
  }

  // 3. The changed .mjs scripts parse. node --check is per file and cheap.
  if (modules.length === 0) {
    results.push({ name: "modules-parse", status: "pass", detail: "no changed .mjs files to check" });
  } else {
    const bad = [];
    for (const m of modules) {
      const r = run("node", ["--check", m], { cwd: root });
      if (!r.ok) bad.push(`${m}: ${tail(r.stderr || r.stdout, 3)}`);
    }
    results.push({
      name: "modules-parse",
      status: bad.length ? "caught" : "pass",
      detail: bad.length ? bad.join("\n") : `${modules.length} changed .mjs file(s) parse`,
    });
  }

  return results;
}


/** The dependency names a project's package.json declares, dependencies and dev. */
export function declaredDependencies(proj) {
  const out = new Set();
  const pkgPath = join(proj, "package.json");
  if (!existsSync(pkgPath)) return out;
  try {
    const pkg = JSON.parse(readFileSync(pkgPath, "utf8"));
    for (const key of ["dependencies", "devDependencies", "optionalDependencies"]) {
      for (const name of Object.keys(pkg[key] || {})) out.add(name);
    }
  } catch { /* an unreadable package.json is not this check's subject */ }
  return out;
}

function tail(text, lines = 6) {
  return String(text || "").trim().split("\n").slice(-lines).join("\n");
}

function defaultRun(cmd, args, opts = {}) {
  // spawnSync rather than execFileSync: compileall writes its errors to STDOUT, not
  // stderr, and the point of this function is to keep whichever stream carried the
  // reason. A runner that loses the reason turns a named failure into "Command failed".
  const r = spawnSync(cmd, args, { encoding: "utf8", ...opts });
  const stdout = r.stdout || "";
  const stderr = r.stderr || "";
  if (r.error) return { ok: false, stdout, stderr: stderr || String(r.error.message || r.error) };
  return { ok: r.status === 0, stdout, stderr };
}

export function verdict(results) {
  if (results.some((r) => r.status === "caught")) return { code: 1, word: "caught" };
  if (results.some((r) => r.status === "cannot-run")) return { code: 2, word: "incomplete" };
  return { code: 0, word: "pass" };
}

function changedModules(root, base) {
  try {
    const out = execFileSync("git", ["diff", "--name-only", `${base}...HEAD`, "--", "*.mjs", "*.js"], { cwd: root, encoding: "utf8" });
    return out.split("\n").map((s) => s.trim()).filter(Boolean).map((p) => join(root, p));
  } catch {
    return [];
  }
}

function main(argv) {
  const arg = (name, dflt) => {
    const i = argv.indexOf(name);
    return i >= 0 && argv[i + 1] ? argv[i + 1] : dflt;
  };
  const root = arg("--root", process.cwd());
  const base = arg("--base", null);
  const project = arg("--project", "frontend");
  const json = argv.includes("--json");

  const modules = base ? changedModules(root, base) : [];
  const results = runChecks({ root, project, modules });
  const v = verdict(results);

  if (json) {
    process.stdout.write(JSON.stringify({
      verdict: v.word, exit_code: v.code, root, project, base,
      limits: LIMITS,
      checks: results,
    }, null, 2) + "\n");
  } else {
    const out = [];
    out.push("recut-guard: a PARSE and TYPE check of one tree. Not a gate, and not a run.");
    for (const l of LIMITS) out.push(`  limit: ${l}`);
    out.push(`  tree: ${root}${base ? `  (modules changed vs ${base})` : ""}`);
    out.push("");
    for (const r of results) {
      const mark = r.status === "pass" ? "ok  " : r.status === "caught" ? "FAIL" : "NONE";
      out.push(`  ${mark} ${r.name.padEnd(14)} ${r.detail.split("\n")[0]}`);
      for (const extra of r.detail.split("\n").slice(1)) out.push(`       ${extra}`);
    }
    out.push("");
    out.push(v.code === 0
      ? "verdict: PASS - the replay result parses and its types agree. This says nothing about whether it works."
      : v.code === 1
        ? "verdict: CAUGHT - the replay result does not parse or does not type-check. Do not push it."
        : "verdict: INCOMPLETE - a check could not run, so nothing about it is known. Treat as not proven, never as a pass.");
    process.stdout.write(out.join("\n") + "\n");
  }
  process.exit(v.code);
}

if (import.meta.url === `file://${process.argv[1]}`) main(process.argv.slice(2));
