import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { spawn, spawnSync } from "node:child_process";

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

test("the specs and the verifier agree on the synthetic token", () => {
  const helper = fs.readFileSync(path.join(root, "tests/fixtures/control-session.ts"), "utf8");
  const verifier = fs.readFileSync(path.join(root, "tests/fixtures/control-verifier.mjs"), "utf8");
  assert.ok(helper.includes(TOKEN), "control-session.ts must use the synthetic token");
  assert.ok(verifier.includes(TOKEN), "control-verifier.mjs must accept the synthetic token");
});

test("the verifier answers the community snapshot the caste hub reads", async (t) => {
  // The caste hub reads /internal/community-snapshot on the SERVER, so no browser stub can
  // answer it and the verifier is the only thing that can. When it did not answer, every
  // hub in every browser shard rendered its "count is not available" fallback and the
  // positive control in locale-restricted.spec.ts passed anyway. This checks the fixture
  // against the contract src/lib/community-snapshot.ts enforces before it will render a
  // count, so the two cannot drift apart again without a red here.
  const port = 8087;
  const child = spawn(process.execPath, [path.join(root, "tests/fixtures/control-verifier.mjs")], {
    env: { ...process.env, CONTROL_TEST_VERIFIER: "1", CONTROL_TEST_VERIFIER_PORT: String(port) },
    stdio: ["ignore", "pipe", "pipe"],
  });
  t.after(() => child.kill("SIGTERM"));
  const deadline = Date.now() + 15_000;
  let up = false;
  while (Date.now() < deadline && !up) {
    try {
      up = (await fetch(`http://127.0.0.1:${port}/__control-test-verifier`)).ok;
    } catch {
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
  }
  assert.ok(up, "the verifier never answered its readiness path");
  const response = await fetch(`http://127.0.0.1:${port}/internal/community-snapshot?caste=Reddy&gender=Bride`);
  assert.equal(response.status, 200, "the hub's count read must be answered, or the page prints its fallback");
  const payload = await response.json();
  assert.ok(
    Number.isFinite(payload.total) && payload.total > 0,
    "a zero total prints the zero sentence, which is the opposite of what the hub test proves"
  );
  assert.equal(payload.counts_published, true, "without this the loader returns null and the hub prints the fallback");
  assert.ok(Array.isArray(payload.preview), "preview must be an array");
});
