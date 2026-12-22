// The door a member meets when phone OTP is off must speak both languages.
//
// The gate raised a 503 with an English-only sentence, so a Telugu member got
// the client's generic "problem in the service" fallback at the one place the
// product most needs to explain itself. This pins the sentence, both languages,
// and pins it to the policy constant that makes it true.
import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), "utf8");
const api = read("../../backend/main.py");
const policy = read("../../backend/auth_policy.py");

const start = api.indexOf("def otp_send(payload: dict):");
const end = api.indexOf("def _otp_send_locked", start);
assert.ok(start > 0 && end > start, "could not find the send gate");
const gate = api.slice(start, end);

test("the gate answers in both languages", () => {
  assert.match(gate, /message_telugu/, "the gate lost its Telugu sentence");
  assert.match(gate, /message_en/, "the gate lost its English sentence");
});

test("the sentences say what the member can do instead", () => {
  assert.match(gate, /ఫోన్ నంబర్ మరియు పాస్‌వర్డ్‌తో లాగిన్ అవ్వండి/, "Telugu route out missing");
  assert.match(gate, /Use your phone number and password/, "English route out missing");
  assert.match(gate, /రికవరీ/, "Telugu recovery route missing");
});

test("no em dash in the gate's copy", () => {
  const lines = gate.split("\n").filter((l) => /message_telugu|message_en/.test(l));
  for (const line of lines) {
    assert.ok(!line.includes("\u2014"), `em dash in: ${line.trim().slice(0, 60)}`);
  }
});

test("the claim still matches the policy that makes it true", () => {
  assert.match(policy, /'phone_otp':\s*False/, "phone_otp is no longer False: the gate copy needs to change with it");
});
