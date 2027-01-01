/**
 * A closed account signs in to the closed screen, and the screen is the whole of it.
 *
 * The member is told, in the words they were shown when they closed the account,
 * that until the stated date they can sign in and take the account back. This test
 * pins the two halves of that promise in the code that carries them: login routes a
 * closed account to the closed screen instead of into the app, and the screen shows
 * the date, the phone rule and one restore button - no profile, no search, no
 * contacts.
 */
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const read = (rel) => fs.readFileSync(path.resolve(here, "..", rel), "utf8");

const LOGIN = read("src/app/(telugu)/login/page-client.tsx");
const CLOSED = read("src/app/(telugu)/account-closed/page-client.tsx");

test("login sends a closed account to the closed screen, not into the app", () => {
  assert.match(LOGIN, /data\?\.account_closed/, "login does not look for the closed marker");
  assert.match(LOGIN, /router\.push\("\/account-closed"\)/, "login does not route to the closed screen");
  // The credential is kept under its own keys: storing it as the member's session
  // would make every screen try to use a credential that opens nothing.
  assert.match(LOGIN, /tsap_closed_token/, "the closed credential is not kept separately");
  assert.match(LOGIN, /tsap_closed_id/, "the closed account id is not kept");
  const closedBranch = LOGIN.slice(LOGIN.indexOf("account_closed"));
  assert.ok(
    closedBranch.indexOf("router.push(\"/account-closed\")") < closedBranch.indexOf("go("),
    "the closed branch must return before the ordinary session redirect"
  );
});

test("the closed screen reads only the closed state", () => {
  assert.match(CLOSED, /\/api\/user\/closed-state/, "the screen does not read the closed state");
  assert.doesNotMatch(CLOSED, /\/api\/user\/erasure-preview/, "the screen must not read the erasure preview");
  assert.doesNotMatch(CLOSED, /\/api\/matches/, "the screen must not read member listings");
  assert.doesNotMatch(CLOSED, /\/api\/user\/profile/, "the screen must not read the profile");
});

test("the closed screen shows the member's own date, not the UTC date", () => {
  assert.match(CLOSED, /erasureDeadlineDate\(/, "the date is not rendered in the member's zone");
  assert.match(CLOSED, /memberTimeZone\(\)/, "the member's zone is not passed to the date");
  assert.doesNotMatch(CLOSED, /due_at[^;]{0,40}slice\(0, 10\)/, "the raw UTC date is being printed");
});

test("the closed screen states the phone rule in both languages", () => {
  assert.match(CLOSED, /message_te/, "the Telugu sentence is not rendered");
  assert.match(CLOSED, /message_en/, "the English sentence is not rendered");
  assert.match(CLOSED, /phone_held|నంబర్/, "the phone rule is not part of the screen");
});

test("the closed screen offers one action: restore", () => {
  assert.match(CLOSED, /\/api\/user\/restore-visibility/, "there is no restore call");
  assert.match(CLOSED, /rememberSession\(/, "restoring does not hand back a live session");
  const buttons = CLOSED.match(/<button/g) || [];
  assert.equal(buttons.length, 1, `the closed screen offers ${buttons.length} buttons; the promise is one action`);
});
