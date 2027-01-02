// A hidden member is told why, in a category they can read, and never in the staff's words.
//
// A staff hide and the automatic report-review flag both leave the member signed in and
// unlisted. Before this, nothing on their account page said so: the payload still carried
// status "approved", so the page derived "visible", and the only record of the decision was
// hidden_reason, an internal note written for staff.
//
// Those two are a HOLD: the member cannot put the profile back themselves, so the notice
// must not promise a button the restore route refuses. The member's own hide is not a hold,
// and it keeps its undo. The console has to be able to list a hold and clear it, or a state
// only staff can clear is a member stuck.
//
// What this file pins, and why each one matters:
//   1. both hold categories exist in both languages, and neither promises a self-serve undo;
//   2. the page reads hidden_by from the payload and branches on that same field;
//   3. the internal staff note is never rendered on this page;
//   4. the undo is offered only for a hide the member made themselves;
//   5. the console lists holds and offers the one action that clears them;
//   6. the page and the restore route branch on the same field, so the promise and the code
//      cannot drift apart.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const page = fs.readFileSync(path.join(root, "src/app/(telugu)/me/page-client.tsx"), "utf8");
const dashboard = fs.readFileSync(path.join(root, "src/components/control/Dashboard.tsx"), "utf8");
const visibility = fs.readFileSync(path.join(root, "src/lib/member-visibility.ts"), "utf8");
const api = fs.readFileSync(path.join(root, "../backend/main.py"), "utf8");
const safety = fs.readFileSync(path.join(root, "../backend/safety.py"), "utf8");

const STAFF_EN = "The site team has hidden your profile from search. It stays hidden until the team reviews it. Open a support ticket and they will look at it with you.";
const STAFF_TE = "సైట్ టీమ్ మీ ప్రొఫైల్‌ను వెతుకుడు నుంచి దాచింది. టీమ్ రివ్యూ చేసే వరకు అది దాచబడి ఉంటుంది. సపోర్ట్ టికెట్ తెరిస్తే వారు మీతో కలిసి చూస్తారు.";
const REVIEW_EN = "A report about your profile is being reviewed, so it is not in search. It stays hidden until that review finishes. Open a support ticket if you want to add anything.";
const REVIEW_TE = "మీ ప్రొఫైల్ గురించి వచ్చిన ఫిర్యాదు రివ్యూ జరుగుతోంది, అందుకే అది వెతుకుడులో కనిపించదు. ఆ రివ్యూ పూర్తయ్యే వరకు అది దాచబడి ఉంటుంది. ఏమైనా చెప్పాలంటే సపోర్ట్ టికెట్ తెరవండి.";

test("the page reads who hid the profile from the payload", () => {
  assert.match(page, /data\.profile\.hidden_by/, "the notice must come from the stored category");
  assert.match(page, /setHiddenBy\(/, "the page must keep the category in state");
});

test("both hold categories are written for the member, in both languages", () => {
  assert.ok(page.includes(STAFF_EN), "missing the site-team reason in English");
  assert.ok(page.includes(STAFF_TE), "missing the site-team reason in Telugu");
  assert.ok(page.includes(REVIEW_EN), "missing the report-review reason in English");
  assert.ok(page.includes(REVIEW_TE), "missing the report-review reason in Telugu");
  assert.ok(page.includes("Why your profile is hidden"), "missing the English heading");
  assert.ok(page.includes("మీ ప్రొఫైల్ ఎందుకు దాచబడింది"), "missing the Telugu heading");
});

test("the hold copy promises no undo the restore route refuses", () => {
  for (const copy of [STAFF_EN, REVIEW_EN, STAFF_TE, REVIEW_TE]) {
    assert.ok(!/show it again|show your profile again|మళ్లీ చూపించవచ్చు|మళ్లీ చూపించు/i.test(copy),
      `hold copy must not promise a self-serve undo: ${copy}`);
  }
  assert.match(STAFF_EN, /support ticket/, "the hold copy must say what to do instead");
  assert.match(REVIEW_EN, /support ticket/, "the hold copy must say what to do instead");
});

test("the internal staff note is never rendered on this page", () => {
  assert.doesNotMatch(page, /hidden_reason/, "hidden_reason is a staff note, not member copy");
});

test("the undo is offered only for a hide the member made themselves", () => {
  const marker = '{visibility === "hidden" && hiddenBy !== "staff" && hiddenBy !== "report_review" && (';
  assert.ok(page.includes(marker), "the restore button must not be offered for a hold");
  assert.match(page, /showProfileAgain/, "the restore control must call the restore route");
  assert.match(page, /\/api\/profile\/\$\{encodeURIComponent\(myId\)\}\/restore/, "restore must call the member's own route");
});

test("the page and the restore route branch on the same field", () => {
  assert.match(safety, /def is_hold\(/, "one predicate decides what a hold is");
  assert.match(safety, /str\(user\.get\("hidden_by"\) or ""\)\.strip\(\)\.lower\(\) in HOLD_BY/,
               "is_hold must read hidden_by, the field the page renders");
  // Slice to the next route rather than a fixed 2000 characters: the handler has grown
  // (closed-account recovery, legal holds, erasure) and a fixed window silently stops
  // reaching the refusal it is meant to find.
  const restoreStart = api.indexOf("def restore_profile_visibility");
  const restoreNext = api.indexOf("\n@app.", restoreStart);
  const restore = api.slice(restoreStart, restoreNext > restoreStart ? restoreNext : restoreStart + 8000);
  assert.match(restore, /safety\.is_hold\(user\)/, "the restore route must refuse a hold");
  assert.match(restore, /HIDDEN_BY_SITE_TEAM/, "the refusal must name the reason");
});

test("the console lists holds and offers the one action that clears them", () => {
  assert.match(dashboard, /"rejected", "hidden", "all"/, "the queue tabs must include holds");
  assert.match(dashboard, /action: "release_hold"/, "the console must be able to clear a hold");
  assert.match(dashboard, /async function releaseHold/, "the console needs the release handler");
  assert.match(dashboard, /Clear hold/, "the row must offer the action in words");
  assert.match(dashboard, /hidden_reason/, "the row must show the staff note the decision was made from");
});

test("every role that can hide a member can see the holds it makes", () => {
  // An action with no view of its own consequence is how the original gap started, so the
  // hold tab follows the hide permission, not the clear permission.
  assert.match(dashboard, /const canHideMembers = \["owner", "worker", "moderator", "support"\]\.includes/,
               "the hold tab must follow the roles the server lets hide");
  assert.match(dashboard, /canHideMembers \? \(\["pending", "hidden"\] as const\)/,
               "a role that can hide must get the holds tab");
  assert.match(dashboard, /const canClearHolds = owner \|\| me\?\.role === "moderator"/,
               "clearing stays narrower than hiding");
  assert.match(dashboard, /canClearHolds \? \(/, "the clear control must be gated on the narrower role");
  assert.match(dashboard, /A moderator can clear this/, "the row must say who can clear it instead of hiding the fact");
});

test("a hidden status is what the page derives hidden from", () => {
  assert.match(visibility, /HIDDEN_STATUSES = \["deleted", "married_fixed", "hidden", "inactive"\]/,
               "status hidden must derive the hidden state the notice renders under");
});
