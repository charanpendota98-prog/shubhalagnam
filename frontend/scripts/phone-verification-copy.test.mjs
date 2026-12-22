// The register result screen may not state a phone-verification fact the
// deployment cannot change.
//
// The success screen used to show a "Phone not OTP verified" badge next to no
// control at all, on a deployment where `auth_policy.capabilities()` returns
// `phone_otp: False` as a constant and `/api/otp/send` refuses in production. A
// member was told a negative fact about themselves with no route to change it.
// The honest shape is a sentence: phone verification is not available yet, and
// email is the route that works today.
//
// This guard pins both sides: the copy on the screen, and the policy it has to
// agree with. If phone OTP is ever switched on, this fails and names the two
// files that have to change together.
import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), "utf8");
const screen = read("../src/app/(telugu)/register/page-client.tsx");
const policy = read("../../backend/auth_policy.py");
const api = read("../../backend/main.py");

test("the unverified phone badge no longer states a fact with no route", () => {
  assert.ok(!screen.includes("Phone not OTP verified"), "the old English badge text is back");
  assert.ok(!screen.includes("ఫోన్ OTP వెరిఫై కాలేదు"), "the old Telugu badge text is back");
});

test("the chip states the state, and the state only, in both languages", () => {
  assert.ok(screen.includes("Phone verification not available"), "English chip missing");
  assert.ok(screen.includes("ఫోన్ వెరిఫికేషన్ అందుబాటులో లేదు"), "Telugu chip missing");
  // A chip carries a status. The moment it carries the explanation too it stops
  // being scannable, so the "yet" and the email route live in the body line.
  const chip = screen.slice(screen.indexOf("Phone OTP verified") - 200, screen.indexOf("Phone OTP verified") + 400);
  assert.ok(!/not available yet/.test(chip), "the chip grew into a sentence");
});

test("the body line carries the three facts, as sentences", () => {
  assert.ok(screen.includes("Phone verification is not available yet. You can verify your email today, and that is enough for password recovery."),
    "English body line missing");
  assert.ok(screen.includes("ఫోన్ వెరిఫికేషన్ ఇంకా అందుబాటులో లేదు. ఇప్పుడు ఈమెయిల్ వెరిఫై చేయవచ్చు. పాస్‌వర్డ్ రికవరీకి అది చాలు."),
    "Telugu body line missing");
});

test("no em dash in either string", () => {
  const at = screen.indexOf('data-testid="phone-verification-unavailable"');
  const note = screen.slice(at, at + 500);
  assert.ok(!note.includes("\u2014"), "an em dash reached member-facing copy");
  assert.ok(!screen.includes("రికవరీకి ఈమెయిల్ వెరిఫై చేయడం ముఖ్యం \u2014"), "the old dashed sentence is back");
});

test("the honest sentence adds no dead control", () => {
  const at = screen.indexOf('data-testid="phone-verification-unavailable"');
  assert.ok(at > 0, "the unavailable-phone note is missing");
  const note = screen.slice(at, at + 700);
  assert.ok(!/<button/i.test(note), "a disabled button is worse than a sentence");
  assert.ok(!/\bdisabled\b/.test(note), "a disabled button is worse than a sentence");
});

test("the copy still agrees with the policy and the route", () => {
  assert.match(policy, /'phone_otp':\s*False/, "phone_otp is no longer False: the copy now needs to say so");
  assert.match(api, /Phone OTP is unavailable/, "the production gate is gone: the copy now needs to say so");
});
