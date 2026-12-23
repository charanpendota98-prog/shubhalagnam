import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

// Drives the real client, not a copy of its rules: src/lib/api.ts is loaded
// with its types stripped and called with the exact bodies the OTP endpoints
// returned (scripts/fixtures/otp-error-bodies.json, captured from the server).
const here = path.dirname(fileURLToPath(import.meta.url));
const fixtures = JSON.parse(fs.readFileSync(path.join(here, "fixtures/otp-error-bodies.json"), "utf8"));
const TELUGU = /[\u0c00-\u0c7f]/;

async function loadClient(lang) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "otp-locale-"));
  const source = fs.readFileSync(path.join(here, "../src/lib/api.ts"), "utf8")
    .replace('from "./safe-media-path"', 'from "./safe-media-path.mjs"');
  fs.writeFileSync(path.join(dir, "api.mts"), source);
  fs.writeFileSync(
    path.join(dir, "safe-media-path.mjs"),
    "export function isSafeRootRelativePath(){return true;}\nexport function isSafeSameOriginPath(){return true;}\n",
  );
  globalThis.window = { location: { origin: "https://manavivaha.in" } };
  globalThis.document = { documentElement: { dataset: { lang } }, cookie: "" };
  globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
  globalThis.sessionStorage = { getItem: () => null, setItem() {}, removeItem() {} };
  return import(path.join(dir, "api.mts"));
}

async function errorShown(lang, body, status) {
  const api = await loadClient(lang);
  globalThis.fetch = async () =>
    new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
  const result = await api.apiFetch("/api/otp/verify", {
    method: "POST",
    body: JSON.stringify({ phone: "9900033344", code: "9999" }),
  });
  return result.error;
}

const CASES = [
  ["invalid_400", 400],
  ["ceiling_429", 429],
  ["cooldown_429", 429],
];

for (const [name, status] of CASES) {
  test(`an English member reads the English message for ${name}`, async () => {
    const body = fixtures[name];
    const shown = await errorShown("en", body, status);
    assert.equal(shown, body.message_en);
    assert.ok(!TELUGU.test(shown), `English screen showed Telugu: ${shown}`);
  });

  test(`a Telugu member reads the Telugu message for ${name}`, async () => {
    const body = fixtures[name];
    const shown = await errorShown("te", body, status);
    assert.equal(shown, body.message_telugu);
  });
}

test("a legacy body with only message_telugu never prints Telugu to an English member", async () => {
  const body = fixtures.legacy_telugu_only;
  const shown = await errorShown("en", body, 429);
  assert.ok(shown && shown.trim(), "English screen showed nothing at all");
  assert.ok(!TELUGU.test(shown), `English screen showed Telugu: ${shown}`);
  assert.ok(!/otp|code_\w+/i.test(shown), `English screen showed a raw code: ${shown}`);
  assert.doesNotMatch(shown, /⚠️/);
});

test("a Telugu member still reads the legacy Telugu body", async () => {
  const body = fixtures.legacy_telugu_only;
  const shown = await errorShown("te", body, 429);
  assert.equal(shown, body.message_telugu);
});
