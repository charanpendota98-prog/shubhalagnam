import test from "node:test";
import assert from "node:assert/strict";
import { mustHaveBlockedMessage, mustHaveBlockedTitle, MUST_BLOCKED_COPY } from "../src/lib/match-fit-choices.mjs";

test("the refused switch is explained in the member's language", () => {
  assert.match(mustHaveBlockedMessage("castes", "en"), /No profile has listed a community yet/);
  assert.match(mustHaveBlockedMessage("castes", "te"), /కులం ఇవ్వలేదు/);
  assert.equal(mustHaveBlockedTitle("en"), "This cannot be a must-have yet");
  assert.ok(/[\u0c00-\u0c7f]/.test(mustHaveBlockedTitle("te")));
});

test("each must-have field has its own sentence, and an unknown one never leaks a key", () => {
  for (const field of ["age", "castes", "marital_statuses"]) {
    for (const lang of ["en", "te"]) {
      const text = mustHaveBlockedMessage(field, lang);
      assert.ok(text.length > 20, `${field}/${lang}`);
      assert.ok(!text.includes("_"), `${field}/${lang} leaks a key`);
    }
  }
  assert.match(mustHaveBlockedMessage("something_new", "en"), /No profile has listed this yet/);
});

test("the hint always says the switch can stay off", () => {
  for (const lang of ["en", "te"]) {
    assert.equal(mustHaveBlockedMessage("castes", lang).endsWith(MUST_BLOCKED_COPY[lang].hint), true);
  }
});

test("no sentence claims a verdict or promises a match", () => {
  const banned = /perfect|guarantee|compatible|పర్ఫెక్ట్|గ్యారంటీ|హామీ/;
  for (const lang of ["en", "te"]) {
    for (const value of Object.values(MUST_BLOCKED_COPY[lang])) assert.ok(!banned.test(value), value);
  }
});
