/* The footer states one channel count, and it is the same count in both places.
 *
 * Twice now an outside reviewer has read the footer and called it careless: the
 * sentence carried the registry total and the community sub-count in one breath
 * ("85 channel directory listings ... 76 of them community-wise"), and the chip
 * under it repeated both. Telugu made it worse, because "76 సమాజాల వారీగా" has no
 * noun and can be read as 76 communities rather than 76 of the 85 listings.
 *
 * The rule this pins: the footer names the size of the directory once, from
 * CHANNEL_STATS.total, and the breakdown by tier stays on /channels, which shows
 * it next to the link counts it belongs with. A sub-count in the footer is how the
 * two numbers start disagreeing again.
 */
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const footer = fs.readFileSync(path.join(here, "../src/components/SiteFooter.tsx"), "utf8");

test("the footer never prints a per-tier channel sub-count", () => {
  assert.equal(
    footer.includes("by_tier"),
    false,
    "the footer prints a tier sub-count again; the breakdown belongs on /channels",
  );
});

test("the directory size comes from the generated registry, not a typed number", () => {
  const totalRefs = footer.match(/CHANNEL_STATS\.total/g) || [];
  assert.ok(totalRefs.length >= 2, "both the sentence and the chip must read CHANNEL_STATS.total");
  // A typed number in the copy is how the two counts drifted apart; class names such as
  // opacity-85 are not copy, so the check looks for the number as visible text.
  assert.equal(/>\s*85\s/.test(footer), false, "a typed channel count is back in the footer copy");
  assert.equal(/>[^<]*\b76\b/.test(footer), false, "a typed community count is back in the footer copy");
});

test("the chip and the sentence say the same thing", () => {
  // Both are built from the same value, so a reader can never see two totals.
  assert.match(footer, /ఛానల్ డైరెక్టరీలో[^`]*\{CHANNEL_STATS\.total\} జాబితాలు/, "the Telugu sentence lost its count");
  assert.match(footer, /`\$\{CHANNEL_STATS\.total\} ఛానల్ జాబితాలు`/, "the Telugu chip lost its count");
  assert.match(footer, /`\$\{CHANNEL_STATS\.total\} channel listings`/, "the English chip lost its count");
});
