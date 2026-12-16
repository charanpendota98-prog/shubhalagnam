// Guard for STA-01: an empty result is explained, not just blank.
//
// With few approved profiles this is the page's only state, so it has to say
// which filters were applied, why the list can be empty on a new site, and
// offer one-tap widening. It must not tell a member to relax filters when they
// set none, and it must not blame them.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const client = readFileSync(join(here, "..", "src", "app", "(telugu)", "matches", "page-client.tsx"), "utf8");
const empty = client.slice(client.indexOf("rows.length === 0 ?"), client.indexOf("rows.map(renderCard)"));

test("the empty state lists the filters that were applied", () => {
  assert.match(empty, /Filters you applied \(\$\{activeChips\.length\}\)/);
  assert.match(empty, /మీరు వాడిన ఫిల్టర్లు \(\$\{activeChips\.length\}\)/);
  assert.match(empty, /\{activeChips\.map\(\(chip\) => \(/, "the empty state must print the applied filter labels");
});

test("the empty state says why a search can come back empty on a new site", () => {
  assert.match(empty, /Mana Vivaha is new, so the list is still small/);
  assert.match(empty, /మన వివాహ కొత్తది, జాబితా ఇంకా చిన్నది/);
});

test("the reason names review as the gate, and promises no timing", () => {
  assert.match(empty, /Profiles appear in the list after review/);
  assert.match(empty, /ప్రొఫైల్స్ రివ్యూ తర్వాతే జాబితాలో కనిపిస్తాయి/);
  for (const promise of [/within \d+ (hours?|days?)/i, /in minutes/i, /instantly/i, /వెంటనే/, /గంటల్లో/, /రోజుల్లో/]) {
    assert.ok(!promise.test(empty), `the reason promises a review time: ${promise}`);
  }
});

test("with no filters set it says this is the whole list instead of asking for a relax", () => {
  assert.match(empty, /You have no filters set, so this is the whole list/);
  assert.match(empty, /మీరు ఏ ఫిల్టర్ పెట్టలేదు/);
  assert.match(empty, /\{activeChips\.length > 0 && \(\s*<p[^>]*>\s*\{te \? "కింది వాటిలో ఒక ఫిల్టర్‌ను సడలించి/, "the relax line must only show when a filter is set");
});

test("the empty state offers one-tap widening and a full reset", () => {
  assert.match(empty, /relaxSuggestions\(filters, \{ limit: 3 \}\)/);
  assert.match(empty, /applyFilterPatch\(suggestion\.patch\)/);
  assert.match(empty, /onClick=\{clearAllFilters\}/);
});

test("widening is the primary action and reset is the quiet one", () => {
  const widen = empty.match(/onClick=\{\(\) => applyFilterPatch\(suggestion\.patch\)\}[\s\S]{0,200}?className="([^"]+)"/);
  assert.ok(widen, "the widening button needs a class list");
  assert.match(widen[1], /bg-\[#7A0C2E\]/, "widening must be the filled primary button");
  assert.ok(!/border border-gold/.test(widen[1]), "widening must not stay the outlined one");
  const reset = empty.match(/onClick=\{clearAllFilters\} className="([^"]+)"/);
  assert.ok(reset, "the reset button needs a class list");
  assert.match(reset[1], /underline/, "reset must be a quiet text link");
  assert.ok(!/maroon-gradient|bg-\[#7A0C2E\]/.test(reset[1]), "reset must not be the loudest control on the panel");
});

test("reset is hidden when no filter is set", () => {
  assert.match(empty, /\{activeChips\.length > 0 && \(\s*<button type="button" onClick=\{clearAllFilters\}/, "reset must only show when there is something to reset");
});

test("the gate heading and its first line do not say the same thing twice", () => {
  const gate = client.slice(client.indexOf("const signInGate = ("), client.indexOf("return (\n    <div className=\"mv-matches-workspace"));
  assert.match(gate, /పూర్తి ప్రొఫైల్స్ సభ్యులకే/, "the heading keeps the claim");
  assert.ok(!/సభ్యులకే కనిపిస్తాయి/.test(gate), "the first line repeats the heading instead of adding the action");
  assert.match(gate, /లాగిన్ అవ్వండి/);
  for (const bullet of gate.matchAll(/<li className="flex items-start gap-1\.5">[\s\S]*?\{te \? "([^"]+)" :/g)) {
    assert.ok(bullet[1].trim().endsWith("."), `a Telugu gate bullet is not a sentence: ${bullet[1]}`);
    assert.ok(!bullet[1].includes(": "), `a Telugu gate bullet is still a label and a noun phrase: ${bullet[1]}`);
  }
});

test("the empty state does not blame the member", () => {
  const blame = [
    /too picky/i,
    /preferences are too/i,
    /no one matches you/i,
    /try being more open/i,
    /మీరు చాలా/,
    /మీ ఎంపికలు చాలా కఠిన/,
  ];
  for (const pattern of blame) {
    assert.ok(!pattern.test(empty), `the empty state blames the member: ${pattern}`);
  }
});
