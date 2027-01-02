// A rejected member is not in public search - listing requires status "approved"
// (backend/main.py _is_approved_profile) - but the /me badge had no rejected
// state, so status "rejected" fell through to "visible in search". The member was
// told they were live while nobody could find them.
//
// This pins the state to the status the backend actually sets on reject, and the
// copy to the fact. It does not add a reason or a next step: the reject note is
// free text a reviewer types for staff, and the member-side resubmit does not put
// the profile back in the review queue, so neither belongs in a badge.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const page = fs.readFileSync(path.join(root, "src/app/(telugu)/me/page-client.tsx"), "utf8");
const api = fs.readFileSync(path.join(root, "../backend/main.py"), "utf8");

test("the backend still produces the status this badge reads", () => {
  const rejectAt = api.indexOf('elif action == "reject"');
  assert.ok(rejectAt > 0, "the reject branch is gone; re-read what status a rejected member has");
  const branch = api.slice(rejectAt, rejectAt + 900);
  assert.match(branch, /user\["status"\] = "rejected"/, "reject must still set status \"rejected\"");
  assert.match(api, /return status == "approved"/, "public listing must still require status \"approved\"");
});

test("the badge has a rejected state read from the status", () => {
  assert.match(
    page,
    /useState<"unknown" \| "visible" \| "hidden" \| "pending" \| "rejected">/,
    "the visibility state machine has no rejected state, so a rejected profile can only be drawn as visible or hidden",
  );
  // The state comes from the shared derivation now (src/lib/member-visibility.ts),
  // which orders rejected before pending and hidden; this guard keeps the page
  // using it rather than growing its own rule again.
  assert.match(page, /memberVisibility\(data\.profile\)/, "the page must read the state from the shared derivation");
  const lib = fs.readFileSync(path.join(root, "src/lib/member-visibility.ts"), "utf8");
  assert.match(lib, /if \(status === "rejected"\) return "rejected";/, "the derivation must map rejected to its own state");
});

test("the rejected badge says the fact, in both languages", () => {
  assert.ok(page.includes('"Profile not visible"'), "missing English copy: Profile not visible");
  assert.ok(page.includes("ప్రొఫైల్ కనిపించదు"), "missing Telugu copy: ప్రొఫైల్ కనిపించదు");
  const rejectedAt = page.indexOf('"Profile not visible"');
  const block = page.slice(Math.max(0, rejectedAt - 700), rejectedAt);
  assert.ok(block.includes("visibility === \"rejected\""), "the rejected copy must sit in the rejected branch");
  assert.ok(page.includes("border-rose-300 bg-rose-50 text-rose-900"), "rejected needs its own rose styling, not amber or sky");
});

test("the rejected state offers no undo it cannot honour", () => {
  // show-again is gated on hidden, and on the hide being the member's own rather than a
  // site-team hold; a rejected profile has nothing to restore either way.
  assert.match(
    page,
    /\{visibility === "hidden" && hiddenBy !== "staff" && hiddenBy !== "report_review" && \(\s*\n\s*<button[\s\S]{0,400}?showProfileAgain/,
    "the show-again control must stay gated on a hidden state the member can undo",
  );
  // The undo control is rendered once, gated on hidden; a rejected profile can
  // never satisfy that gate, so it never sees it.
  assert.equal(
    (page.match(/showProfileAgain/g) || []).length,
    2,
    "showProfileAgain should appear once as the handler and once inside the hidden gate, not in another branch",
  );
});
