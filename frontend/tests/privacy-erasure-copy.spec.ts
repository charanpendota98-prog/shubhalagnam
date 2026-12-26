import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

/**
 * The privacy page must never say the erasure capability is absent.
 *
 * It used to. The erasure list item and the summary were rendered in a short form
 * until `useErasureSelfService()` resolved, and that short form said, in the served
 * HTML, that self-service erasure "is not available right now" (Telugu: "ఇప్పుడు
 * self-service erasure అందుబాటులో లేదు") and "is switched off at the moment". The
 * sentence was true when it was written and stopped being true when self-service
 * erasure shipped, so for the first few hundred milliseconds the page denied a
 * right it then granted - on the page whose whole job is to state what happens to
 * a reader's data.
 *
 * The copy now renders the resolved version first and swaps down only for a reader
 * who genuinely lacks the capability, and the absence sentences are gone. This test
 * exists because the next person to shorten that paragraph will not know why the
 * clause was removed, and the failure mode is a served page that states something
 * untrue about the product rather than a page that looks wrong.
 *
 * It reads the source rather than the served page on purpose: the claim has to be
 * absent from every branch of the copy, including the ones no test run reaches.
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
      "The resolved copy is the default now; there is no fallback sentence to add it to.",
  ).toEqual([]);
});

test("the resolved erasure copy is the server-rendered default", () => {
  const source = readFileSync(SOURCE, "utf8");
  // `=== false` renders the short copy only for a reader who lacks the capability;
  // `!== true` renders it for the unknown state too, which is the served default.
  expect(source.includes("erasureSelfService !== true")).toBe(false);
  expect(source.split("erasureSelfService === false").length - 1).toBe(4);
});
