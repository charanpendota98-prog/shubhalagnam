import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

/**
 * Two privacy lines and one registration line promised a sharing that does not run and a
 * control wider than the one that exists.
 *
 * What is true today: the only sharing flag in the product gates being listed in the
 * community channel for the member's caste (backend/channels_config.py:963 reads
 * community_channel_opt_in, and nothing else in the codebase writes it). Publishing fails
 * closed and the publish log carries only dry-run entries, newest 2026-10-06, so nothing is
 * posted to a channel or to WhatsApp at all.
 *
 * The copy said the opposite in the present tense: the privacy purpose list claimed "Posting
 * your profile in channels/WhatsApp", the registration consent claimed "the channel/WhatsApp
 * sharing you choose", and the public-channels bullet described a profile card as if it were
 * being shown. The fix keeps the feature named so each line survives publishing being switched
 * on, states today's truth first, and narrows the promise to the caste community channel plus
 * the opt-in.
 *
 * These pins assert the CLAIM, not the bytes: each one fails if the old claim comes back or if
 * the new conditional is dropped, in either language. There was no earlier pin on these three
 * strings; scripts/channel-claims.test.mjs gates the terms promotion phrase and reads the
 * footer, the saved-search workspace and the terms page, none of which is one of these.
 */
const here = dirname(fileURLToPath(import.meta.url));
const read = (...p) => readFileSync(join(here, ...p), "utf8");
const privacy = read("..", "src", "app", "(telugu)", "privacy", "page-client.tsx");
const register = read("..", "src", "app", "(telugu)", "register", "page-client.tsx");
const router = read("..", "..", "backend", "channels_config.py");
const me = read("..", "src", "app", "(telugu)", "me", "page-client.tsx");
const dataRights = read("..", "src", "app", "(telugu)", "data-rights", "page-client.tsx");

// The control ships from the consent lane, so its label is pinned here as a constant: the copy
// points a member at it by name, and a rename on either side has to fail this test.
const CONTROL_LABEL_EN = "Community channel sharing";
const CONTROL_LABEL_TE = "Community channel లో profile";

test("precondition: the only sharing flag is the caste community-channel opt-in", () => {
  assert.ok(router.includes("community_channel_opt_in"),
    "the flag these sentences are measured against is gone from channels_config.py");
});

test("the purpose list does not claim a posting that does not happen", () => {
  assert.ok(!privacy.includes("Posting your profile in channels/WhatsApp"),
    "the English purpose bullet claims a posting that does not run");
  assert.ok(!privacy.includes("channels/WhatsApp లో post చెయ్యడం"),
    "the Telugu purpose bullet claims a posting that does not run");
  assert.ok(privacy.includes("Nothing is posted to a channel or WhatsApp today"),
    "the English purpose bullet lost today's truth");
  assert.ok(privacy.includes("ఇప్పుడు ఛానల్ లేదా WhatsApp లో మీ ప్రొఫైల్ పోస్ట్ అవ్వదు"),
    "the Telugu purpose bullet lost today's truth");
});

test("the registration consent does not promise a sharing wider than the control", () => {
  assert.ok(!register.includes("the channel/WhatsApp sharing you choose"),
    "the English consent line still promises a choice wider than the flag");
  assert.ok(!register.includes("మీరు ఎంచుకున్న ఛానల్/WhatsApp షేరింగ్"),
    "the Telugu consent line still promises a choice wider than the flag");
  assert.ok(register.includes("if you tick Community channel sharing on your account page when that publishing is switched on"),
    "the English consent line lost the conditional or the pointer to the control");
  assert.ok(register.includes("మీ ఖాతా పేజీలో Community channel లో profile ఎంచుకుంటే"),
    "the Telugu consent line lost the conditional or the pointer to the control");
});

test("the public-channels bullet is conditional about the disclosure", () => {
  assert.ok(!privacy.includes("Channels (public):</b> profile card shows"),
    "the English public-channels bullet still describes the card in the present tense");
  assert.ok(!privacy.includes("ఛానళ్లు (పబ్లిక్):</b> profile card లో పేరు"),
    "the Telugu public-channels bullet still describes the card in the present tense");
  assert.ok(privacy.includes("no channel post is live today"),
    "the English public-channels bullet lost today's truth");
  assert.ok(privacy.includes("ఇప్పుడు ఛానల్ లో ఏ పోస్ట్ లేదు"),
    "the Telugu public-channels bullet lost today's truth");
});

test("the consent line points at the control by the control's own label", () => {
  assert.ok(register.includes(CONTROL_LABEL_EN),
    "the English consent line must name the control's label");
  assert.ok(register.includes(CONTROL_LABEL_TE),
    "the Telugu consent line must name the control's label");
  // While the control is not in this tree, the copy's label is the only record of it and the two
  // must land in the same batch. Once it is in the tree, this fails if the member sees a label
  // different from the one the consent line points at.
  if (me.includes("community_channel_opt_in")) {
    assert.ok(me.includes(CONTROL_LABEL_EN) && me.includes(CONTROL_LABEL_TE),
      "the control's label changed: update the consent copy and this pin together");
  }
});

test("the withdraw-consent row promises only the control that exists", () => {
  // The row used to promise stopping "channel/WhatsApp sharing" in "your settings": no settings
  // screen exists, there is no WhatsApp sharing to stop, and the only control is the caste
  // community-channel listing. The row now names that control and the page it is on. If WhatsApp
  // sharing is ever built, the sentence comes back with the control, in the same commit.
  assert.ok(!dataRights.includes("stop channel/WhatsApp sharing in your settings"),
    "the English row still promises stopping WhatsApp sharing in a settings screen that does not exist");
  assert.ok(!dataRights.includes("ఛానల్/WhatsApp షేరింగ్ ఆపవచ్చు"),
    "the Telugu row still promises stopping WhatsApp sharing");
  assert.ok(dataRights.includes("switch off Community channel sharing on your account page"),
    "the English row lost the control it can actually offer");
  assert.ok(dataRights.includes("మీ ఖాతా పేజీలో ప్రొఫైల్‌ను search నుంచి hide చెయ్యవచ్చు, Community channel లో profile ఆపవచ్చు"),
    "the Telugu row lost the control it can actually offer, or the account page it is on");
});
