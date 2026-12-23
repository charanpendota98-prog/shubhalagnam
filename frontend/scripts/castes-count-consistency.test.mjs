/**
 * A count printed in copy must be computed from the collection that renders the cards.
 *
 * /castes said "61 current registration options" while its own catalogue showed 88,
 * because five copy and metric references read CASTES_DETAILED (the Hindu detailed
 * catalogue) while the cards and the religion tabs read REGISTRATION_COMMUNITIES.
 *
 * This guards the REFERENCE, not the number: a hard-coded 88 passes today and drifts
 * the next time a community is added, which is exactly what happened here.
 */
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { COMMUNITIES_BY_RELIGION, REGISTRATION_COMMUNITIES } from "../src/lib/telugu-data.ts";

const here = dirname(fileURLToPath(import.meta.url));
const page = readFileSync(join(here, "..", "src", "app", "(telugu)", "castes", "castes-client.tsx"), "utf8");

const COUNT_SITES = {
  "intro (Telugu)": "{REGISTRATION_COMMUNITIES.length} ప్రస్తుత నమోదు ఎంపికల జాబితాకు",
  "intro (English)": "{REGISTRATION_COMMUNITIES.length} current registration options",
  "hero metric": '{ value: REGISTRATION_COMMUNITIES.length, en: "registration options"',
  "search copy (Telugu)": "${REGISTRATION_COMMUNITIES.length} నమోదు ఎంపికలు",
  "search copy (English)": "${REGISTRATION_COMMUNITIES.length} current registration choices",
  "catalogue button": '{REGISTRATION_COMMUNITIES.length} {te ? "ఎంపికలు" : "current options"}',
};

test("the registration collection is the whole of every religion's list", () => {
  const sum = Object.values(COMMUNITIES_BY_RELIGION).reduce((total, list) => total + list.length, 0);
  assert.equal(REGISTRATION_COMMUNITIES.length, sum,
    "REGISTRATION_COMMUNITIES must flatten every religion's registration list, or the page's count is not the catalogue's count");
  assert.ok(REGISTRATION_COMMUNITIES.length > 0);
});

test("every count site reads the collection that renders the cards", () => {
  const wrong = Object.entries(COUNT_SITES).filter(([, anchor]) => !page.includes(anchor)).map(([site]) => site);
  assert.deepEqual(wrong, [], `these count sites no longer compute from REGISTRATION_COMMUNITIES: ${wrong.join(", ")}`);
});

test("no count site fell back to the Hindu-only catalogue", () => {
  assert.ok(!page.includes("CASTES_DETAILED.length"),
    "a count in copy is reading CASTES_DETAILED, which is the Hindu catalogue only - point it at REGISTRATION_COMMUNITIES");
});
