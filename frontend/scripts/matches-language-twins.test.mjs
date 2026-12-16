// Guard for WT-02: the two language pages are true twins, and the bracket rule
// is the one the site actually uses.
//
// Rule 1: a value carries the English name in brackets only on the Telugu page,
//         and only when the value has no Telugu name.
// Rule 2: never print a bracket whose text is identical to the text beside it.
//         This is not the suppression rule 1 forbids: rule 1 stops a wrong value
//         being hidden, rule 2 removes a pure repetition such as Other (Other).
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { englishBracket } from "../src/lib/language-bracket.mjs";
import { CASTE_TELUGU, DISTRICT_TELUGU } from "../src/lib/telugu-data.ts";

const here = dirname(fileURLToPath(import.meta.url));
const client = readFileSync(join(here, "..", "src", "app", "(telugu)", "matches", "page-client.tsx"), "utf8");
const helper = readFileSync(join(here, "..", "src", "lib", "language-bracket.mjs"), "utf8");

test("rule 1: no bracket on the English page, and none beside a translated value", () => {
  assert.equal(englishBracket("Hyderabad", "Hyderabad", false, false), "");
  assert.equal(englishBracket("రెడ్డి", "Reddy", true, true), "", "a translated value must stand alone");
});

test("rule 2: no bracket whose text equals the text beside it", () => {
  assert.equal(englishBracket("Other", "Other", true, false), "", "Other (Other) must not print");
  assert.equal(englishBracket("USA / NRI", "USA / NRI", true, false), "");
});

test("a bracket still prints when it adds the other language", () => {
  assert.equal(englishBracket("రెడ్డి", "Reddy", true, false), "(Reddy)");
  assert.equal(englishBracket("", "Reddy", true, false), "(Reddy)");
});

test("the bracket is suppressed for those two reasons and no other", () => {
  const guards = helper.split("\n").filter((line) => /if \(.+\) return "";/.test(line)).map((line) => line.trim());
  assert.deepEqual(guards, [
    'if (!te) return "";',
    'if (hasTeluguName) return "";',
    'if (!raw) return "";',
    'if (String(raw) === String(displayed)) return "";',
  ], "the helper grew or lost a suppression reason");
});

test("every list site goes through the helper, so no site can drift", () => {
  const calls = [...client.matchAll(/englishBracket\(/g)].length;
  assert.equal(calls, 8, `found ${calls} helper calls, expected two per site on four sites`);
  const literals = client.split("\n").filter((line) => /\{te && !(?:CASTE|DISTRICT)_TELUGU\[[cd]\] && <span/.test(line));
  assert.deepEqual(literals, [], "a site still builds its own bracket instead of using the helper");
  const bare = client.split("\n").filter((line) => />\(\{(?:c|d)\}\)</.test(line));
  assert.deepEqual(bare, [], "a bracket is still hard-coded in the markup");
});

test("the rule is written down in the code a reader will open", () => {
  assert.match(helper, /Never print a bracket whose text is identical to the text beside it/);
  assert.match(helper, /not the suppression rule 1 forbids/);
  assert.match(client, /Telugu page {2}- a value shows its Telugu name, and carries the English name/);
});

test("the translations these rules depend on still exist", () => {
  assert.ok(Object.keys(CASTE_TELUGU).length > 20, "the caste translation table went missing");
  assert.ok(Object.keys(DISTRICT_TELUGU).length > 20, "the district translation table went missing");
});
