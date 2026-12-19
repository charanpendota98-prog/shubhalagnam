# Playbook: legal

**Last reviewed:** 2026-12-19, cycle 20:51 IST. A playbook rots silently, so the date is part of the file.

Read `027-verifying-what-the-site-does.md` for the cross-lane rules. This file is only what this lane owns. The deep version is `../skills/telugu-copy.md` and `../skills/member-data-rights.md`; this sheet is what a run reads first.

**Every entry here is a habit or a guard. A habit gets a guard within a week or it is deleted, and this file says which it is.**

## 1. What this lane owns
The Terms, the privacy and deletion promises, the grievance route, the referral programme's stated terms, and every claim about verification, approval or money. It does not own the product's behaviour, only the promise about it, and the promise is only true if the endpoint behind it behaves that way. A copy change that would be true only if code changed is a code request first.

## 2. Invariants it must not break
- Terms carry the referral programme and grievance sections in both languages, keep payouts off, make no income promise, and name no grievance officer: `frontend/scripts/terms-referral.test.mjs:38`, `:46`, `:54`.
- No page offers the plans as a per-request rate, claims Aadhaar verification, promises a reach penalty, or states a verification badge without saying a review decides it: `frontend/scripts/no-per-request-copy.test.mjs:84`, `:119`, `:136`.
- Deletion copy may say media is kept, may not say permanent, and may not claim full erasure, because the endpoint does neither: `frontend/scripts/deletion-copy-truth.test.mjs:36`, `:46`, `:57`, `:91`.
- A WhatsApp claim exists only inside the gated module and promises nothing when unconfigured: `frontend/scripts/channel-claims.test.mjs:32`, `:47`.
- The Terms render the owner-selected policy email without an empty link or a certification claim: `frontend/scripts/shared-landmarks.test.mjs:16`.

## 3. Proof standard
The served page bytes for both locales, the clause quoted verbatim, and the code path that makes it true, cited by file and line. A promise is proved against behaviour, not against other copy. **Guard:** the five guards above fail a re-added claim; none of them can tell you whether a new promise is true, so the report is the instrument. **What would make this report wrong:** the clause was read in the source rather than in the served page, only one locale was read, or the promise was checked against the copy instead of against what the endpoint does.

## 4. Three mistakes this lane has made
- The Terms promised "Aadhaar/PAN/photo verification" while we hold no UIDAI or MeitY approval, and the pricing cards quoted a per-request rate Cherry had ruled out. Now: `no-per-request-copy.test.mjs` fails both. **Guard.**
- The deletion copy said permanent while a deleted profile can be shown again, and implied full erasure while the endpoint keeps media. Now: `deletion-copy-truth.test.mjs` compares the promise to the endpoint. **Guard.**
- Three pages carried three different prices for the same thing, so a member reading two pages learned two facts. Now: the pricing snapshot guard pins the numbers; the naming rule is still a habit. **Habit.**

## 5. Where the open work lives
`/en/terms` was read cache-busted tonight: 90,665 bytes, "Last updated: 19 Dec 2026", zero occurrences of the four ruled-out claims. The open items are the ones no guard can hold: a new promise's truth, and whether a clause reads the same in Telugu as in English.
