// The register form cannot submit a gender nobody chose.
//
// The form asks who the profile is for. "My son", "my daughter", "my brother" and
// "my sister" set the gender and hide the Bride/Groom control, so that value is a
// fact the member never picked. Two things went wrong with it: the derived value
// stayed pressed after the answer changed back to "Myself", and the answer itself
// was thrown away, so eight bride records carrying men's names could not be
// explained afterwards.
//
// These pins cover the three things that keep it from happening again: the field
// starts empty, an empty field blocks the submit, and a derived value is cleared the
// moment the answer stops implying it.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const src = fs.readFileSync(
  path.join(root, "src/app/(telugu)/register/page-client.tsx"),
  "utf8",
);

test("the gender field starts empty, with no default to press", () => {
  assert.match(src, /\n\s*gender: "",/, "the initial form state must not pre-select a gender");
  assert.doesNotMatch(
    src,
    /\n\s*gender: "(Bride|Groom)",/,
    "no initial state may start on Bride or Groom; an untouched form must not carry an answer",
  );
});

test("an untouched form cannot submit", () => {
  // Both entry points: the quick form submits from step 1, the wizard from step 5.
  assert.match(src, /const validateQuick = \(\)[\s\S]{0,200}?if \(!f\.gender\) e\.push\(\{field:"gender"/, "the quick form must refuse an empty gender");
  assert.match(src, /if \(s === 1\) \{\s*\n\s*if \(!f\.gender\) e\.push\(\{field:"gender"/, "step 1 must refuse an empty gender");
  assert.match(src, /const errsList = isQuick\s*\n?\s*\? validateQuick\(\)/, "the submit path must run the quick validation for a quick submit");
  assert.match(
    src,
    /if \(errsList\.length\) \{[\s\S]{0,600}?return;/,
    "a validation error must stop the submit before the request is built",
  );
});

test("a derived gender is cleared when the answer stops implying one", () => {
  assert.match(
    src,
    /else if \(prev\.gender_source === "derived"\) \{[\s\S]{0,400}?next\.gender = "";\s*\n\s*next\.gender_source = "";/,
    "switching back to Myself/Relative must clear the value a relationship answer set",
  );
});

test("the answer travels with the registration so the record can explain itself", () => {
  assert.match(src, /"gender", "full_name", "profile_for", "registrant"/, "the registrant answer must be in the submitted payload");
  assert.match(src, /next\.gender = option\.gender;\s*\n\s*next\.gender_source = "derived";/, "and a derived value must be marked as derived, not left looking like the member's own pick");
});
