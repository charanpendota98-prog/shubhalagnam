import test from "node:test";
import assert from "node:assert/strict";
import { FIT_COPY, fitCardLine, fitWhySheet, hiddenCounterLine, sortParam } from "../src/lib/match-fit-copy.mjs";

const fit = { matched: 3, checked: 4, unknown: 1, show_count: true, percent: 75,
  checks: [{ key: "diet", status: "met" }, { key: "districts", status: "differs" }, { key: "x", status: "weird" }] };

test("card line has no percentage and omits not listed when zero", () => {
  assert.equal(fitCardLine(fit, "en"), "3 matched of 4 checked, 1 not listed");
  assert.equal(fitCardLine({ ...fit, unknown: 0 }, "en"), "3 matched of 4 checked");
  assert.ok(!/%/.test(fitCardLine(fit, "te")) && !/%/.test(fitCardLine(fit, "en")));
  assert.match(fitCardLine(fit, "te"), /^చూసిన 4 లో 3 సరిపోయాయి, 1 ఇవ్వలేదు$/);
});

test("under 3 confirmed or bad input shows no count", () => {
  assert.equal(fitCardLine({ ...fit, show_count: false }), "");
  assert.equal(fitCardLine(null), "");
  assert.equal(fitCardLine({ show_count: true, checked: 0 }), "");
  assert.equal(fitCardLine({ show_count: "true", checked: 3 }), "");
  assert.equal(fitCardLine({ show_count: true, checked: 2, matched: 9, unknown: -4 }, "en"), "2 matched of 2 checked");
});

test("percentage only in the why sheet; unknown statuses fall back to not listed", () => {
  const s = fitWhySheet(fit, "en");
  assert.equal(s.percentLine, "75% of checked choices");
  assert.deepEqual(s.rows.map((r) => r.status), ["met", "differs", "unknown"]);
  assert.equal(fitWhySheet({ ...fit, show_count: false }, "en").percentLine, "");
  assert.ok(fitWhySheet({ ...fit, show_count: false }, "en").note);
});

test("hidden counter sums per-field counts, empty when zero", () => {
  assert.equal(hiddenCounterLine({ castes: 2, age: 1 }, "en"), "3 hidden");
  assert.equal(hiddenCounterLine({}, "en"), "");
  assert.equal(hiddenCounterLine(undefined, "en"), "");
});

test("Newest is default; best_fit is opt-in", () => {
  assert.equal(sortParam(undefined), "");
  assert.equal(sortParam("newest"), "");
  assert.equal(sortParam("best_fit"), "best_fit");
});

test("banned words never appear in any copy", () => {
  const banned = /perfect|best match|compatib|guarantee|పర్ఫెక్ట్|కంపాటిబిలిటీ|గ్యారంటీ/i;
  for (const lang of Object.values(FIT_COPY))
    for (const v of Object.values(lang)) assert.ok(!banned.test(typeof v === "function" ? v(1, 2, 1) : v));
});
