// Guard for FLT-04: the community list follows the religion filter.
//
// The panel used one flat caste list and nine hardcoded Hindu quick chips, so a
// Muslim or Christian search was offered Hindu caste names and a Hindu search was
// offered the Muslim and Christian lists. The fix has two halves that can drift
// apart: the list must be drawn from the religion's own pool, and a caste that the
// new religion does not carry must be cleared when the religion changes.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const client = readFileSync(join(here, "..", "src", "app", "(telugu)", "matches", "page-client.tsx"), "utf8");

test("the caste list is drawn from the religion's own community list", () => {
  assert.match(client, /COMMUNITIES_BY_RELIGION/, "the per-religion lists must be imported");
  assert.match(client, /const communityPool = useMemo\(\s*\(\) => \(filters\.religion \? \(COMMUNITIES_BY_RELIGION\[filters\.religion\] \|\| CASTES\) : CASTES\)/);
  assert.match(client, /if \(!casteSearch\) return communityPool;/, "the visible list must start from the pool, not from the flat CASTES list");
  assert.match(client, /return communityPool\.filter\(/, "the search inside the list must search the pool too");
});

test("no hardcoded Hindu quick chip survives a non-Hindu religion", () => {
  assert.match(client, /const quickCastes = useMemo\(\s*\(\) => \[[^\]]*\]\.filter\(\(c\) => communityPool\.includes\(c\)\)/, "the chips must be filtered through the pool");
  assert.match(client, /\{quickCastes\.length > 0 && <div className="flex flex-wrap gap-1">/, "the chip row must disappear when the pool has none of them");
  assert.match(client, /\{quickCastes\.map\(\(c\) => \{/, "the row must render the filtered chips");
});

test("changing the religion clears a caste the new religion does not carry", () => {
  assert.match(client, /const pool = value \? \(COMMUNITIES_BY_RELIGION\[value\] \|\| CASTES\) : CASTES;/);
  assert.match(client, /const kept = selected\.filter\(\(item\) => pool\.includes\(item\)\);/);
  assert.match(client, /if \(kept\.length !== selected\.length\) \{\s*next\.caste = kept\.join\(","\);\s*next\.sub_caste = "";/);
});
