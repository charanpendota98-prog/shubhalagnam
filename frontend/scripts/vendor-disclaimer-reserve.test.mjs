/**
 * The vendor promo-kit disclaimer reserves two lines, whatever font is present.
 *
 * It is an 11px Telugu paragraph at leading-relaxed, so one line is 17.875px and two are
 * 35.75px. Our webfont needs two lines for that sentence and the fallback needs one, so
 * without a floor the block is 17.88 or 35.75 depending on whether the font has arrived and
 * the whole page below it moves 18px. Measured at 1280x900 on a production build with the
 * service worker bypassed: document 8893 font-loaded against 8875 font-blocked before the
 * floor, identical after it.
 *
 * The assertion is a FLOOR, not today's rendered height: a pixel comparison against 35.75
 * would break the moment the copy changes, and then someone would weaken the test instead of
 * the layout. What must stay true is that the block cannot be shorter than two lines at its
 * own font size, so a third line of copy still shifts nothing.
 */
import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {dirname, join} from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const source = readFileSync(join(here, "..", "src", "components", "HomeVendorsShowcase.tsx"), "utf8");

test("the vendor disclaimer reserves at least two lines of its own font size", () => {
  // The paragraph is the one carrying the ₹149 promo-kit sentence; find its opening tag.
  const tag = /<p className="([^"]*)"[^>]*>\s*\{te\s*\n?\s*\?\s*"₹149/.exec(source)
    ?? /<p className="([^"]*)"[^>]*>[\s\S]{0,200}?₹149/.exec(source);
  assert.ok(tag, "the disclaimer paragraph was not found; if it was rewritten, keep the ₹149 sentence or update this test with it");

  const classes = tag[1];
  const size = /text-\[(\d+(?:\.\d+)?)px\]/.exec(classes);
  assert.ok(size, `the disclaimer must declare an explicit font size, found: ${classes}`);

  const leading = /leading-\[(\d+(?:\.\d+)?)px\]/.exec(classes);
  const named = /leading-(tight|snug|normal|relaxed|loose)\b/.exec(classes);
  const ratios = {tight: 1.25, snug: 1.375, normal: 1.5, relaxed: 1.625, loose: 2};
  const lineHeight = leading ? Number(leading[1]) : named ? ratios[named[1]] * Number(size[1]) : Number(size[1]) * 1.5;

  const floor = /min-h-\[(\d+(?:\.\d+)?)px\]/.exec(classes);
  assert.ok(floor, `the disclaimer needs a min-height floor; it does not depend on the font otherwise. classes: ${classes}`);

  const twoLines = Number(size[1]) * lineHeight / Number(size[1]) * 2;
  assert.ok(
    Number(floor[1]) >= twoLines - 0.01,
    `the disclaimer floor is ${floor[1]}px but two lines at ${size[1]}px / ${lineHeight}px is ${twoLines.toFixed(2)}px, so a font swap can still shorten the block`,
  );
});
