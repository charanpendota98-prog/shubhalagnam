/**
 * The copy-string sweep has to be trustworthy, or it gets switched off.
 *
 * It exists because a copy patch three times left a suite pinning the wording it
 * removed. These tests build a throwaway repository and prove the four things that
 * decide whether anyone keeps running it:
 *   1. it goes red when a suite still expects the whole removed string;
 *   2. it goes red when a suite pins only one clause of a longer sentence, which is how
 *      the register review-gate pin survived the first version;
 *   3. it stays quiet about a clause that is still on the page - the common word
 *      పాస్‌వర్డ్ was reported twelve times by a version that skipped this;
 *   4. it finds all of that when it is run from frontend/, which is how npm runs it.
 * The fourth one is the reason this file exists: the first version passed its own tests
 * and did nothing in CI, because git ran with the caller's working directory and every
 * repo-relative pathspec matched nothing.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const SCRIPT = path.resolve(import.meta.dirname, "..", "..", "scripts", "copy-string-sweep.py");
const OLD = "రివ్యూ చేసే వరకు ఏదీ publish కాదు";
const NEW = "రివ్యూ చేసే వరకు ఏదీ బయటకు కనిపించదు";
const LEAD = "మీ వివరాలు మీ నియంత్రణలోనే ఉంటాయి";
const SURVIVOR = "పాస్‌వర్డ్";

function git(cwd, ...args) {
  const run = spawnSync("git", args, { cwd, encoding: "utf8" });
  assert.equal(run.status, 0, `git ${args.join(" ")} failed: ${run.stderr}`);
  return run.stdout.trim();
}

function repo({ testBody }) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "copy-sweep-"));
  git(dir, "init", "-q");
  git(dir, "config", "user.email", "sweep@test.invalid");
  git(dir, "config", "user.name", "Copy Sweep");
  fs.mkdirSync(path.join(dir, "backend", "tests"), { recursive: true });
  fs.mkdirSync(path.join(dir, "frontend"), { recursive: true });
  // One sentence, two clauses, and a word that survives the change.
  fs.writeFileSync(path.join(dir, "backend", "page.py"),
    `LEAD = "${LEAD}; ${OLD}. ${SURVIVOR}"\n`);
  fs.writeFileSync(path.join(dir, "backend", "tests", "test_page.py"), `${testBody}\n`);
  git(dir, "add", "-A");
  git(dir, "commit", "-qm", "base");
  const base = git(dir, "rev-parse", "HEAD");
  fs.writeFileSync(path.join(dir, "backend", "page.py"),
    `LEAD = "${LEAD}; ${NEW}. ${SURVIVOR}"\n`);
  git(dir, "add", "-A");
  git(dir, "commit", "-qm", "copy change");
  return { dir, base };
}

function sweep(dir, base, { from } = {}) {
  return spawnSync("python3", [SCRIPT, "--base", base], { cwd: from ? path.join(dir, from) : dir, encoding: "utf8" });
}

test("a suite still expecting the whole removed sentence fails the sweep", () => {
  const { dir, base } = repo({ testBody: `assert "${LEAD}; ${OLD}." in page` });
  const run = sweep(dir, base);
  assert.equal(run.status, 1, run.stdout + run.stderr);
  assert.match(run.stdout, /PINNED/);
});

test("a suite pinning one clause of the sentence is still found", () => {
  const { dir, base } = repo({ testBody: `assert "${OLD}" in page` });
  const run = sweep(dir, base);
  assert.equal(run.status, 1, run.stdout + run.stderr);
  assert.match(run.stdout, /one clause of a longer sentence/);
});

test("a clause that survives the change is never reported", () => {
  const { dir, base } = repo({ testBody: `assert "${SURVIVOR}" in page` });
  const run = sweep(dir, base);
  assert.equal(run.status, 0, run.stdout + run.stderr);
  assert.match(run.stdout, /0 pin/);
  assert.doesNotMatch(run.stdout, /PINNED/);
});

test("it finds the pin when run from a subdirectory, which is how npm runs it", () => {
  const { dir, base } = repo({ testBody: `assert "${OLD}" in page` });
  const run = sweep(dir, base, { from: "frontend" });
  assert.equal(run.status, 1, run.stdout + run.stderr);
  assert.match(run.stdout, /PINNED/);
});

/** A repository where the before/after source is spelled out, for the shape cases. */
function shaped({ before, after, testBody }) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "copy-sweep-shape-"));
  git(dir, "init", "-q");
  git(dir, "config", "user.email", "sweep@test.invalid");
  git(dir, "config", "user.name", "Copy Sweep");
  fs.mkdirSync(path.join(dir, "backend", "tests"), { recursive: true });
  fs.mkdirSync(path.join(dir, "frontend"), { recursive: true });
  fs.writeFileSync(path.join(dir, "backend", "page.py"), before);
  fs.writeFileSync(path.join(dir, "backend", "tests", "test_page.py"), `${testBody}\n`);
  git(dir, "add", "-A");
  git(dir, "commit", "-qm", "base");
  const base = git(dir, "rev-parse", "HEAD");
  fs.writeFileSync(path.join(dir, "backend", "page.py"), after);
  git(dir, "add", "-A");
  git(dir, "commit", "-qm", "copy change");
  return { dir, base };
}

