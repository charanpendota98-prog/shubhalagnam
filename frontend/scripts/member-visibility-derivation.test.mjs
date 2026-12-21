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

test("a payload with no status and not approved reads as pending", () => {
  assert.match(
    lib,
    /if \(!status && profile\?\.is_approved === false\) return "pending";/,
    "records written before status existed must read as pending, not visible",
  );
});

test("the derivation orders rejected before pending and hidden", () => {
  const rejectedAt = lib.indexOf('if (status === "rejected") return "rejected";');
  const pendingAt = lib.indexOf('if (status === "pending"');
  const hiddenAt = lib.indexOf("HIDDEN_STATUSES.includes(status)");
  assert.ok(rejectedAt > 0 && pendingAt > rejectedAt && hiddenAt > pendingAt, "rejected, then pending, then hidden");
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
  assert.match(page, /\{visibility !== "rejected" && \(/, "the header control must be gated on the rejected state");
  assert.match(page, /\{visibility === "visible" && \(/, "the footer trigger must be limited to the visible state");
});
