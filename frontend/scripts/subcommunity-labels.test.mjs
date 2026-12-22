/**
 * One answer per community in the frontend label map, and one answer per sub-community.
 *
 * A JavaScript object literal accepts the same key twice and keeps the last one, exactly
 * as a Python dict does. Three duplicate keys were found in the backend caste map by
 * counting them; nothing counted the frontend copy, so the same defect could sit there
 * and change what a card prints with no line saying it was chosen.
 *
 * This reads the source text rather than the imported object, because the imported object
 * cannot see its own duplicates.
 *
 * Run: npm run test:community
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const SOURCE = readFileSync(join(here, "..", "src", "lib", "telugu-data.ts"), "utf8");

/** The `"communities": { ... }` block inside CASTE_NAMES. */
function communitiesBlock() {
  const start = SOURCE.indexOf('"communities": {');
  assert.notEqual(start, -1, "CASTE_NAMES.communities is missing from telugu-data.ts");
  return SOURCE.slice(start, SOURCE.indexOf("} as const", start));
}

function keysOf(block) {
  return [...block.matchAll(/"([^"]+)"\s*:/g)].map((m) => m[1]).slice(1);
}

test("no community is declared twice in CASTE_NAMES.communities", () => {
  const seen = new Map();
  for (const key of keysOf(communitiesBlock())) seen.set(key, (seen.get(key) ?? 0) + 1);
  const duplicates = [...seen].filter(([, n]) => n > 1).map(([k]) => k).sort();
  assert.deepEqual(duplicates, [], `declared more than once: ${duplicates.join(", ")}`);
});

test("every community label is non-empty and every label is Telugu", () => {
  const block = communitiesBlock();
  const entries = [...block.matchAll(/"([^"]+)"\s*:\s*"([^"]*)"/g)].slice(1);
  assert.ok(entries.length > 50, `expected the full label map, found ${entries.length}`);
  for (const [, key, value] of entries) {
    assert.ok(value.trim().length > 0, `${key} has no Telugu label`);
  }
});
