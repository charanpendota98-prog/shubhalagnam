// Guard for FLT-03: every range is a minimum and a maximum, and a minimum above
// the maximum is corrected visibly rather than silently.
//
// Age and height already did this. Salary corrected by clearing the other bound,
// which widened the search to "any salary" and dropped the member's own maximum
// off the form with no explanation. The three ranges must keep the same shape.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const client = readFileSync(join(here, "..", "src", "app", "(telugu)", "matches", "page-client.tsx"), "utf8");

test("every range filter has both a minimum and a maximum control", () => {
  for (const key of ["age_min", "age_max", "height_min", "height_max", "salary_min", "salary_max"]) {
    assert.ok(client.includes(`filters.${key}`), `${key} has no control bound to it`);
  }
});

test("a minimum above the maximum is corrected to the chosen value, not cleared", () => {
  assert.match(client, /if \(adjusted\) \{\s*next\.salary_min = value;\s*next\.salary_max = value;/, "salary must snap both bounds to the chosen value");
  assert.ok(!/next\.salary_max = 0;/.test(client), "salary must not clear the other bound");
  assert.ok(!/next\.salary_min = 0;/.test(client), "salary must not clear the other bound");
  assert.match(client, /const adjusted = min > max;/, "age keeps its correction");
  assert.match(client, /if \(key === "height_min"\) next\.height_max = value;/, "height keeps its correction");
});

test("the correction is said out loud, in both languages, for all three ranges", () => {
  for (const notice of ["ageAdjusted", "heightAdjusted", "salaryAdjusted"]) {
    assert.match(client, new RegExp(`\\{${notice} && <p role="status"`), `${notice} has no visible notice`);
  }
  assert.match(client, /Minimum salary cannot exceed maximum salary/);
  assert.match(client, /కనిష్ఠ జీతం గరిష్ఠ జీతాన్ని మించకూడదు/);
});

test("the chosen bounds persist in the URL", () => {
  assert.match(client, /params\.set\(key, String\(value\)\)/, "filters must be mirrored into the address bar");
  assert.match(client, /if \(\(key === "age_min" \|\| key === "age_max"\) && value === DEFAULT_FILTERS\[key\]\) return;/, "only defaults are left out of the URL");
});
