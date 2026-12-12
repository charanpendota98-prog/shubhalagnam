/**
 * Locks the published vivaha muhurtham labels to the verified panchang fixture.
 *
 * The calendar is a hardcoded literal array — nothing computes a tithi — so the
 * only thing that can catch a silent drift is a test that compares every row with
 * a checked-in expectation. The expectation file was generated from the verified
 * panchang JSON (Drik Panchang, Hyderabad, Amanta months); see its `note`.
 *
 * Dates and time windows are deliberately not asserted here: they are the page's
 * published data and were not part of the correction. What is asserted is the
 * month, the paksha, the tithi and the nakshatra for each row.
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DATA = path.join(HERE, "../src/lib/muhurtham-data.ts");
const FIXTURE = path.join(HERE, "../tests/fixtures/muhurtham-verified-2026-2027.json");

const EXPECTED = JSON.parse(fs.readFileSync(FIXTURE, "utf8"));

function rows() {
  const text = fs.readFileSync(DATA, "utf8");
  const pattern =
    /date: "([\d-]+)",\s*\n\s*teluguDate: "[^"]*",\s*\n\s*teluguMonth: "([^"]*)",\s*\n\s*thithi: "([^"]*)",\s*\n\s*nakshatram: "([^"]*)",/g;
  const out = [];
  let m;
  while ((m = pattern.exec(text)) !== null) {
    out.push({ date: m[1], month: m[2], thithi: m[3], nakshatra: m[4] });
  }
  return out;
}

test("every muhurtham row carries the verified month, paksha, tithi and nakshatra", () => {
  const shipped = rows();
  assert.equal(shipped.length, EXPECTED.rows.length, "row count changed");
  assert.deepEqual(
    shipped.map((r) => r.date),
    EXPECTED.rows.map((r) => r.date),
    "dates or their order changed",
  );
  for (const want of EXPECTED.rows) {
    const got = shipped.find((r) => r.date === want.date);
    assert.ok(got, `missing row ${want.date}`);
    assert.equal(got.month, want.month, `${want.date} month`);
    assert.equal(got.thithi, `${want.paksha} ${want.tithi}`, `${want.date} paksha and tithi`);
    assert.equal(got.nakshatra, want.nakshatra, `${want.date} nakshatra`);
  }
});

test("the row the review found on Amavasya stays out of the calendar", () => {
  const dates = rows().map((r) => r.date);
  for (const removed of EXPECTED.removed) {
    assert.ok(!dates.includes(removed.date), `${removed.date} is published again`);
  }
  assert.ok(!dates.includes("2026-11-08"), "2026-11-08 (Diwali, Amavasya) is published again");
});

test("the calendar stays in date order with no duplicates", () => {
  const dates = rows().map((r) => r.date);
  assert.deepEqual(dates, [...dates].sort(), "dates are not in ascending order");
  assert.equal(new Set(dates).size, dates.length, "duplicate date");
});
