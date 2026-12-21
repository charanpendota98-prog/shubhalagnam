// A rejected member who resubmits must land in the queue a reviewer works from.
// review_gate.submit only sets review_state "submitted"; status stayed "rejected",
// and control_profile_queue filters strictly on status, so the member was told
// their profile went for review while no reviewer could see it.
// This pins the transition and the audit trail that has to survive it.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const api = fs.readFileSync(path.join(root, "../backend/main.py"), "utf8");
const gate = fs.readFileSync(path.join(root, "../backend/review_gate.py"), "utf8");

function endpoint(route) {
  const at = api.indexOf('"' + route + '"');
  assert.ok(at > 0, route + " not found");
  const after = api.slice(at);
  const def = /(^|\n)(async )?def [a-z_]+/.exec(after);
  const start = at + def.index;
  const next = api.indexOf("\n@app.", start);
  return api.slice(start, next > start ? next : start + 8000);
}

const submit = endpoint("/api/profile/{tsap_id}/submit-for-review");

test("resubmitting after a rejection puts the profile back to pending", () => {
  assert.match(
    submit,
    /if str\(u\.get\("status"\) or ""\)\.strip\(\)\.lower\(\) == "rejected":/,
    "the submit endpoint must notice a rejected profile",
  );
  assert.match(submit, /u\["status"\] = "pending"/, "a rejected profile must go back to pending on resubmit");
});

test("the rejection stays on record for audit", () => {
  assert.match(submit, /u\["status_before_resubmit"\] = "rejected"/, "the prior status must be kept");
  assert.match(submit, /u\["resubmitted_at"\]/, "the resubmission time must be kept");
  assert.doesNotMatch(
    submit,
    /u\.pop\("reject_note"|del u\["reject_note"|u\["reject_note"\] = ""/,
    "the reviewer's rejection note must not be erased by a resubmission",
  );
});

test("the queue a reviewer works from still filters on status", () => {
  const queue = endpoint("/api/control/profile-queue");
  assert.match(
    queue,
    /current != status/,
    "control_profile_queue must keep filtering on status, which is why the resubmission has to change status rather than only review_state",
  );
});

test("review_gate still does not approve anything on submit", () => {
  assert.match(gate, /user\["review_state"\] = SUBMITTED/, "submit must still only mark the review state");
  assert.doesNotMatch(gate, /user\["status"\] = "approved"/, "submitting must never approve a profile");
});
