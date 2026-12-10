import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import {
  CHOICE_COPY, CHOICE_KEYS, HINDU_ONLY_KEYS, MIN_CONFIRMED_FOR_COUNT,
  allowedChoiceKeys, buildSavePayload, choiceRows, choiceStateFrom, confirmedCount,
  hinduChoicesAllowed, mustHaveAllowed, mustHaveStateFrom, progressLine, setCounted, storedValues, toggleMustHave,
} from "../src/lib/match-fit-choices.mjs";
import { fitKeyLabel } from "../src/lib/match-fit-copy.mjs";

const panel = fs.readFileSync("src/components/FitChoicesPanel.tsx", "utf8");
const fit = fs.readFileSync("src/components/FitMatchesPanel.tsx", "utf8");
const lib = fs.readFileSync("src/lib/match-fit-choices.mjs", "utf8");

const STORED = {
  age_min: 24, age_max: 30, height_min: "5'4\"", height_max: "6'0\"",
  castes: ["Kamma"], sub_castes: ["Chowdary"], caste_no_bar: false,
  educations: ["B.Tech / B.E.", "M.Tech / M.E."], jobs: ["Software / IT Professional"],
  min_salary: "₹5 - 7 Lakhs / year", districts: ["Hyderabad", "Ranga Reddy"],
  states: ["TS", "AP"], states_explicit: false, marital_statuses: ["Never Married"],
  diet: "Vegetarian", mother_tongues: ["Telugu"], family_types: ["Nuclear"],
  notes: "n", confirmed: [], must_have: [],
};

test("the panel can count every choice the engine scores", () => {
  // Mirrors match_fit.NICE_KEYS; a key the engine scores must be confirmable here,
  // otherwise the count can never reach MIN_CONFIRMED_FOR_COUNT (the v3 defect).
  assert.deepEqual([...CHOICE_KEYS, ...HINDU_ONLY_KEYS].sort(), [
    "diet", "districts", "dosham", "educations", "family_types", "gothram_exclude", "height",
    "jobs", "min_salary", "mother_tongues", "rasis", "states", "stars", "sub_castes",
  ].sort());
  assert.equal(MIN_CONFIRMED_FOR_COUNT, 3);
});

test("three confirmations are reachable now, so the count can appear", () => {
  let s = choiceStateFrom(STORED, "Hindu");
  assert.equal(confirmedCount(s), 0);
  assert.match(progressLine(s, "en"), /Confirm 3 more/);
  for (const key of ["educations", "jobs", "districts"]) s = setCounted(s, key, true);
  assert.equal(confirmedCount(s), 3);
  assert.match(progressLine(s, "en"), /3 choices confirmed/);
  assert.match(progressLine(s, "te"), /[\u0c00-\u0c7f]/);
});

test("religion first: a Muslim or Christian member is never offered a Hindu-only choice", () => {
  const stored = { ...STORED, stars: ["Rohini"], rasis: ["Mesha"], gothram_exclude: true, dosham: "Yes" };
  for (const religion of ["Muslim", "Christian", "", undefined]) {
    const keys = allowedChoiceKeys(religion);
    for (const hindu of HINDU_ONLY_KEYS) assert.ok(!keys.includes(hindu), `${religion}:${hindu}`);
    const s = choiceStateFrom(stored, religion);
    for (const hindu of HINDU_ONLY_KEYS) assert.equal(s[hindu], undefined, `${religion}:${hindu}`);
  }
  assert.equal(hinduChoicesAllowed("Hindu"), true);
  const hinduState = choiceStateFrom(stored, "Hindu");
  for (const hindu of HINDU_ONLY_KEYS) assert.ok(hinduState[hindu], hindu);
  assert.deepEqual(choiceRows(hinduState, "Hindu").filter((k) => HINDU_ONLY_KEYS.includes(k)).length, 4);
  assert.deepEqual(choiceRows(choiceStateFrom(stored, "Muslim"), "Muslim").filter((k) => HINDU_ONLY_KEYS.includes(k)), []);
});

test("stored values are read, never invented", () => {
  assert.deepEqual(storedValues(STORED, "educations"), ["B.Tech / B.E.", "M.Tech / M.E."]);
  assert.deepEqual(storedValues(STORED, "diet"), ["Vegetarian"]);
  assert.deepEqual(storedValues({ diet: "Any" }, "diet"), []);
  assert.deepEqual(storedValues({ height_min: "5'4\"" }, "height"), ["5'4\""]);
  assert.deepEqual(storedValues({ gothram_exclude: true }, "gothram_exclude"), ["on"]);
  assert.deepEqual(storedValues({ gothram_exclude: "false" }, "gothram_exclude"), []);
  assert.deepEqual(storedValues({ educations: ["B.Tech", 5, " "] }, "educations"), ["B.Tech"]);
  assert.deepEqual(storedValues(null, "jobs"), []);
  // The stored TS/AP default is not a choice the member made.
  assert.deepEqual(storedValues(STORED, "states"), []);
  assert.deepEqual(storedValues({ ...STORED, states_explicit: true, states: ["TS"] }, "states"), ["TS"]);
});

