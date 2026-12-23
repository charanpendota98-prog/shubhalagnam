// The account page asks for the three facts that decide whether a member can be matched.
//
// Marital status is a hard gate, so an empty one rejects every candidate; mother tongue and
// family type are ranking keys with the same gap on twenty profiles. The ask rides the
// account page, shows only what is missing, and collects only these three - astrology
// fields are deliberately absent, because a member who is guessing produces a value worse
// than an empty one.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const ask = fs.readFileSync(path.join(root, "src/components/MatchFactsAsk.tsx"), "utf8");
const me = fs.readFileSync(path.join(root, "src/app/(telugu)/me/page-client.tsx"), "utf8");

test("the account page renders the ask", () => {
  assert.match(me, /<MatchFactsAsk \/>/, "the account page must render the ask");
});

test("only the three gating or ranking fields are asked for", () => {
  assert.match(ask, /key: "marital_status"/);
  assert.match(ask, /key: "mother_tongue"/);
  assert.match(ask, /key: "family_type"/);
  for (const forbidden of ["gothram", "star", "rasi", "dosham", "salary"]) {
    assert.doesNotMatch(ask, new RegExp(`key: "${forbidden}"`), `${forbidden} must not be in the ask`);
  }
});

test("only the missing fields are shown", () => {
  assert.match(ask, /const missing = ASK\.filter\(\(f\) => !String\(profile\[f\.key\] \|\| ""\)\.trim\(\)\);/,
    "the ask must be computed from what the record already holds");
  assert.match(ask, /if \(!missing\.length && !saved\) return null;/, "and must render nothing when nothing is missing");
});

test("it saves through the profile update route with the member's own id", () => {
  assert.match(ask, /"\/api\/profile\/update"/);
  assert.match(ask, /const body: Record<string, string> = \{ tsap_id: myId \};/);
});

test("it does not claim the member did something wrong", () => {
  assert.match(ask, /Your registration form never asked for them, so nothing here is your fault\./);
});
