/**
 * The copy-string sweep has to be trustworthy, or it gets switched off.
 *
 * It exists because a copy patch twice left a suite pinning the wording it removed.
 * These tests build a throwaway repository and prove the two things that decide
 * whether anyone keeps running it: it goes red when a test still expects the old
 * string, and it stays quiet about strings the change never touched. The second half
 * is the one that matters - the first version of the tool reported 45 pins when the
 * truth was zero, almost all of them a common word that appeared on a changed line.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const SCRIPT = path.resolve(import.meta.dirname, "..", "..", "scripts", "copy-string-sweep.py");
const OLD = "FREE లో ఇచ్చేది:";
const NEW = "ఉచితంగా లభించేది:";
const UNTOUCHED = "ప్రొఫైల్ ఫోటో";

function git(cwd, ...args) {
  const run = spawnSync("git", args, { cwd, encoding: "utf8" });
  assert.equal(run.status, 0, `git ${args.join(" ")} failed: ${run.stderr}`);
  return run.stdout.trim();
}

function repoWithCopyChange({ pin }) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "copy-sweep-"));
  git(dir, "init", "-q");
  git(dir, "config", "user.email", "sweep@test.invalid");
  git(dir, "config", "user.name", "Copy Sweep");
  fs.mkdirSync(path.join(dir, "backend", "tests"), { recursive: true });
  // The base has the old wording and a common word that the change will not touch.
  // Two literals on one line, the way real copy sits: one is replaced, the one beside
  // it is not. That is the case the filter has to get right, and it is the case the
  // first version of the tool got wrong on 45 real strings.
  fs.writeFileSync(path.join(dir, "backend", "page.py"), `HEADING = "${OLD}" + "${UNTOUCHED}"\n`);
  fs.writeFileSync(path.join(dir, "backend", "tests", "test_page.py"), `assert "${UNTOUCHED}" in page\n`);
  git(dir, "add", "-A");
  git(dir, "commit", "-qm", "base");
  const base = git(dir, "rev-parse", "HEAD");
  // The change improves the wording and leaves the common word alone.
  fs.writeFileSync(path.join(dir, "backend", "page.py"), `HEADING = "${NEW}" + "${UNTOUCHED}"\n`);
  git(dir, "add", "-A");
  git(dir, "commit", "-qm", "copy change");
  if (pin) {
    fs.writeFileSync(path.join(dir, "backend", "tests", "test_page.py"), `assert "${OLD}" in page\n`);
  }
  return { dir, base };
}

function sweep(dir, base, explicitFiles = true) {
  const args = [SCRIPT, "--base", base];
  if (explicitFiles) args.push("--files", "backend/page.py");
  return spawnSync("python3", args, { cwd: dir, encoding: "utf8" });
}

test("a suite still expecting the removed wording fails the sweep", () => {
  const { dir, base } = repoWithCopyChange({ pin: true });
  const run = sweep(dir, base);
  assert.equal(run.status, 1, run.stdout + run.stderr);
  assert.match(run.stdout, /PINNED/);
  assert.match(run.stdout, /1 pin/);
  // The same result without being told which files changed: the default list has to
  // find them, including work that is not committed yet.
  const discovered = sweep(dir, base, false);
  assert.equal(discovered.status, 1, discovered.stdout + discovered.stderr);
  assert.match(discovered.stdout, /1 pin/);
});

test("an updated suite passes, and untouched words are never reported", () => {
  const { dir, base } = repoWithCopyChange({ pin: false });
  const run = sweep(dir, base);
  assert.equal(run.status, 0, run.stdout + run.stderr);
  assert.match(run.stdout, /0 pin/);
  // The false-positive filter: a word that was on a changed line but is still in the
  // file must not be reported as removed, however often a suite mentions it.
  assert.doesNotMatch(run.stdout, /ప్రొఫైల్/);
});

test("no resolvable base skips loudly instead of pretending to pass", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "copy-sweep-empty-"));
  git(dir, "init", "-q");
  const run = spawnSync("python3", [SCRIPT], { cwd: dir, encoding: "utf8" });
  assert.equal(run.status, 0, run.stdout + run.stderr);
  assert.match(run.stdout, /SKIPPED/);
});
