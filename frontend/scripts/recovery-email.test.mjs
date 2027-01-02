import test from "node:test";
import assert from "node:assert/strict";
import {
  needsRecoveryEmail,
  recoveryPromptKey,
  recoveryPromptDismissUntil,
  shouldShowRecoveryPrompt,
  RECOVERY_PROMPT_DISMISS_MS,
} from "../src/lib/recovery-email.mjs";

const T0 = Date.UTC(2026, 11, 26, 0, 0, 0);

test("no email on record means the prompt shows", () => {
  assert.equal(needsRecoveryEmail({ email: "", email_verified: false }), true);
  assert.equal(needsRecoveryEmail({ tsap_id: "MV1001" }), true);
  assert.equal(needsRecoveryEmail({}), true);
});

test("a stored but unverified address still means the prompt shows", () => {
  assert.equal(needsRecoveryEmail({ email: "a@b.co", email_verified: false }), true);
  assert.equal(needsRecoveryEmail({ email: "a@b.co" }), true);
});

test("a verified address means it never shows again, dismissal or not", () => {
  assert.equal(needsRecoveryEmail({ email: "a@b.co", email_verified: true }), false);
  assert.equal(shouldShowRecoveryPrompt({ email: "a@b.co", email_verified: true }, undefined, T0), false);
  assert.equal(shouldShowRecoveryPrompt({ email: "a@b.co", email_verified: true }, null, T0), false);
});

test("a missing or malformed profile shows nothing rather than nagging", () => {
  assert.equal(needsRecoveryEmail(null), false);
  assert.equal(needsRecoveryEmail(undefined), false);
  assert.equal(needsRecoveryEmail("MV1001"), false);
  assert.equal(shouldShowRecoveryPrompt(null, undefined, T0), false);
});

test("the dismissal key is per member", () => {
  assert.equal(recoveryPromptKey("mv1001"), "recovery-email-prompt-dismissed-until:MV1001");
  assert.notEqual(recoveryPromptKey("MV1001"), recoveryPromptKey("MV1002"));
});

test("a dismissal hides it for seven days, then it returns", () => {
  const profile = { tsap_id: "MV1001" };
  const until = recoveryPromptDismissUntil(T0);
  assert.equal(until - T0, RECOVERY_PROMPT_DISMISS_MS);
  assert.equal(RECOVERY_PROMPT_DISMISS_MS, 7 * 24 * 60 * 60 * 1000);
  assert.equal(shouldShowRecoveryPrompt(profile, until, T0), false);
  assert.equal(shouldShowRecoveryPrompt(profile, until, T0 + 6 * 24 * 60 * 60 * 1000), false);
  assert.equal(shouldShowRecoveryPrompt(profile, until, T0 + 7 * 24 * 60 * 60 * 1000 - 1), false);
  assert.equal(shouldShowRecoveryPrompt(profile, until, T0 + 7 * 24 * 60 * 60 * 1000), true);
});

test("an unreadable dismissal shows the prompt instead of hiding it", () => {
  assert.equal(shouldShowRecoveryPrompt({ tsap_id: "MV1001" }, undefined, T0), true);
  assert.equal(shouldShowRecoveryPrompt({ tsap_id: "MV1001" }, null, T0), true);
  assert.equal(shouldShowRecoveryPrompt({ tsap_id: "MV1001" }, "not-a-date", T0), true);
  assert.equal(shouldShowRecoveryPrompt({ tsap_id: "MV1001" }, Number.NaN, T0), true);
});
