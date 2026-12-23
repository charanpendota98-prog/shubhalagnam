/**
 * The matches community checklist must offer every community a member can register as.
 *
 * It used to be CASTES, which telugu-data derives from CASTES_DETAILED - the Hindu
 * detailed catalogue, 61 names - while registration offers 88 across Hindu, Muslim and
 * Christian. 21 registration names (Sheikh, Pathan, Converted Christian...) could be
 * registered and never selected in search.
 *
 * This guards the REFERENCE, not the number: it asserts the checklist is computed from
 * REGISTRATION_COMMUNITIES and names the communities that are missing when it is not.
 */
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { CASTES, CASTE_SUBCASTES, CASTE_TELUGU, REGISTRATION_COMMUNITIES } from "../src/lib/telugu-data.ts";
import { casteChoices } from "../src/lib/match-caste-choices.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const page = readFileSync(join(here, "..", "src", "app", "(telugu)", "matches", "page-client.tsx"), "utf8");

test("every registration community is offered when no religion is chosen", () => {
  const offered = new Set(casteChoices(REGISTRATION_COMMUNITIES, ""));
  const missing = REGISTRATION_COMMUNITIES.map((c) => c.en).filter((name) => !offered.has(name));
  assert.deepEqual(missing, [], `these communities can be registered but not selected in search: ${missing.join(", ")}`);
});

test("choosing a religion narrows the list without hiding that religion's own communities", () => {
  for (const religion of ["Hindu", "Muslim", "Christian"]) {
    const offered = casteChoices(REGISTRATION_COMMUNITIES, religion);
    const own = REGISTRATION_COMMUNITIES.filter((c) => c.religion === religion).map((c) => c.en);
    const missing = own.filter((name) => !offered.includes(name));
    assert.deepEqual(missing, [], `${religion}: missing ${missing.join(", ")}`);
    const strangers = offered.filter((name) => !own.includes(name));
    assert.deepEqual(strangers, [], `${religion}: offers ${strangers.join(", ")} from another religion`);
  }
});

test("the checklist is computed from the registration catalogue, not the Hindu catalogue", () => {
  // When this fails, say which communities the page has stopped offering rather than
  // only that a reference moved: the names are the thing someone has to act on.
  const registrationNames = REGISTRATION_COMMUNITIES.map((c) => c.en);
  const offeredByPage = page.includes("casteChoices(REGISTRATION_COMMUNITIES") ? registrationNames : CASTES;
  const lost = registrationNames.filter((name) => !offeredByPage.includes(name));
  const where = lost.length ? ` (they would lose: ${lost.join(", ")})` : "";
  assert.ok(page.includes("casteChoices(REGISTRATION_COMMUNITIES"),
    `the checklist no longer reads REGISTRATION_COMMUNITIES${where}`);
  assert.ok(!/\bCASTES\b/.test(page),
    `the page is back on CASTES, the Hindu detailed catalogue only${where}`);
  assert.ok(!page.includes("CASTES_DETAILED"),
    `the page reads CASTES_DETAILED, the Hindu catalogue only${where}`);
});

test("a non-Hindu community carries its Telugu label and its subcastes", () => {
  const unlabelled = REGISTRATION_COMMUNITIES.filter((c) => !CASTE_TELUGU[c.en]).map((c) => c.en);
  assert.deepEqual(unlabelled, [], `no Telugu label: ${unlabelled.join(", ")}`);
  const dudekula = REGISTRATION_COMMUNITIES.find((c) => c.en === "Dudekula");
  assert.ok(dudekula.subcastes.length > 0);
  const reachable = dudekula.subcastes.filter((sc) => (CASTE_SUBCASTES["Dudekula"] || []).includes(sc));
  assert.equal(reachable.length, dudekula.subcastes.length,
    "a non-Hindu community's subcastes never reach the subcaste checklist");
});
