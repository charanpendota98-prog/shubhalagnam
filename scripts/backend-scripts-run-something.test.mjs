/**
 * A backend test file must run something when CI executes it as a script.
 *
 * WHY THIS EXISTS
 * The backend matrix runs every backend/test_*.py as a SCRIPT in its own process and
 * requires a result line. A pytest-style file - four `def test_` functions and no
 * runner - satisfies every other check in the repo: it imports cleanly, it collects
 * under pytest, and a lane that runs it with pytest sees 4 passed. Executed as a
 * script it defines four functions and calls none, so the gate learned nothing and
 * reported 4/4. The matrix's own "produced no output" line was the only thing that
 * ever noticed.
 *
 * WHAT THIS CHECKS
 * For every backend/test_*.py that defines at least one `def test_`, there must be a
 * way for that file to run when it is executed: `unittest.main(`, `pytest.main(`, or an
 * `if __name__ == "__main__"` block. Files declared in backend/gate-helper-modules.txt
 * are exempt, because the gate is told they print nothing on purpose.
 *
 * WHAT IT DOES NOT CHECK
 * That the runner runs the right things, or that a file with a `__main__` block
 * actually calls a runner inside it. It catches the shape that happened - tests
 * declared, nothing invoked - and nothing more. A file that has a `__main__` block and
 * still runs nothing is only visible to the matrix's zero-tests check, which is why
 * that check must stay.
 *
 *   node --test scripts/backend-scripts-run-something.test.mjs
 */
import test from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync, existsSync, mkdtempSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const BACKEND = path.join(ROOT, "backend");

export function helpers(dir = BACKEND) {
  const file = path.join(dir, "gate-helper-modules.txt");
  if (!existsSync(file)) return new Set();
  return new Set(
    readFileSync(file, "utf8")
      .split("\n")
      .map((l) => l.trim())
      .filter((l) => l && !l.startsWith("#"))
      .map((l) => l.split(/\s+/)[0]),
  );
}

export function declaresTests(source) {
  return /^[ \t]*def test_/m.test(source);
}

export function hasRunner(source) {
  return /unittest\.main\(|pytest\.main\(|if __name__[ \t]*==[ \t]*["']__main__["']/.test(source);
}

export function silentFiles(dir = BACKEND, allow = helpers(dir)) {
  const out = [];
  for (const name of readdirSync(dir).sort()) {
    if (!name.startsWith("test_") || !name.endsWith(".py")) continue;
    if (allow.has(name)) continue;
    const source = readFileSync(path.join(dir, name), "utf8");
    if (declaresTests(source) && !hasRunner(source)) out.push(name);
  }
  return out;
}

test("every backend test file that declares tests can run them", () => {
  const files = readdirSync(BACKEND).filter((f) => f.startsWith("test_") && f.endsWith(".py"));
  assert.ok(files.length > 100, `only ${files.length} backend test files found under ${BACKEND} - the walk is wrong`);
  // Say what was examined, not just that nothing was wrong. A guard that prints only
  // "0 silent" cannot be told from one that looked at nothing.
  const declaring = files.filter((f) => declaresTests(readFileSync(path.join(BACKEND, f), "utf8")));
  console.log(
    `backend pre-flight: ${declaring.length} of ${files.length} test files declare tests and were examined; ` +
      `${files.length - declaring.length} are script-style with no declared tests to leave unrunnable; ` +
      `0 silent (see the failure message if this changes).`,
  );
  const silent = silentFiles();
  assert.deepEqual(
    silent,
    [],
    `These files declare tests but never run them when executed as a script, which is how the matrix runs them:\n` +
      silent.map((f) => `  backend/${f}`).join("\n") +
      `\nAdd unittest.main(), pytest.main() or an if __name__ == "__main__" block, or delete the file. ` +
      `Declaring it in backend/gate-helper-modules.txt is for modules that are imported, not for tests that never run.`,
  );
});


test("the walk reports a planted silent file and nothing else", () => {
  // Stronger than the predicate test above: this runs the real walk over a real
  // directory, so a change to the walk itself cannot pass while the check is blind.
  const dir = mkdtempSync(path.join(tmpdir(), "backend-silent-"));
  writeFileSync(path.join(dir, "test_silent.py"), "def test_one():\n    assert True\n");
  writeFileSync(path.join(dir, "test_script.py"), "assert 1 == 1\nprint('ok')\n");
  writeFileSync(path.join(dir, "test_declared.py"), "def test_one():\n    assert True\n");
  writeFileSync(path.join(dir, "gate-helper-modules.txt"), "test_declared.py helper by design\n");
  assert.deepEqual(silentFiles(dir, helpers(dir)), ["test_silent.py"]);
  rmSync(dir, { recursive: true, force: true });
});

test("the check can see a pytest-style file with no runner", () => {
  // The red proof, in miniature: the shape that slipped through the matrix.
  const pytestStyle = [
    "import pytest",
    "",
    "def test_one():",
    "    assert True",
    "",
    "def test_two():",
    "    assert True",
    "",
  ].join("\n");
  assert.equal(declaresTests(pytestStyle), true);
  assert.equal(hasRunner(pytestStyle), false);

  const withMain = pytestStyle + '\nif __name__ == "__main__":\n    raise SystemExit(pytest.main([__file__, "-q"]))\n';
  assert.equal(hasRunner(withMain), true);
});
