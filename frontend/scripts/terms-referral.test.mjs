// Step 11a: the Terms page carries the referral programme and grievance
// sections, routes grievances through the support contact only, and names
// no officer (Cherry's decision, 2026-12-04).
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

const terms = fs.readFileSync("src/app/(telugu)/terms/page-client.tsx", "utf8");

test("terms has referral programme and grievance sections in both languages", () => {
  assert.match(terms, /<Section title=\{te \? "10\. Referral programme[^"]*" : "10\. Referral programme"\}>/);
  assert.match(terms, /<Section title=\{te \? "11\. [^"]*Grievances\)" : "11\. Grievances"\}>/);
  assert.ok(terms.includes('data-testid="terms-referral-section"'));
  assert.ok(terms.includes('data-testid="terms-grievance-section"'));
});

test("referral terms keep payouts off and make no income promise", () => {
  const i = terms.indexOf('data-testid="terms-referral-section"');
  const j = terms.indexOf('data-testid="terms-grievance-section"');
  const block = terms.slice(i, j);
  assert.match(block, /tracked only/);
  assert.match(block, /No income promise/);
  assert.match(block, /No payouts happen until/);
  // No rupee amounts or earn-money headlines in the terms copy.
  assert.doesNotMatch(block, /Rs\.?\s?\d|₹\s?\d|earn money|free money/i);
});

test("grievances route via the support contact and name no officer", () => {
  const j = terms.indexOf('data-testid="terms-grievance-section"');
  const block = terms.slice(j, terms.indexOf("</Section>", j));
  assert.match(block, /POLICY_SUPPORT_EMAIL/);
  assert.match(block, /no individual officer is named/);
  assert.doesNotMatch(block, /grievanceOfficer|GRIEVANCE_OFFICER|Officer:|\[Name\]|TBD|placeholder/i);
});
