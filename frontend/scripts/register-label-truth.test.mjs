import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

/**
 * A label that says "optional" about a field the form refuses to submit without is not a
 * copy nit: the member reads optional, skips the field, and is stopped at submit by a rule
 * nobody showed them. The quick form said "Education (optional)" while validateStep
 * refused without education, and the full form in the same product labelled it required.
 *
 * The photo consent had the mirror problem: permission to upload a photo was demanded from
 * members who had not attached one. The photo itself is required, so the consent is
 * required the moment a photo exists and pointless before that.
 */
const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "..", "src", "app", "(telugu)", "register", "page-client.tsx"), "utf8");

test("education is not labelled optional while the form requires it", () => {
  assert.match(src, /if \(!f\.education\) e\.push/, "precondition: education is required by validation");
  assert.doesNotMatch(src, /విద్యార్హత \(ఐచ్ఛికం\)/, "the Telugu label still says education is optional");
  assert.doesNotMatch(src, /Education \(optional\)/, "the English label still says education is optional");
  assert.doesNotMatch(src, /Select education \(optional\)/, "the placeholder still says education is optional");
});

test("photo permission is required only once a photo is attached, in both validation paths", () => {
  const conditional = src.match(/if \(photoFile && !f\.photo_consent_confirmed\)/g) || [];
  assert.equal(conditional.length, 2, "both the step-5 and the final validation must gate consent on the photo");
  assert.doesNotMatch(src, /if \(!f\.photo_consent_confirmed\) e\.push/,
    "an unconditional consent check asks for permission to upload a photo that does not exist");
});

test("the consent label and its aria state follow the same rule as the validation", () => {
  assert.match(src, /aria-required=\{file \? true : undefined\}/, "aria-required must follow the photo, not be constant");
  assert.match(src, /\{file \? <span className="text-rose-700" aria-hidden="true"> \*<\/span> : null\}/,
    "the required marker must follow the photo, not be constant");
});

test("date of birth is enforced as a group, so its three selects need no required attribute", () => {
  // Recorded rather than fixed: the three selects carry no required attribute because the
  // date is one value. This pins that the group validation is what enforces it, so nobody
  // "fixes" the missing attribute by adding three that would fire before the app's message.
  assert.match(src, /if \(!f\.dob\) e\.push/, "the date of birth group validation is gone");
  assert.match(src, /aria-label=\{te \? "రోజు" : "Day"\}/, "the day select is gone");
});

test('the phone verification chip is not asserted where nobody can verify a phone', () => {
  // The chip said "Phone not OTP verified" beside no control, on a deployment where the OTP
  // route answers 503 by policy. A member read a state they could not change. The login page
  // already asks /api/auth/capabilities before it promises an OTP flow; the register result
  // screen must ask the same question before it reports the state.
  assert.match(src, /api\/auth\/capabilities/, 'the register page must ask whether phone OTP is available');
  const at = src.indexOf('Phone not OTP verified');
  assert.ok(at > 0, 'precondition: the chip copy exists');
  const around = src.slice(Math.max(0, at - 1500), at);
  // This guard was written to stop the unverified chip being shown unconditionally. It did its
  // job: it went red on a redesign that gated the chip differently. The property survives the
  // redesign, so the pattern widens rather than the assertion being removed. The gate may name
  // either the fetched capability or the value derived from the register response key - both are
  // the same answer, and the response key is the one that cannot fail on its own. What must never
  // happen is the chip rendering with no gate at all.
  const gated = /phoneVerified\s*\|\|\s*(phoneOtpOffered|phoneOtpAvailable === true)/;
  assert.ok(gated.test(around), 'the unverified chip must be gated on the capability, not shown unconditionally');
  // The negative control is an ASSERTION, not a comment: a widening that also matches an ungated
  // chip would be a deleted guard wearing this test's name, and the next person to widen this
  // pattern has to keep failing on an ungated chip whether or not they read a comment.
  const ungated = src
    .replace('{(phoneVerified || phoneOtpOffered) && (\n                  <span', '{<span')
    .replace(/\n                \)\}\n              <\/div>/, '\n              </div>');
  assert.notStrictEqual(ungated, src, 'the negative control must actually remove the gate');
  const unAt = ungated.indexOf('Phone not OTP verified');
  const unAround = ungated.slice(Math.max(0, unAt - 1500), unAt);
  assert.ok(!gated.test(unAround), 'the pattern must not match a chip with no gate: it is the property, not a string');
});
