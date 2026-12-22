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

// The section titles live in one per-page array that feeds both the headings and
// the index, so this asserts the CONTENT of that array rather than the shape of a
// JSX literal. A regex against `<Section title={te ? ...}>` proved only that a
// string was in a file: it passed on any page whose source happened to contain it,
// and it broke the moment the titles moved, without a word of copy changing.
const sectionsBlock = () => {
  const start = terms.indexOf("const SECTIONS");
  assert.ok(start > -1, "terms has no SECTIONS array");
  const end = terms.indexOf("];", start);
  assert.ok(end > start, "SECTIONS array is not terminated");
  return terms.slice(start, end);
};

const SECTION_ENTRY = /\{\s*te:\s*"((?:[^"\\]|\\.)*)",\s*en:\s*"((?:[^"\\]|\\.)*)"\s*\}/g;
export const sectionTitles = (block) =>
  [...block.matchAll(SECTION_ENTRY)].map((m) => ({ te: m[1], en: m[2] }));

// Read lazily so that a page without the array fails these two assertions rather
// than aborting every other check in this file at import time.
const titles = () => sectionTitles(sectionsBlock());

// The Telugu label is Telugu-first ("10. రెఫరల్ ప్రోగ్రామ్ (Referral programme)"),
// so the check is: the heading's own number, the English term it must carry, and
// Telugu script present in the Telugu string.
const isTelugu = (s) => /[\u0C00-\u0C7F]/.test(s);

export function hasSection(entries, position, number, englishTerm) {
  const entry = entries[position];
  if (!entry) return false;
  const enOk = entry.en.startsWith(`${number}. `) && entry.en.includes(englishTerm);
  const teOk = entry.te.startsWith(`${number}. `) && entry.te.includes(englishTerm) && isTelugu(entry.te);
  return enOk && teOk;
}

test("terms has referral programme and grievance sections in both languages", () => {
  const list = titles();
  assert.equal(list.length, 11, "terms should carry 11 section titles");
  assert.ok(hasSection(list, 9, "10", "Referral programme"), "section 10 is the referral programme in both languages");
  assert.ok(hasSection(list, 10, "11", "Grievances"), "section 11 is the grievances section in both languages");
});

test("the section-title check fails on the copy it is meant to protect", () => {
  // Mutation cases: the check must bite when a title is missing, unnumbered,
  // untranslated, or sitting in the wrong position.
  const good = titles();
  assert.ok(!hasSection(good, 9, "11", "Grievances"), "the referral position is not the grievance section");
  assert.ok(!hasSection(good, 10, "10", "Referral programme"), "the grievance position is not the referral section");
  assert.ok(!hasSection(good, 9, "10", "Grievance"), "an English-only rename is caught");
  const swapped = [...good];
  swapped[9] = good[10];
  swapped[10] = good[9];
  assert.ok(!hasSection(swapped, 9, "10", "Referral programme"), "two titles swapped by position is caught");
  const englishOnly = good.map((t) => ({ te: t.en, en: t.en }));
  assert.ok(!hasSection(englishOnly, 9, "10", "Referral programme"), "a Telugu title replaced by English is caught");
  assert.ok(!hasSection([], 9, "10", "Referral programme"), "a missing array is caught");
});

test("referral terms keep payouts off and make no income promise", () => {
  assert.match(referralBlock, /tracked only/);
  assert.match(referralBlock, /No income promise/);
  assert.match(referralBlock, /No payouts happen until/);
  assert.ok(!hasAmount(referralBlock), "no rupee amounts in the referral terms");
  assert.doesNotMatch(referralBlock, /earn money|free money|డబ్బు సంపాదించ/i);
});

test("grievances route via the support contact and name no officer", () => {
  assert.match(grievanceBlock, /POLICY_SUPPORT_EMAIL/);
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
