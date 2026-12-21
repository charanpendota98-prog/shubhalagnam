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

test("the badge says phone verification is not available yet, in both languages", () => {
  assert.ok(screen.includes("Phone verification is not available yet"), "English sentence missing");
  assert.ok(screen.includes("ఫోన్ వెరిఫికేషన్ ఇంకా అందుబాటులో లేదు"), "Telugu sentence missing");
});

test("the sentence names the route that works today", () => {
  assert.ok(screen.includes("Email is the one that matters for recovery"), "English route sentence missing");
  assert.ok(screen.includes("రికవరీకి ఈమెయిల్ వెరిఫై చేయడం ముఖ్యం"), "Telugu route sentence missing");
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
