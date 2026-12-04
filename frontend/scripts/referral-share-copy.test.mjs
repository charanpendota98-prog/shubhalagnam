// Step 11b-4: the frontend fallback/poster share copy must never carry amounts.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import {
  fallbackShareMessages,
  posterShareText,
  partnerShareText,
} from "../src/lib/referral-share-copy.mjs";

const MONEY = /₹|\bRs\b\.?|\brupees?\b|रूपा|రూపాయ/i;
const RULES = "https://manavivaha.in/referral";
const LINK = "https://manavivaha.in/r/MVTST42";

test("fallback share messages carry no amounts in either language", () => {
  for (const te of [true, false]) {
    const messages = fallbackShareMessages(te, LINK, RULES);
    assert.equal(messages.length, 3);
    for (const m of messages) {
      assert.ok(!MONEY.test(m), `amount leaked into share message: ${m}`);
    }
  }
});

test("every fallback message and the poster text link the programme terms", () => {
  for (const te of [true, false]) {
    for (const m of fallbackShareMessages(te, LINK, RULES)) {
      assert.ok(m.includes("manavivaha.in/referral"), `missing terms link: ${m}`);
    }
    const poster = posterShareText(te, LINK);
    assert.ok(!MONEY.test(poster), `amount leaked into poster text: ${poster}`);
    assert.ok(poster.includes("manavivaha.in/referral"));
  }
});

test("money matcher catches a mutation", () => {
  const poisoned = fallbackShareMessages(false, LINK, RULES)[0] + " Win ₹50 now!";
  assert.ok(MONEY.test(poisoned));
});

test("partner register WhatsApp share text carries no amounts or plan codes", () => {
  for (const te of [true, false]) {
    const m = partnerShareText(te, LINK);
    assert.ok(!MONEY.test(m), m);
    assert.ok(!/S_\d{2,3}/.test(m), m);
    assert.ok(!/[+]\d\b/.test(m), m);
    assert.ok(m.includes("manavivaha.in/referral") && m.includes(LINK));
  }
});

// Source scan: no wa.me / t.me share literal anywhere in src may inline an amount,
// a plan code or the referral credit figures. Shared copy lives in referral-share-copy.mjs.
test("no inline wa.me/t.me referral share literal carries amounts", () => {
  const walk = (d) => readdirSync(d).flatMap((n) => {
    const p = join(d, n);
    return statSync(p).isDirectory() ? walk(p) : /\.(tsx?|mjs)$/.test(n) ? [p] : [];
  });
  const offenders = [];
  for (const f of walk("src")) {
    const src = readFileSync(f, "utf8");
    if (!/referral/i.test(src)) continue;
    for (const [i, line] of src.split("\n").entries()) {
      if (/wa\.me\/\?text=|t\.me\/share/.test(line) && (MONEY.test(line) || /S_\d{2,3}/.test(line))) {
        offenders.push(`${f}:${i + 1}`);
      }
    }
  }
  assert.deepEqual(offenders, []);
});

test("source scan catches a regression", () => {
  const bad = "href={`https://wa.me/?text=${encodeURIComponent('A one-time ₹50 reward')}`}";
  assert.ok(/wa\.me\/\?text=/.test(bad) && MONEY.test(bad));
});
