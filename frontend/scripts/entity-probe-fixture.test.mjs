/**
 * The fixture that stands in for the backend must answer every id shape the specs use, and
 * must answer the NEW internal probe exactly as the OLD public surface answered it.
 *
 * WHY THIS EXISTS. #1043 moved the proxy's existence probe from /api/search/<id> to
 * /internal/entity-exists/profile/<id>. The fixture's new matcher allowed only [A-Za-z0-9]+
 * after the shape, so MISSING-PROFILE-404 fell through to the generic 404, the proxy read
 * that as "unknown", and the page answered 200 where three assertions wanted a real 404. It
 * was found because one spec happens to use a hyphen, which is luck rather than coverage.
 *
 * The rule this turns into a test: a replacement surface must be at least as tolerant as the
 * surface it replaced. So this does not check the two ids that exist today. It discovers the
 * ids from the specs themselves, so a third shape is covered the day it is written, and it
 * asks the fixture BOTH ways for each one - old surface and new - and fails if their verdicts
 * disagree. A miss on the old surface is a 404; on the new one it is {"state":"missing"};
 * anything else has to line up.
 */
import test from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import net from "node:net";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(here, "..");
const testsDir = path.join(frontendRoot, "tests");
const fixture = path.join(testsDir, "fixtures", "control-verifier.mjs");

/** Every entity id a spec asks for, taken from the specs rather than written down here. */
function idsTheSpecsUse() {
  const ids = new Set();
  const patterns = [
    /\/search\/((?:PRESENT|MISSING|BOOM|HANG|REFUSE)-[A-Za-z0-9-]+)/g,
    /\/vendors\/((?:PRESENT|MISSING|BOOM|HANG|REFUSE)-[A-Za-z0-9-]+)/g,
    /MISSING-[A-Za-z0-9-]+/g,
    /PROFILE_ID\s*=\s*['"]([^'"]+)['"]/g,
  ];
  for (const name of fs.readdirSync(testsDir)) {
    if (!name.endsWith(".spec.ts")) continue;
    const text = fs.readFileSync(path.join(testsDir, name), "utf8");
    for (const re of patterns) {
      for (const match of text.matchAll(re)) {
        const id = (match[1] ?? match[0]).replace(/^.*\//, "");
        if (/^(PRESENT|MISSING|BOOM|HANG|REFUSE)-/.test(id)) ids.add(id);
      }
    }
  }
  return [...ids].sort();
}

function freePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address();
      server.close(() => resolve(port));
    });
  });
}

function request(port, pathname, timeoutMs = 4000) {
  return new Promise((resolve) => {
    const req = http.get({ host: "127.0.0.1", port, path: pathname, timeout: timeoutMs }, (res) => {
      let body = "";
      res.setEncoding("utf8");
      res.on("data", (chunk) => (body += chunk));
      res.on("end", () => resolve({ status: res.statusCode, body }));
    });
    req.on("timeout", () => {
      req.destroy();
      resolve({ status: null, body: "", timedOut: true });
    });
    req.on("error", () => resolve({ status: null, body: "", refused: true }));
  });
}

async function startFixture(port) {
  const child = spawn(process.execPath, [fixture], {
    cwd: frontendRoot,
    env: { ...process.env, CONTROL_TEST_VERIFIER: "1", CONTROL_TEST_VERIFIER_PORT: String(port) },
    stdio: ["ignore", "pipe", "pipe"],
  });
  let output = "";
  child.stdout.on("data", (d) => (output += d));
  child.stderr.on("data", (d) => (output += d));
  const ready = Date.now() + 10_000;
  while (Date.now() < ready) {
    const probe = await request(port, "/__control-test-verifier", 500);
    if (probe.status === 200) return { child, output: () => output };
    await new Promise((r) => setTimeout(r, 100));
  }
  child.kill("SIGKILL");
  throw new Error(`the fixture never answered on ${port}: ${output}`);
}

const ids = idsTheSpecsUse();

test("the suite's ids were actually discovered, so this file cannot pass by finding nothing", () => {
  assert.ok(
    ids.length >= 2,
    `no entity ids were discovered in the specs (found ${JSON.stringify(ids)}), so every ` +
      "assertion below would pass without asking the fixture anything",
  );
  assert.ok(
    ids.some((id) => id.includes("-", "MISSING-".length)),
    `the discovery found only hyphen-free ids (${JSON.stringify(ids)}), which is exactly the ` +
      "shape that hid the bug this file exists for",
  );
});

test("the internal probe answers every id shape the specs use, as the old surface did", async () => {
  const port = await freePort();
  const { child, output } = await startFixture(port);
  try {
    const disagreements = [];
    for (const id of ids) {
      // HANG and REFUSE are the two shapes a live listener cannot fake, and neither carries a
      // verdict to compare; they are asserted by entity-404.spec.ts in a browser instead.
      if (id.startsWith("HANG-") || id.startsWith("REFUSE-")) continue;
      const oldSurface = await request(port, `/api/search/${id}`);
      const newSurface = await request(port, `/internal/entity-exists/profile/${id}`);
      if (newSurface.status === 200) {
        let state = null;
        try {
          state = JSON.parse(newSurface.body).state;
        } catch {
          state = null;
        }
        const oldSaysMissing = oldSurface.status === 404;
        if (oldSaysMissing && state !== "missing") {
          disagreements.push(
            `${id}: /api/search answered ${oldSurface.status} (a miss) but the internal probe ` +
              `said ${JSON.stringify(state)}, so the proxy renders 200 for a profile the old ` +
              "surface called missing",
          );
        }
        if (!oldSaysMissing && state === "missing") {
          disagreements.push(
            `${id}: the internal probe says missing but /api/search answered ${oldSurface.status}, ` +
              "so the edge would 404 a profile the public route serves",
          );
        }
      } else if (oldSurface.status === 404 && newSurface.status !== 200) {
        disagreements.push(
          `${id}: the old surface said 404 for this id, and the internal probe answered ` +
            `${newSurface.status} instead of a verdict, so it is no longer at least as tolerant`,
        );
      }
    }
    assert.deepEqual(disagreements, [], disagreements.join("\n"));
  } finally {
    child.kill("SIGKILL");
    void output;
  }
});
