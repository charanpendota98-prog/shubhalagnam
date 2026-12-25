import test from "node:test";
import assert from "node:assert/strict";
import { emptiedByChoices, emptiedByText, emptyAdvice } from "../src/lib/match-empty-advice.mjs";

const block = {
  reason: "no_profile_inside_saved_preferences",
  closest_relaxation: { advice: "no_relaxation_helps", would_return: 0 },
  emptied_by: [
    { key: "caste", label: "community", label_te: "కులం" },
    { key: "min_salary", label: "minimum income", label_te: "ఆదాయం" },
  ],
};

test("nothing is named unless the saved choices are the stated cause", () => {
  assert.deepEqual(emptiedByChoices({ reason: "no_saved_preferences" }, false), []);
  assert.equal(emptiedByText({}, false), "");
  assert.equal(emptiedByText(null, true), "");
});

test("every criterion in effect is named, with its action", () => {
  const rows = emptiedByChoices(block, false);
  assert.deepEqual(rows.map((r) => r.label), ["community", "minimum income"]);
  assert.deepEqual(rows.map((r) => r.action), ["Widen community", "Widen minimum income"]);
});

test("the sentence names them and says what widening does", () => {
  assert.equal(
    emptiedByText(block, false),
    "Your own choices are what emptied this list: community and minimum income. Widen one of them to see who is there.",
  );
});

test("one criterion reads as one, not as a list of one", () => {
  const one = { ...block, emptied_by: [{ key: "caste", label: "community", label_te: "కులం" }] };
  assert.equal(
    emptiedByText(one, false),
    "Your own choices are what emptied this list: community. Widen one of them to see who is there.",
  );
});

test("the Telugu sentence carries no English and names the Telugu criteria", () => {
  const text = emptiedByText(block, true);
  assert.ok(text.includes("కులం") && text.includes("ఆదాయం"), text);
  assert.ok(!/community|minimum income|Widen/.test(text), text);
});

test("a row with no Telugu name is dropped rather than rendered with its English one", () => {
  const mixed = { ...block, emptied_by: [{ key: "caste", label: "community" }] };
  assert.equal(emptiedByText(mixed, true), "");
  assert.equal(emptiedByChoices(mixed, true).length, 0);
});

test("the general advice is still there when no criterion can be named", () => {
  assert.ok(emptyAdvice(block, false).startsWith("No member matches your saved choices yet"));
  assert.equal(emptiedByText({ reason: "no_profile_inside_saved_preferences" }, false), "");
});
