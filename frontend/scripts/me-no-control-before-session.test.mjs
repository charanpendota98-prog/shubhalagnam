// A signed-out visitor must never see a member control, not even for a frame.
// The page is server-rendered before any session is known, and the member actions
// used to be unconditional in that shell: a visitor loading /me saw an enabled
// "Hide profile" beside the account hero and then the sign-in gate replaced it.
// Not rendered is the requirement - not hidden with CSS, not disabled after the
// fact, because either still puts a control a visitor can press in front of them.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const page = fs.readFileSync(path.join(root, "src/app/(telugu)/me/page-client.tsx"), "utf8");

test("the member actions are gated on a known member id", () => {
  assert.match(
    page,
    /\{myId && visibility !== "rejected" && visibility !== "draft" && \(\s*\n\s*<button[^]*?setShowDeleteModal\(true\)/,
    "the hide/withdraw control must not render until the member is known",
  );
  assert.match(
    page,
    /\{myId && \(\s*\n\s*<Link href="\/referral"/,
    "the referrals link must not render until the member is known",
  );
});

test("every member action in the header carries its own gate", () => {
  for (const marker of ['setShowDeleteModal(true)', 'href="/referral"']) {
    const at = page.indexOf(marker);
    assert.ok(at > 0, marker + " not found");
    const before = page.slice(Math.max(0, at - 400), at);
    assert.match(before, /\{myId && /, marker + " must sit inside a myId gate");
  }
  assert.ok((page.match(/\{myId && /g) || []).length >= 2, "both member actions need their own gate");
});
