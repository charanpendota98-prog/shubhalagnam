import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import {
  formatPaise, countdownLabel, progressPercent, rowLabel, stateLabel, parseRewardsWallet,
} from "../src/lib/referral-wallet-view.mjs";

const good = () => ({
  success: true, rewards_open: false,
  wallet: { pending_paise: 5000, available_paise: 0, holdback_paise: 0, lifetime_credited_paise: 5000, wallet_state: "OK", as_of: "x" },
  progress: { paid_referrals: 1, badge: "Starter", next_achievement: { n: 5, amount_paise: 10000, remaining: 4 } },
  statement: [{ id: 1, type: "referral_commission", amount_paise: 5000, state: "PENDING", available_in_seconds: 86400, fully_released_in_seconds: 172800 }],
});

test("formatPaise: integer paise, Indian grouping, signed", () => {
  assert.equal(formatPaise(0), "\u20b90");
  assert.equal(formatPaise(5000), "\u20b950");
  assert.equal(formatPaise(5001), "\u20b950.01");
  assert.equal(formatPaise(99), "\u20b90.99");
  assert.equal(formatPaise(123456789), "\u20b912,34,567.89");
  assert.equal(formatPaise(-2500), "-\u20b925");
  for (const bad of [1.5, "5000", NaN, Infinity, null, undefined, true, 2 ** 60]) {
    assert.throws(() => formatPaise(bad), TypeError, String(bad));
  }
});

test("countdownLabel", () => {
  assert.equal(countdownLabel(0, false), "available now");
  assert.equal(countdownLabel(1, false), "in 1 hour");
  assert.equal(countdownLabel(86400, false), "in 1 day");
  assert.equal(countdownLabel(86401, false), "in 2 days");
  assert.equal(countdownLabel(30 * 86400, true), "30 రోజుల్లో");
  // Telugu singular after a count of 1 (repo convention: 1 రోజు), plural >= 2.
  assert.equal(countdownLabel(3600, true), "1 గంటలో");
  assert.equal(countdownLabel(3601, true), "2 గంటల్లో");
  assert.equal(countdownLabel(86400, true), "1 రోజులో");
  assert.equal(countdownLabel(2 * 86400, true), "2 రోజుల్లో");
  for (const bad of [-1, 1.5, null, undefined, "5"]) assert.equal(countdownLabel(bad, false), "");
});

test("progressPercent", () => {
  assert.equal(progressPercent(0, { n: 5 }), 0);
  assert.equal(progressPercent(3, { n: 5 }), 60);
  assert.equal(progressPercent(5, { n: 5 }), 100);
  assert.equal(progressPercent(9, { n: 5 }), 100);
  assert.equal(progressPercent(3, null), 100);
  assert.equal(progressPercent(-1, { n: 5 }), 0);
  assert.equal(progressPercent(1, { n: 0 }), 0);
});

test("labels exist for every ledger row type and state in both languages", () => {
  for (const t of ["referral_commission", "milestone_bonus", "reversal", "payout_reserve", "payout_success", "payout_return", "admin_adjust"]) {
    assert.ok(rowLabel(t, false) && rowLabel(t, true), t);
  }
  for (const s of ["PENDING", "AVAILABLE_WITH_HOLDBACK", "AVAILABLE"]) assert.ok(stateLabel(s, false) && stateLabel(s, true), s);
  assert.equal(rowLabel("nope", false), "");
});

test("parseRewardsWallet accepts the real shape and rejects anything not integer paise", () => {
  assert.ok(parseRewardsWallet(good()));
  const mutate = (fn) => { const g = good(); fn(g); return parseRewardsWallet(g); };
  assert.equal(parseRewardsWallet(null), null);
  assert.equal(parseRewardsWallet({}), null);
  assert.equal(mutate((g) => { g.success = false; }), null);
  assert.equal(mutate((g) => { g.rewards_open = "no"; }), null);
  assert.equal(mutate((g) => { g.wallet.pending_paise = 50.5; }), null);
  assert.equal(mutate((g) => { g.wallet.available_paise = "0"; }), null);
  assert.equal(mutate((g) => { g.wallet.holdback_paise = null; }), null);
  assert.equal(mutate((g) => { g.wallet.wallet_state = "WEIRD"; }), null);
  assert.equal(mutate((g) => { g.progress.paid_referrals = -1; }), null);
  assert.equal(mutate((g) => { g.progress.next_achievement = { n: 5, amount_paise: 1.5, remaining: 4 }; }), null);
  assert.equal(mutate((g) => { g.statement[0].amount_paise = 12.5; }), null);
  assert.equal(mutate((g) => { g.statement[0].type = "mystery"; }), null);
  assert.equal(mutate((g) => { g.statement[0].available_in_seconds = "9"; }), null);
  assert.equal(mutate((g) => { g.statement = {}; }), null);
  assert.ok(mutate((g) => { g.progress.next_achievement = null; }));
  // Bad shape: non-positive achievement thresholds and rows without id/state
  // must fail closed (Arena #297 F3).
  assert.equal(mutate((g) => { g.progress.next_achievement = { n: 0, amount_paise: 10000, remaining: 0 }; }), null);
  assert.equal(mutate((g) => { g.progress.next_achievement = { n: -3, amount_paise: 10000, remaining: 8 }; }), null);
  assert.equal(mutate((g) => { delete g.statement[0].id; }), null);
  assert.equal(mutate((g) => { g.statement[0].id = ""; }), null);
  assert.equal(mutate((g) => { delete g.statement[0].state; }), null);
  assert.equal(mutate((g) => { g.statement[0].state = ""; }), null);
  assert.ok(mutate((g) => { g.statement[0].id = "row-9"; }));
  assert.ok(mutate((g) => { g.wallet.available_paise = -4000; g.wallet.wallet_state = "BLOCKED_RECOVERY"; }));
});

test("component renders nothing unless the server returns a valid payload, and has no withdraw or share control", () => {
  const src = fs.readFileSync("src/components/ReferralRewardsWallet.tsx", "utf8");
  assert.match(src, /\/rewards-wallet\?limit=50/);
  assert.match(src, /if \(!res\.ok\) \{ setData\(null\); return; \}/);
  assert.match(src, /setData\(parseRewardsWallet\(await res\.json\(\)\)\)/);
  assert.match(src, /if \(!data\) return null;/);
  assert.match(src, /abort\(\)/);
  const code = src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");
  assert.doesNotMatch(code, /payout|withdraw|navigator\.share|wa\.me|whatsapp|t\.me|clipboard/i);
  // Money is drawn only through formatPaise (integer paise), never raw math.
  assert.ok(!/toFixed|parseFloat|Number\(/.test(code));
  // Mounted exactly once, on the referral dashboard.
  const client = fs.readFileSync("src/app/(telugu)/referral/referral-client.tsx", "utf8");
  // Mounted exactly once, keyed by member id so an id switch can never paint
  // the previous member's panel, even for a frame (Arena #297 F1).
  assert.equal(client.split("<ReferralRewardsWallet key={tsapId} tsapId={tsapId} shareCode={dash?.code || \"\"} />").length - 1, 1);
});
