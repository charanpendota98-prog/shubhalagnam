---
name: mv-interest-lifecycle
description: Follow an interest from sent to accepted, declined or expired, including the free-three rule, credit refunds and the contact reveal. Use when changing the interest routes, the requests inbox, or any copy that describes what accepting or declining does.
---

# mv-interest-lifecycle

There is no chat on this site, by decision. Interest plus consent is the whole model:
one member asks, the other answers, and only an acceptance opens contact.

## 1. The ladder

`backend/interest.py` owns the counts and the rules.

- FREE: 3 requests, from registration.
- ₹99: 5, ₹199: 12, ₹299: 25, ₹499: 50 (90-day validity). ₹299 and ₹499 include
  who-viewed while active.
- Add-ons: 1-day boost ₹49, who-viewed 30 days ₹49, manual photo review request ₹199.
- Referral ₹50 may qualify once on the referred member's first qualifying paid plan
  (₹99 and above); exclusions and manual payout review apply.

Prices and counts come from this module, never from a doc, a screenshot or a PR body.

## 2. The states, and what each promises

| State | What the member may say afterwards |
|---|---|
| sent | "Your request is with them. It expires in 7 days." Nothing more. |
| accepted | Contact access is granted. The member may reach the other directly. |
| declined | One request credit comes back. The published policy says so; the code must too. |
| expired | The 7-day window closed. The interest is fresh again; nothing was charged twice. |

Every state has both languages, and no state promises a reply, a view or a match.

## 3. Rules the engine enforces

- Two requests to the same profile are refused (duplicate block).
- Maximum 20 requests a day (spam and fraud block).
- A request expires after 7 days.
- Same gender, your own profile, and an unknown id are refused.
- Decline refunds one credit. This is a published-policy invariant, so a refund that
  silently fails is a copy defect as well as a money defect.

## 4. Contact reveal

Acceptance grants contact, and the reveal itself is a token, not a phone number.

- Issue a QR/short-lived token; resolve returns a `wa.me` link and a masked number only.
- Single use: a second resolve answers `already_used`.
- Expired, tampered, or a different caller answers `bad_token`.
- No accepted interest answers `not_mutual`. A blocked pair answers `blocked`, and the
  check runs again at redeem time.
- Blocking revokes outstanding tokens in both directions.
- The raw phone never appears in the resolve body, and never in a search payload.

## 5. What to check before you report it done

- Send on a fresh member: 3 free, the 4th refused with the plan message.
- Accept: contact access appears; the token resolves once, then refuses a replay.
- Decline: credit balance returns to where it was, and the member's own screen says so.
- Expiry: a request past 7 days reads expired, not pending, and no credit is lost.
- Block after accept: the token stops resolving and no new one issues.

## Mistakes this exists to prevent

- A blocked member's phone still visible on the Requests page (2026-11-16). A block that
  hides the profile but not the contact is not a block.
- A save that failed but reported success, across requests, shortlist, notes and
  preferences (2026-11-17 batch). Read the response, not the click.
- Contact details shown before acceptance, or a QR that carries the phone number.
- A refund promised in copy and not returned by the code.
- "They have been notified" when only a queue row was written.
