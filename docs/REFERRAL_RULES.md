# Referral Rules v2.3 (rules memo)

Status: rules written down before any money logic is built. Constants live in
`backend/referral_rules.py`. This PR changes no runtime behavior.
Supersedes the v2.2 memo. Decision record, 2026-12-02: the repeating
Rs.100-per-5 milestone bonus is replaced by one-time achievement bonuses
(plan v2.3).

## 1. Purpose and status

These rules govern the Manavivaha referral program upgrade (plan v2.3,
decision recorded 2026-12-02). **Payouts stay OFF until all three gates pass:
(1) payment-gateway approval that explicitly covers referral payouts, (2) CA
sign-off on TDS/GST/wording, (3) the owner's explicit go.** Nothing in the
program may turn on cash payout before then. Until payments are live
(checkout OFF), referrals only track; nothing credits.

## 2. Commission and achievements

- **Commission: flat Rs.50 per paid referral at every level.** No ladder;
  the amount never changes with count. (A Rs.60 step-up past 10 referrals
  was considered and rejected: negative margin with bonuses.)
- **Achievement bonus: a ONE-TIME wallet bonus when the paid-referral count
  first reaches each threshold:**

  | Paid referrals | 5 | 10 | 15 | 25 | 50 | 100 |
  |---|---|---|---|---|---|---|
  | Bonus | Rs.100 | Rs.150 | Rs.200 | Rs.300 | Rs.500 | Rs.1,000 |

  One achievement per threshold per verified person. No repeating bonus;
  nothing beyond 100 unless a new tier is added later.
- A "paid referral" is a distinct referred member with a captured,
  non-reversed, first qualifying plan payment
  (`S_99`/`S_199`/`S_299`/`S_499`, amount at least Rs.99).
- All amounts are code constants (`COMMISSION_HARD_CAP_PAISE`,
  `ACHIEVEMENT_HARD_CAPS_PAISE`). Admin configuration may only **lower**
  them, never raise, never add thresholds; changes apply from the next day
  and never rewrite past ledger rows.
- Examples: 5 paying friends = Rs.250 + Rs.100 = Rs.350. 15 = Rs.750 +
  Rs.450 = Rs.1,200. 100 = Rs.5,000 + Rs.2,250 = Rs.7,250 (the lifetime
  reward cap per referrer).

### Margin (Rs.99 sale = Rs.83.90 + GST; gateway ~Rs.2.3; net ~Rs.81.6)

Margin = 81.6 x N - 50 x N - cumulative bonuses, before payout fees,
refunds and support. Checked by test for every count 1 to 1,000: the margin
never goes negative.

| Paid referrals | Net revenue | Commission | Bonus (cumulative) | Margin | Per sale | Avg cost per sale |
|---|---|---|---|---|---|---|
| 5 | 408 | 250 | 100 | 58 | 11.6 | 70.0 |
| 10 | 816 | 500 | 250 | 66 | 6.6 | 75.0 |
| 15 | 1,224 | 750 | 450 | 24 | 1.6 | 80.0 |
| 25 | 2,040 | 1,250 | 750 | 40 | 1.6 | 80.0 |
| 50 | 4,080 | 2,500 | 1,250 | 330 | 6.6 | 75.0 |
| 100 | 8,160 | 5,000 | 2,250 | 910 | 9.1 | 72.5 |

**The thinnest points are exactly 15 and 25 referrals (Rs.1.6 per sale).**
A refunded sale also removes its revenue, so a cohort is recomputed at
reversal; at 15/25 one unrecovered reversal wipes the whole tier margin.
That is why every fraud guard in section 9 is mandatory and the bonus
amounts are lower-only config constants. Between checkpoints the margin is
higher. Rs.81.6 net must be validated against the actual gateway fee,
GST/ITC and payout costs before launch; this table excludes payout fees,
chargeback fees and support.

### Levels are badges only

Levels (Starter 0-4, Rising 5-14, Pro 15-24, Elite 25-99, Legend 100+) are
display tiers computed from the ledger. They never change any amount.
Badges unlock at the same counts as achievements (5, 15, 25, 100); 10 and
50 are bonus-only celebrations. Copy calls achievements "bonus", never
"level".

### Achievement lifecycle

- The achievement row is created in the SAME transaction as the commission
  of the N-th paid referral (budget reserved there too), and starts
  PENDING.
