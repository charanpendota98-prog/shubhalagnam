import test from "node:test";
import assert from "node:assert/strict";
import { widenedNotice, widenedStepText } from "../src/lib/match-widened-notice.mjs";

const age = {
  key: "age",
  stated: [40, 45],
  widened_to: [37, 48],
  detail: "age 40-45 widened to 37-48",
  detail_te: "వయస్సు 40-45 నుంచి 37-48 కి సడలించాం",
  label: "age",
  label_te: "వయస్సు",
};
const caste = { key: "caste", detail: "community choice not applied", detail_te: "కులం ఎంపిక వర్తించలేదు", label: "community", label_te: "కులం" };
const marital = { key: "marital_status", detail: "marital status not applied", detail_te: "వైవాహిక స్థితి ఎంపిక వర్తించలేదు", label: "marital status", label_te: "వైవాహిక స్థితి" };

test("a step with Telugu uses the route's Telugu verbatim", () => {
  assert.equal(widenedStepText(age, true), "వయస్సు 40-45 నుంచి 37-48 కి సడలించాం");
  assert.equal(widenedStepText(age, false), "age 40-45 widened to 37-48");
});

test("a step with no Telugu is named by its label alone, never by the English detail", () => {
  const noTe = { key: "caste", detail: "community choice not applied", label: "community", label_te: "కులం" };
  assert.equal(widenedStepText(noTe, true), "కులం");
  assert.ok(!/community|applied/.test(widenedStepText(noTe, true)));
  assert.equal(widenedStepText(noTe, false), "community choice not applied");
});

test("community and marital status each have their own Telugu, not a literal", () => {
  assert.equal(widenedStepText(caste, true), "కులం ఎంపిక వర్తించలేదు");
  assert.equal(widenedStepText(marital, true), "వైవాహిక స్థితి ఎంపిక వర్తించలేదు");
  assert.notEqual(widenedStepText(caste, true), widenedStepText(marital, true));
});

test("a Telugu notice never carries an English clause, even with a step that has no Telugu", () => {
  const text = widenedNotice([age, { key: "caste", detail: "community choice not applied", label: "community", label_te: "కులం" }], true);
  assert.ok(text.includes("వయస్సు 40-45"), text);
  assert.ok(text.includes("కులం"), text);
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

// This case was written when the page held its own list of three keys, so an unknown
// criterion meant "the page cannot name this" and dropping it kept English out of a
// Telugu sentence. The reason still applies to a step the route sends with no label at
// all; it no longer applies to the nine real criteria, which now carry their labels from
// the route - see the test below, where an education-only step used to render "".
test("a step the route sends with no label and no detail is dropped rather than shown blank", () => {
  assert.equal(widenedStepText({ key: "districts", detail: "district choice not applied" }, true), "");
  assert.equal(widenedNotice([{ key: "districts", detail: "district choice not applied" }], true), "");
});

test("a step for any of the nine criteria renders, including the six the page did not know", () => {
  const steps = [
    { key: "educations", label: "education", label_te: "విద్య" },
    { key: "min_salary", label: "minimum income", label_te: "ఆదాయం" },
    { key: "jobs", label: "profession", label_te: "ఉద్యోగం" },
    { key: "diet", label: "diet", label_te: "ఆహారం" },
    { key: "sub_castes", label: "sub-community", label_te: "ఉపకులం" },
    { key: "height", label: "height", label_te: "ఎత్తు" },
  ];
  for (const step of steps) {
    assert.equal(widenedStepText(step, true), step.label_te);
    assert.equal(widenedStepText(step, false), step.label);
  }
  const text = widenedNotice(steps, true);
  assert.ok(steps.every((step) => text.includes(step.label_te)), text);
});

test("an empty detail string falls back to the label rather than showing a blank", () => {
  assert.equal(widenedStepText({ key: "age", detail: "", detail_te: "  ", label: "age", label_te: "వయస్సు" }, true), "వయస్సు");
});
