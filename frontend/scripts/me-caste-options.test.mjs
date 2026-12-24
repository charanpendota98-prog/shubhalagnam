/**
 * Every community list a member chooses from must be the registration catalogue.
 *
 * The partner-preference picker and the profile's own-community select were both
 * CASTES_DETAILED - the Hindu detailed catalogue, 61 names - while registration
 * offers 88. A member could search Sheikh and not ask for one, and a member whose
 * own community is Converted Christian could not record it on their own profile.
 *
 * Guards the REFERENCE, not a count, and names the communities that go missing.
 */
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { CASTES, REGISTRATION_COMMUNITIES } from "../src/lib/telugu-data.ts";
import { casteChoices } from "../src/lib/match-caste-choices.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const page = readFileSync(join(here, "..", "src", "app", "(telugu)", "me", "page-client.tsx"), "utf8");

test("both community lists on the profile read the registration catalogue", () => {
  const registrationNames = REGISTRATION_COMMUNITIES.map((c) => c.en);
  const onCatalogue = page.includes("casteChoices(REGISTRATION_COMMUNITIES");
  const lost = registrationNames.filter((name) => !(onCatalogue ? casteChoices(REGISTRATION_COMMUNITIES, "") : CASTES).includes(name));
  const where = lost.length ? ` (they would lose: ${lost.join(", ")})` : "";
  assert.ok(onCatalogue, `the profile's community lists no longer read REGISTRATION_COMMUNITIES${where}`);
  assert.ok(!page.includes("CASTES_DETAILED"), `the profile is back on CASTES_DETAILED, the Hindu catalogue only${where}`);
  assert.ok(!/\bCASTES\b/.test(page), `the profile is back on CASTES, the Hindu catalogue only${where}`);
});

test("the own-community select and its listed-check read the same list as the picker", () => {
  assert.ok(page.includes("const isListedCaste = casteOptions.some("),
    "the own-community select no longer checks against casteOptions, so a Muslim or Christian member is shown as Other");
  assert.ok(page.includes("{casteOptions.map((c) => ("),
    "the own-community select renders something other than casteOptions");
});

test("every registration community can be saved as a partner preference", () => {
  const offered = new Set(casteChoices(REGISTRATION_COMMUNITIES, ""));
  const missing = REGISTRATION_COMMUNITIES.map((c) => c.en).filter((name) => !offered.has(name));
  assert.deepEqual(missing, [], `cannot be saved as a preference: ${missing.join(", ")}`);
});
