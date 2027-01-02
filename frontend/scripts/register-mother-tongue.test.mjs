import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

// Mother tongue is a preference key on 14 rows and 0 of 21 members carry a value, because
// the registration form never asked. These tests hold the two things that make it safe to
// ask: it is on the form and in the payload, and it can never block a member.
const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "../..");
const page = fs.readFileSync(
  path.join(root, "frontend/src/app/(telugu)/register/page-client.tsx"),
  "utf8",
);
const list = fs.readFileSync(path.join(root, "frontend/src/lib/mother-tongue.ts"), "utf8");

function options() {
  return [...list.matchAll(/value:\s*"([^"]+)",\s*te:\s*"([^"]+)"/g)].map((m) => ({
    value: m[1],
    te: m[2],
  }));
}

test("the form asks for mother tongue", () => {
  assert.match(page, /id="quick-mother-tongue"/);
  assert.match(page, /MOTHER_TONGUE_OPTIONS\.map/);
  assert.match(page, /set\("mother_tongue"/);
});

test("the value reaches the registration payload", () => {
  assert.match(page, /"religion", "mother_tongue"/);
});

test("an empty answer is accepted: nothing validates the field", () => {
  // A required field here is the one place on this form that could stop a real member
  // registering, so the test is that no error is ever pushed for it.
  assert.doesNotMatch(page, /if\s*\(\s*!f\.mother_tongue/);
  assert.doesNotMatch(page, /field:\s*"mother_tongue"/);
  const label = page.slice(page.indexOf('htmlFor="quick-mother-tongue"'), page.indexOf("quick-mother-tongue\"", page.indexOf('htmlFor="quick-mother-tongue"') + 10));
  assert.doesNotMatch(label, /text-rose-600 font-black">\*</, "the label must not carry the required asterisk");
});

test("a tongue that is not on the list can still be given", () => {
  assert.match(page, /<option value="Other">/);
  assert.match(page, /maxLength=\{60\}/);
});

test("the options are the site's own seven, not a Telugu-first list", () => {
  const values = options().map((o) => o.value);
  assert.deepEqual(values, ["Telugu", "Kannada", "Tamil", "Hindi", "Urdu", "Malayalam", "English"]);
  // Urdu is what makes this list usable by the Muslim members Cherry's rule is about.
  assert.ok(values.includes("Urdu"));
});

test("the list matches the labels the matches filter already renders", () => {
  const matches = fs.readFileSync(
    path.join(root, "frontend/src/app/(telugu)/matches/page-client.tsx"),
    "utf8",
  );
  const row = matches.match(/const motherTongueTe: Record<string, string> = \{([^}]*)\}/);
  assert.ok(row, "the matches filter's label map is gone");
  for (const { value, te } of options()) {
    assert.match(row[1], new RegExp(`${value}:\\s*"${te}"`), `${value} label drifted from the matches filter`);
  }
});
