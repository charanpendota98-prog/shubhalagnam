import test from "node:test";
import assert from "node:assert/strict";
import { inactiveNotice } from "../src/lib/match-inactive-notice.mjs";

const blank = (key, label, label_te) => ({ key, label, label_te, reason: "field_blank", missing: 8, total: 8 });
const shown = (key, label, label_te) => ({ key, label, label_te, reason: "reported_only", missing: 8, total: 8 });

test("nothing inactive renders nothing at all", () => {
  assert.equal(inactiveNotice([], false), "");
  assert.equal(inactiveNotice([], true), "");
  assert.equal(inactiveNotice(undefined, false), "");
  assert.equal(inactiveNotice([{ key: "caste", reason: "something_else" }], false), "");
});

test("one criterion with no data is named, and the sentence says what would fix it", () => {
  const text = inactiveNotice([blank("min_salary", "minimum income", "ఆదాయం")], false);
  assert.equal(
    text,
    "minimum income is not removing anyone yet: none of the profiles here state it. It starts working as members fill it in.",
  );
});

test("several criteria are joined, and the sentence goes plural with them", () => {
  const text = inactiveNotice([
    blank("marital_status", "marital status", "వైవాహిక స్థితి"),
    blank("min_salary", "minimum income", "ఆదాయం"),
    blank("height", "height", "ఎత్తు"),
  ], false);
  assert.ok(text.startsWith("marital status, minimum income and height are not removing anyone yet"), text);
  assert.ok(text.includes("none of the profiles here state them"), text);
  assert.ok(text.endsWith("They start working as members fill them in."), text);
});

test("a criterion that is shown but never filters gets its own sentence, not the missing-data one", () => {
  const text = inactiveNotice([shown("educations", "education", "విద్య")], false);
  assert.equal(text, "education is shown on each profile but does not remove anyone from your list.");
  assert.ok(!/fill/.test(text), text);
});

test("both reasons together read as two sentences, missing data first", () => {
  const text = inactiveNotice([
    shown("jobs", "profession", "ఉద్యోగం"),
    blank("diet", "diet", "ఆహారం"),
  ], false);
  const [first, ...rest] = text.split(". ");
  assert.ok(first.startsWith("diet is not removing anyone yet"), text);
  assert.ok(rest.join(". ").includes("profession is shown on each profile"), text);
});

test("the Telugu notice carries no English clause and names the Telugu criteria", () => {
  const text = inactiveNotice([
    blank("marital_status", "marital status", "వైవాహిక స్థితి"),
    shown("educations", "education", "విద్య"),
  ], true);
  assert.ok(text.includes("వైవాహిక స్థితి"), text);
  assert.ok(text.includes("విద్య"), text);
  assert.ok(!/removing anyone|shown on each profile|marital status|education/.test(text), text);
});

test("a row with no Telugu label is dropped, never rendered with its English name", () => {
  assert.equal(inactiveNotice([{ key: "caste", label: "community", reason: "field_blank" }], true), "");
  const mixed = inactiveNotice([
    { key: "caste", label: "community", reason: "field_blank" },
    { key: "diet", label: "diet", label_te: "ఆహారం", reason: "field_blank" },
  ], true);
  assert.ok(mixed.includes("ఆహారం"), mixed);
  assert.ok(!/community/.test(mixed), mixed);
});
