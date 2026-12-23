import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const source = fs.readFileSync(
  path.join(process.cwd(), "src/app/(telugu)/register/page-client.tsx"),
  "utf8",
);

test("registration submit has a synchronous double-click lock and releases it in finally", () => {
  assert.match(source, /submitLockRef\.current \|\| busy \|\| result/);
  assert.match(source, /submitLockRef\.current = true/);
  assert.match(source, /submitLockRef\.current = false/);
  assert.match(source, /finally\s*\{[\s\S]*submitLockRef\.current = false/);
  assert.match(source, /disabled=\{busy \|\| photoPreparing\}/);
});

test("registration retries use an opaque key and XHR progress without fabricating success", () => {
  assert.match(source, /shubhalagnam_registration_request_v1/);
  assert.match(source, /fd\.append\("registration_key", registrationKey\)/);
  assert.match(source, /xhr\.upload\.onprogress/);
  assert.match(source, /status < 200 \|\| status >= 300/);
  assert.match(source, /cardUrl = tsap \? String\(result\.card_url \|\| ""\)/);
});

test("referral success copy requires the server's nested attachment result", () => {
  assert.match(source, /const joined_with = result\.referral\?\.joined_with/);
  assert.match(source, /\{joined_with\?\.ok === true && Number\.isSafeInteger\(joined_with\.bonus_credits\) && \(/);
  assert.doesNotMatch(source, /result\.joined_with\?\.ok \|\| refLocked/);
});


test("only a confirmed response can clear the draft or retry key", () => {
  const gate = source.indexOf("const confirmation = (status === 200 || status === 201) ? registrationConfirmation(d) : null");
  const error = source.indexOf("if (!confirmation)", gate);
  const result = source.indexOf("setResult(confirmation)", error);
  const clear = source.indexOf("localStorage.removeItem(DRAFT_KEY)", result);
  assert.ok(gate > 0 && error > gate && result > error && clear > result);
  assert.match(source, /result\.credits/);
  assert.doesNotMatch(source, /joined_with\?\.bonus_credits \?\? 1/);
});


test("queued autosave cannot recreate a completed registration draft", () => {
 assert.match(source,/if \([^)]*registrationCompleteRef\.current[^)]*\) return/);
 assert.ok(source.indexOf("registrationCompleteRef.current = true") < source.indexOf("setResult(confirmation)"));
});

test("a submit the pre-hydration guard cancels is answered, not swallowed", () => {
  const guard = fs.readFileSync(
    path.join(process.cwd(), "src/app/(telugu)/register/page.tsx"),
    "utf8",
  );
  // The guard must still cancel the native GET.
  assert.match(guard, /e\.preventDefault\(\)/);
  assert.match(guard, /e\.stopPropagation\(\)/);
  assert.match(guard, /__mvRegisterFormReady/);
  // The line ships in the first response and says the form is not ready: true whether or not
  // anyone tapped, so nothing has to reveal it and a script failure cannot silence it.
  assert.match(source, /data-hint="not-ready"/);
  assert.ok(!/data-hint="tapped"[^>]*hidden/.test(source));
  assert.ok(!/data-mv-js/.test(guard), "nothing may depend on a script to reveal the answer");
  assert.ok(!/tap did not count/i.test(source), "a member who has not tapped is not told they did");
  assert.ok(!/నొక్కినది నమోదు కాలేదు/.test(source), "the deleted Telugu clause stays deleted");
  // The block goes away once the form is ready, and keeps its height so the CTA cannot move.
  assert.match(source, /visibility: ready \? "hidden" : "visible"/);
});