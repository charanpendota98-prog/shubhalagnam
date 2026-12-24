import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

// A whitelist with no test is a list that loses members quietly, and COMPRESSED already
// fell off this one once: the message was right and it rendered at the top of the form
// instead of beside the photo. This reads the codes the backend can actually emit and
// holds the curated list to them.
const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "../..");
const page = fs.readFileSync(
  path.join(root, "frontend/src/app/(telugu)/register/page-client.tsx"),
  "utf8",
);
const backendDir = path.join(root, "backend");

function curated() {
  const start = page.indexOf("const PHOTO_REJECTION_REASONS = new Set([");
  assert.ok(start > -1, "the curated photo rejection list is gone");
  const end = page.indexOf("]);", start);
  const body = page.slice(start, end);
  return new Set([...body.matchAll(/"([A-Z][A-Z0-9_]+)"/g)].map((m) => m[1]));
}

function emitted() {
  const codes = new Set();
  for (const file of ["photo_validate.py", "photo_face.py", "photo_text.py"]) {
    const full = path.join(backendDir, file);
    if (!fs.existsSync(full)) continue;
    const source = fs.readFileSync(full, "utf8");
    for (const m of source.matchAll(/_fail\(\s*"([A-Z][A-Z0-9_]+)"/g)) codes.add(m[1]);
    const reasons = source.indexOf("REASONS = {");
    if (reasons > -1) {
      const block = source.slice(reasons, source.indexOf("\n}", reasons));
      for (const m of block.matchAll(/^\s*"([A-Z][A-Z0-9_]+)":/gm)) codes.add(m[1]);
    }
  }
  // Outcomes, not refusals: these are not shown as photo-card errors.
  for (const code of ["OK", "PASS", "SKIPPED", "REVIEW"]) codes.delete(code);
  return codes;
}

test("every photo rejection code the backend emits renders on the photo card", () => {
  const list = curated();
  const missing = [...emitted()].filter((code) => !list.has(code)).sort();
  assert.deepEqual(missing, [], `not on the photo card, so they fall through to the page banner: ${missing.join(", ")}`);
});

test("the list carries the codes that already fell through once", () => {
  const list = curated();
  for (const code of ["COMPRESSED", "LOW_RES", "TOO_BIG", "BLURRY"]) {
    assert.ok(list.has(code), `${code} is not on the photo card`);
  }
});
