/**
 * The "why this match" sheet must say only what one of the two members entered, and
 * must never imply the site checked anything. These tests pin that, because the copy
 * rules on this site were broken twice before by wording nobody tested.
 */
import test from "node:test";
import assert from "node:assert/strict";

import {
  SCORE_COPY,
  groupLabel,
  hasScore,
  readEligibility,
  shouldShowStatedLine,
  resultsCountLabel,
  COMPARISON_HEADING,
  kootaLabel,
  scoreAvailable,
  scoreSheetView,
  scoreSortParam,
} from "../src/lib/match-score-copy.mjs";

const FORBIDDEN = [/verif/i, /checked by/i, /guarantee/i, /compatib/i, /perfect/i, /best match/i, /\d+\s?%/];

const ROW = {
  version: "score-v1",
  total_bp: 920,
  must_missed: 0,
  as_of: "2026-12-21",
  components: [
    {
      name: "preferences",
      weight: 0.5,
      value_bp: 917,
      contribution_bp: 458,
      status: "scored",
      reciprocal: true,
      facts: [
        { group: "age", key: "age", status: "met", chose: ["24", "30"], listed: "26" },
        { group: "community", key: "castes", status: "met", chose: ["Reddy"], listed: "Reddy" },
        { group: "height", key: "height", status: "unknown", chose: ["5.0", "5.9"], listed: "" },
      ],
    },
    {
      name: "jathakam",
      weight: 0.3,
      value_bp: 897,
      contribution_bp: 269,
      status: "applicable",
      points: 26,
      points_max: 29,
      kootas: [{ key: "nadi", points: 0, max: 8 }, { key: "bhakoot", points: 7, max: 7 }],
      flags: { rajju_same: true, rajju_group: "Kantha", vedha: false },
      not_computed: [{ key: "vashya", points: 2 }, { key: "graha_maitri", points: 5 }],
      reference_only: true,
    },
    {
      name: "behaviour",
      weight: 0.2,
      value_bp: 966,
      contribution_bp: 193,
      status: "scored",
      facts: [{ kind: "accepted", count: 1, weight: 2.9 }, { kind: "viewed", count: 2, weight: 0.9 }],
    },
  ],
};

test("every line describes a fact a member entered, and never implies the site checked it", () => {
  for (const lang of ["te", "en"]) {
    const view = scoreSheetView(ROW, lang);
    const text = [view.title, view.note, ...view.lines, ...view.groups.map((g) => g.text)].join(" | ");
    for (const bad of FORBIDDEN) {
      assert.equal(bad.test(text), false, `${lang}: forbidden wording ${bad} in ${text}`);
    }
  }
});

test("the viewer's own choices show both values; an unlisted field says so and invents nothing", () => {
  const view = scoreSheetView(ROW, "en");
  assert.deepEqual(view.groups.map((g) => g.label), ["Age", "Community", "Height"]);
  assert.equal(view.groups[0].text, "Age: 26 (24, 30)");
  assert.equal(view.groups[1].text, "Community: Reddy (Reddy)");
  assert.equal(view.groups[2].text, "Height: Not listed");
  assert.ok(view.groups.every((g) => g.status));
});

test("jathakam appears as points and flags, and the uncomputed kootas are named", () => {
  const view = scoreSheetView(ROW, "en");
  const joined = view.lines.join(" | ");
  assert.match(joined, /Jathakam \(reference only\): 26 of 29 points/);
  assert.match(joined, /Nadi 0\/8/);
  assert.match(joined, /Vashya and Graha Maitri are not calculated/);
  assert.match(joined, /Same Rajju/);
  assert.equal(/Vedha/.test(joined), false, "a flag that is false must not appear");
});

test("a jathakam part that did not apply says so once and never says why", () => {
  const absent = {
    ...ROW,
    components: ROW.components.map((part) =>
      part.name === "jathakam"
        ? { name: "jathakam", weight: 0.3, value_bp: 500, contribution_bp: 150, status: "not_applicable", reason: "not_hindu" }
        : part),
  };
  const view = scoreSheetView(absent, "en");
  const joined = view.lines.join(" | ");
  assert.match(joined, /Jathakam is not used for this profile/);
  for (const leak of ["Hindu", "Muslim", "Christian", "not_hindu", "hidden", "restricted"]) {
    assert.equal(joined.includes(leak), false, "the reason must not reach the member: " + leak);
  }
});

test("the other member's preferences never appear as values", () => {
  const view = scoreSheetView(ROW, "en");
  assert.equal(view.lines.some((line) => /they want|they chose|their preference/i.test(line)), false);
  assert.match(view.lines.join(" | "), /Your profile meets what they are looking for/);
});

test("no percentage is produced for any part, in either language", () => {
  for (const lang of ["te", "en"]) {
    const view = scoreSheetView(ROW, lang);
    const text = [view.title, view.note, ...view.lines, ...view.groups.map((g) => g.text)].join(" ");
    assert.equal(/\d+\s?%/.test(text), false, text);
  }
});

test("garbage in gives an empty sheet, never a throw", () => {
  for (const bad of [null, undefined, 0, "", [], {}, { components: "x" }, { components: [null] }]) {
    const view = scoreSheetView(bad, "en");
    assert.equal(view.groups.length, 0);
    assert.equal(view.lines.length, 0);
    assert.equal(typeof view.title, "string");
  }
});

