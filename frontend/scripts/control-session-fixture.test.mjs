import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";

/**
 * Structural guards for the isolated CI control-session fixture.
 *
 * The fixture (tests/fixtures/control-verifier.mjs + control-session.ts) exists
 * only so the browser suite can satisfy the real server-side dashboard gate in a
 * CI job that has no backend. These checks keep it test-only:
 *
 *   1. nothing under src/ mentions the fixture or its synthetic token, so it
 *      cannot be imported into the application bundle;
 *   2. the fixture lives outside src/, so the Next build never compiles it;
 *   3. the verifier refuses to start without an explicit opt-in;
 *   4. the token the specs present and the token the verifier accepts are the same.
 */

const root = process.cwd();
const TOKEN = "synthetic-control-session-not-a-credential";

function sourceFiles(dir, out = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) sourceFiles(full, out);
    else if (/\.(ts|tsx|mjs|js)$/.test(entry.name)) out.push(full);
  }
  return out;
}

test("no application source references the test control-session fixture", () => {
  const offenders = sourceFiles(path.join(root, "src")).filter((file) => {
    const text = fs.readFileSync(file, "utf8");
    return text.includes(TOKEN) || text.includes("control-test-verifier") || text.includes("fixtures/control-session");
  });
  assert.deepEqual(offenders, [], "the fixture and its token must never be reachable from src/");
});

test("the fixture lives outside the application source tree", () => {
  for (const file of ["tests/fixtures/control-verifier.mjs", "tests/fixtures/control-session.ts"]) {
    const resolved = path.resolve(root, file);
    assert.ok(fs.existsSync(resolved), `${file} must exist`);
    assert.ok(
      !resolved.startsWith(path.join(root, "src") + path.sep),
      `${file} must stay outside src/ so the production build cannot include it`
    );
  }
});

test("the verifier refuses to start without an explicit test-only opt-in", () => {
  const env = { ...process.env };
  delete env.CONTROL_TEST_VERIFIER;
  const result = spawnSync(process.execPath, [path.join(root, "tests/fixtures/control-verifier.mjs")], {
    env,
    encoding: "utf8",
    timeout: 15_000,
  });
  assert.equal(result.status, 1, "the verifier must exit non-zero rather than listen");
  assert.match(result.stderr, /refusing to start/, "it must say why it refused");
});

test("the specs and the verifier agree on the synthetic tokens", () => {
  const helper = fs.readFileSync(path.join(root, "tests/fixtures/control-session.ts"), "utf8");
  const verifier = fs.readFileSync(path.join(root, "tests/fixtures/control-verifier.mjs"), "utf8");
  /* Both tokens: the accepted one, and the one that makes the verifier answer 500 so the gate's
     "unknown" state can be proven end to end. A drift between the two files would leave the
     second spec asking for a token the verifier treats as an ordinary rejection. */
  for (const token of [TOKEN, "synthetic-control-session-backend-down"]) {
    assert.ok(helper.includes(token), `control-session.ts must use ${token}`);
    assert.ok(verifier.includes(token), `control-verifier.mjs must answer for ${token}`);
  }
});
