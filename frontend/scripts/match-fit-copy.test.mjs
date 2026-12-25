import test from "node:test";
import assert from "node:assert/strict";
import { FIT_COPY, fitCardLine, fitWhySheet, hiddenCounterLine, sortParam, fitKeyLabel } from "../src/lib/match-fit-copy.mjs";

const fit = { matched: 3, checked: 4, unknown: 1, show_count: true, percent: 75,
  checks: [{ key: "diet", status: "met" }, { key: "districts", status: "differs" }, { key: "x", status: "weird" }] };

test("card line has no percentage and omits not listed when zero", () => {
  assert.equal(fitCardLine(fit, "en"), "3 matched of 4 checked, 1 not listed");
  assert.equal(fitCardLine({ ...fit, unknown: 0 }, "en"), "3 matched of 4 checked");
  assert.ok(!/%/.test(fitCardLine(fit, "te")) && !/%/.test(fitCardLine(fit, "en")));
  assert.match(fitCardLine(fit, "te"), /^చూసిన 4 లో 3 సరిపోయాయి, 1 ఇవ్వలేదు$/);
});

test("the card counts sentences, not fields the engine looked at", () => {
  // A candidate's blank field is looked at and then said nothing about, so the
  // line counts the four that produced a sentence, not the five examined.
  const withBlank = { ...fit, checked: 5, shown: 4, matched: 3, unknown: 1 };
  assert.equal(fitCardLine(withBlank, "en"), "3 matched of 4 checked, 1 not listed");
  // A payload built before `shown` existed keeps reading checked.
  assert.equal(fitCardLine(fit, "en"), "3 matched of 4 checked, 1 not listed");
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
  const banned = /perfect|best match|compatib|guarantee|పర్ఫెక్ట్|కంపాటిబిలిటీ|గ్యారంటీ|హామీ|సంపూర్ణ|సామరస్యం|ఉత్తమ/i;
  for (const lang of Object.values(FIT_COPY))
    for (const v of Object.values(lang)) assert.ok(!banned.test(typeof v === "function" ? v(1, 2, 1) : v));
});

test("Arena #304-style break cases: garbage hidden input gives empty", () => {
  for (const bad of [true, "3", [1, 2], { age: true }, { age: "2" }, 2.5, { age: -1 }, { age: 1.5 }, null, NaN])
    assert.equal(hiddenCounterLine(bad, "en"), "", JSON.stringify(bad));
});

test("inherited keys never leak into labels or language fallback", () => {
  for (const k of ["constructor", "toString", "__proto__", "valueOf"]) {
    const s = fitWhySheet({ ...fit, checks: [{ key: "diet", status: k }] }, "en");
    assert.equal(s.rows[0].status, "unknown");
    assert.equal(typeof s.rows[0].label, "string");
    assert.equal(fitCardLine(fit, k), fitCardLine(fit, "te"));
    assert.equal(hiddenCounterLine({ a: 1 }, k), hiddenCounterLine({ a: 1 }, "te"));
  }
});

test("percent only renders for a finite number in 0..100", () => {
  for (const bad of [500, -5, null, undefined, true, [], "75", NaN, Infinity])
    assert.equal(fitWhySheet({ ...fit, percent: bad }, "en").percentLine, "", String(bad));
  assert.equal(fitWhySheet({ ...fit, percent: 0 }, "en").percentLine, "0% of checked choices");
  assert.equal(fitWhySheet({ ...fit, percent: 100 }, "en").percentLine, "100% of checked choices");
});

test("not listed never exceeds checked", () => {
  assert.equal(fitCardLine({ matched: 3, checked: 4, unknown: 99, show_count: true }, "en"), "3 matched of 4 checked, 4 not listed");
});

test("new choice keys have labels in both languages, never Other", () => {
  assert.equal(fitKeyLabel("mother_tongues", "en"), "Mother tongue");
  assert.equal(fitKeyLabel("family_types", "en"), "Family type");
  assert.notEqual(fitKeyLabel("mother_tongues", "te"), "ఇతర");
  assert.notEqual(fitKeyLabel("family_types", "te"), "ఇతర");
});
