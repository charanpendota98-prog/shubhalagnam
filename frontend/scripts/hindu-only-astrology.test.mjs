// Guards for FLT-05: star, rasi, gothram and dosham are Hindu-only fields.
//
// The rule is religion-first and the plan calls it a release blocker: those
// fields must never appear for a Muslim or Christian profile, in the filters or
// on a profile. The regression this catches is the easy one, a panel or a tab
// that renders regardless of the religion selected.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const app = join(here, "..", "src", "app", "(telugu)");
const client = readFileSync(join(app, "matches", "page-client.tsx"), "utf8");
const profile = readFileSync(join(app, "search", "[id]", "ProfileView.tsx"), "utf8");

test("the astrology filters are offered only when the religion filter is Hindu", () => {
  assert.match(client, /const hinduSelected = String\(filters\.religion \|\| ""\)\.trim\(\) === "Hindu";/);
  assert.match(
    client,
    /\{hinduSelected && \(\n\s*<div className="border-t border-slate-100 pt-3 space-y-3">\n\s*<h3[^\n]*జ్యోతిష్య వివరాలు \(ఐచ్ఛికం\)/,
    "the desktop astrology block must sit behind hinduSelected",
  );
});

test("the mobile sheet offers no Astrology tab for a non-Hindu religion", () => {
  assert.match(
    client,
    /\.\.\.\(hinduSelected \? \[\{ k: "astro", l: te \? "జ్యోతిషం" : "Astrology" \}\] : \[\]\)/,
    "the astro tab must be conditional, not a fixed entry in the tab list",
  );
  assert.match(client, /\{hinduSelected && mobileFilterTab === "astro" && \(/, "the astro tab content must be conditional too");
});

test("changing the religion away from Hindu clears star, rasi and dosham", () => {
  assert.match(client, /const changeReligion = \(value: string\) => \{/);
  assert.match(client, /if \(value !== "Hindu"\) \{\s*next\.star = "";\s*next\.rasi = "";\s*next\.dosham = "";/);
  assert.match(client, /if \(value !== "Hindu" && mobileFilterTab === "astro"\) setMobileFilterTab\("basic"\);/);
  const selects = client.match(/onChange=\{\(e\) => changeReligion\(e\.target\.value\)\}/g) || [];
  assert.equal(selects.length, 2, "both religion selects (desktop panel and mobile sheet) must clear the stale fields");
});

test("a result card shows no star or rasi for a row that states another religion", () => {
  assert.match(client, /const showHinduFields = !rowReligion \|\| rowReligion === "hindu";/);
  assert.match(client, /\{showHinduFields && star &&/);
  assert.match(client, /\{showHinduFields && rasi &&/);
});

test("the profile page renders no Hindu-only row for a profile that states another religion", () => {
  assert.match(profile, /const showHinduFields = !profileReligion \|\| profileReligion === "hindu";/);
  const gated = profile.match(/\.\.\.\(showHinduFields \? \[\[/g) || [];
  assert.equal(gated.length, 3, "nakshatra/rasi, gothram and dosham rows must all be conditional");
});
