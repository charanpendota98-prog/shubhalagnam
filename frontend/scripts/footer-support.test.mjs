// The footer prints a support address only when one is configured and verified.
//
// Both directions are asserted, because either arm alone is satisfied by a footer
// that never renders an address at all - which is the state the site is leaving.
// manavivaha@gmail.com hard-bounced on 20 December 2026 (delivery status failure,
// recipient does not accept mail), so a source-text check for the string "mailto:"
// could not tell a verified address from a dead one. This checks the rule instead.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { footerSupportAddress } from "../src/lib/footer-support.ts";

const here = path.dirname(fileURLToPath(import.meta.url));
const FOOTER = fs.readFileSync(path.resolve(here, "../src/components/SiteFooter.tsx"), "utf8");
const FACTS = fs.readFileSync(path.resolve(here, "../src/lib/policy-facts.ts"), "utf8");

test("with no address configured and none published, the footer has no mailbox", () => {
  assert.match(FACTS, /POLICY_SUPPORT_EMAIL = ""/, "this test assumes no published address");
  assert.equal(footerSupportAddress("", ""), null);
  assert.equal(footerSupportAddress("   ", "  "), null);
  assert.equal(footerSupportAddress(undefined, undefined), null);
});

test("a configured address is the one the footer prints", () => {
  assert.equal(footerSupportAddress("help@example.test", ""), "help@example.test");
  assert.equal(footerSupportAddress("  help@example.test  ", ""), "help@example.test");
  assert.equal(footerSupportAddress("", "published@example.test"), "published@example.test");
});

test("the footer never types an address: the href is built from the resolved value", () => {
  assert.ok(FOOTER.includes("mailto:${supportAddress}"), "the mailto is not built from the resolved value");
  assert.equal(
    /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/.test(FOOTER),
    false,
    "an address literal appears in the footer source",
  );
});

test("the mailbox renders only inside the resolved-value guard", () => {
  const guard = FOOTER.indexOf("{supportAddress ? (");
  const mailbox = FOOTER.indexOf("mailto:${supportAddress}");
  assert.ok(guard > -1, "the footer no longer guards the mailbox on the resolved value");
  assert.ok(mailbox > guard, "the mailbox renders outside the guard");
});

test("the Help centre is always rendered, address or not", () => {
  assert.ok(FOOTER.includes("href={SUPPORT_ROUTE}"), "the complaints route is missing");
  assert.match(FOOTER, /Help centre|సహాయ కేంద్రం/);
});
