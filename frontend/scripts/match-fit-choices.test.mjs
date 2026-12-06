import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { CHOICE_KEYS, CHOICE_COPY, choiceStateFrom, toggleOption, setAny, setCounted, buildSavePayload } from "../src/lib/match-fit-choices.mjs";
import { fitKeyLabel } from "../src/lib/match-fit-copy.mjs";

const panel = fs.readFileSync("src/components/FitChoicesPanel.tsx", "utf8");
const fit = fs.readFileSync("src/components/FitMatchesPanel.tsx", "utf8");
const copySrc = fs.readFileSync("src/lib/match-fit-copy.mjs", "utf8");

const STORED = { age_min: 24, age_max: 30, height_min: "5'4\"", height_max: "6'0\"", castes: ["Kamma"], sub_castes: [],
  caste_no_bar: false, educations: ["B.Tech"], jobs: ["Software"], min_salary: "Any", districts: ["Hyderabad"],
  states: ["TS", "AP"], states_explicit: false, marital_statuses: ["Never Married"], diet: "Any", notes: "n",
  confirmed: ["diet", "stars"], must_have: ["age"], saved_at: "x" };

test("only the two non-Hindu-only rows exist", () => {
  assert.deepEqual([...CHOICE_KEYS], ["mother_tongues", "family_types"]);
  for (const hindu of ["stars", "rasis", "gothram_exclude", "dosham"]) assert.ok(!panel.includes(hindu), hindu);
});

test("state reads stored values, tolerates junk", () => {
  const s = choiceStateFrom({ mother_tongues: ["Telugu", 5, " "], family_types: "Joint", confirmed: ["mother_tongues"] });
  assert.deepEqual(s.mother_tongues, { values: ["Telugu"], counted: true });
  assert.deepEqual(s.family_types, { values: [], counted: false });
  assert.deepEqual(choiceStateFrom(null).mother_tongues, { values: [], counted: false });
});

test("Any stores [] and un-counts; emptying a row un-counts it", () => {
  let s = choiceStateFrom({ mother_tongues: ["Telugu", "Hindi"], confirmed: ["mother_tongues"] });
  assert.deepEqual(setAny(s, "mother_tongues").mother_tongues, { values: [], counted: false });
  s = toggleOption(toggleOption(s, "mother_tongues", "Telugu"), "mother_tongues", "Hindi");
  assert.deepEqual(s.mother_tongues, { values: [], counted: false });
  assert.equal(setCounted(s, "mother_tongues", true).mother_tongues.counted, false);
  assert.equal(toggleOption(s, "bogus", "x"), s);
});

test("save payload re-sends everything stored and edits only its own keys", () => {
  let s = choiceStateFrom(STORED);
  s = toggleOption(s, "mother_tongues", "Telugu");
  s = setCounted(s, "mother_tongues", true);
  const p = buildSavePayload("M001", STORED, s);
  for (const k of ["age_min", "age_max", "height_min", "height_max", "castes", "educations", "jobs", "min_salary", "districts", "marital_statuses", "diet", "notes", "must_have"]) {
    assert.deepEqual(p[k], STORED[k], k);
  }
  assert.equal(p.tsap_id, "M001");
  assert.deepEqual(p.mother_tongues, ["Telugu"]);
  assert.deepEqual(p.family_types, []);
  assert.deepEqual(p.confirmed, ["diet", "stars", "mother_tongues"]);   // other confirmations kept
  assert.ok(!("states" in p), "default states must not become an explicit choice");
  assert.ok(!("saved_at" in p));
});

test("explicit states are kept; unconfirming removes only our keys", () => {
  const stored = { ...STORED, states_explicit: true, states: ["TS"], mother_tongues: ["Urdu"], confirmed: ["diet", "mother_tongues"] };
  const s = setCounted(choiceStateFrom(stored), "mother_tongues", false);
  const p = buildSavePayload("M001", stored, s);
  assert.deepEqual(p.states, ["TS"]);
  assert.deepEqual(p.confirmed, ["diet"]);
  assert.deepEqual(p.mother_tongues, ["Urdu"]);
});

test("panel never saves blind, is mounted once inside the flagged panel", () => {
  assert.ok(panel.includes("stored !== null"));
  assert.ok(panel.includes("buildSavePayload(myId, stored, state)"));
  assert.equal((fit.match(/<FitChoicesPanel/g) || []).length, 1);
});

test("copy exists in both languages and labels are real, not Other", () => {
  for (const lang of ["te", "en"]) {
    for (const k of Object.keys(CHOICE_COPY.en)) assert.ok(CHOICE_COPY[lang][k], `${lang}.${k}`);
    for (const key of CHOICE_KEYS) assert.notEqual(fitKeyLabel(key, lang), lang === "en" ? "Other" : "ఇతర");
  }
  assert.ok(!copySrc.includes("mother_tongues: \"మాతృభాష\", family_types: \"కుటుంబ రకం\", // NEEDS"), "marker cleared on the two reviewed labels");
});
