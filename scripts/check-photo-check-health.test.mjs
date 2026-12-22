/**
 * Tests for the nightly photo-check probe.
 *
 * The failure this exists for is silent by construction: the site serves every page and
 * /api/health answers "ok" while registration returns 503 for every member. So the tests
 * are about the probe telling "ok" apart from "unavailable" and from "not reported",
 * because "not reported" must never read as "fine".
 *
 *   node --test scripts/check-photo-check-health.test.mjs
 */
import test from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { execFile } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const SCRIPT = path.join(path.dirname(fileURLToPath(import.meta.url)), "check-photo-check-health.mjs");

async function runAgainst(body) {
  const server = createServer((req, res) => {
    res.setHeader("content-type", "application/json");
    res.end(JSON.stringify(body));
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const port = server.address().port;
  const code = await new Promise((resolve) => {
    execFile(process.execPath, [SCRIPT, `http://127.0.0.1:${port}`], (err) => resolve(err ? err.code : 0));
  });
  await new Promise((r) => server.close(r));
  return code;
}

test("photo_check ok passes", async () => {
  assert.equal(await runAgainst({ status: "ok", photo_check: "ok" }), 0);
});

test("photo_check unavailable fails", async () => {
  assert.equal(await runAgainst({ status: "ok", photo_check: "unavailable" }), 1);
});

test("a missing photo_check field fails rather than passing", async () => {
  assert.equal(await runAgainst({ status: "ok" }), 1);
});
