import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

/**
 * A member who finishes registration with fields missing is not done, and the site must
 * not say they are. The completion step lives inside registration because that is the
 * only moment they can act: registration leaves a draft, OTP is not configured, and a
 * member who closes the page cannot sign back in to finish.
 *
 * It asks the gate, not its own list: the missing fields come from the response, and the
 * submission goes through the gate's own route, so a refusal names what is still missing
 * instead of silently doing nothing.
 */
const here = dirname(fileURLToPath(import.meta.url));
const src = (...parts) => readFileSync(join(here, "..", "src", ...parts), "utf8");
const step = src("app", "(telugu)", "register", "CompletionStep.tsx");
const page = src("app", "(telugu)", "register", "page-client.tsx");

test("the result screen only shows the success copy once the gate says submitted", () => {
  assert.match(page, /gateReview\.state !== "submitted"/, "the success screen is no longer gated on the review state");
  assert.match(page, /gateReview\.missing\.length > 0/, "the completion step is no longer triggered by missing fields");
  assert.match(page, /<CompletionStep/, "the completion step is not rendered");
});

test("the completion step takes its fields from the gate, not a hard-coded list", () => {
  assert.match(step, /review\.missing \|\| \[\]/);
  assert.match(step, /field\.te : field\.en/, "labels must follow the member's language");
});

test("submitting goes through the gate's own route", () => {
  assert.match(step, /\/api\/profile\/update/);
  assert.match(step, /submit-for-review/);
  assert.match(step, /block\?\.missing\?\.length/, "a refusal must surface the gate's missing list");
});

test("matching fields are pickers over the site's own option lists", () => {
  // Free text on marital_status or family_type produces "joint", "Joint" and "joint
  // family" - values the matching engine cannot compare. These are the same lists the
  // account page and the match filters use.
  assert.match(step, /MARITAL_STATUS_FILTER_OPTIONS/, "marital status must use the shared option list");
  assert.match(step, /FAMILY_TYPES/, "family type must use the shared option list");
  assert.match(step, /HEIGHTS/, "height must use the shared option list");
});
