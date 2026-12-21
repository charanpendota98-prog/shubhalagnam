// A rejected member gets the reviewer's own words, quoted, with the date.
// There are no reason codes: the reviewer types free text into a prompt, so the
// note is only fit for the member now that the prompt asks for words written for
// them. The note is never rewritten on the way through, and the date keeps it a
// decision made on a day rather than a standing judgement.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const page = fs.readFileSync(path.join(root, "src/app/(telugu)/me/page-client.tsx"), "utf8");
const api = fs.readFileSync(path.join(root, "../backend/main.py"), "utf8");
const dashboard = fs.readFileSync(path.join(root, "src/components/control/Dashboard.tsx"), "utf8");

test("the reviewer is asked for words the member will read", () => {
  assert.match(
    dashboard,
    /Write what the member will read\. This note is shown to them, so be specific and be kind\./,
    "the reject prompt must say who reads the note and what tone to use",
  );
  assert.match(
    dashboard,
    /సభ్యులు చదివే మెసేజ్ రాయండి\. ఇది వారికి కనిపిస్తుంది\./,
    "the prompt carries the Telugu line as two sentences",
  );
  assert.doesNotMatch(
    dashboard,
    /Enter a specific rejection reason:/,
    "the internal-only wording must be gone; it produced notes nobody meant the member to read",
  );
});

test("the rejection keeps a note and a date on record", () => {
  const at = api.indexOf('elif action == "reject"');
  const branch = api.slice(at, at + 900);
  assert.match(branch, /user\["reject_note"\] = note/, "the note must be stored");
  // Assert what the line must BE, not how it must read. An exact pin on the
  // spelling went red the day the write was deliberately given a timezone, and a
  // second exact pin would just move the same red to the next reformat. The
  // property is: rejected_at is written from a datetime call that carries a zone.
  const stored = branch.match(/user\["rejected_at"\]\s*=\s*([^\n]+)/);
  assert.ok(stored, "the rejection date must be stored");
  assert.match(stored[1], /timezone\.utc|tz\s*=|astimezone\(/, "the rejection date must carry a timezone, not a naive local value");
});

test("the member page shows the note verbatim under a label in both languages", () => {
  assert.ok(page.includes('"Why your profile is not visible"'), "missing English label");
  assert.ok(page.includes("మీ ప్రొఫైల్ ఎందుకు కనిపించడం లేదు"), "missing Telugu label");
  assert.match(page, /setRejectInfo\(\{/, "the page must read the note and date from the profile payload");
  assert.match(page, /\{rejectInfo\?\.note \? \([\s\S]{0,120}\{rejectInfo\.note\}/, "the note must be rendered as stored");
  // No rewriting: no replace/slice/trim applied at render time.
  const render = page.slice(page.indexOf("{rejectInfo?.note"), page.indexOf("{rejectInfo?.note") + 400);
  assert.doesNotMatch(render, /\.replace\(|\.slice\(|\.substring\(/, "the note is quoted, not softened or cut on the way through");
});

test("the date is shown, day-precision, in the member's locale", () => {
  const render = page.slice(page.indexOf("{rejectInfo?.at"), page.indexOf("{rejectInfo?.at") + 400);
  assert.match(render, /toLocaleDateString\(te \? "te-IN" : "en-IN"/, "the date must follow the member's locale");
  assert.match(render, /day: "2-digit", month: "long", year: "numeric"/, "date only: day, month, year, no time");
  assert.doesNotMatch(render, /hour|minute|second/, "no time of day in the rejection date");
});

test("a resubmission still does not erase the note", () => {
  const submitAt = api.indexOf('if str(u.get("status") or "").strip().lower() == "rejected":');
  const block = api.slice(submitAt, submitAt + 500);
  assert.doesNotMatch(block, /reject_note/, "resubmitting must not touch the stored rejection note");
});
