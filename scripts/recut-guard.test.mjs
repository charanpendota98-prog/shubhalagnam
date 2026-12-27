/**
 * The red and green proofs for scripts/recut-guard.mjs.
 *
 * A guard that has only ever been seen to pass is a guard nobody has tested. So every
 * check here is proved in BOTH directions on a tree built for the purpose: a sound tree
 * passes, and a broken tree is caught and named. The broken trees are constructed, not
 * believed to be broken.
 *
 * Two of the proofs are of the guard's LIMITS, and they assert that the guard PASSES.
 * That is deliberate. A parse and type check cannot see two individually correct
 * changes that are wrong together at runtime, and if a later change ever made these
 * two fail, the guard would have started claiming more than it can know. The limit is
 * a test result here rather than a comment, so it fails loudly the day it stops being
 * true in the other direction.
 */

import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, mkdirSync, writeFileSync, rmSync } from "node:fs";
import { join } from "node:path";
import { tmpdir } from "node:os";
import { runChecks, verdict } from "./recut-guard.mjs";

const GUARD = new URL("./recut-guard.mjs", import.meta.url).pathname;

function tree(files) {
  const root = mkdtempSync(join(tmpdir(), "recut-guard-"));
  for (const [path, body] of Object.entries(files)) {
    const full = join(root, path);
    mkdirSync(join(full, ".."), { recursive: true });
    writeFileSync(full, body);
  }
  return root;
}

const SOUND = {
  "backend/ok.py": "def add(a, b):\n    return a + b\n",
  "frontend/tsconfig.json": JSON.stringify({ compilerOptions: { strict: true, noEmit: true, target: "es2022", module: "es2022", moduleResolution: "bundler" }, include: ["*.ts"] }),
  "frontend/good.ts": "export const n: number = 1;\n",
  "scripts/ok.mjs": "export const x = 1;\n",
};

function checks(root, opts = {}) {
  return runChecks({ root, project: "frontend", modules: opts.modules || [], ...opts });
}
const named = (results, name) => results.find((r) => r.name === name);

