// Step 11b-3: share-prompt policy pins (plan v2.3 §17.5/§17.6).
import test from "node:test";
import assert from "node:assert/strict";
import {
  SNOOZE_DAYS, MAX_DISMISSALS, hasMoneyWording, readState, decideSharePrompt,
  dismissState, sharedState, writeState, claimSessionSlot, shareText, shareLinks,
} from "../src/lib/referral-share-policy.mjs";

const DAY = 86400 * 1000;
const NOW = 1_780_000_000_000;

const memStorage = (seed = {}) => {
  const m = new Map(Object.entries(seed));
  return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), _map: m };
};
const fresh = { dismissals: 0, snoozedUntil: 0, retired: false };

test("server gate, session cap and code requirement fail closed", () => {
  assert.equal(decideSharePrompt({ now: NOW, state: fresh, sessionShown: false, serverAllowed: true, shareCode: "ABC123" }), "show");
  assert.equal(decideSharePrompt({ now: NOW, state: fresh, sessionShown: false, serverAllowed: false, shareCode: "ABC123" }), "hide");
  assert.equal(decideSharePrompt({ now: NOW, state: fresh, sessionShown: false, serverAllowed: undefined, shareCode: "ABC123" }), "hide");
  assert.equal(decideSharePrompt({ now: NOW, state: fresh, sessionShown: true, serverAllowed: true, shareCode: "ABC123" }), "hide");
  assert.equal(decideSharePrompt({ now: NOW, state: fresh, sessionShown: false, serverAllowed: true, shareCode: "" }), "hide");
  assert.equal(decideSharePrompt({ now: NOW, state: null, sessionShown: false, serverAllowed: true, shareCode: "ABC123" }), "hide");
});

test("snooze on dismiss and share; third dismissal retires", () => {
  let s = fresh;
  s = dismissState(s, NOW);
  assert.deepEqual(s, { dismissals: 1, snoozedUntil: NOW + SNOOZE_DAYS * DAY, retired: false });
  assert.equal(decideSharePrompt({ now: NOW + DAY, state: s, sessionShown: false, serverAllowed: true, shareCode: "C" }), "hide");
  assert.equal(decideSharePrompt({ now: NOW + (SNOOZE_DAYS + 1) * DAY, state: s, sessionShown: false, serverAllowed: true, shareCode: "C" }), "show");
  s = dismissState(s, NOW);
  s = dismissState(s, NOW);
  assert.equal(s.retired, true);
  assert.equal(decideSharePrompt({ now: NOW + 365 * DAY, state: s, sessionShown: false, serverAllowed: true, shareCode: "C" }), "hide");
  const shared = sharedState(fresh, NOW);
  assert.deepEqual(shared, { dismissals: 0, snoozedUntil: NOW + SNOOZE_DAYS * DAY, retired: false });
});

test("state storage round-trips and corrupt state fails closed", () => {
  const st = memStorage();
  writeState(st, { dismissals: 2, snoozedUntil: NOW, retired: false });
  assert.deepEqual(readState(st), { dismissals: 2, snoozedUntil: NOW, retired: false });
  assert.deepEqual(readState(memStorage()), fresh);
  for (const bad of ["{oops", "null", '"x"', '{"dismissals":-1,"snoozedUntil":0,"retired":false}', '{"dismissals":1.5,"snoozedUntil":0,"retired":false}', '{"dismissals":1,"snoozedUntil":"x","retired":false}', '{"dismissals":1,"snoozedUntil":0,"retired":"no"}']) {
    assert.equal(readState(memStorage({ mv_share_prompt_v1: bad })), null, bad);
  }
});

test("share text carries code, link and terms but never money wording", () => {
  for (const te of [true, false]) {
    const links = shareLinks(te, "CODE42");
    assert.ok(links.whatsapp.startsWith("https://wa.me/?text="));
    assert.ok(links.telegram.startsWith("https://t.me/share/url?url="));
    for (const url of Object.values(links)) {
      const decoded = decodeURIComponent(url);
      assert.ok(!hasMoneyWording(decoded), decoded);
      assert.ok(decoded.includes("manavivaha.in/referral"), decoded);
    }
    assert.ok(decodeURIComponent(links.whatsapp).includes("/r/CODE42?c=whatsapp"));
    assert.ok(decodeURIComponent(links.telegram).includes("/r/CODE42?c=telegram"));
    assert.ok(!decodeURIComponent(links.telegram.split("&text=")[1]).includes("/r/CODE42"));
  }
});

test("money-wording matcher catches mutations", () => {
  for (const bad of ["plans from ₹99", "A one-time ₹50 reward", "ninety-nine rupees", "Rs.50 bonus", "₹50 బహుమతి", "రూపాయల బహుమతి"]) {
    assert.ok(hasMoneyWording(bad), bad);
  }
  for (const good of ["Free registration • 3 interest requests", "ఉచిత నమోదు • 3 ఆసక్తి రిక్వెస్ట్లు", "Referral rewards, if any, follow the programme terms."]) {
    assert.ok(!hasMoneyWording(good), good);
  }
  // a mutated builder that sneaks an amount in produces no text at all
  const text = shareText(true, "C", "https://manavivaha.in/r/C?c=whatsapp");
  assert.ok(text && !hasMoneyWording(text));
});

test("session slot: claimed once, then taken; storage failure fails closed", () => {
  const st = memStorage();
  assert.equal(claimSessionSlot(st), "claimed");
  assert.equal(claimSessionSlot(st), "taken");
  const throwing = { getItem: () => null, setItem: () => { throw new Error("quota"); } };
  assert.equal(claimSessionSlot(throwing), "unavailable");
  assert.equal(claimSessionSlot({ getItem: () => { throw new Error("denied"); }, setItem() {} }), "unavailable");
  const forgetful = { getItem: () => null, setItem: () => {} };
  assert.equal(claimSessionSlot(forgetful), "unavailable");
});