- It becomes AVAILABLE only when, inside one writer transaction, all N
  counted sales are re-read as not reversed and each is past T+30 measured
  from its own settlement time (not the job's clock). The 20% holdback
  applies to the bonus too, with a stated release date.
- If a counted sale is reversed (before or after release) and the count
  drops below N, the bonus gets a milestone_reversal row (full amount) in
  the same transaction as the payment reversal. The wallet may go negative;
  no new credits or payouts until recovered, and the cluster (phone, payer
  instrument, payout destination) is flagged.
- When the count reaches N again with new valid sales, a NEW generation row
  is created (re-earn). Idempotency key
  `achievement:{referrer}:{N}:{generation}`; a partial unique index allows
  only one pending/available row per (referrer, N). Re-earn follows the
  verified person across accounts; no re-earn of a threshold while the
  balance is negative from its reversal.
- If enough other valid sales still support N after a reversal, no bonus
  reversal is needed.
- One count function feeds badges, bonuses and reconciliation: distinct
  referred members with a qualifying payment that has not been reversed. A
  reversal lowers the count whenever it happens.

## 3. Credit rule

- A registration with a referral code only **tracks** the link.
- Commission is created only by a **signature-verified gateway webhook** for
  a **captured** payment of a first qualifying plan. The webhook handler
  only enqueues; a single consumer mints.
- Failed, abandoned or refunded payments never credit.
- **One commission per referred member.** Repurchases, renewals, upgrades
  and add-ons pay 0. A partial refund that takes the net payment below
  Rs.99 disqualifies the sale; a later profile deletion does not revoke a
  legitimately paid referral.
- One eligibility decision per referred sale applies to commission, count,
  achievement and payout alike: a blocked sale earns none and counts for
  none.
- The wallet shows commission and bonus instantly as **PENDING** (not
  withdrawable).

## 4. Ledger rules

- Separate SQLite (WAL) database for money. **Integer paise** everywhere.
- **Immutable events and compensating entries only**; balance and
  PENDING/AVAILABLE/CANCELLED states are derived from events, never edited
  or deleted. "Cancel the row" means writing a compensating row.
  Uniqueness is enforced by DB constraints, not "search then append".
  `BEGIN IMMEDIATE` before reading the count; the unique index is the
  backstop, not the check.
- Row fields: id, user, type, amount_paise, state, idempotency_key (unique),
  ref, level_at_time, rule_version, created_at.
- Types: `referral_commission`, `milestone_bonus`, `reversal`,
  `payout_reserve`, `payout_success`, `payout_return`, `admin_adjust`
  (two-person approval, alerted), plus `signup_credit` and its expiry and
  `budget_release` when those ship (each with its own idempotency key).
- Idempotency keys: `commission:{provider}:{payment_id}`,
  `achievement:{referrer}:{N}:{generation}`, `reversal:{refund_id}`,
  `payout:{payout_id}`. Refund/dispute IDs are provider-scoped.
- One entitlement per referred member, enforced by its own unique key.
  Entitlement, count read, budget reservation and ledger row commit in **one
  transaction**.
- Monthly budget Rs.50,000 (about 600 paid referrals at the worst-case
  Rs.81.33 cost of the 15-25 cohort). Commission and bonus are both
  reserved atomically in the credit transaction. At 80% of the monthly
  budget, referral prompts and share CTAs auto-hide and admin is alerted.
  Budget exhausted = no new credit, and referrals already made stay honored
  in a disclosed queue (no silent denial). Raise it deliberately before it
  runs out.
- The existing R2-R5 reward ledger (JSONL, whole-rupee amounts, shadow flag)
  must be mapped and replaced or migrated by PR 3, with a reconciliation
  checkpoint before cutover. Never run both as spendable.

## 5. States and timing

`PENDING` (visible now) → `AVAILABLE` at T+30 after settlement (80% of the
amount; the other 20% holdback releases 30 days later; the holdback window
is a config constant, pending the CA call on dispute exposure) → `RESERVED`
→ `PAID`. Side states: `REVIEW`, `REVERSED`, `REJECTED`.

## 6. Refund and dispute handling

- Refund while PENDING: a compensating cancel entry.
- Refund after release: a reversal row written in the SAME transaction as the
  payment reversal - including the achievement clawback of section 2, which
  is never a separate or asynchronous job. A negative balance blocks
  withdrawal and new credits until recovered. Cash already paid is recovered
  only by offset against future credits.
- A late refund event arriving before the credit must still win (store the
  refund, apply when the credit lands).
- Refunded/disputed buyers drop out of the paid count (which can un-hit an
  achievement; see section 2).
- If the refund rate over the last 30 qualified sales exceeds 20%, the
  referrer's level freezes and goes to review. Early-cohort trigger: 2
  refunds/disputes within a referrer's first 10 sales goes to review
  (review, not confiscation).

## 7. Withdrawal rules

- Minimum withdrawal Rs.50; the payout fee is shown and paid by the user
  **on top** (balance must cover amount + fee).
- At least 2 referred payments must have reached AVAILABLE before the first
  withdrawal.
- One payout per user per 7 days. First payout to a new destination has a
  72h cooldown. UPI/bank destination with name match.
- PhonePe payout, daily batch at a fixed IST time (server clock is UTC;
  convert explicitly). The kill switch is re-read on every run.
- Withdrawal writes `payout_reserve` and the payout_id **before** any
  provider call (outbox row in the same transaction).

## 8. Payout failure semantics

- Only a **provider-confirmed** failure releases the reserve (once).
- Timeout, transport error or ambiguous response: the payout stays RESERVED
  as UNKNOWN, is polled with the same payout_id, is never resubmitted, and
  funds are never returned automatically.
- User copy never promises "zero loss". Say the balance is safe and a failed
  transfer is retried after confirmation.
- TDS: payouts pause at Rs.12,000 per PAN per financial year (commission +
  bonus + crystallized signup credit aggregated) until a TDS process exists.
  The stop-line is an internal control, not a tax rule. PAN is collected
  only then, encrypted, not in profile JSON.

## 9. Fraud rules

**BLOCK (no commission, no count):**

- referrer and referred share phone, email root, or device fingerprint;
- referrer's payout VPA/bank equals the referred payer's VPA/card fingerprint
  (with fuzzy name match);
- referred profile not phone-verified, not 18+, deleted, or inactive at
  release time;
- test/staff phones;
- same payer instrument or device across several referred members of one
  referrer FAILS the achievement insert (block, not a review queue);
- reward-funded or discounted purchases do not count.

**REVIEW (held, cannot reach AVAILABLE until cleared):**

- same IP /24 or household cluster (mobile CGNAT and shared family
  phones/devices are real customers, so review with a reason shown to admin
  and an appeal path, never auto-block);
- more than 5 qualified credits per referrer per day; spike versus 7-day
  average;
- same payout destination used by more than one account;
- an achievement reached with unusually fast or clustered paid referrals;
- early-cohort trigger (section 6).

One achievement schedule per verified person (phone + payout destination +
PAN once known), not per account, so splitting one farm across two
referrers earns nothing extra. Bans follow phone, payout instrument and
payer instrument to new accounts. Site-wide daily mint cap inside the
monthly budget. The old soft "flag but still credit" behavior is removed.

## 10. Signup credit (separate flag, OFF by default)

- On phone-verified registration (18+, one per verified person and per
  device/payer cluster), the wallet gets a **random Rs.10-Rs.20 credit**
  (whole rupees, server-side CSPRNG, drawn once, never re-rolled, never
  client-supplied), shown as PENDING with the note "unlocks after your
  first paying friend's commission clears".
- Withdrawable only together with the member's first PAID referral
  commission, after that sale clears T+30, plus every existing withdrawal
  rule. Never withdrawable alone, never buys plans, never transfers.
- Expires after 90 days if the member never converts a paid referral
  (idempotent expiry row releasing the exposure). The credit does NOT
  expire while a qualifying paid referral captured within the 90 days is
  still clearing T+30. A deleted/expired account cannot re-register with
  the same verified phone/device/payer cluster and draw again.
- Reversed only if the qualifying first sale is reversed and no other
  cleared paid referral remains - not for an unrelated later refund.
- Exposure: reserve capacity BEFORE displaying a credit (no redraw, no
  silent denial; when the cap is reached the signup screen simply shows no
  credit). Issuance cap Rs.10,000/month
  (`SIGNUP_CREDIT_MONTHLY_EXPOSURE_CAP_PAISE`); outstanding conditional
  credits across the 90-day window count toward a rolling exposure ceiling;
  the main budget reserves the amount at crystallization, inside the same
  transaction as that commission.
- Margin with the credit stays non-negative for every count 1..1,000
  (script-tested; worst case +Rs.4 total at 15 referrals).
- Ships as its own feature flag, OFF by default, first as a capped pilot
  with a holdout group; success measured by incremental retained paid
  referrals, not registrations. Disclosure: "Signup credit is a promotional
  wallet credit, subject to verification and the first paid referral. Not
  withdrawable on its own." No "free money" copy. Counsel reviews the
  random promotion terms before it ships.

## 11. Shop QR program (flag OFF)

- Each shop is an admin-approved influencer-track partner: unique code and
  QR (`/r/SHOP-<id>?c=qr`), printable Telugu/English poster and table card,
  no rupee amounts printed.
- Same flat Rs.50, same achievement table, same holds and fraud rules. One
  achievement schedule per approved legal payee (not per branch, employee
  or QR).
- **Buyer-led registration and direct gateway payment only**: no
  shop-created accounts, no collected cash, no pay-on-behalf. The rule is
  stated in the shop agreement, the poster and the onboarding kit, with a
  revoke clause.
- A shop owner cannot be the payer or share a device/payer instrument with
  referred buyers; scan bursts from one device are throttled; IP rules are
  off for shop traffic (every shop shares Wi-Fi), device and
  payer-instrument rules carry the load; admin can pause a shop; the
  refund-rate freeze applies only above a minimum sample size.
- The shop dashboard shows counts only; shops never see buyer identities.
- KYC (owner PAN, bank, GST status) before the first QR goes live. CA
  sign-off (TDS/GST) before any shop payout.
- Payout details: the shop's UPI ID is collected ONLY at the first
  withdrawal request, never upfront. The account-holder name must match the
  approved shop owner or business name (mismatch goes to admin review); the
  72-hour new-destination cooldown and PAN/KYC rules apply as usual.
- Shopkeeper onboarding is Telugu-first and big-button (English toggle):
  phone number + shop name only, admin approval via call/WhatsApp before
  the QR goes live, then a printable A4/A5 poster and table card (no rupee
  amounts). Whether phone OTP for shops needs a paid SMS/WhatsApp provider
  is an open decision for the owner before build step 15; no paid provider
  without his yes.

## 12. Influencer rules

Admin approves. Vanity code plus campaign links (`/r/CODE?c=reel1`). The
dashboard shows counts only: clicks, registered, verified, paid,
pending/available commission, progress to the next bonus. No buyer names,
cities or contact data. Same flat Rs.50 + achievement table, same holds,
same fraud rules. KYC (PAN) before first payout.

## 13. Touchpoints and prompts (north star: every eligible adult may opt in)

- Show referral surfaces only to verified, 18+, non-restricted members.
- Prompts only on neutral, user-initiated surfaces: post-registration,
  dashboard, settings, wallet. **Never** on accepted-interest or
  first-match-view moments, and never inside match, chat, payment, support,
  refund or grievance flows.
- One prompt per session, an account-wide frequency cap across all channels
  (email, push, in-app), dismiss = 14-day snooze, and a persistent one-tap
  **"never show again"** that is permanent. A persistent referral entry
  lives in settings regardless of prompts.
- The leaderboard is **OPT-IN** with masked names and paid counts only, no
  rupee amounts.
- CTA wording: "Rs.50 when a friend you invite completes a paid plan,
  subject to verification and refund checks." No "earn money" headlines.
- Disclose the 30-day attribution cookie and event tracking; no
  recipient-level tracking.
- Every touchpoint is a feature flag gated by the referral master flag and
  logged (shown, tapped, shared, registered, paid). If complaints or the
  dismiss rate exceed a threshold, the touchpoint auto-snoozes.

## 14. Copy rules

- Say "referral commission" and "bonus", never "income", "earn money" or
  "zero loss". Do not call achievements "levels"; levels are badges.
- Under every shown amount: "Total gross rewards earned, not all
  withdrawable yet. Subject to verification, refund checks, holds and
  applicable tax."
- No rupee amounts in WhatsApp/Telegram share text or printed QR material.
- Telugu terms must match the English terms.

## 15. Out of scope / not allowed

- No payout path live before the gates in section 1.
- No welcome cash beyond the flagged, capped signup credit of section 10.
- No chain or upline payout, ever. One hop only.
- No contact-list import.
- No collecting Rs.99 outside an approved gateway (explicitly binding on
  shops).
- No rupee-amount public leaderboard, no user-to-user transfers.

## 16. Legal checklist before payouts

- CA confirmation on TDS (194H/194R, bonus and crystallized signup credit
  included), GST invoicing (commission does not reduce GST on the Rs.99
  invoice) and commission/bonus wording.
- Counsel review of count-based achievement rewards and the random signup
  credit against money-circulation, prize-chit and direct-selling rules
  (single hop, tied to real paid sales, no entry fee).
- Gateway approval must explicitly cover referral payouts.
- Off-box encrypted backup of the money DB, restore-tested, before the
  ledger carries real balances.
