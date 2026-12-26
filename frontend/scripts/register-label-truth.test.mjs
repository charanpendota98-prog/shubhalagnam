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

test("no register sentence names the account page by a label the menu does not have", () => {
  // The site's menu calls /me "Account" / "ఖాతా" (SiteHeader.tsx NAV_MORE). Three
  // register sentences named it "My Profile" instead, so a member who read them went
  // looking for a menu item that does not exist. The Telugu halves named it the same
  // way, and the quoted one carried the English label inside the Telugu sentence.
  const menu = readFileSync(join(here, "..", "src", "components", "SiteHeader.tsx"), "utf8");
  assert.match(menu, /\{ href: "\/me", en: "Account", te: "ఖాతా" \}/,
    "precondition: the menu label for /me is Account / ఖాతా");
  assert.doesNotMatch(src, /My Profile/, "a register sentence still names My Profile, which no menu shows");
  assert.doesNotMatch(src, /&ldquo;My Profile&rdquo;/, "a Telugu sentence still quotes the English label inside it");
  // Only the sentences that pointed at the account page by the wrong name are pinned:
  // "మీ ప్రొఫైల్" as a plain noun is legitimate (the member's profile is a thing, not a
  // menu), and "నా ప్రొఫైల్ సవరించండి" is a button label. A blanket match on the noun
  // would fire on correct copy, which is how a guard gets disabled.
  assert.doesNotMatch(src, /మీ ప్రొఫైల్‌లో వివరాలను/, "the editable-details sentence still sends the member to a menu named ప్రొఫైల్");
  assert.doesNotMatch(src, /నా ప్రొఫైల్‌లో పత్ర పరిశీలన/, "the document-review sentence still sends the member to a menu named ప్రొఫైల్");
  assert.match(src, /మీ ఖాతా పేజీలో వివరాలను ఎప్పుడైనా సవరించవచ్చు/,
    "the editable-details sentence must name the real menu");
  assert.match(src, /ఖాతా పేజీలోని జాతక పత్రాల రివ్యూ/,
    "the document-review sentence must name the real menu");
});
