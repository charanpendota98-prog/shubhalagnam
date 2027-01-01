// Step 11a: the Terms page carries the referral programme and grievance
// sections, routes grievances through the support contact only, and names
// no officer (Cherry's decision, 2026-12-04). The checks are exported-style
// helpers so the test can prove they FAIL on bad input (mutation cases).
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

const terms = fs.readFileSync("src/app/(telugu)/terms/page-client.tsx", "utf8");

const sectionBetween = (src, startMarker, endMarker) => {
  const i = src.indexOf(startMarker);
  assert.ok(i > -1, "missing marker " + startMarker);
  const j = src.indexOf(endMarker, i);
  assert.ok(j > i, "missing end marker " + endMarker);
  return src.slice(i, j);
};

// Any currency word/symbol (Latin, rupee sign, Telugu) with a digit of ANY
// script within a few characters, before or after.
const DIGIT = "\\p{Nd}";
const CUR = "(?:rs\\.?|inr|rupees?|rupee|₹|రూ\\.?|రూపాయలు|రూపాయి)";
const amountRe = new RegExp(`${CUR}\\s*[:\\-]?\\s*${DIGIT}|${DIGIT}[\\d,.\\p{Nd}]*\\s*${CUR}`, "iu");
export function hasAmount(text) { return amountRe.test(text); }

// The only allowed mentions of an "officer" are the two explicit
// no-officer sentences (English / Telugu). Anything else is a failure.
const ALLOWED = ["no individual officer is named", "ప్రత్యేకంగా పేరు పెట్టిన అధికారి లేరు"];
export function namesOfficer(text) {
  let t = text;
  for (const a of ALLOWED) t = t.split(a).join(" ");
  return /officer|అధికారి|grievanceOfficer|GRIEVANCE_OFFICER|\[name\]|\bTBD\b|placeholder|\bMr\.?\s|\bMs\.?\s|\bMrs\.?\s|\bShri\b|\bSmt\b|శ్రీ/i.test(t);
}

const referralBlock = sectionBetween(terms, 'data-testid="terms-referral-section"', 'data-testid="terms-grievance-section"');
const grievanceBlock = sectionBetween(terms, 'data-testid="terms-grievance-section"', "</Section>");

test("terms has referral programme and grievance sections in both languages", () => {
  // The Telugu label is Telugu-first now ("10. రెఫరల్ ప్రోగ్రామ్ (Referral programme)"),
  // so match the section by its number and its English term rather than by the
  // order the two languages appear in.
  assert.match(terms, /<Section title=\{te \? "10\. [^"]*Referral programme\)" : "10\. Referral programme"\}>/);
  assert.match(terms, /<Section title=\{te \? "11\. [^"]*Grievances\)" : "11\. Grievances"\}>/);
});

test("referral terms keep payouts off and make no income promise", () => {
  assert.match(referralBlock, /tracked only/);
  assert.match(referralBlock, /No income promise/);
  assert.match(referralBlock, /No payouts happen until/);
  assert.ok(!hasAmount(referralBlock), "no rupee amounts in the referral terms");
  assert.doesNotMatch(referralBlock, /earn money|free money|డబ్బు సంపాదించ/i);
});

test("grievances route via the support contact and name no officer", () => {
  // The mailbox that used to be named here bounced on 20 December 2026; the route
  // is the in-app Help centre, which creates a real ticket.
  assert.match(grievanceBlock, /SUPPORT_ROUTE|Help centre|సహాయ కేంద్రం/);
  assert.ok(!namesOfficer(grievanceBlock), "grievance copy names an officer or placeholder");
  // The whole page must not wire the optional officer config either.
  assert.ok(!/grievanceOfficer|GRIEVANCE_OFFICER/.test(terms));
});

test("the checks themselves fail on bad input (mutation cases)", () => {
  // Named officer in prose, in both languages, and placeholder forms.
  for (const bad of [
    "Grievance Officer John Doe, email x",
    "Contact Mr. Rao for complaints",
    "Grievance officer: [Name]",
    "ఫిర్యాదుల అధికారి శ్రీ రావు",
    "Officer name TBD",
  ]) assert.ok(namesOfficer(bad), "should flag: " + bad);
  assert.ok(!namesOfficer("no individual officer is named; email support"));
  // Rupee amounts in Latin, Telugu and other-script digits.
  for (const bad of ["Rs.50 per referral", "Rs 50", "₹ 100", "50 rupees", "రూ. 50", "రూ ౫౦", "Rs. ५०", "₹٥٠", "100 రూపాయలు"]) {
    assert.ok(hasAmount(bad), "should flag amount: " + bad);
  }
  assert.ok(!hasAmount("18+ members, 48 hours, 15 days"));
});
