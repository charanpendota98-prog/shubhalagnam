import test from "node:test";
import assert from "node:assert/strict";
import { emptyAdvice } from "../src/lib/match-empty-advice.mjs";

test("the empty page says relaxing will not help, in the member's language", () => {
  const prefs = { reason: "no_profile_inside_saved_preferences", closest_relaxation: { advice: "no_relaxation_helps", would_return: 0 } };
  assert.match(emptyAdvice(prefs, false), /widening them would not help/);
  assert.match(emptyAdvice(prefs, true), /షరతులు సడలించినా ఫలితం ఉండదు/);
});

test("a member with no saved choices is told that, not told to relax a choice", () => {
  const prefs = { reason: "no_profile_inside_saved_preferences", closest_relaxation: { advice: "no_saved_choices" } };
  assert.match(emptyAdvice(prefs, false), /have not saved any choices/);
});

test("an empty list the choices did not cause gets no claim from this module", () => {
  assert.equal(emptyAdvice({ reason: "no_saved_preferences" }, false), "");
  assert.equal(emptyAdvice({}, false), "");
  assert.equal(emptyAdvice(null, true), "");
  assert.equal(emptyAdvice({ reason: "no_profile_inside_saved_preferences" }, false), "");
  assert.equal(emptyAdvice({ reason: "no_profile_inside_saved_preferences", closest_relaxation: { advice: "something_new" } }, false), "");
});
