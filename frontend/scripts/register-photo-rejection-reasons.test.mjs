import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const source = readFileSync(join(here, "..", "src", "app", "(telugu)", "register", "page-client.tsx"), "utf8");
const whitelist = source.match(/const PHOTO_REJECTION_REASONS = new Set\(\[([\s\S]*?)\]\);/);

test("COMPRESSED registration rejection is routed to the photo card", () => {
  assert.ok(whitelist, "the curated photo rejection whitelist must remain identifiable");
  const reasons = [...whitelist[1].matchAll(/"([A-Z_]+)"/g)].map((match) => match[1]);
  assert.ok(reasons.includes("COMPRESSED"), "COMPRESSED must not fall through to the page-level form error summary");
  assert.match(source, /if \(reason && PHOTO_REJECTION_REASONS\.has\(reason\)\)[\s\S]{0,500}setPhotoServerError\(photoMessage \|\| registrationFailureMessage\(d, te\)\)/,
    "whitelisted photo reasons must be attached to the photo card");
});
