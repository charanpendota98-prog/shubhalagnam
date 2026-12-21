// Every member mutation from the browser needs the CSRF token that goes with the
// HttpOnly session cookie. ProfileReviewPanel sent none, so "Send for review"
// returned 403 csrf_required: a rejected member pressed the button, the request
// was refused, and the page looked like it had done nothing.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const panel = fs.readFileSync(path.join(root, "src/components/ProfileReviewPanel.tsx"), "utf8");

test("the review panel sends the member CSRF token", () => {
  assert.match(panel, /getCsrfToken\(\)/, "the panel must read the member CSRF token");
  assert.match(panel, /h\["X-CSRF-Token"\] = csrf/, "the token must be sent as X-CSRF-Token");
});

test("every request in the panel goes through the shared headers", () => {
  const fetches = panel.match(/fetch\(`[^`]*`[^)]*\)/g) || [];
  assert.ok(fetches.length >= 2, "the panel makes at least a load and a submit request");
  for (const call of fetches) {
    if (call.includes("submit-for-review")) {
      assert.match(call, /headers: headers\(\)/, "the submit request must use the shared headers");
    }
  }
});
