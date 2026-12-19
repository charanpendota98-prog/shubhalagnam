import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const GATE = path.resolve(import.meta.dirname, "copy-pins-gate.mjs");

function git(cwd, ...args) {
  const run = spawnSync("git", args, { cwd, encoding: "utf8" });
  assert.equal(run.status, 0, `git ${args.join(" ")} failed: ${run.stderr}`);
  return (run.stdout || "").trim();
}

// A throwaway repo shaped like ours: copy in frontend/src, a spec in frontend/tests,
// and the sweep script where the gate looks for it.
function repo() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "copypins-"));
  fs.mkdirSync(path.join(dir, "scripts"), { recursive: true });
  fs.mkdirSync(path.join(dir, "frontend", "src"), { recursive: true });
  fs.mkdirSync(path.join(dir, "frontend", "tests"), { recursive: true });
  const sweep = path.resolve(import.meta.dirname, "..", "..", "scripts", "copy-string-sweep.py");
  fs.copyFileSync(sweep, path.join(dir, "scripts", "copy-string-sweep.py"));
  git(dir, "init", "-q", "-b", "main");
  git(dir, "config", "user.email", "t@example.invalid");
  git(dir, "config", "user.name", "t");
  fs.writeFileSync(path.join(dir, "frontend", "src", "page.tsx"),
    'export const A = "రివ్యూ చేసే వరకు ఏదీ బయటకు కనిపించదు";\n');
  fs.writeFileSync(path.join(dir, "frontend", "tests", "a.spec.ts"),
    'await expect(body).toContainText("రివ్యూ చేసే వరకు ఏదీ బయటకు కనిపించదు");\n');
  git(dir, "add", "-A");
  git(dir, "commit", "-q", "-m", "base");
  // CI has the base branch as a remote-tracking ref; mirror that so the gate resolves it.
  git(dir, "update-ref", "refs/remotes/origin/main", git(dir, "rev-parse", "HEAD"));
  return dir;
}

function gate(dir, env) {
  return spawnSync("node", [GATE], {
    cwd: path.join(dir, "frontend"),
    encoding: "utf8",
    env: { ...process.env, ...env },
  });
}

test("a PR-shaped change that removes a pinned string fails and names the file and the clause", () => {
  const dir = repo();
  fs.writeFileSync(path.join(dir, "frontend", "src", "page.tsx"),
    'export const A = "మొదటి మూడు ఆసక్తి అభ్యర్థనలు ఉచితం";\n');
  git(dir, "commit", "-qam", "copy change");
  const run = gate(dir, { GITHUB_BASE_REF: "main", GITHUB_EVENT_NAME: "pull_request" });
  const out = `${run.stdout}${run.stderr}`;
  assert.equal(run.status, 1, out);
  assert.match(out, /PINNED:/, out);
  assert.match(out, /frontend\/tests\/a\.spec\.ts/, out);
});

test("a removal nothing pins passes", () => {
  const dir = repo();
  fs.writeFileSync(path.join(dir, "frontend", "tests", "a.spec.ts"), "// no copy pinned here\n");
  fs.writeFileSync(path.join(dir, "frontend", "src", "page.tsx"),
    'export const A = "మొదటి మూడు ఆసక్తి అభ్యర్థనలు ఉచితం";\n');
  git(dir, "commit", "-qam", "copy change with the spec updated");
  const run = gate(dir, { GITHUB_BASE_REF: "main", GITHUB_EVENT_NAME: "pull_request" });
  const out = `${run.stdout}${run.stderr}`;
  assert.equal(run.status, 0, out);
  assert.match(out, /0 pin\(s\)/, out);
});

test("no resolvable base fails with the reason instead of passing", () => {
  const dir = repo();
  const run = gate(dir, { GITHUB_BASE_REF: "does-not-exist", GITHUB_EVENT_NAME: "pull_request" });
  const out = `${run.stdout}${run.stderr}`;
  assert.equal(run.status, 2, out);
  assert.match(out, /no base could be resolved/i, out);
  assert.match(out, /nothing was compared/i, out);
});
