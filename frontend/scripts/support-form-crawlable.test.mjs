/**
 * The support-form guard must fail on the shape it exists to catch.
 *
 * A guard that has only ever run green is a guard nobody knows the shape of. These cases
 * serve, from a stub, each site the guard has to judge, and assert the verdict. The one
 * that matters most is "uncovered": a 200 HTML form with no robots cover anywhere. If that
 * case ever passes, the guard is decorative.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";

const ROOT = fileURLToPath(new URL("..", import.meta.url));

function startStub(mode) {
  return new Promise((resolve, reject) => {
    const child = spawn(process.execPath, [path.join(ROOT, "scripts/fixtures/support-form-stub.mjs")], {
      env: { ...process.env, MODE: mode, PORT: "0" },
      stdio: ["ignore", "pipe", "pipe"],
    });
    let buffer = "";
    const timer = setTimeout(() => reject(new Error(`stub ${mode} did not start`)), 10000);
    child.stdout.on("data", (chunk) => {
      buffer += chunk.toString();
      const match = buffer.match(/PORT=(\d+)/);
      if (match) {
        clearTimeout(timer);
        resolve({ child, base: `http://127.0.0.1:${match[1]}` });
      }
    });
    child.on("error", reject);
  });
}

function runGuard(base) {
  return new Promise((resolve) => {
    const child = spawn(process.execPath, [path.join(ROOT, "scripts/support-form-crawlable.mjs")], {
      env: { ...process.env, BASE_URL: base },
      stdio: ["ignore", "pipe", "pipe"],
    });
    let out = "";
    child.stdout.on("data", (chunk) => (out += chunk.toString()));
    child.stderr.on("data", (chunk) => (out += chunk.toString()));
    child.on("close", (code) => resolve({ code, out }));
  });
}

async function judge(mode) {
  const { child, base } = await startStub(mode);
  try {
    return await runGuard(base);
  } finally {
    child.kill();
  }
}

test("a 404 form under a disallowed /api/ passes, and says so", async () => {
  const { code, out } = await judge("absent");
  assert.equal(code, 0, out);
  assert.match(out, /no page to index/);
  assert.match(out, /not indexable as a page/);
});

test("a 200 HTML form covered by the /api/ disallow passes", async () => {
  const { code, out } = await judge("disallowed");
  assert.equal(code, 0, out);
  assert.match(out, /robots\.txt disallows the path/);
});

test("a 200 HTML form carrying meta noindex passes", async () => {
  const { code, out } = await judge("noindex");
  assert.equal(code, 0, out);
  assert.match(out, /meta robots noindex/);
});

test("a 200 HTML form carrying X-Robots-Tag noindex passes", async () => {
  const { code, out } = await judge("header-noindex");
  assert.equal(code, 0, out);
  assert.match(out, /X-Robots-Tag: noindex/);
});

test("a 200 HTML form with no cover anywhere FAILS - this is the shape the guard exists for", async () => {
  const { code, out } = await judge("uncovered");
  assert.equal(code, 1, out);
  assert.match(out, /a crawler can index the support form as a page/);
});

test("a form listed in the sitemap FAILS even when the response is uncovered too", async () => {
  const { code, out } = await judge("listed");
  assert.equal(code, 1, out);
  assert.match(out, /is listed in the sitemap/);
});
