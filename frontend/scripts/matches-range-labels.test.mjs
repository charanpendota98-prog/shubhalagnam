// Guard for the salary range labels.
//
// A minimum select used to list salary bands ("₹5 - 6 లక్షలు") while the
// maximum select next to it listed ceilings ("₹5 లక్షల వరకు"). Both could hold
// the same value under two different labels, so a corrected range looked like
// two different limits. A minimum is now always a floor ("₹5 లక్షలు+"), the way
// the applied-filter chip reads it, and both controls label an amount from the
// same helper.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { salaryAmountLabel, salaryCeilingLabel, salaryFloorLabel } from "../src/lib/salary-labels.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const client = readFileSync(join(here, "..", "src", "app", "(telugu)", "matches", "page-client.tsx"), "utf8");

// The ceilings the maximum select offers, read from the source so the two
// lists cannot drift apart without this test failing.
const ceilingList = client.match(/const SALARY_CEILING_VALUES = \[([^\]]+)\]/);
const ceilings = ceilingList
  ? ceilingList[1].split(",").map((v) => Number(v.trim().replace(/_/g, ""))).filter((v) => v > 0)
  : [];

test("the maximum select still offers ceilings we can check against", () => {
  assert.ok(ceilings.length >= 5, `found ${ceilings.length} ceiling options`);
});

test("a minimum reads as a floor, the same way the applied-filter chip reads it", () => {
  assert.equal(salaryFloorLabel(500_000, true), "₹5 లక్షలు+");
  assert.equal(salaryFloorLabel(500_000, false), "₹5 Lakhs+");
  assert.equal(salaryFloorLabel(1_000_000, true), "₹10 లక్షలు+");
  assert.equal(salaryFloorLabel(10_000_000, true), "₹1 కోటి+");
  assert.equal(salaryFloorLabel(100_000, true), "₹1 లక్ష+");
  assert.equal(salaryFloorLabel(0, true), "ఏదైనా");
  assert.equal(salaryCeilingLabel(500_000, true), "₹5 లక్షలు వరకు");
  assert.equal(salaryCeilingLabel(500_000, false), "Up to ₹5 Lakhs");
  assert.equal(salaryCeilingLabel(10_000_000, true), "₹1 కోటి వరకు");
});

test("no minimum is labelled as a band or with a per-year suffix", () => {
  const floors = [1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 40, 50, 75, 100, 150, 200];
  for (const lakhs of floors) {
    for (const te of [true, false]) {
      const label = salaryFloorLabel(lakhs * 100_000, te);
      assert.ok(label.endsWith("+"), `${label} does not read as a floor`);
      assert.ok(!/\d\s*[-–]\s*\d/.test(label), `${label} is a band, not a floor`);
      assert.ok(!/సం|year|\/yr/i.test(label), `${label} carries a per-year suffix`);
    }
  }
});

test("the minimum and the maximum label the same amount the same way", () => {
  assert.ok(ceilings.length >= 5, `found ${ceilings.length} ceilings`);
  for (const value of ceilings) {
    const amountTe = salaryAmountLabel(value, true);
    const amountEn = salaryAmountLabel(value, false);
    const floorTe = salaryFloorLabel(value, true);
    const ceilingTe = salaryCeilingLabel(value, true);
    const ceilingEn = salaryCeilingLabel(value, false);
    assert.ok(floorTe.startsWith(amountTe) && floorTe.endsWith("+"), `${floorTe} is not a floor of ${amountTe}`);
    assert.equal(ceilingTe, `${amountTe} వరకు`, "the ceiling must put the same amount first, then the direction");
    assert.equal(ceilingEn, `Up to ${amountEn}`, "the ceiling must put the direction first, then the same amount");
    assert.ok(!ceilingTe.startsWith("వరకు"), `${ceilingTe} puts the direction before the amount, unlike the select it came from`);
  }
});

test("both salary minimum selects render the floor label, in both languages", () => {
  assert.match(client, /import \{ salaryAmountLabel, salaryCeilingLabel, salaryFloorLabel \} from "@\/lib\/salary-labels\.mjs";/);
  const floorOptions = [...client.matchAll(/minLakhs > 0\)\.map\(\(salary\) => <option key=\{salary\.id\} value=\{String\(Math\.round\(salary\.minLakhs \* 100_000\)\)\}>\{salaryFloorLabel\(Math\.round\(salary\.minLakhs \* 100_000\), te\)\}<\/option>\)/g)];
  assert.equal(floorOptions.length, 1, "the desktop minimum select must use the floor label");
  const mobileFloor = [...client.matchAll(/\{salaryFloorLabel\(Math\.round\(salary\.minLakhs \* 100_000\), te\)\}/g)];
  assert.equal(mobileFloor.length, 2, "desktop and mobile minimum selects must both use the floor label");
  assert.ok(!/minLakhs > 0\)[\s\S]{0,200}salary\.te : salary\.en/.test(client), "a minimum select still prints the band text");
  assert.match(client, /label: salaryFloorLabel\(Number\(filters\.salary_min\), te\),/, "the chip must read the same way as the option");
  assert.equal([...client.matchAll(/\{salaryCeilingLabel\(value, te\)\}/g)].length, 2, "desktop and mobile maximum selects must both use the ceiling label");
  assert.match(client, /label: salaryCeilingLabel\(Number\(filters\.salary_max\), te\),/, "the maximum chip must read in the same order as the option it came from");
  assert.ok(!/వరకు \$\{salaryAmountLabel/.test(client), "a chip still puts the direction before the amount");
});

test("age and height minimums carry plain values, not bands", () => {
  assert.match(client, /\{Array\.from\(\{ length: 43 \}, \(_, i\) => i \+ 18\)\.map\(\(age\) => <option key=\{age\} value=\{age\}>\{age\}<\/option>\)\}/);
  const minHeight = /aria-label=\{te \? "కనిష్ఠ ఎత్తు" : "Min Height"\}[\s\S]{0,400}?\{HEIGHTS\.map\(\(height\) => <option key=\{height\} value=\{height\}>\{heightLabel\(height\)\}<\/option>\)\}/;
  assert.match(client, minHeight, "the minimum height select must list plain heights");
});
