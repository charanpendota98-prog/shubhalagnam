// Step 11b-4: the frontend fallback/poster share copy must never carry amounts.
import test from "node:test";
import assert from "node:assert/strict";
import {
  fallbackShareMessages,
  posterShareText,
} from "../src/lib/referral-share-copy.mjs";

const MONEY = /₹|\bRs\b\.?|\brupees?\b|रूपा|రూపాయ/i;
const RULES = "https://manavivaha.in/referral";
const LINK = "https://manavivaha.in/r/MVTST42";

test("fallback share messages carry no amounts in either language", () => {
  for (const te of [true, false]) {
    const messages = fallbackShareMessages(te, LINK, RULES);
    assert.equal(messages.length, 3);
    for (const m of messages) {
      assert.ok(!MONEY.test(m), `amount leaked into share message: ${m}`);
    }
  }
});

test("every fallback message and the poster text link the programme terms", () => {
  for (const te of [true, false]) {
    for (const m of fallbackShareMessages(te, LINK, RULES)) {
      assert.ok(m.includes("manavivaha.in/referral"), `missing terms link: ${m}`);
    }
    const poster = posterShareText(te, LINK);
    assert.ok(!MONEY.test(poster), `amount leaked into poster text: ${poster}`);
    assert.ok(poster.includes("manavivaha.in/referral"));
  }
});

test("money matcher catches a mutation", () => {
  const poisoned = fallbackShareMessages(false, LINK, RULES)[0] + " Win ₹50 now!";
  assert.ok(MONEY.test(poisoned));
});
