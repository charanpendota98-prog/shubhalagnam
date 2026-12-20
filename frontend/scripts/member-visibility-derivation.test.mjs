// #533's pending badge read `status === "pending"`, but a freshly registered
// member's own profile payload carried no status key at all, so the pending
// branch was unreachable and every new member was told "Profile visible in
// search" while waiting for approval. The visit digest folded "rejected" into
// "pending" and told a rejected member their profile was in review.
//
// The fix is one derivation used by every surface, plus registration writing the
// state it means. This pins both, and pins that the surfaces use the derivation
// instead of their own conditionals.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const lib = fs.readFileSync(path.join(root, "src/lib/member-visibility.ts"), "utf8");
const page = fs.readFileSync(path.join(root, "src/app/(telugu)/me/page-client.tsx"), "utf8");
const digest = fs.readFileSync(path.join(root, "src/components/VisitDigest.tsx"), "utf8");
const api = fs.readFileSync(path.join(root, "../backend/main.py"), "utf8");

test("an unapproved, unsubmitted record reads as a draft, never as visible", () => {
  assert.match(lib, /return "draft";/, "the derivation needs a draft state");
  assert.match(
    lib,
    /if \(profile\?\.is_approved === true\) return "visible";/,
    "only an approved record may claim visibility",
  );
  assert.match(
    lib,
    /if \(reviewState === "submitted" \|\| visibility === "pending_review"\) return "pending";/,
    "in review means submitted, not merely registered",
  );
});

test("the derivation orders rejected before hidden before visible", () => {
  const rejectedAt = lib.indexOf('if (status === "rejected") return "rejected";');
  const hiddenAt = lib.indexOf("HIDDEN_STATUSES.includes(status)");
  const visibleAt = lib.indexOf('return "visible";');
  assert.ok(rejectedAt > 0 && hiddenAt > rejectedAt && visibleAt > hiddenAt, "rejected, then hidden, then visible");
});


test("the page and the digest both use the derivation", () => {
  assert.match(page, /memberVisibility\(data\.profile\)/, "the /me badge must use the shared derivation");
  assert.doesNotMatch(page, /const awaitingReview = status === "pending"/, "the page must not keep its own pending rule");
  assert.match(digest, /memberVisibility\(/, "the digest must use the shared derivation");
  assert.doesNotMatch(digest, /\["pending", "rejected"\]\.includes\(status\)/, "the digest must not fold rejected into pending");
});

test("a rejected member reads rejected, once, and is not offered a hide", () => {
  assert.ok(digest.includes('"Profile was not approved"'), "the digest needs its own rejected copy");
  assert.ok(digest.includes("ప్రొఫైల్ ఆమోదం కాలేదు"), "and the Telugu for it");
  // Two controls open the hide dialog: the header pill (gated on not-rejected)
  // and the footer trigger (gated on visible, since only there does it hide).
  // Both read the same derivation, so neither can appear in a state where the
  // action would do nothing.
  assert.equal((page.match(/setShowDeleteModal\(true\)/g) || []).length, 2, "there are exactly two hide triggers");
  assert.match(page, /\{myId && visibility !== "rejected" && visibility !== "draft" && \(/, "the header control must be gated on a known member and the states where hiding does nothing");
  assert.match(page, /\{visibility === "visible" && \(/, "the footer trigger must be limited to the visible state");
});

test("a draft profile is not told it is visible or in review", () => {
  // The two false claims found on staging: "Profile appears in public search" for
  // an unapproved draft, and "Profile is in review" for a draft never submitted.
  assert.ok(page.includes('"Not submitted yet"'), "the badge needs the draft state");
  assert.ok(page.includes("ఇంకా రివ్యూకి పంపలేదు"), "and its Telugu");
  assert.ok(digest.includes('"Not submitted yet"'), "the digest needs it too");
  // The copy must sit in the badge chain after the rejected copy and before the
  // "visible" fallback, so a draft can never reach the visible sentence.
  const draftAt = page.indexOf("Not submitted yet");
  const rejectedAt = page.indexOf('"Profile not visible"');
  const visibleAt = page.indexOf('"Profile visible in search"');
  assert.ok(rejectedAt > -1 && visibleAt > -1, "the other badge sentences must exist");
  assert.ok(draftAt > rejectedAt && draftAt < visibleAt, "the draft copy must sit between rejected and visible, not in the fallback");
});

test("a draft names what it still needs, from the gate's own list", () => {
  // The rule is review_gate.CORE_REVIEW_FIELDS; the page must ask the server for
  // it rather than keep a second copy of the eight keys that can drift.
  assert.ok(page.includes('/quality`'), "the page must read the review block");
  assert.ok(page.includes("review.missing"), "and take the missing list from it");
  assert.ok(page.includes("Fill these to send it for review"), "the draft line needs English copy");
  assert.ok(page.includes("రివ్యూకి పంపాలంటే ఇవి నింపాలి"), "and Telugu");
  for (const key of ["about_myself", "expectations", "family_type"]) {
    assert.ok(!new RegExp(`\\b${key}\\b[^\\n]*\\bmissing`).test(page), `no hardcoded ${key} list in the page`);
  }
});

test('the derivation has exactly one route to visible', async () => {
  // Not "is visible correct" - that is the tests above. This one asserts the function has ONE
  // input that can produce the claim "your profile appears in search", because a claim with two
  // sources is a claim with no source: the day they disagree, the site tells a member their
  // profile is public when it is not, which is the defect this whole series exists to remove.
  const src = fs.readFileSync(new URL('../src/lib/member-visibility.ts', import.meta.url), 'utf8');
  const routes = [...src.matchAll(/return "visible"/g)].length;
  assert.equal(routes, 1, 'memberVisibility returns "visible" from more than one place');
  assert.doesNotMatch(src, /status\s*===\s*["']approved["']/, 'a status string is a second route to visible; only is_approved may decide it');
});
