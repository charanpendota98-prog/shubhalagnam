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
  // The guard must still cancel the native GET, and must now say why.
  assert.match(guard, /e\.preventDefault\(\)/);
  // Reached by class, not by id: the page renders one hint beside the quick CTA and one
  // beside the full CTA, and as an id both carried the same value.
  assert.match(guard, /querySelectorAll\("\.mv-register-hint"\)/);
  assert.doesNotMatch(guard, /getElementById\("mv-register-not-ready"\)/);
  assert.doesNotMatch(source, /id="mv-register-not-ready"/);
  assert.match(guard, /hint\("tapped"\)/);
  assert.match(guard, /__mvRegisterTapped=true/);
  // Both sentences ship in the first response, so the answer needs no React and no timer.
  assert.match(source, /data-hint="waiting"/);
  assert.match(source, /data-hint="tapped"/);
  // Invisible until it is worth showing, and held long enough to be read after hydration.
  assert.match(source, /hidden=\{ready && !held\}/);
  assert.match(source, /const \[hintHeld, setHintHeld\] = useState\(false\)/);
});

test("a browser without JavaScript is told why, and is not handed a form that cannot register", () => {
  // The submit is this page's handler and the photo, consent record and idempotency key
  // are built in the browser, so with scripting off the CTA cannot register anyone. The
  // honest answer is a message that says so; a native POST would be a second registration
  // path for a visitor who cannot use the first.
  assert.match(source, /<noscript>/);
  assert.match(source, /#register-form,\.mv-register-navigation\{display:none\}/);
  assert.match(source, /"Registration needs JavaScript"/);
  assert.match(source, /"నమోదుకు JavaScript అవసరం"/);
  // It has to be in the first response: before the form it describes, and in the same
  // component that renders the form rather than behind a client-only branch.
  assert.ok(source.indexOf("<noscript>") < source.indexOf('id="register-form"'));
  // The style hides a form that is really there, under the id it names.
  assert.match(source, /id="register-form"/);
});
