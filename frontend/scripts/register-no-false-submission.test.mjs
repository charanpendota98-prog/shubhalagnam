// Registration does not submit a profile for review: it writes review_state
// "draft", and the only caller of submit-for-review is the account page, which
// refuses until eight core fields are filled - none of which the quick form
// collects. The confirmation screen told every unapproved member "Submitted for
// review" and showed a "Review pending" pill, so the product claimed an outcome
// that had not happened, on the first screen a member reads.
//
// The rule this pins: a member is never told they submitted unless the response
// says the review is submitted.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const src = fs.readFileSync(path.join(root, "src/app/(telugu)/register/page-client.tsx"), "utf8");

test("the submission claim is gated on a submitted review state", () => {
  assert.match(src, /const reviewSubmitted =/, "the page must read the review state from the response");
  assert.match(
    src,
    /profileApproved \? "Approved" : reviewSubmitted \? "Submitted for review" : "Saved — not submitted for review yet"/,
    "the header must claim submission only when the review state says submitted",
  );
  assert.match(
    src,
    /profileApproved\s*\n?\s*\? T\("ప్రొఫైల్ ఆమోదించబడింది", "Profile approved"\)\s*\n?\s*: reviewSubmitted\s*\n?\s*\? T\("రివ్యూ కోసం వేచి ఉంది", "Review pending"\)/,
    "the pill must claim review pending only when the review state says submitted",
  );
});

test("a member who has not submitted is told what is missing, by name", () => {
  assert.match(src, /"Not submitted yet"/, "the pill needs a truthful state for a saved profile");
  assert.match(src, /"ఇంకా రివ్యూకి పంపలేదు"/, "and its Telugu");
  assert.match(
    src,
    /details are needed first: \$\{\(result\.review\.missing \|\| \[\]\)/,
    "the copy must name the missing details rather than say 'complete your profile'",
  );
  assert.match(
    src,
    /Marital status is one of them\./,
    "marital status decides whether filtering members can see the profile, and the copy must say so when it is missing",
  );
});

test("nothing in this file claims a submission outside that gate", () => {
  // Comments explain the defect and name the old copy, so count code lines only.
  const code = src
    .split("\n")
    .filter((line) => !/^\s*(\/\/|\{\/\*|\*)/.test(line))
    .join("\n");
  const claims = code.match(/"Submitted for review"|"Review pending"/g) || [];
  assert.equal(claims.length, 2, "each claim should appear exactly once in code, inside its gated branch");
});
