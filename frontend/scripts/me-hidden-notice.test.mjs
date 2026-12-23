// A hidden member is told, in a category they can read, and never in the staff's words.
//
// A staff hide and the automatic report-review flag both leave the member signed in and
// unlisted. Before this, nothing on their account page said so: the payload still carried
// status "approved", so the page derived "visible", and the only record of the decision was
// hidden_reason, an internal note written for staff. The page now reads hidden_by and shows
// one of two categories: the site team hid it, or a report about it is under review.
//
// What this file pins, and why each one matters:
//   1. both categories exist in both languages, with the reason written for a member;
//   2. the page reads hidden_by from the profile payload, not a guess from the note;
//   3. the internal note is never rendered, in any branch of this page;
//   4. the undo the notice promises is on the same page, because a member who is told they
//      can show their profile again must have the control that does it.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const page = fs.readFileSync(path.join(root, "src/app/(telugu)/me/page-client.tsx"), "utf8");
const visibility = fs.readFileSync(path.join(root, "src/lib/member-visibility.ts"), "utf8");

test("the page reads who hid the profile from the payload", () => {
  assert.match(page, /data\.profile\.hidden_by/, "the notice must come from the stored category");
  assert.match(page, /setHiddenBy\(/, "the page must keep the category in state");
});

test("both categories are written for the member, in both languages", () => {
  assert.ok(
    page.includes("The site team has hidden your profile from search. You can show it again from here. To ask why, open a support ticket."),
    "missing the site-team reason in English",
  );
  assert.ok(
    page.includes("సైట్ టీమ్ మీ ప్రొఫైల్‌ను వెతుకుడు నుంచి దాచింది. ఇక్కడ నుంచి మళ్లీ చూపించవచ్చు. కారణం తెలుసుకోవాలంటే సపోర్ట్ టికెట్ ద్వారా అడగండి."),
    "missing the site-team reason in Telugu",
  );
  assert.ok(
    page.includes("A report about your profile is being reviewed, so it is not in search. You can show it again from here. For details, open a support ticket."),
    "missing the report-review reason in English",
  );
  assert.ok(
    page.includes("మీ ప్రొఫైల్ గురించి వచ్చిన ఫిర్యాదు రివ్యూ జరుగుతోంది, అందుకే అది వెతుకుడులో కనిపించదు. ఇక్కడ నుంచి మళ్లీ చూపించవచ్చు. వివరాలకు సపోర్ట్ టికెట్ ద్వారా అడగండి."),
    "missing the report-review reason in Telugu",
  );
  assert.ok(page.includes("Why your profile is hidden"), "missing the English heading");
  assert.ok(page.includes("మీ ప్రొఫైల్ ఎందుకు దాచబడింది"), "missing the Telugu heading");
});

test("the internal staff note is never rendered on this page", () => {
  assert.doesNotMatch(page, /hidden_reason/, "hidden_reason is a staff note, not member copy");
});

test("the notice only appears for a hidden profile, and only for the two staff-side categories", () => {
  const marker = '{visibility === "hidden" && (hiddenBy === "staff" || hiddenBy === "report_review")';
  const at = page.indexOf(marker);
  assert.ok(at >= 0, "the notice must be gated on a hidden profile and one of the two staff-side categories");
  const notice = page.slice(at, at + 900);
  assert.match(notice, /hiddenBy === "staff"/, "the staff category must be distinguishable");
  assert.match(notice, /"report_review"/, "the report-review category must be distinguishable");
});

test("the undo the notice promises is on the same page", () => {
  assert.match(page, /visibility === "hidden" && \(/, "the restore control must be rendered for a hidden profile");
  assert.match(page, /showProfileAgain/, "the restore control must call the restore route");
  assert.match(page, /\/api\/profile\/\$\{encodeURIComponent\(myId\)\}\/restore/, "restore must call the member's own route");
});

test("a hidden status is what the page derives hidden from", () => {
  assert.match(visibility, /HIDDEN_STATUSES = \["deleted", "married_fixed", "hidden", "inactive"\]/,
               "status hidden must derive the hidden state the notice renders under");
});
