/**
 * A rejected photo is a decision the member has received and cannot see.
 *
 * The staff review route writes photo_status plus photo_reason and photo_reason_te and
 * sends nothing (backend/main.py, the photo review route). The reason was read back in
 * exactly one place, the photo card inside the edit tab of the member's own profile, so a
 * member whose photo was rejected sat waiting for an answer that had already been given.
 *
 * The account page already carries a decision about the member: the visibility badge and,
 * for a rejected profile, "Why your profile is not visible" with the reviewer's note and
 * its date. A photo decision belongs in the same place, on the same profile read, with no
 * new channel, no notification and no key: WhatsApp and Telegram are off in production and
 * this has to work with them off.
 *
 * These tests hold the two rules that keep that panel honest: a Telugu reader is answered
 * from the Telugu field, and a note written for a colleague is never quoted to the member.
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { memberPhotoDecision, readsAsStaffInstruction } from "../src/lib/photo-decision.mjs";

const root = new URL("..", import.meta.url).pathname;
const page = fs.readFileSync(path.join(root, "src/app/(telugu)/me/page-client.tsx"), "utf8");
const api = fs.readFileSync(path.join(root, "../backend/main.py"), "utf8");
const picker = fs.readFileSync(path.join(root, "src/app/(telugu)/admin/photos/photos-client.tsx"), "utf8");

const TELUGU_REASON = "గ్రూప్ ఫోటో వద్దు — మీ single ఫోటో మాత్రమే పంపండి";

test("a rejected photo arrives as a decision, in both languages, with its date", () => {
  const decision = memberPhotoDecision({
    photo_status: "rejected",
    photo_reason: "Group photo — single photo only",
    photo_reason_te: TELUGU_REASON,
    photo_reviewed_at: "2026-12-12T04:10:00+00:00",
  });
  assert.equal(decision.state, "rejected", "the state the page gates on must survive the read");
  assert.equal(decision.noteEn, "Group photo — single photo only");
  assert.equal(decision.noteTe, TELUGU_REASON, "a Telugu reader must be answered from the Telugu field");
  assert.equal(decision.at, "2026-12-12T04:10:00+00:00", "the date is part of the decision, as it is for a profile");
});

test("a missing Telugu note is not filled with the English one", () => {
  // Records written before the picker sent both languages carry the English note in both
  // fields, or nothing in the Telugu one. Answering a Telugu reader in English is the same
  // defect as not answering: the decision still shows, the English note does not.
  const decision = memberPhotoDecision({ photo_status: "rejected", photo_reason: "Face not clearly visible", photo_reason_te: "" });
  assert.equal(decision.state, "rejected");
  assert.equal(decision.noteTe, "", "a Telugu reader must not be handed the English note");
  assert.equal(decision.noteEn, "Face not clearly visible");
});

test("a note written for a colleague is never quoted to the member", () => {
  const internal = [
    "Check her ID before approving, the name looks different",
    "Call the member — she said she would resend",
    "staff: duplicate of MV1042, hold",
    "Notify owner before rejecting this one",
    "Call 9876543210 to confirm it is the same person",
    "Escalate to admin, do not approve yet",
    "సిబ్బంది: ఆమె ఐడీ తనిఖీ చేయండి",
  ];
  for (const note of internal) {
    assert.equal(readsAsStaffInstruction(note), true, `not recognised as a note for staff: ${note}`);
    const decision = memberPhotoDecision({ photo_status: "rejected", photo_reason: note, photo_reason_te: note });
    assert.equal(decision.state, "rejected", "withholding the note must not hide the decision");
    assert.equal(decision.noteEn, "", `quoted to the member: ${note}`);
    assert.equal(decision.noteTe, "", `quoted to the member: ${note}`);
  }
});

test("every reason staff can pick in the queue reaches the member", () => {
  // The picker is the only way a reason is chosen in the console. If one of its entries
  // ever reads to this filter as an instruction to staff, the member would be shown the
  // decision with no reason at all, so the list is read from the picker itself.
  const pairs = [...picker.matchAll(/\{\s*en:\s*"((?:[^"\\]|\\.)*)",\s*te:\s*"((?:[^"\\]|\\.)*)"\s*\}/g)];
  assert.ok(pairs.length >= 5, "the staff picker's reason list is gone or changed shape");
  for (const [, en, te] of pairs) {
    assert.equal(readsAsStaffInstruction(en), false, `a pickable reason would be withheld: ${en}`);
    assert.equal(readsAsStaffInstruction(te), false, `a pickable reason would be withheld: ${te}`);
  }
});

test("an approved or pending photo carries no note to show", () => {
  for (const status of ["approved", "pending", "none", "", undefined]) {
    const decision = memberPhotoDecision({ photo_status: status, photo_reason: "Group photo — single photo only", photo_reason_te: TELUGU_REASON });
    assert.notEqual(decision.state, "rejected");
    assert.equal(decision.noteEn, "");
    assert.equal(decision.noteTe, "");
    assert.equal(decision.at, "");
  }
});

test("the account page shows the photo decision where it shows the profile decision", () => {
  assert.match(page, /import \{ memberPhotoDecision \} from "@\/lib\/photo-decision\.mjs"/, "the page must derive the decision in one place");
  assert.match(page, /setPhotoDecision\(memberPhotoDecision\(data\.profile\)\)/, "the decision must come from the same profile read as the visibility badge");
  assert.match(page, /\{photoDecision\?\.state === "rejected" && \(/, "the panel must be gated on the rejected state");
  assert.ok(page.includes('"Please choose another photo"'), "missing the existing English copy from the photo card");
  assert.ok(page.includes("మరో ఫోటో అవసరం"), "missing the existing Telugu copy from the photo card");
  assert.match(page, /\{te \? photoDecision\.noteTe : photoDecision\.noteEn\}/, "the note must follow the member's language");
});

test("the page never reads the staff fields directly", () => {
  // One derivation, one set of rules. A second read of photo_reason on the page would
  // bypass the Telugu preference and the staff-note guard in a single line.
  assert.doesNotMatch(page, /profile\??\.photo_reason\b/, "the page must not read photo_reason itself");
  assert.doesNotMatch(page, /profile\??\.photo_status\b/, "the page must not read photo_status itself");
});

test("the panel can be acted on: it opens the photo card", () => {
  assert.match(page, /const openPhotoSection = \(\) => \{\s*\n\s*setTab\("edit"\);/, "the control must open the tab the photo card lives in");
  assert.ok(page.includes('id="me-photo_url"'), "the photo card anchor the control scrolls to is gone");
  assert.match(page, /onClick=\{openPhotoSection\}/, "the panel's control must be wired to that handler");
});

test("the backend still gives the owner page the fields it reads", () => {
  // The panel reads the decision off the owner's own profile payload. If a later change
  // strips these from that payload the panel empties silently, so the producer is pinned.
  const blockStart = api.indexOf("safe_profile = {k: v for k, v in user.items()");
  assert.ok(blockStart > -1, "the owner profile payload block is gone; re-read where the page gets its fields");
  const block = api.slice(blockStart, blockStart + 400);
  for (const key of ["photo_status", "photo_reason", "photo_reason_te", "photo_reviewed_at"]) {
    assert.ok(!block.includes(`"${key}"`), `${key} is now stripped from the owner's own profile payload`);
  }
});

test("a photo decision records when it was made, with a zone", () => {
  const at = api.indexOf('if kind == "photo":\n            previous = {key: u.get(key) for key in ("photo_status"');
  assert.ok(at > -1, "the photo review branch is gone; re-read where a decision is written");
  const branch = api.slice(at, at + 1400);
  const stored = branch.match(/u\["photo_reviewed_at"\]\s*=\s*([^\n]+)/);
  assert.ok(stored, "a photo decision must record when it was made, so the member's panel can date it");
  assert.match(stored[1], /timezone\.utc|tz\s*=|astimezone\(/, "the decision date must carry a timezone, not a naive local value");
});
