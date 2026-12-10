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
