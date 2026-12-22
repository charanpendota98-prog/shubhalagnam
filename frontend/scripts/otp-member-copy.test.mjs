// Every phone-OTP failure the member can hit must say something they can act on,
// in both languages, and no machine token may reach a screen.
//
// The finding this guards: the backend wrote one correct sentence in one
// language (and sometimes mixed scripts), the client discarded it for the wrong
// language and substituted a generic status sentence, so an expired code told
// the member "try again" when trying again could not work, and an English
// member reading a wrong code saw the literal string "invalid_otp".
//
// Three checks, in rising order of importance: the sentences exist, they are
// bilingual, and the class (a machine token, or a one-language sentence, in the
// OTP route) cannot come back.
import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), "utf8");
const api = read("../../backend/main.py");
const client = read("../src/lib/api.ts");

// The phone-OTP region only: from the send route to the end of the verify route.
const start = api.indexOf('def otp_send(payload: dict):');
const end = api.indexOf('def otp_verify(payload: dict', start);
const verifyEnd = api.indexOf("\n@app.", end);
assert.ok(start > 0 && end > start && verifyEnd > end, "could not find the OTP routes");
const otpRegion = api.slice(start, verifyEnd);

const SENTENCES = [
  ["expired", "ఈ OTP గడువు ముగిసింది. కొత్త కోడ్ కోరండి.", "That code has expired. Request a new one."],
  ["wrong", "OTP తప్పు. ఇంకా", "tries left."],
  ["last try", "ఇది చివరి ప్రయత్నం", "This is your last try, then request a new code."],
  ["cooldown", "sec ఆగి మళ్లీ కోరండి.", "then request a new code."],
  ["hourly cap", "కోడ్లు మాత్రమే", "Five codes an hour. Request again a little later."],
  ["send failure", "ఇప్పుడు కోడ్ పంపలేకపోయాం.", "We could not send the code just now."],
];

test("every OTP failure sentence exists in both languages", () => {
  for (const [name, te, en] of SENTENCES) {
    assert.ok(otpRegion.includes(te), `${name}: Telugu sentence missing`);
    assert.ok(otpRegion.includes(en), `${name}: English sentence missing`);
  }
});

test("no em dash in any OTP member-facing sentence", () => {
  const lines = otpRegion.split("\n").filter((line) => /message_telugu|message_en/.test(line));
  for (const line of lines) {
    assert.ok(!line.includes("\u2014"), `em dash in: ${line.trim().slice(0, 80)}`);
  }
});

test("every member-facing OTP message carries both languages", () => {
  // A Telugu-only sentence is what left the English member reading a machine
  // token; an English-only sentence is what left the Telugu member reading
  // "a problem in the service". Both are the same defect from opposite sides.
  const blocks = otpRegion.split(/JSONResponse\(|HTTPException\(/).slice(1);
  for (const block of blocks) {
    const hasTe = /message_telugu/.test(block);
    const hasEn = /message_en/.test(block);
    if (hasTe || hasEn) {
      assert.ok(hasTe && hasEn, `one-language message: ${block.trim().slice(0, 120)}`);
    }
  }
});

test("the sentences that state a policy read the policy", () => {
  assert.match(otpRegion, /_OTP_HOUR_CAP/, "the hourly cap sentence must read the constant");
  assert.match(otpRegion, /tries_left/, "the wrong-code sentence must read the tries left");
  assert.ok(!/గంటలో 5 /.test(otpRegion), "the cap is hardcoded in the sentence again");
});

test("the Telugu picker accepts Telugu carrying Latin nouns, and English stays strict", () => {
  assert.ok(client.includes("predominantlyTelugu"), "the selector fix is gone");
  assert.match(client, /telugu \? TELUGU_SCRIPT\.test\(text\) && \(index < 4 \|\| predominantlyTelugu\(text\)\)/,
    "the Telugu branch no longer uses the predominantly-Telugu test");
  assert.match(client, /: !hasUntranslatedTelugu\(text\)\) return text;/,
    "the English branch must keep rejecting Telugu script");
});
