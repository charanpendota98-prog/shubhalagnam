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
  stubDocument({
    field: { getAttribute: () => "err" },
    err: { textContent: "Caste is required" },
  });
  assert.deepEqual(describedByTexts("field"), ["Caste is required"]);
  assert.equal(describedByMatches("field", "Caste is required"), true);
});

test("two ids: both texts, in the order the attribute names them", () => {
  stubDocument({
    field: { getAttribute: () => "err why" },
    err: { textContent: "Caste is required" },
    why: { textContent: "Choose the religion above first" },
  });
  assert.deepEqual(describedByTexts("field"), ["Caste is required", "Choose the religion above first"]);
  // Either description satisfies a match, which is the property the two specs needed.
  assert.equal(describedByMatches("field", "Caste is required"), true);
  assert.equal(describedByMatches("field", "Choose the religion above first"), true);
  assert.equal(describedByMatches("field", "Something else"), false);
});

test("empty attribute: nothing, and no crash", () => {
  stubDocument({ field: { getAttribute: () => "" } });
  assert.deepEqual(describedByTexts("field"), []);
  assert.equal(describedByMatches("field", "anything"), false);
  assert.deepEqual(describedByTexts(""), []);
  assert.deepEqual(describedByTexts(null), []);
});

test("malformed: unknown ids, stray whitespace and a missing element", () => {
  stubDocument({
    field: { getAttribute: () => "  err   missing-id  " },
    err: { textContent: "  •  Caste is required  " },
  });
  // The bullet and the padding are stripped, so the text compares to the summary line's text;
  // an id that resolves to nothing contributes nothing rather than an empty string.
  assert.deepEqual(describedByTexts("field"), ["Caste is required"]);
  assert.deepEqual(describedByTexts("not-an-element"), []);
});
