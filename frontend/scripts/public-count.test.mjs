// Guard for MT-08's count rule.
//
// Below five the page shows a count-free phrase, never the number, and the phrase
// is the same string for every count below five so one match cannot be told from
// three. Five is one constant in one place.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DEFAULT_MATCH_FILTERS } from "../src/lib/match-filter-query.mjs";
import {
  PUBLIC_COUNT_THRESHOLD,
  PUBLIC_COUNT_FILTER_KEYS,
  publicCountLine,
  publicCountCta,
  matchCountQuery,
  hasActiveFilters,
} from "../src/lib/public-count.mjs";

test("the threshold is five and it is the only place it is written", () => {
  assert.equal(PUBLIC_COUNT_THRESHOLD, 5);
});

test("zero is a phrase with a way forward, never a bare zero", () => {
  for (const te of [true, false]) {
    const line = publicCountLine(0, te);
    assert.ok(line && !/\d/.test(line), `zero printed a number: ${line}`);
    assert.ok(!/\b0\b/.test(line));
  }
});

test("one to four share one phrase, so one match cannot be told from four", () => {
  const te = [1, 2, 3, 4].map((n) => publicCountLine(n, true));
  const en = [1, 2, 3, 4].map((n) => publicCountLine(n, false));
  assert.equal(new Set(te).size, 1, `Telugu below-five lines differ: ${JSON.stringify(te)}`);
  assert.equal(new Set(en).size, 1, `English below-five lines differ: ${JSON.stringify(en)}`);
  for (const line of [...te, ...en]) assert.ok(!/\d/.test(line), `a below-five line printed a number: ${line}`);
});

test("five and above print the number", () => {
  assert.match(publicCountLine(5, false), /^5 profiles match these filters$/);
  assert.match(publicCountLine(37, true), /37/);
});

test("an unknown count renders nothing rather than a zero", () => {
  assert.equal(publicCountLine(null, false), null);
  assert.equal(publicCountLine(null, true), null);
  assert.equal(publicCountLine(undefined, false), null);
  assert.equal(publicCountLine(NaN, false), null);
  assert.equal(publicCountLine(-1, false), null);
});

test("the action is one register link, in both languages", () => {
  assert.match(publicCountCta(false), /Register free/);
  assert.match(publicCountCta(true), /రిజిస్టర్/);
});

test("every filter the page may count by is one the backend accepts", () => {
  // The backend rejects an unknown count filter with 400 rather than ignoring it,
  // so a filter added on the page and not here would turn the count line into an
  // error instead of a number. Read the list from the source that enforces it.
  const main = readFileSync(new URL("../../backend/main.py", import.meta.url), "utf8");
  const block = main.slice(main.indexOf("_MATCH_COUNT_FILTERS = ("));
  const allowed = new Set(
    block.slice(0, block.indexOf(")")).match(/"([a-z_]+)"/g).map((token) => token.replace(/"/g, "")),
  );
  assert.ok(allowed.size > 10, "could not read the backend filter list");
  for (const key of PUBLIC_COUNT_FILTER_KEYS) {
    assert.ok(allowed.has(key), `${key} is counted by the page but rejected by /api/match-count`);
  }
});

test("member-only keys never reach the count", () => {
  const query = matchCountQuery({
    gender: "Bride", caste: "Reddy", age_min: 24, age_max: 32, verified_only: true,
    sort: "new", limit: 30, offset: 60, exclude_viewed: true, exclude_interested: true,
  });
  const sent = new URLSearchParams(query);
  assert.equal(sent.get("gender"), "Bride");
  assert.equal(sent.get("caste"), "Reddy");
  assert.equal(sent.get("verified_only"), "true");
  for (const key of ["sort", "limit", "offset", "exclude_viewed", "exclude_interested", "group_by"]) {
    assert.equal(sent.get(key), null, `${key} was sent to the count`);
  }
});

test("defaults are dropped, so the count is of the same set the results area lists", () => {
  const sent = new URLSearchParams(matchCountQuery({ gender: "", age_min: 0, verified_only: false, q: "" }));
  assert.equal([...sent.keys()].length, 0);
});

test("with no filter applied the line names the site, not a filter nobody set", () => {
  const te = publicCountLine(37, true, false);
  const en = publicCountLine(37, false, false);
  assert.match(en, /^37 profiles are on the site$/);
  assert.ok(!/filters/i.test(en), `unfiltered English still mentions filters: ${en}`);
  assert.ok(!/ఫిల్టర్లు|ఫిల్టర్లకు/.test(te), `unfiltered Telugu still mentions filters: ${te}`);
  // The same count, said both ways, must not be the same sentence.
  assert.notEqual(publicCountLine(37, false, true), en);
});

test("zero with no filter says the site is empty, not that a filter matched nothing", () => {
  const en = publicCountLine(0, false, false);
  assert.match(en, /No profiles are listed on the site yet/);
  assert.ok(!/match/i.test(en), en);
});

test("the page's own defaults are not a filter the visitor chose", () => {
  const defaults = { ...DEFAULT_MATCH_FILTERS };
  assert.equal(hasActiveFilters(defaults), false, "the untouched page counted as filtered");
  assert.equal(hasActiveFilters({ ...defaults, caste: "Reddy" }), true);
  assert.equal(hasActiveFilters({ ...defaults, age_max: 40 }), true);
  assert.equal(hasActiveFilters({ ...defaults, q: "Anitha" }), true);
  assert.equal(hasActiveFilters({ ...defaults, verified_only: true }), true);
  assert.equal(hasActiveFilters({ ...defaults, caste: "" }), false);
});
