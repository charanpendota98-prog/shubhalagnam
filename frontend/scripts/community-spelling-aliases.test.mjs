/**
 * A retired community spelling must reach the picker's search.
 *
 * Batch 2 merged five duplicate community spellings, so a member who knows
 * their community by the name the list used to offer types that name and the
 * substring search finds nothing: "moghal" is not a substring of "mughal".
 * The fix is a retired-spelling map carried from the catalogue to the picker
 * and read by the search filter.
 *
 * The map existing is not the fix. Two things have to hold for a member to see
 * it, and each fails silently on its own:
 *
 *   1. the search filter READS the map. Without the clause, the map is inert
 *      and every other guard stays green, because the data is right and
 *      nothing consults it.
 *   2. the map is passed to the picker whose options are the labels it keys
 *      on. The keys are COMMUNITY labels, so a map handed to the sub-caste
 *      picker can never fire: its options are sub-caste labels, and
 *      "Mughal (Any)" is not a key.
 *
 * Both are asserted against the source, because neither is observable from the
 * data and neither needs a browser to check.
 */
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(here, "..");
const page = fs.readFileSync(path.join(frontendRoot, "src/app/(telugu)/register/page-client.tsx"), "utf8");
const teluguData = fs.readFileSync(path.join(frontendRoot, "src/lib/telugu-data.ts"), "utf8");
const catalogue = JSON.parse(fs.readFileSync(path.resolve(frontendRoot, "..", "backend/community_catalog.json"), "utf8"));

/** The exported map, read as source because it is a TS module the runner cannot import. */
function retiredMap() {
  const start = teluguData.indexOf("export const RETIRED_COMMUNITY_SPELLINGS");
  assert.notEqual(start, -1, "telugu-data.ts has no RETIRED_COMMUNITY_SPELLINGS export");
  const block = teluguData.slice(start, teluguData.indexOf("};", start));
  const map = {};
  for (const line of block.split("\n")) {
    const m = line.match(/^\s*"?([A-Za-z][A-Za-z ()/.'-]*)"?:\s*\[(.*)\],?\s*$/);
    if (!m) continue;
    map[m[1].trim()] = Array.from(m[2].matchAll(/"([^"]+)"/g), (x) => x[1]);
  }
  return map;
}

test("the picker's search reads the retired-spelling map", () => {
  // The clause that makes typing a retired spelling find its survivor.
  assert.match(
    page,
    /aliases\s*&&\s*\(aliases\[o\]\s*\|\|\s*\[\]\)\.some\(/,
    "the sub-caste/community search no longer reads `aliases`, so a retired spelling finds nothing and the map is inert",
  );
  assert.match(
    page,
    /\[options,\s*q,\s*teMap,\s*aliases\]/,
    "the search memo does not list `aliases` in its dependencies, so it will not re-run when the map arrives",
  );
});

test("EVERY community picker is given the map, not just one of them", () => {
  // The register page renders its fields twice: the quick path, which is the mode the page
  // starts in, and step 1 of the full form. A map wired into one of them closes the gap for
  // whoever takes that path and leaves it open for everybody else, which is how this test
  // failed the first time it ran: the quick path had no aliases prop at all.
  const blocks = Array.from(page.matchAll(/<SearchSelect\b[\s\S]*?\/>/g), (m) => m[0]);
  const communityPickers = blocks.filter((b) => /options=\{casteOpts\}/.test(b));
  assert.ok(communityPickers.length >= 2, `found ${communityPickers.length} community pickers, expected the quick path and step 1`);
  const unwired = communityPickers.filter((b) => !/aliases=\{RETIRED_COMMUNITY_SPELLINGS\}/.test(b));
  assert.deepEqual(
    unwired.map((b) => (b.match(/label=\{([^}]+)\}/) || [])[1]),
    [],
    "a community picker is not given the retired-spelling map, so typing a retired spelling finds nothing on that path",
  );
  assert.match(page, /^\s*RETIRED_COMMUNITY_SPELLINGS,\s*$/m, "page-client.tsx does not import RETIRED_COMMUNITY_SPELLINGS");
});

test("every retired spelling maps a real community label to a different one", () => {
  const map = retiredMap();
  assert.ok(Object.keys(map).length >= 5, `the map holds ${Object.keys(map).length} entries, the merge was five`);
  for (const [surviving, retired] of Object.entries(map)) {
    // Communities live under a religion key: muslim_subcastes, hindu_subcastes, christian_denominations.
    const offered = Object.entries(catalogue)
      .filter(([, v]) => v && typeof v === "object" && !Array.isArray(v))
      .flatMap(([, v]) => Object.keys(v));
    assert.ok(offered.includes(surviving), `${surviving} is not a community label in the catalogue, so the alias can never fire`);
    for (const old of retired) {
      assert.notEqual(old, surviving, `${surviving} maps to itself`);
      assert.ok(!offered.includes(old), `${old} is still offered as its own community, so it did not need retiring`);
    }
  }
});
