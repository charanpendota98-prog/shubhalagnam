/**
 * Four cases, no judgement: one id, two ids, an empty attribute, a malformed one.
 *
 * The resolver is the shared answer to "what does this control actually announce", and the
 * thing it must never do is answer nothing when the control names two descriptions. These
 * cases fail the day someone writes a third parser or "simplifies" the split.
 */
import test from "node:test";
import assert from "node:assert/strict";
import { describedByMatches, describedByTexts } from "../tests/helpers/described-by.mjs";

function stubDocument(nodes) {
  globalThis.document = {
    getElementById: (id) => (Object.prototype.hasOwnProperty.call(nodes, id) ? nodes[id] : null),
  };
  return nodes;
}

test("one id: the text it names", () => {
  stubDocument({ err: { textContent: "Caste is required" } });
  assert.deepEqual(describedByTexts("err"), ["Caste is required"]);
  assert.equal(describedByMatches("err", "Caste is required"), true);
});

test("two ids: both texts, in the order the attribute names them", () => {
  stubDocument({
    err: { textContent: "Caste is required" },
    why: { textContent: "Choose the religion above first" },
  });
  assert.deepEqual(describedByTexts("err why"), ["Caste is required", "Choose the religion above first"]);
  // Either description satisfies a match, which is the property the two specs needed.
  assert.equal(describedByMatches("err why", "Caste is required"), true);
  assert.equal(describedByMatches("err why", "Choose the religion above first"), true);
  assert.equal(describedByMatches("err why", "Something else"), false);
});

test("empty attribute: nothing, and no crash", () => {
  stubDocument({});
  assert.deepEqual(describedByTexts(""), []);
  assert.equal(describedByMatches("field", "anything"), false);
  assert.deepEqual(describedByTexts(""), []);
  assert.deepEqual(describedByTexts(null), []);
});

test("a control with NO id of its own still resolves, which is the case that bit the specs", () => {
  // The date-of-birth control carries aria-describedby="dob-error" and has no id at all. Every
  // other case here presupposes a control that can be named, which is why four green cases did
  // not stop a resolver keyed on the element id from skipping it and reporting a field that does
  // announce its error as one that does not.
  stubDocument({ "dob-error": { textContent: "Select date of birth" } });
  assert.deepEqual(describedByTexts("dob-error"), ["Select date of birth"]);
  assert.equal(describedByMatches("dob-error", "Select date of birth"), true);
});

test("malformed: unknown ids, stray whitespace and a missing element", () => {
  stubDocument({ err: { textContent: "  •  Caste is required  " } });
  // The bullet and the padding are stripped, so the text compares to the summary line's text;
  // an id that resolves to nothing contributes nothing rather than an empty string.
  assert.deepEqual(describedByTexts("  err   missing-id  "), ["Caste is required"]);
  assert.deepEqual(describedByTexts("not-an-element"), []);
});
