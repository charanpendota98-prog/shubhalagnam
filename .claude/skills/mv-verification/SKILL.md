---
name: mv-verification
description: Keep the verification badges honest: which check produced which badge, what a photo approval does and does not prove, and what the member-facing label may say. Use when touching verification, the badge card, the review queue, or any copy that claims a member was checked.
---

# mv-verification

A badge is a claim about a check that happened. Five checks exist, they are independent,
and none of them implies another.

## 1. The five checks

`backend/ecosystem3.py` runs multi-badge independent verification:

| Badge | Produced by | Proves |
|---|---|---|
| selfie | staff approves the selfie (`selfie_status: approved`, `selfie_verified`) | a person submitted that selfie and staff looked at it |
| photo | staff approves the profile photo | the photo was reviewed before it may be shown |
| government_id | ID review | the ID document was reviewed |
| education | document review | the document was reviewed |
| employment | document review | the document was reviewed |

Independent means independent: an approved photo never sets `selfie_verified`, and a
plan purchase sets nothing at all.

## 2. What each label may say

`frontend/src/lib/verification-label.ts` renders a badge label; the emoji set is fixed
(11 icons) and stripped before comparison. Labels are exact claims, for example:

- "Phone number access confirmed by OTP" (and the Telugu equivalent).
- "Photo reviewed and approved by staff".

So a label names the check and who performed it. It never says "verified" alone,
"genuine person", "identity confirmed", or "Aadhaar verified" unless an Aadhaar check
actually ran, which it does not today.

## 3. The rules

- **A badge exists only where something was verified.** No badge for a field that was
  merely filled in.
- **It says exactly what was verified.** "Photo reviewed" is not "identity verified".
- **Holding a badge never confirms a phone number**, and a plan purchase implies no
  check.
- **ID review is a separate workflow** from photo review and from the report queue. The
  queue's actions (warn, hide, ban, dismiss) do not grant verification.
- **Never claim Aadhaar, PAN or KYC that did not happen.** This is a hard line, not a
  preference: it is a legal claim about a government system.
- **Selfie and photo are different objects.** Rejecting a selfie does not reject the
  profile photo, and the member is told which one failed, in both languages.

## 4. Changing anything here

1. Name the check the change touches, and the field that records its result.
2. Follow the label to the component the route renders, then quote the page title.
3. Check the badge on a member with one check, two checks, and none.
4. Run `node --test scripts/verification-label.test.mjs` and the badge browser specs.
5. Screenshot the badge at 390 and 1280 in both languages.

## 5. Proof that closes the work

- The member's record before and after: which status fields changed, and which did not.
- The rendered badge, with its exact label, on a member who has that check only.
- A negative: a member with no check shows no badge, and a member with a photo shows no
  identity claim.

## Mistakes this exists to prevent

- One approval lighting up several badges.
- A copy line that upgrades "photo reviewed" into "verified member".
- A badge rendered from a field that exists but was never set by a review.
- A Telugu label that says something stronger than the English one.
