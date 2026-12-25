/**
 * Red proof for scripts/created-path-collision.mjs.
 *
 * Two branches create the same path -> the script must refuse and name it. Two branches
 * create different paths -> it must pass. And a base that does not resolve must exit 2
 * rather than 0, because a check that cannot run must not read as a check that passed.
 *
 * The repository is built in a temporary directory with real git rather than mocked: the
 * thing under test is a git query, and a mock would prove the mock.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const script = path.join(here, "created-path-collision.mjs");

function sh(cwd, cmd, args) {
  return execFileSync(cmd, args, { cwd, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });
}

function makeRepo() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "created-path-"));
  sh(dir, "git", ["init", "-q", "-b", "main"]);
  sh(dir, "git", ["config", "user.email", "test@example.invalid"]);
  sh(dir, "git", ["config", "user.name", "test"]);
  fs.writeFileSync(path.join(dir, "README.md"), "base\n");
  sh(dir, "git", ["add", "-A"]);
  sh(dir, "git", ["commit", "-qm", "base"]);
  return dir;
}

function branchWith(dir, name, files) {
  sh(dir, "git", ["checkout", "-q", "-b", name, "main"]);
  for (const [rel, body] of Object.entries(files)) {
    const full = path.join(dir, rel);
    fs.mkdirSync(path.dirname(full), { recursive: true });
    fs.writeFileSync(full, body);
  }
  sh(dir, "git", ["add", "-A"]);
  sh(dir, "git", ["commit", "-qm", name]);
  sh(dir, "git", ["checkout", "-q", "main"]);
}

function run(dir, args) {
  try {
    const stdout = sh(dir, process.execPath, [script, ...args]);
    return { code: 0, stdout };
  } catch (err) {
    return { code: err.status ?? 1, stdout: `${err.stdout ?? ""}${err.stderr ?? ""}` };
  }
}

test("two branches creating the same path are refused, and the path is named", () => {
  const dir = makeRepo();
  branchWith(dir, "one", { "docs/term.json": "{}\n" });
  branchWith(dir, "two", { "docs/term.json": "{}\n" });
  const r = run(dir, ["--base", "main", "--head", "one", "--other", "two"]);
  assert.equal(r.code, 1, "a shared created path must be a failure");
  assert.match(r.stdout, /docs\/term\.json/);
  assert.match(r.stdout, /also created by two/);
});

test("two branches creating different paths pass", () => {
  const dir = makeRepo();
  branchWith(dir, "one", { "docs/a.json": "{}\n" });
  branchWith(dir, "two", { "docs/b.json": "{}\n" });
  const r = run(dir, ["--base", "main", "--head", "one", "--other", "two"]);
  assert.equal(r.code, 0, "different created paths are not a collision");
  assert.match(r.stdout, /no path is created by two branches/);
});

test("an edit to a path that already exists on the base is not a collision", () => {
  const dir = makeRepo();
  branchWith(dir, "one", { "README.md": "one\n" });
  branchWith(dir, "two", { "README.md": "two\n" });
  const r = run(dir, ["--base", "main", "--head", "one", "--other", "two"]);
  assert.equal(r.code, 0, "both branches editing one file is normal and resolvable, not a created-path collision");
});

test("a branch that shares no history with the base is compared, not refused", () => {
  // The regression this covers: a two-dot comparison needs no merge base, so an unrelated
  // branch is readable. With three dots this exact case exited 2 and, because the step reads
  // every open pull request's branch, it failed every pull request in the repository.
  const dir = makeRepo();
  branchWith(dir, "one", { "docs/a.json": "{}\n" });
  sh(dir, "git", ["checkout", "-q", "--orphan", "orphan"]);
  sh(dir, "git", ["rm", "-rq", "--cached", "."]);
  fs.rmSync(path.join(dir, "README.md"), { force: true });
  fs.writeFileSync(path.join(dir, "orphan-only.json"), "{}\n");
  sh(dir, "git", ["add", "-A"]);
  sh(dir, "git", ["commit", "-qm", "orphan"]);
  sh(dir, "git", ["checkout", "-q", "main"]);
  const r = run(dir, ["--base", "main", "--head", "one", "--other", "orphan"]);
  assert.equal(r.code, 0, "a branch with no merge base must still be compared rather than refused");
  assert.match(r.stdout, /orphan/);
});

test("a base that does not resolve exits 2, never 0", () => {
  const dir = makeRepo();
  branchWith(dir, "one", { "docs/a.json": "{}\n" });
  const r = run(dir, ["--base", "no-such-base", "--head", "one", "--other", "one"]);
  assert.equal(r.code, 2, "a check that cannot run must not read as a check that passed");
  assert.match(r.stdout, /cannot diff/);
});
