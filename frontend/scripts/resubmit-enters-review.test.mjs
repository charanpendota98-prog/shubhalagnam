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
  // The queue filters on the console bucket, not on the raw field: #795 made "approved" mean
  // what the site means by it. The property this test exists for is unchanged - the filter is a
  // function of status, so a resubmission that sets only review_state is still invisible.
  assert.match(
    queue,
    /if status != "all" and _console_bucket\(user\) != status:/,
    "control_profile_queue must keep filtering on the status bucket, which is why the resubmission has to change status rather than only review_state",
  );
  // The behaviour behind this - a rejected record with review_state set is still in the
  // reviewer's "rejected" bucket, never promoted by that field - is pinned where it can be
  // called rather than read: backend/test_console_approved_one_predicate.py.
  const at = api.indexOf("def _console_bucket");
  assert.ok(at > 0, "the bucket the queue filters on must exist");
  const bucket = api.slice(at, at + 2000);
  assert.match(
    bucket,
    /user\.get\("status"\)/,
    "the bucket must be derived from status, or the resubmission transition stops being what puts a member in front of a reviewer",
  );
  assert.match(
    bucket,
    /_is_approved_profile\(user\)/,
    "the approved bucket is the site's own predicate, not a second answer to the same question",
  );
});

test("review_gate still does not approve anything on submit", () => {
  assert.match(gate, /user\["review_state"\] = SUBMITTED/, "submit must still only mark the review state");
  assert.doesNotMatch(gate, /user\["status"\] = "approved"/, "submitting must never approve a profile");
});
