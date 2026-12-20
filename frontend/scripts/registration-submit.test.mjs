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

test("the success header never claims a review the record does not have", () => {
  assert.match(source, /const reviewSubmitted = reviewBlock\?\.state === "submitted"/);
  assert.match(source, /const statusLabel = profileApproved/);
  assert.match(source, /Draft — not sent for review yet/);
  assert.doesNotMatch(source, /profileApproved \? "Approved" : "Submitted for review"/);
  assert.match(source, /data-testid="registration-status-line"/);
  // Nothing left to fill once the profile is already with the reviewer.
  assert.match(source, /result\.review && !reviewSubmitted && Number\.isSafeInteger/);
});

const meSource = fs.readFileSync(
  path.join(process.cwd(), "src/app/(telugu)/me/page-client.tsx"),
  "utf8",
);
const reviewPanelSource = fs.readFileSync(
  path.join(process.cwd(), "src/components/ProfileReviewPanel.tsx"),
  "utf8",
);

test("gender is asked in words on registration and correctable on the account", () => {
  // The question asks what the profile is, and each card answers it in words.
  assert.match(source, /Is this profile for a bride or a groom\?/);
  assert.match(source, /\{ v: "Bride", l: te \? "వధువు" : "A bride" \}/);
  assert.match(source, /\{ v: "Groom", l: te \? "వరుడు" : "A groom" \}/);
  assert.doesNotMatch(source, /Whose profile is this\?/);
  // The member can correct the stored value, and the completion panel asks.
  assert.match(meSource, /id=\{`me-gender`\}/);
  assert.match(meSource, /setField\("gender"/);
  assert.match(meSource, /gender=\{String\(profile\.gender \|\| ""\)\}/);
  assert.match(reviewPanelSource, /You are listed as a bride\. Is that right\?/);
  assert.match(reviewPanelSource, /No, change it/);
});
