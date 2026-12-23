import test from "node:test";
import assert from "node:assert/strict";
import { widenedNotice, widenedStepText } from "../src/lib/match-widened-notice.mjs";

const age = { key: "age", stated: [40, 45], widened_to: [37, 48], detail: "age 40-45 widened to 37-48" };
const caste = { key: "caste", detail: "community choice not applied" };
const marital = { key: "marital_status", detail: "marital status not applied" };

test("the age step is composed from the numbers, in both languages", () => {
  assert.equal(widenedStepText(age, false), "age 40-45 widened to 37-48");
  assert.equal(widenedStepText(age, true), "వయస్సు 40-45 నుంచి 37-48 కి సడలించాం");
});

test("community and marital status each have their own Telugu, not a literal", () => {
  assert.equal(widenedStepText(caste, true), "కులం ఎంపిక వర్తించలేదు");
  assert.equal(widenedStepText(marital, true), "వైవాహిక స్థితి ఎంపిక వర్తించలేదు");
  assert.notEqual(widenedStepText(caste, true), widenedStepText(marital, true));
});

test("a Telugu notice never carries an English clause", () => {
  const text = widenedNotice([age, caste], true);
  assert.ok(text.includes("వయస్సు 40-45"), text);
  assert.ok(text.includes("కులం ఎంపిక"), text);
  assert.ok(!/widened to|not applied/.test(text), text);
});

test("the notice joins the steps in the order the route relaxed them", () => {
  assert.equal(
    widenedNotice([age, caste], false),
    "No profiles matched your preferences, so we widened them: age 40-45 widened to 37-48; community choice not applied",
  );
});

test("nothing widened renders nothing, so the line stays off the page", () => {
  assert.equal(widenedNotice([], false), "");
  assert.equal(widenedNotice([], true), "");
  assert.equal(widenedNotice(undefined, false), "");
});

test("an unknown step is dropped rather than shown in English", () => {
  assert.equal(widenedStepText({ key: "districts" }, true), "");
  assert.equal(widenedNotice([{ key: "districts" }, age], true), "మీ ప్రాధాన్యతలకు సరిపోయే ప్రొఫైల్స్ ఏవీ లేవు, కాబట్టి షరతులు సడలించాం: వయస్సు 40-45 నుంచి 37-48 కి సడలించాం");
});

test("an age step without its numbers says nothing rather than a broken sentence", () => {
  assert.equal(widenedStepText({ key: "age" }, false), "");
  assert.equal(widenedStepText({ key: "age", stated: [40, 45] }, false), "");
});
