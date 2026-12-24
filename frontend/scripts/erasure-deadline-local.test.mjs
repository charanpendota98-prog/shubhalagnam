/**
 * The erasure deadline is shown as the member's date, not the UTC date.
 *
 * The account page promised "the exact date the erasure runs" and rendered it as
 * `due_at.slice(0, 10)` labelled "(UTC)". At 2027-01-04T20:00:00Z that prints
 * 4 January, while the member in IST is already in 5 January - a date five and a
 * half hours behind their own calendar on the one screen where the date matters.
 *
 * The case is pinned at the boundary on purpose: a 5h30m offset only changes the
 * DATE near midnight, so a midday timestamp would pass either way and prove
 * nothing.
 */
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { erasureDeadlineDate } from "../src/lib/erasure-deadline.ts";

const here = path.dirname(fileURLToPath(import.meta.url));
const PAGE = path.resolve(here, "../src/app/(telugu)/me/page-client.tsx");
const source = fs.readFileSync(PAGE, "utf8");

// 14 days after 2026-12-21T20:00:00Z, the instant deadline_from() hands out.
const DUE = "2027-01-04T20:00:00+00:00";

test("the old rule really was wrong at this instant", () => {
  // Not a restatement of the fix: the measurement the fix exists for.
  assert.equal(DUE.slice(0, 10), "2027-01-04");
  assert.equal(erasureDeadlineDate(DUE, "en-IN", "Asia/Kolkata"), "5 January 2027");
});

test("the member's zone decides the date, both locales", () => {
  assert.equal(erasureDeadlineDate(DUE, "en-IN", "Asia/Kolkata"), "5 January 2027");
  assert.equal(erasureDeadlineDate(DUE, "en-IN", "UTC"), "4 January 2027");
  const te = erasureDeadlineDate(DUE, "te-IN", "Asia/Kolkata");
  assert.ok(te.includes("5"), `the Telugu date does not carry the IST day: ${te}`);
  assert.ok(/జనవరి/.test(te), `the Telugu date is not in Telugu: ${te}`);
});

test("a value with no offset is read as UTC, not as local time", () => {
  assert.equal(erasureDeadlineDate("2027-01-04T20:00:00", "en-IN", "Asia/Kolkata"), "5 January 2027");
});

test("an empty or unusable value renders nothing rather than a wrong date", () => {
  assert.equal(erasureDeadlineDate("", "en-IN", "Asia/Kolkata"), "");
  assert.equal(erasureDeadlineDate("not a date", "en-IN", "Asia/Kolkata"), "");
});

test("the page renders the deadline through the formatter, not by slicing the string", () => {
  const slices = source.split("\n").filter((line) => /due_at[^\n]*slice\(0, 10\)/.test(line));
  assert.deepEqual(slices, [], `the page still slices due_at: ${slices.join(" | ")}`);
  assert.ok(source.includes("erasureDeadlineDate"), "the page does not use the formatter");
  assert.ok(!source.includes("(UTC)"), "the page still labels the deadline UTC");
});
