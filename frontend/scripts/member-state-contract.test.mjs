// A field the backend sends and the type does not declare is a silent mismatch: nothing
// fails until a screen reads it, and then the compiler fails on the screen rather than on
// the contract. It happened once - member_state was sent on a report's target and missing
// from ReportItem, so the reports tab would not typecheck when it read the field.
//
// This pins the declaration, not the screen: the staff serialiser (backend/main.py
// staff_member_row) sends `status` and `member_state` on every staff member row, so the
// row's declared type has to carry both, and the next field added to the serialiser gets
// declared here or fails here.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const dashboard = fs.readFileSync(path.join(root, "src/components/control/Dashboard.tsx"), "utf8");
const api = fs.readFileSync(path.join(root, "../backend/main.py"), "utf8");

function typeBlock(source, name) {
  const start = source.indexOf(`type ${name} = {`);
  assert.ok(start > 0, `type ${name} is gone; re-read what shape the backend sends`);
  const end = source.indexOf("\n};", start);
  return source.slice(start, end);
}

test("the staff serialiser still sends the state pair", () => {
  const at = api.indexOf("def staff_member_row");
  assert.ok(at > 0, "staff_member_row is gone; the contract this test pins no longer exists");
  const body = api.slice(at, at + 900);
  assert.match(body, /"status":/, "the serialiser must send the raw status");
  assert.match(body, /"member_state":/, "the serialiser must send the derived state");
});

test("a report target's declared type carries the state pair", () => {
  const target = typeBlock(dashboard, "ReportItem");
  const at = target.indexOf("\n  target?:");
  assert.ok(at > 0, "ReportItem no longer declares a target");
  const targetLine = target.slice(at, target.indexOf("\n", at + 1));
  assert.match(targetLine, /member_state\?: string/,
    "member_state is sent on a report target and not declared; the next screen that reads it will not compile");
  assert.match(targetLine, /status\?: string/,
    "status is sent on a report target and not declared");
});

test("the queue row's declared type carries the state pair", () => {
  const queue = typeBlock(dashboard, "QueueItem");
  assert.match(queue, /member_state\?: string/,
    "the profile queue row is sent member_state and does not declare it");
});