test("a removed URL path is not copy, so a test that still calls the endpoint is not a pin", () => {
  // The WhatsApp patch: the /requests page stopped calling /api/wa/status, and eight
  // backend tests legitimately call that endpoint and assert its payload. A path is not
  // a sentence, and a page that stopped using one did not change any copy.
  const { dir, base } = shaped({
    before: 'STATUS = "/api/wa/status"\nLINE = "మీకు వచ్చిన requests లో ఎన్నింటికి మీరు సమాధానం ఇచ్చారు"\n',
    after: 'LINE = "మీకు వచ్చిన requests లో ఎన్నింటికి మీరు సమాధానం ఇచ్చారు"\n',
    testBody: 'def test_status():\n    assert client.get("/api/wa/status").status_code == 200\n',
  });
  const run = sweep(dir, base);
  assert.equal(run.status, 0, run.stdout + run.stderr);
  assert.doesNotMatch(run.stdout, /PINNED/);
  assert.match(run.stdout, /1 path-shaped string\(s\) skipped as not copy/);
});

test("a copy string that merely contains a slash is still copy and still pinned", () => {
  // The other direction, and the one that matters: widening the exclusion until it
  // swallows real copy would be a silent hole. This sentence has a slash in it and is
  // a sentence.
  const SENTENCE = "Telugu/English రెండింటిలో రాయండి";
  const { dir, base } = shaped({
    before: `LINE = "${SENTENCE}"\n`,
    after: 'LINE = "Telugu/English రెండింటిలోనూ రాయండి"\n',
    testBody: `assert "${SENTENCE}" in page\n`,
  });
  const run = sweep(dir, base);
  assert.equal(run.status, 1, run.stdout + run.stderr);
  assert.match(run.stdout, /PINNED/);
  assert.doesNotMatch(run.stdout, /path-shaped/);
});

test("a removed query string is a path, and a removed sentence with a slash in it is not", () => {
  const { dir, base } = shaped({
    before: 'A = "/api/wa/status?scope=admin"\nB = "privacy/terms రెండూ చదవండి"\n',
    after: 'B = "privacy/terms రెండూ చదవండి"\n',
    testBody: 'assert "/api/wa/status?scope=admin" in routes\n',
  });
  const run = sweep(dir, base);
  assert.equal(run.status, 0, run.stdout + run.stderr);
  assert.doesNotMatch(run.stdout, /PINNED/);
});

test("no resolvable base skips loudly instead of pretending to pass", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "copy-sweep-empty-"));
  git(dir, "init", "-q");
  const run = spawnSync("python3", [SCRIPT], { cwd: dir, encoding: "utf8" });
  assert.equal(run.status, 0, run.stdout + run.stderr);
  assert.match(run.stdout, /SKIPPED/);
});

/** A repository where a sentence leaves one source file and arrives in another. */
function extracted({ arriveIn }) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "copy-sweep-moved-"));
  git(dir, "init", "-q");
  git(dir, "config", "user.email", "sweep@test.invalid");
  git(dir, "config", "user.name", "Copy Sweep");
  fs.mkdirSync(path.join(dir, "backend", "tests"), { recursive: true });
  fs.mkdirSync(path.join(dir, "frontend"), { recursive: true });
  fs.writeFileSync(path.join(dir, "backend", "page.py"), `LINE = "${OLD}"\n`);
  fs.writeFileSync(path.join(dir, "backend", "tests", "test_page.py"), `assert "${OLD}" in page\n`);
  git(dir, "add", "-A");
  git(dir, "commit", "-qm", "base");
  const base = git(dir, "rev-parse", "HEAD");
  fs.writeFileSync(path.join(dir, "backend", "page.py"), `LINE = "${NEW}"\n`);
  if (arriveIn) fs.writeFileSync(path.join(dir, arriveIn), `LINE = "${OLD}"\n`);
  git(dir, "add", "-A");
  git(dir, "commit", "-qm", "copy change");
  return { dir, base };
}

test("a sentence extracted into another source file is reported as moved, with the file named", () => {
  // The 404 patch: "This page was not found (404)" left not-found.tsx and arrived in a
  // shared panel. The copy still reaches a reader, so the specs pinning it are correct,
  // and the sweep must say so out loud rather than either failing them or going quiet.
  const { dir, base } = extracted({ arriveIn: "backend/panel.py" });
  const run = sweep(dir, base);
  assert.equal(run.status, 0, run.stdout + run.stderr);
  assert.doesNotMatch(run.stdout, /PINNED/);
  assert.match(run.stdout, /MOVED/);
  assert.match(run.stdout, /backend\/panel\.py/, "the moved line must name the file that still contains the copy");
  assert.match(run.stdout, /1 moved string/);
});

test("a sentence that left the site entirely is still a pin", () => {
  // The other direction, so the moved rule cannot become a hole: nothing else in the
  // source contains it, so a suite still asserting it is pinning wording that is gone.
  const { dir, base } = extracted({ arriveIn: null });
  const run = sweep(dir, base);
  assert.equal(run.status, 1, run.stdout + run.stderr);
  assert.match(run.stdout, /PINNED/);
  assert.doesNotMatch(run.stdout, /MOVED/);
});
