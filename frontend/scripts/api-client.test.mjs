import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const source = fs.readFileSync(new URL("../src/lib/api.ts", import.meta.url), "utf8");

test("API client never retries a mutation by default", () => {
  assert.match(source, /retries:\s*requestedRetries/);
  assert.match(source, /requestedRetries\s*\?\?\s*\(method\s*===\s*"GET"\s*\?\s*1\s*:\s*0\)/);
  assert.doesNotMatch(source, /retries\s*=\s*1\s*[,}]/);
});

test("API client parses empty and non-JSON responses defensively", () => {
  assert.match(source, /const text = await response\.text\(\)/);
  assert.match(source, /if \(!text\.trim\(\)\)/);
  assert.match(source, /JSON\.parse\(text\)/);
  assert.match(source, /server returned an unreadable response/);
  assert.match(source, /apiDisplayMessage\(data, true, ""\)/);
  assert.doesNotMatch(source, /String\(d\.message_telugu \|\| d\.detail \|\| d\.error/);
});

test("logout clears the member id together with both token stores", () => {
  const clear = source.slice(source.indexOf("export function clearAuth"), source.indexOf("type Opts"));
  assert.match(clear, /localStorage\.removeItem\(TOKEN_KEY\)/);
  assert.match(clear, /localStorage\.removeItem\(TSAP_KEY\)/);
  assert.match(clear, /sessionStorage\.removeItem\(TOKEN_KEY\)/);
  assert.match(clear, /sessionStorage\.removeItem\(TSAP_KEY\)/);
});

test("expired sessions clear both stale token and stale profile id", () => {
  const auth = fs.readFileSync(new URL("../src/lib/auth.ts", import.meta.url), "utf8");
  assert.match(auth, /if \(result\.status === 401\) clearAuth\(\)/);
  assert.match(auth, /apiGet<\{ valid\?: boolean; tsap_id\?: string \}>\("\/api\/auth\/verify"\)/);
  assert.doesNotMatch(auth, /apiPost<\{ valid\?: boolean; tsap_id\?: string \}>\("\/api\/auth\/verify"/);
});

test("protected downloads use auth headers rather than query-string credentials", () => {
  assert.match(source, /export async function downloadAuthenticatedFile/);
  assert.match(source, /fetch\(path, \{ headers: authHeaders\(true\), credentials: "same-origin" \}\)/);
  assert.doesNotMatch(source, /[?&]token=\$\{encodeURIComponent/);
});

test("member sessions prefer HttpOnly cookies and do not persist bearer tokens", () => {
  const token = source.slice(source.indexOf("export function getToken"), source.indexOf("export function getCsrfToken"));
  assert.match(token, /sessionStorage\.getItem\(TOKEN_KEY\)/);
  assert.doesNotMatch(token.slice(0, token.indexOf("export function getTsapId")), /localStorage\.getItem\(TOKEN_KEY\)/);
  assert.match(source, /credentials: "same-origin"/);
  assert.match(source, /headers\["X-CSRF-Token"\]/);
});

test("API message language follows the active document, not a stale saved preference", () => {
  const start = source.indexOf('function selectedLanguage()');
  const body = source.slice(source.indexOf('{', start) + 1, source.indexOf('\n}', start));
  const select = new Function('window', 'document', 'localStorage', body);
  for (const active of ['te', 'en']) {
    const stale = active === 'te' ? 'en' : 'te';
    assert.equal(select({}, {documentElement:{dataset:{lang:active}}}, {getItem:()=>stale}), active);
  }
  assert.equal(select(undefined, {}, {}), 'te');
});

test("the real apiGet surfaces the HTTP status the 401 guard reads", () => {
  // The auth probe's stale-credential clear is guarded on result.status === 401.
  // That guard is only real if the shipped client puts the HTTP status on every
  // result, so this compiles src/lib/api.ts and drives the real apiFetch with a
  // stubbed fetch instead of trusting the shape of the source text.
  const here = path.dirname(fileURLToPath(import.meta.url));
  const out = fs.mkdtempSync(path.join(os.tmpdir(), "api-client-"));
  const build = spawnSync(
    process.execPath,
    [
      path.join(here, "..", "node_modules", "typescript", "bin", "tsc"),
      path.join(here, "..", "src", "lib", "api.ts"),
      path.join(here, "..", "src", "lib", "safe-media-path.ts"),
      "--outDir", out,
      "--module", "commonjs",
      "--target", "es2022",
      "--moduleResolution", "node",
      "--skipLibCheck",
      "--esModuleInterop",
    ],
    { encoding: "utf8" },
  );
  assert.equal(build.status, 0, build.stdout + build.stderr);

  const probe = path.join(out, "probe.cjs");
  fs.writeFileSync(probe, `
const assert = require("node:assert/strict");
const api = require(${JSON.stringify(path.join(out, "api.js"))});
const reply = (status, body) => async () =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
(async () => {
  // A credential the server rejects: the probe must see 401, not just "not ok".
  global.fetch = reply(401, { valid: false, detail: "expired" });
  const rejected = await api.apiGet("/api/auth/verify");
  assert.equal(rejected.status, 401);
  assert.equal(rejected.ok, false);
  assert.equal(rejected.needsLogin, true);

  // A signed-out visitor presents no credential: 200 valid:false, so the guard stays quiet.
  global.fetch = reply(200, { valid: false });
  const signedOut = await api.apiGet("/api/auth/verify");
  assert.equal(signedOut.status, 200);
  assert.equal(signedOut.data.valid, false);

  // A live session keeps its identity.
  global.fetch = reply(200, { valid: true, tsap_id: "MV000001" });
  const live = await api.apiGet("/api/auth/verify");
  assert.equal(live.status, 200);
  assert.equal(live.data.tsap_id, "MV000001");
  console.log("real client status probe ok");
})().catch((err) => { console.error(err); process.exit(1); });
`);
  const run = spawnSync(process.execPath, [probe], { encoding: "utf8" });
  assert.equal(run.status, 0, run.stdout + run.stderr);
  assert.match(run.stdout, /real client status probe ok/);
});

test("a 429 on a shared address reaches the member as a sentence in both languages", () => {
  // The generic middleware refusal is keyed on the client IP, which in India is a
  // shared address (CGNAT): the sentence must say the connection is shared rather
  // than accuse the reader, and it must exist in English too. It used to be a
  // Telugu-only line saying "you are trying too fast", so an English member was
  // shown the machine code `rate_limited` by the extractor's fallthrough.
  const here = path.dirname(fileURLToPath(import.meta.url));
  const out = fs.mkdtempSync(path.join(os.tmpdir(), "api-client-429-"));
  const build = spawnSync(
    process.execPath,
    [
      path.join(here, "..", "node_modules", "typescript", "bin", "tsc"),
      path.join(here, "..", "src", "lib", "api.ts"),
      path.join(here, "..", "src", "lib", "safe-media-path.ts"),
      "--outDir", out,
      "--module", "commonjs",
      "--target", "es2022",
      "--moduleResolution", "node",
      "--skipLibCheck",
      "--esModuleInterop",
    ],
    { encoding: "utf8" },
  );
  assert.equal(build.status, 0, build.stdout + build.stderr);

  const probe = path.join(out, "probe-429.cjs");
  fs.writeFileSync(probe, `
const assert = require("node:assert/strict");
const api = require(${JSON.stringify(path.join(out, "api.js"))});
const FIXED = {
  success: false, error: "rate_limited", limit: 5, window_seconds: 300, retry_after: 300,
  message_en: "Too many requests from this network just now. This address is shared with other people on the same connection, so the limit can be reached without you being the one who reached it. Please wait 300 seconds and try again.",
  message_telugu: "ఈ నెట్‌వర్క్ నుంచి ఇప్పుడే చాలా రిక్వెస్ట్‌లు వచ్చాయి. ఈ అడ్రస్ ఒకే కనెక్షన్ వాడేవాళ్లందరూ పంచుకుంటారు, కాబట్టి లిమిట్ మీరు కాకుండా వేరే ఎవరో దాటించి ఉండొచ్చు. 300 సెకన్ల తర్వాత మళ్లీ ప్రయత్నించండి.",
};
const LEGACY = { success: false, error: "rate_limited", limit: 5, window_seconds: 300, retry_after: 300,
  message_telugu: "చాలా fast గా try చేస్తున్నారు — 300 sec తర్వాత మళ్లీ try చెయ్యండి" };
const reply = (body) => async () =>
  new Response(JSON.stringify(body), { status: 429, headers: { "content-type": "application/json", "Retry-After": "300" } });

globalThis.window = { location: { origin: "https://manavivaha.in" } };
globalThis.document = { documentElement: { dataset: { lang: "en" } } };

(async () => {
  global.fetch = reply(FIXED);
  const english = await api.apiPost("/api/auth/forgot", {});
  assert.notEqual(english.error, "rate_limited", "an English member was shown the machine code");
  assert.match(english.error, /shared|network/i, english.error);
  assert.equal(english.retryAfter, 300);

  document.documentElement.dataset.lang = "te";
  const telugu = await api.apiPost("/api/auth/forgot", {});
  assert.match(telugu.error, /నెట్‌వర్క్/, telugu.error);
  assert.doesNotMatch(telugu.error, /fast గా try చేస్తున్నారు/, "the refusal still accuses the reader");

  // A body with no English sentence (an older deployment) must still not put the
  // machine code on screen.
  document.documentElement.dataset.lang = "en";
  global.fetch = reply(LEGACY);
  const legacy = await api.apiPost("/api/auth/forgot", {});
  assert.notEqual(legacy.error, "rate_limited");
  assert.ok(legacy.error.trim().length > 0);
  console.log("429 shared-address probe ok");
})().catch((err) => { console.error(err); process.exit(1); });
`);
  const run = spawnSync(process.execPath, [probe], { encoding: "utf8" });
  assert.equal(run.status, 0, run.stdout + run.stderr);
  assert.match(run.stdout, /429 shared-address probe ok/);
});
