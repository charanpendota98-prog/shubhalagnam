import { test, expect } from './fixtures/api-stub-guard';
import { readFileSync } from "node:fs";
import { join } from "node:path";

/**
 * The privacy page must never say the erasure capability is absent.
 *
 * It used to. The off-variant - the copy the server renders until
 * /api/auth/capabilities answers - said self-service erasure "is not available right
 * now" (Telugu: "ఇప్పుడు self-service erasure అందుబాటులో లేదు") and "is switched off at
 * the moment". That was true when it was written and stopped being true when
 * self-service erasure shipped, so for every member who had the feature the page
 * denied a right it granted a few hundred milliseconds later, on the page whose whole
 * job is to state what happens to their data.
 *
 * This test exists because the next person to shorten that paragraph will not know why
 * the clause was removed, and the failure mode is a served page that states something
 * untrue about the product rather than a page that looks wrong. It reads the source
 * rather than the rendered page on purpose: the claim has to be absent from every
 * branch of the copy, including the ones no run reaches.
 */

const SOURCE = join(__dirname, "..", "src", "app", "(telugu)", "privacy", "page-client.tsx");

const ABSENCE_CLAIMS = [
  "self-service erasure అందుబాటులో లేదు",
  "self-service erase is switched off",
  "Self-service erase is switched off",
  "self-service erasure is not available",
  "Self-service erasure is not available",
];

test("the erasure copy never asserts that the capability is absent", () => {
  const source = readFileSync(SOURCE, "utf8");
  const found = ABSENCE_CLAIMS.filter((claim) => source.includes(claim));
  expect(
    found,
    `the privacy page states that erasure is unavailable: ${found.join(" | ")}. ` +
      "The off-variant must not deny a right it cannot see; say what to do instead.",
  ).toEqual([]);
});
