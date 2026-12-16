// Guard for MOB-02: a result card is readable without zoom.
//
// The card carries 8 to 10 facts and used to set most of them between 8 and
// 11.5 px. At 390 wide nothing in it may be under 12 px, the primary actions
// stay at least 44 px tall, and no label may be cut mid-word.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const client = readFileSync(join(here, "..", "src", "app", "(telugu)", "matches", "page-client.tsx"), "utf8");
const card = client.slice(client.indexOf("const renderCard = (row: Row) => {"), client.indexOf("const skeletonCards = ("));

test("the card region is the code this test thinks it is", () => {
  assert.ok(card.length > 3000, "the card source did not slice correctly");
  assert.match(card, /matches-profile-card/);
});

test("no card text is smaller than 12px", () => {
  const sizes = [...card.matchAll(/text-\[([\d.]+)px\]/g)].map((m) => Number(m[1]));
  const tooSmall = sizes.filter((size) => size < 12);
  assert.deepEqual(tooSmall, [], `card text below 12px: ${tooSmall.join(", ")}`);
});

test("no card label is cut with an ellipsis", () => {
  // Comments mention the old behaviour; only class lists count.
  const markup = card.replace(/\{\/\*[\s\S]*?\*\/\}/g, "");
  assert.ok(!/\btruncate\b/.test(markup), "a card label still uses truncate, which cuts mid-word");
});

test("every card action is at least 44px tall", () => {
  const actions = [...card.matchAll(/className="(mv-btn[^"]*|inline-flex min-h-11[^"]*)"/g)].map((m) => m[1]);
  assert.ok(actions.length >= 4, `found ${actions.length} card actions`);
  for (const action of actions) {
    assert.match(action, /min-h-11/, `a card action lost its 44px minimum: ${action}`);
  }
});

test("the verification check is readable on a phone, not only in a tooltip", () => {
  assert.match(card, /const check = row\.is_verified \? recordedCheckBadge\(row, te\) : null;/);
  assert.match(card, /\{check\.icon\}\{check\.label\}/, "the check label must be printed as visible card text");
  assert.ok(!/title=\{[^}]*\}[^>]*>\s*\{check\.icon\} \{check\.label\}/.test(card), "the check label must not sit inside the badge, where it is 8px and truncated");
});