test("an empty row can never be counted, and unknown keys are ignored", () => {
  let s = choiceStateFrom(STORED, "Hindu");
  assert.equal(setCounted(s, "mother_tongues", true).mother_tongues.counted, true);
  const emptied = { ...s, mother_tongues: { kind: "list", values: [], counted: false } };
  assert.equal(setCounted(emptied, "mother_tongues", true).mother_tongues.counted, false);
  assert.equal(setCounted(s, "bogus", true), s);
  assert.equal(confirmedCount(null), 0);
});

test("must-have is offered only for a choice the member actually made", () => {
  assert.equal(mustHaveAllowed(STORED, "age"), true);
  assert.equal(mustHaveAllowed(STORED, "castes"), true);
  assert.equal(mustHaveAllowed({ ...STORED, castes: [] }, "castes"), false);
  assert.equal(mustHaveAllowed({ ...STORED, caste_no_bar: true }, "castes"), false);
  assert.equal(mustHaveAllowed({ ...STORED, marital_statuses: [] }, "marital_statuses"), false);
  assert.equal(mustHaveAllowed(STORED, "jobs"), false);
  const m = toggleMustHave(mustHaveStateFrom({ must_have: ["age"] }), "castes", true);
  assert.deepEqual(m, { age: true, castes: true, marital_statuses: false });
  assert.equal(toggleMustHave(m, "jobs", true), m);
});

test("save payload re-sends everything stored and only counts confirmed choices", () => {
  let s = choiceStateFrom(STORED, "Hindu");
  s = setCounted(s, "educations", true);
  s = setCounted(s, "jobs", true);
  const p = buildSavePayload("M001", STORED, s, { age: true });
  for (const key of ["age_min", "age_max", "castes", "caste_no_bar", "marital_statuses", "notes"]) {
    assert.deepEqual(p[key], STORED[key], key);
  }
  assert.equal(p.tsap_id, "M001");
  assert.deepEqual(p.educations, STORED.educations);
  assert.deepEqual(p.confirmed.sort(), ["educations", "jobs"]);
  assert.deepEqual(p.must_have, ["age"]);
  assert.ok(!("states" in p), "the default states must not become an explicit choice");
  assert.ok(!("saved_at" in p));
  // Un-counting removes it from confirmed but keeps the stored values.
  const un = buildSavePayload("M001", STORED, setCounted(s, "jobs", false), {});
  assert.deepEqual(un.confirmed, ["educations"]);
  assert.deepEqual(un.jobs, STORED.jobs);
  assert.deepEqual(un.must_have, []);
});

test("a cleared height writes empty bounds instead of a stale range", () => {
  const s = choiceStateFrom(STORED, "Hindu");
  s.height = { kind: "range", values: [], counted: false };
  const p = buildSavePayload("M001", STORED, s, {});
  assert.equal(p.height_min, "");
  assert.equal(p.height_max, "");
});

test("panel never saves blind and is mounted once inside the flagged panel", () => {
  assert.ok(panel.includes("stored !== null"));
  assert.ok(panel.includes("buildSavePayload(myId, stored, state"));
  assert.ok(panel.includes("choiceStateFrom(prefs.data.preferences, who)"));
  assert.equal((fit.match(/<FitChoicesPanel/g) || []).length, 1);
  assert.ok(!/perfect|best match|guarantee|compatib|dangerouslySetInnerHTML/i.test(panel));
});

test("copy exists in both languages and every row label is real, not Other", () => {
  for (const lang of ["te", "en"]) {
    for (const k of Object.keys(CHOICE_COPY.en)) assert.ok(CHOICE_COPY[lang][k], `${lang}.${k}`);
    for (const key of [...CHOICE_KEYS, ...HINDU_ONLY_KEYS]) {
      assert.notEqual(fitKeyLabel(key, lang), lang === "en" ? "Other" : "ఇతర", key);
    }
  }
});

test("the library stays free of React and network code", () => {
  assert.ok(!/from "react"|fetch\(|apiGet|apiPost/.test(lib));
});

test("the confirm rows collapse behind a real button and keep their state", () => {
  assert.ok(panel.includes("aria-expanded={open}"));
  assert.ok(panel.includes('aria-controls="fit-choice-rows"'));
  assert.ok(panel.includes("onClick={() => setOpen((v) => !v)}"));
  assert.ok(panel.includes("progressLine(state, l)"));
  assert.ok(panel.includes('id="fit-choice-rows"'));
  assert.ok(panel.includes("hidden={!open}"));
  const must = panel.indexOf("{copy.mustTitle}");
  const collapsible = panel.indexOf('id="fit-choice-rows"');
  assert.ok(must > collapsible, "must-have section renders outside the collapsible rows");
  assert.ok(!panel.includes("{copy.count}"));
  assert.ok(panel.includes("aria-label={copy.countOne(label)}"));
  for (const lang of ["te", "en"]) {
    assert.equal(typeof CHOICE_COPY[lang].countOne, "function");
    assert.ok(CHOICE_COPY[lang].showChoices && CHOICE_COPY[lang].hideChoices);
  }
});
