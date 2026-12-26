/**
 * The matrix must report every failing backend script, not the first one.
 *
 * WHY
 * The loop used to exit at the first failing file. One red in backend/ left eighteen
 * more files failing the same way invisible; they were found by scanning the directory
 * by hand. An exit code cannot tell the difference between "one file is broken" and
 * "nineteen files are broken", so asserting a non-zero exit proves nothing here. The
 * only assertion that catches it is that BOTH planted failures are named in the output.
 *
 * The second test runs the OLD shape (exit at first failure) against the same fixture
 * and asserts it names only one - so the first test cannot pass by accident, and the
 * difference between the two shapes is measured rather than asserted in prose.
 *
 *   node --test scripts/run-backend-scripts.test.mjs
 */
import test from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync, mkdirSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const SCRIPT = path.join(ROOT, "scripts", "run-backend-scripts.sh");

function fixture() {
  const dir = mkdtempSync(path.join(tmpdir(), "backend-matrix-"));
  writeFileSync(path.join(dir, "test_a_first_failure.py"), "print('a ran')\nraise SystemExit(3)\n");
  writeFileSync(path.join(dir, "test_b_second_failure.py"), "print('b ran')\nraise SystemExit(4)\n");
  writeFileSync(path.join(dir, "test_c_passes.py"), "print('c ran and reported')\n");
  writeFileSync(path.join(dir, "gate-helper-modules.txt"), "# none\n");
  return dir;
}

function run(cmd, args, opts = {}) {
  try {
    const out = execFileSync(cmd, args, { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"], ...opts });
    return { code: 0, out };
  } catch (err) {
    return { code: err.status ?? 1, out: `${err.stdout ?? ""}${err.stderr ?? ""}` };
  }
}

test("both failing scripts are named, and the run exits non-zero", () => {
  const dir = fixture();
  const { code, out } = run("bash", [SCRIPT, dir], { env: { ...process.env, PYTHON: "python3" } });
  assert.notEqual(code, 0, "a run with two failing scripts must exit non-zero");
  assert.match(out, /test_a_first_failure\.py: exited 3/, "first failure must be named with its exit code");
  assert.match(out, /test_b_second_failure\.py: exited 4/, "second failure must be named - this is the assertion the old loop failed");
  assert.match(out, /2 FAILED/, "the count of failures must be reported");
  assert.match(out, /test_c_passes\.py/, "a passing script still runs after the failures");
  rmSync(dir, { recursive: true, force: true });
});

test("a script that prints nothing is a failure, not a pass", () => {
  const dir = fixture();
  writeFileSync(path.join(dir, "test_d_silent.py"), "x = 1\n");
  const { code, out } = run("bash", [SCRIPT, dir], { env: { ...process.env, PYTHON: "python3" } });
  assert.notEqual(code, 0);
  assert.match(out, /test_d_silent\.py: produced no output/);
  rmSync(dir, { recursive: true, force: true });
});

test("a declared helper may print nothing", () => {
  const dir = fixture();
  writeFileSync(path.join(dir, "test_e_helper.py"), "x = 1\n");
  writeFileSync(path.join(dir, "gate-helper-modules.txt"), "test_e_helper.py imported by other suites\n");
  const { out } = run("bash", [SCRIPT, dir], { env: { ...process.env, PYTHON: "python3" } });
  assert.match(out, /declared helper module, no output expected: test_e_helper\.py/);
  rmSync(dir, { recursive: true, force: true });
});

test("a script that hangs is named as timed out and the run continues", () => {
  const dir = fixture();
  writeFileSync(path.join(dir, "test_f_hangs.py"), "import time\ntime.sleep(30)\nprint('never')\n");
  const { code, out } = run("bash", [SCRIPT, dir], {
    env: { ...process.env, PYTHON: "python3", PER_FILE_TIMEOUT: "1" },
  });
  assert.notEqual(code, 0);
  // The wording changed with the fix this batch carries: a timeout is its own outcome, not a
  // failure, so the script names it in its own block with the elapsed time and the cap and
  // says the run is INCOMPLETE. This assertion pinned the old sentence ("timed out after 1s")
  // and went red on a change that was deliberate, so it now holds the property rather than
  // the phrasing: the file is named as a timeout, the run says it is incomplete, and the file
  // is not counted among the failures.
  assert.match(out, /test_f_hangs\.py: TIMEOUT after \d+s \(cap 1s\)/, "the hang must be named as a timeout, not as a failure");
  assert.match(out, /TIMED OUT .*INCOMPLETE/, "the run must say it is incomplete rather than failed");
  assert.doesNotMatch(out, /=== \d+ FAILED[\s\S]*test_f_hangs\.py/, "a timeout must not be counted among the failures");
  // The point of the timeout: the files behind it still run. Without this the fix
  // would stop the run one way instead of another.
  assert.match(out, /test_c_passes\.py/, "a script after the hang must still run");
  rmSync(dir, { recursive: true, force: true });
});

test("the old exit-at-first-failure shape names only one, which is why this exists", () => {
  const dir = fixture();
  const old = path.join(dir, "old-loop.sh");
  writeFileSync(
    old,
    [
      "set -euo pipefail",
      "cd \"$1\"",
      "for f in test_*.py; do",
      "  echo \"=== $f ===\"",
      "  python3 \"$f\"",
      "done",
    ].join("\n"),
  );
  const { out } = run("bash", [old, dir]);
  assert.match(out, /test_a_first_failure\.py/, "the old shape reports the first failure");
  assert.doesNotMatch(out, /test_b_second_failure\.py/, "and never reaches the second - the defect reproduced");
  rmSync(dir, { recursive: true, force: true });
});