test("a sound tree passes every check, and the verdict is pass", () => {
  const root = tree(SOUND);
  try {
    const r = checks(root, { modules: [join(root, "scripts/ok.mjs")] });
    assert.equal(named(r, "python-parse").status, "pass");
    assert.equal(named(r, "typescript").status, "pass");
    assert.equal(named(r, "modules-parse").status, "pass");
    assert.equal(verdict(r).code, 0);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test("a Python file that does not parse is caught, and the file is named", () => {
  const root = tree({ ...SOUND, "backend/broken.py": "def f(:\n    return 1\n" });
  try {
    const r = checks(root);
    assert.equal(named(r, "python-parse").status, "caught");
    assert.match(named(r, "python-parse").detail, /broken\.py/);
    assert.equal(verdict(r).code, 1);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test("a type error is caught: the tree parses and still does not agree", () => {
  const root = tree({ ...SOUND, "frontend/bad.ts": "export const n: number = \"not a number\";\n" });
  try {
    const r = checks(root);
    assert.equal(named(r, "typescript").status, "caught");
    assert.match(named(r, "typescript").detail, /bad\.ts/);
    assert.equal(verdict(r).code, 1);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test("a changed .mjs that does not parse is caught, and only the broken one is named", () => {
  const root = tree({ ...SOUND, "scripts/broken.mjs": "export const = ;\n" });
  try {
    const r = checks(root, { modules: [join(root, "scripts/ok.mjs"), join(root, "scripts/broken.mjs")] });
    assert.equal(named(r, "modules-parse").status, "caught");
    assert.match(named(r, "modules-parse").detail, /broken\.mjs/);
    assert.doesNotMatch(named(r, "modules-parse").detail, /ok\.mjs:/);
    assert.equal(verdict(r).code, 1);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test("a project with dependencies but no node_modules is INCOMPLETE, never a pass", () => {
  // The real shape: a Next project whose tsconfig exists and whose node_modules does
  // not. tsc would report every import missing; reporting that as a red would be a
  // false accusation about the tree, and reporting it as green would be a false pass.
  const root = tree({ ...SOUND, "frontend/package.json": JSON.stringify({ name: "x", dependencies: { next: "15.0.0" } }) });
  try {
    const r = checks(root);
    assert.equal(named(r, "typescript").status, "cannot-run");
    assert.match(named(r, "typescript").detail, /node_modules is absent/);
    const v = verdict(r);
    assert.equal(v.code, 2);
    assert.equal(v.word, "incomplete");
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test("LIMIT, asserted: a Python rename without its call sites passes - the guard cannot see it", () => {
  // Two individually correct movements: the definition renamed, the caller untouched.
  // It parses, so compileall is happy, and the failure is a NameError at the call.
  // This is the gap the guard states in its own output. If this test ever fails
  // because the guard started catching it, the guard's stated limits are out of date.
  const root = tree({
    "backend/lib.py": "def renamed_helper():\n    return 1\n",
    "backend/caller.py": "from lib import helper\n\ndef use():\n    return helper()\n",
  });
  try {
    const r = checks(root);
    assert.equal(named(r, "python-parse").status, "pass", "compileall parses a name that does not resolve");
    assert.equal(verdict(r).code, 2, "no frontend in this tree, so the run is incomplete rather than green");
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test("LIMIT, asserted: two correct hunks at the same anchor merge clean into a tree that parses", () => {
  // The adjacent-line case that produced 3ed0461a: two branches each add a function at
  // the same anchor. git merges them with no conflict. The merged file defines the name
  // twice, parses, and the second definition silently wins. compileall cannot see it.
  const root = tree({
    "backend/a.py": "def first():\n    return 'a'\n\n\ndef shared():\n    return 'from a'\n",
    "backend/b.py": "def second():\n    return 'b'\n\n\ndef shared():\n    return 'from b'\n",
  });
  try {
    const r = checks(root);
    assert.equal(named(r, "python-parse").status, "pass", "a duplicate definition parses; only a call tells them apart");
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test("the CLI prints its limits above its results and exits with the verdict", () => {
  const root = tree({ ...SOUND });
  try {
    let out = "";
    let code = 0;
    try {
      out = execFileSync("node", [GUARD, "--root", root, "--project", "frontend"], { encoding: "utf8" });
    } catch (e) { out = e.stdout; code = e.status; }
    assert.equal(code, 0, out);
    assert.match(out, /a PARSE and TYPE check/);
    assert.match(out, /limit: It does not run anything/);
    assert.match(out, /verdict: PASS/);
    assert.ok(out.indexOf("limit:") < out.indexOf("ok   python-parse"), "the limits come before the results");
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test("the CLI exits 2 and says INCOMPLETE when a check cannot run", () => {
  const root = tree({ ...SOUND, "frontend/package.json": JSON.stringify({ dependencies: { next: "15.0.0" } }) });
  try {
    let out = "";
    let code = 0;
    try {
      out = execFileSync("node", [GUARD, "--root", root, "--project", "frontend"], { encoding: "utf8" });
    } catch (e) { out = e.stdout; code = e.status; }
    assert.equal(code, 2, out);
    assert.match(out, /NONE typescript/);
    assert.match(out, /verdict: INCOMPLETE/);
    assert.doesNotMatch(out, /verdict: PASS/);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test("a missing DECLARED dependency is cannot-run, not a red against the tree", () => {
  // The real incident, in miniature: a partial install makes a package's types vanish
  // and tsc reports implicit-any in every file that used them. Those errors are facts
  // about the checkout. Reporting them as CAUGHT would accuse a clean tree.
  const root = tree({
    ...SOUND,
    "frontend/package.json": JSON.stringify({ dependencies: { "html-to-image": "1.11.11" } }),
    // An install that ran and is incomplete: node_modules exists, the package does not.
    "frontend/node_modules/.keep": "",
    "frontend/uses.ts": "import { toPng } from \"html-to-image\";\nexport const f = toPng;\n",
  });
  try {
    const r = checks(root);
    assert.equal(named(r, "typescript").status, "cannot-run");
    assert.match(named(r, "typescript").detail, /html-to-image/);
    assert.equal(verdict(r).code, 2);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test("a missing UNDECLARED module is a real red: the tree imports something nothing provides", () => {
  const root = tree({
    ...SOUND,
    "frontend/package.json": JSON.stringify({ dependencies: { next: "15.0.0" } }),
    "frontend/node_modules/.keep": "",
    "frontend/uses.ts": "import { toPng } from \"not-a-dependency\";\nexport const f = toPng;\n",
  });
  try {
    const r = checks(root);
    assert.equal(named(r, "typescript").status, "caught", "the module is in neither package.json nor node_modules");
    assert.equal(verdict(r).code, 1);
  } finally { rmSync(root, { recursive: true, force: true }); }
});
