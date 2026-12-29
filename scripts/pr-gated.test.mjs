import test from "node:test";
import assert from "node:assert/strict";

import { verdictOf, line } from "./pr-gated.mjs";

const green = { name: "quality-gates", status: "completed", conclusion: "success", updated_at: "2026-12-22T05:00:00Z" };
const queued = { name: "quality-gates", status: "queued", conclusion: null, updated_at: "2026-12-22T05:00:00Z" };

function pr(over = {}) {
  return { number: 700, base: { ref: "main" }, mergeable_state: "blocked", changed_files: 3, ...over };
}

test("a PR on main with a completed gate run is GATED", () => {
  const v = verdictOf(pr(), [green]);
  assert.equal(v.verdict, "GATED");
  assert.equal(v.reason, "");
  assert.equal(v.completedCount, 1);
  assert.equal(v.conclusion, "success");
});

test("behind is still gated: the base moving does not remove the run", () => {
  assert.equal(verdictOf(pr({ mergeable_state: "behind" }), [green]).verdict, "GATED");
});

test("blocked is not treated as ungated - it is the normal state of a waiting PR", () => {
  assert.equal(verdictOf(pr({ mergeable_state: "blocked" }), [green]).verdict, "GATED");
});

test("a stacked PR is NOT GATED, whatever it looks like", () => {
  const v = verdictOf(pr({ base: { ref: "feat/subcommunity-telugu-labels-r2" }, mergeable_state: "clean" }), []);
  assert.equal(v.verdict, "NOT GATED");
  assert.match(v.reason, /stacked/);
});

test("a conflicting PR is NOT GATED", () => {
  const v = verdictOf(pr({ mergeable_state: "dirty" }), [green]);
  assert.equal(v.verdict, "NOT GATED");
  assert.match(v.reason, /conflicting/);
});

test("an empty diff is NOT GATED even with a green run", () => {
  const v = verdictOf(pr({ changed_files: 0 }), [green]);
  assert.equal(v.verdict, "NOT GATED");
  assert.match(v.reason, /empty diff/);
});

test("no run at all is NOT GATED", () => {
  const v = verdictOf(pr(), []);
  assert.equal(v.verdict, "NOT GATED");
  assert.match(v.reason, /no run/);
});

test("a queued run is not a completed run", () => {
  const v = verdictOf(pr(), [queued]);
  assert.equal(v.verdict, "NOT GATED");
  assert.equal(v.runCount, 1);
  assert.equal(v.completedCount, 0);
  assert.match(v.reason, /no completed run/);
});

test("an uncomputed mergeable_state is NOT GATED: nothing is known yet", () => {
  const v = verdictOf(pr({ mergeable_state: "unknown" }), [green]);
  assert.equal(v.verdict, "NOT GATED");
  assert.match(v.reason, /uncomputed/);
});

test("a red gate run is RUN FAILED, never GATED", () => {
  const red = { ...green, conclusion: "failure" };
  const v = verdictOf(pr(), [red]);
  assert.equal(v.verdict, "RUN FAILED");
  assert.equal(v.conclusion, "failure");
  assert.equal(v.reason, "");
  assert.match(line(v), /conclusion=failure RUN FAILED$/);
});

test("every non-success conclusion is RUN FAILED, not only failure", () => {
  for (const conclusion of ["failure", "cancelled", "timed_out", "neutral", "skipped", null]) {
    const v = verdictOf(pr(), [{ ...green, conclusion }]);
    assert.equal(v.verdict, "RUN FAILED", `conclusion ${conclusion}`);
  }
});

test("structure outranks the run: a stacked PR with a failed run is NOT GATED", () => {
  const v = verdictOf(pr({ base: { ref: "feat/x" } }), [{ ...green, conclusion: "failure" }]);
  assert.equal(v.verdict, "NOT GATED");
  assert.match(v.reason, /stacked/);
});

test("the line carries number, base, state, run count and the reason", () => {
  const stacked = line(verdictOf(pr({ number: 734, base: { ref: "feat/x" }, changed_files: 3 }), []));
  assert.match(stacked, /^#734 base=feat\/x state=blocked runs=0 completed=0 conclusion=- NOT GATED \(stacked, no run\)$/);
  const gated = line(verdictOf(pr({ number: 726 }), [green]));
  assert.match(gated, /^#726 base=main state=blocked runs=1 completed=1 conclusion=success GATED$/);
});
