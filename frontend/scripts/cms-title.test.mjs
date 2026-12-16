import assert from "node:assert/strict";
import test from "node:test";
import { cmsTitleHasBrand, formatCmsTitle } from "../src/lib/cms-title.ts";

test("preserves editor titles with a standalone English or Telugu brand", () => {
  for (const title of ["About మన వివాహ", "About Mana Vivaha", "Guide: MANAVIVAHA", "మన వివాహ గురించి", "Mana Vivaha (మన వివాహ)"]) {
    assert.equal(cmsTitleHasBrand(title), true);
    for (const locale of ["te", "en"]) assert.equal(formatCmsTitle(title, locale), title);
  }
});

test("adds the normal locale suffix only to unbranded titles", () => {
  assert.equal(formatCmsTitle("Contact Us", "en"), "Contact Us | Mana Vivaha (మన వివాహ)");
  assert.equal(formatCmsTitle("మమ్మల్ని సంప్రదించండి", "te"), "మమ్మల్ని సంప్రదించండి | మన వివాహ (Mana Vivaha)");
  assert.equal(cmsTitleHasBrand("MyManavivahaGuide"), false);
});