test("the control is decided by the server's answer, not by a build flag", () => {
  assert.equal(scoreAvailable({ compatibility_score_calculated: true }), true);
  assert.equal(scoreAvailable({ compatibility_score_calculated: false }), false);
  assert.equal(scoreAvailable({}), false);
  assert.equal(scoreAvailable(null), false);
  assert.equal(scoreSortParam("best_fit"), "score");
  assert.equal(scoreSortParam("newest"), "new");
  assert.equal(hasScore(ROW), false, "a bare score block is not a row");
  assert.equal(hasScore({ match_score: ROW }), true);
});

test("both languages are complete: no English leaking into Telugu, no missing key", () => {
  const te = Object.keys(SCORE_COPY.te).sort();
  const en = Object.keys(SCORE_COPY.en).sort();
  assert.deepEqual(te, en);
  for (const key of te) {
    assert.ok(String(SCORE_COPY.te[key]).length > 0, key);
  }
  // Telugu copy must not be romanised and must not fall back to the English sentence.
  for (const key of ["title", "preferences", "behaviour", "note", "jathakamAbsent"]) {
    assert.notEqual(SCORE_COPY.te[key], SCORE_COPY.en[key], key);
    assert.match(String(SCORE_COPY.te[key]), /[\u0C00-\u0C7F]/, key);
  }
});

test("group and koota labels are named, never a raw key", () => {
  assert.equal(groupLabel("community", "en"), "Community");
  assert.equal(groupLabel("nonsense", "en"), "Other");
  assert.equal(groupLabel("community", "te"), "కులం");
  assert.equal(kootaLabel("nadi", "en"), "Nadi");
  assert.equal(kootaLabel("nonsense", "en"), "Other");
  assert.equal(kootaLabel("nadi", "te"), "నాడి");
});

test("the eligibility line names what filtered the list, and the way out", () => {
  const stated = {
    eligibility_basis: "stated_preferences",
    stated_preferences_applied: true,
    stated_filter_label_en: "Showing people who match the choices you saved.",
    stated_filter_label_te: "మీరు దాచుకున్న ఎంపికలకు సరిపోయే ప్రొఫైల్స్ చూపిస్తున్నాం.",
    stated_filter: { summary_en: "community Reddy", summary_te: "సమాజం Reddy", fields: { castes: ["Reddy"] } },
  };
  const view = readEligibility(stated, "en");
  assert.equal(view.basis, "stated_preferences");
  assert.equal(view.action, "preferences");
  assert.equal(view.ignored, false);
  assert.equal(view.summary, "community Reddy");
  assert.match(view.label, /choices you saved/);
  const te = readEligibility(stated, "te");
  assert.match(te.summary, /[\u0C00-\u0C7F]/);
  const ignored = readEligibility({
    eligibility_basis: "plausibility_band",
    stated_filter_ignored: true,
    stated_filter_ignored_label_en: "Showing everyone, ignoring the choices you saved.",
    stated_filter_ignored_label_te: "మీరు దాచుకున్న ఎంపికలను పక్కన పెట్టి అందరినీ చూపిస్తున్నాం.",
  }, "en");
  assert.equal(ignored.ignored, true);
  assert.match(ignored.label, /ignoring the choices you saved/);
  const bandOnly = readEligibility({ eligibility_basis: "plausibility_band" }, "en");
  assert.equal(bandOnly.label, "");
  assert.equal(bandOnly.action, "widen");
  assert.equal(readEligibility(null, "en"), null);
});

test("the stated line never renders above an empty list that explains itself", () => {
  const stated = { basis: "stated_preferences", label: "Showing people who match the choices you saved.",
                   ignored: false, summary: "community NoSuchCommunity" };
  // with results, the line is true and renders
  assert.equal(shouldShowStatedLine(stated, 3), true);
  // empty list: the empty block names the choices and offers both controls, so the line
  // above it would contradict the sentence directly below it
  assert.equal(shouldShowStatedLine(stated, 0), false);
  // an ignored-choices line is a different line and is handled by its own block
  assert.equal(shouldShowStatedLine({ ...stated, ignored: true }, 3), false);
  // nothing stated, nothing to say
  assert.equal(shouldShowStatedLine({ basis: "plausibility_band", label: "", ignored: false }, 3), false);
  assert.equal(shouldShowStatedLine(null, 3), false);
});

test("the result count agrees with itself at 0, 1 and many, in both languages", () => {
  assert.equal(resultsCountLabel(0, "en"), "No matching profiles found");
  assert.equal(resultsCountLabel(1, "en"), "1 matching profile found");
  assert.equal(resultsCountLabel(13, "en"), "13 matching profiles found");
  for (const n of [0, 1, 13]) assert.doesNotMatch(resultsCountLabel(n, "en"), /1 matching profiles/);
  const te = [resultsCountLabel(0, "te"), resultsCountLabel(1, "te"), resultsCountLabel(13, "te")];
  for (const line of te) assert.match(line, /[\u0C00-\u0C7F]/);
  assert.equal(new Set(te).size, 3, "the three Telugu forms must not collapse into one string");
  assert.doesNotMatch(te.join(" "), /profiles found/i);
});

test("the comparison heading on the Telugu page is Telugu, not Telugu with an English noun", () => {
  assert.doesNotMatch(COMPARISON_HEADING.te, /[A-Za-z]/,
    "the Telugu heading must not carry a Latin word such as 'profiles'");
  assert.match(COMPARISON_HEADING.te, /[\u0C00-\u0C7F]/);
  assert.match(COMPARISON_HEADING.en, /profiles/);
});
