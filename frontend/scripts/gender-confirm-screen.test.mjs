// A held row asks the member one question, and a member with no hold is never asked.
//
// A registration form fault could store a gender the member never chose, and a held
// row cannot be approved until the member says which applies. The backend route
// /api/profile/gender-confirm already worked; nothing called it, so the hold was
// silent and the only route to an answer was a phone call. These pins cover the two
// ends of the screen: the prompt that sends the member to it, and the screen telling a
// member with nothing to settle that there is nothing to settle.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const me = fs.readFileSync(path.join(root, "src/app/(telugu)/me/page-client.tsx"), "utf8");
const screen = fs.readFileSync(
  path.join(root, "src/app/(telugu)/me/gender-confirm/page-client.tsx"),
  "utf8",
);

test("the prompt on the account page is driven by the row, not by a fixed banner", () => {
  assert.match(me, /const needsGenderAnswer = Boolean\(genderReview\?\.needs_answer\);/, "the prompt must read the row's own state");
  assert.match(me, /\{needsGenderAnswer && \(/, "and it must be conditional");
});

test("the prompt says the member did nothing wrong and links to the screen", () => {
  assert.match(me, /Nothing you did wrong/, "the copy must not read as an accusation");
  assert.match(me, /href="\/me\/gender-confirm"/, "and it must send the member to the screen");
});

test("the screen posts the member's answer to the route that records it", () => {
  assert.match(screen, /"\/api\/profile\/gender-confirm"/, "the screen must call the existing route");
  assert.match(screen, /\{ tsap_id: myId, gender: value \}/, "with the member's own id and the answer");
});

test("the screen shows what is stored before asking", () => {
  assert.match(screen, /Stored now/, "the member must see the current value");
  assert.match(screen, /Which applies to you\? Your answer is what gets recorded\./, "and be told their answer is what counts");
});

test("a member with no hold is not offered a decision, even by URL", () => {
  assert.match(screen, /if \(!needsAnswer && !done\) \{/, "the screen must check the row before showing the question");
  assert.match(screen, /Nothing on your profile is waiting for you to confirm it\./, "and say so plainly rather than asking anyway");
});

test("the screen never claims it approves or publishes anything", () => {
  assert.match(
    screen,
    /does not approve, reject or publish anything by itself/,
    "the member must not think answering publishes their profile",
  );
});
