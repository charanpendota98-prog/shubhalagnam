/**
 * The /requests plan fallback is a copy of the backend catalogue.
 *
 * When /api/plans fails, the requests page renders PLANS_FALLBACK, and its Telugu
 * bullets have to say exactly what the API would have said. A copy of data is only
 * safe if something fails when the original changes, so this guard compares the
 * two: backend/interest.py PLANS[code].perksTe against the fallback's perksTe for
 * every plan the fallback carries.
 *
 * Adding a plan to the fallback without adding it to the backend fails here, and
 * so does editing one side's wording. The fix is always to make them agree, never
 * to loosen this file.
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const BACKEND = path.join(ROOT, "..", "backend", "interest.py");
const REQUESTS = path.join(ROOT, "src", "app", "(telugu)", "requests", "page-client.tsx");

function backendBullets() {
  const source = fs.readFileSync(BACKEND, "utf8");
  const out = new Map();
  for (const m of source.matchAll(/"([A-Z_0-9]+)":\s*\{(.*?)\n    \},/gs)) {
    const perksTe = m[2].match(/"perksTe":\s*(\[[^\]]*\])/s);
    if (!perksTe) continue;
    out.set(m[1], JSON.parse(perksTe[1]));
  }
  return out;
}

function fallbackBullets() {
  const source = fs.readFileSync(REQUESTS, "utf8");
  const block = source.match(/const PLANS_FALLBACK: Plan\[\] = \[(.*?)\n\];/s);
  assert.ok(block, "PLANS_FALLBACK not found in the requests page");
  const out = new Map();
  for (const m of block[1].matchAll(/code:\s*"([A-Z_0-9]+)"(.*?)(?=\n  \{ code:|\s*$)/gs)) {
    const perksTe = m[2].match(/perksTe:\s*(\[[^\]]*\])/s);
    assert.ok(perksTe, `fallback plan ${m[1]} has no Telugu bullets`);
    out.set(m[1], JSON.parse(perksTe[1]));
  }
  return out;
}

test("the requests fallback carries the backend's Telugu bullets verbatim", () => {
  const backend = backendBullets();
  const fallback = fallbackBullets();
  assert.ok(fallback.size >= 4, `expected the four paid plans, found ${fallback.size}`);
  for (const [code, bullets] of fallback) {
    assert.ok(backend.has(code), `${code} is in the fallback but not in backend/interest.py`);
    assert.deepEqual(
      bullets,
      backend.get(code),
      `${code} fallback bullets differ from backend/interest.py PLANS[${code}].perksTe; make them agree`,
    );
  }
});
