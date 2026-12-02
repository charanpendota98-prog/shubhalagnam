# Referral Rules v2.2 (rules memo)

Status: rules written down before any money logic is built. Constants live in
`backend/referral_rules.py`. This PR changes no runtime behavior.
Supersedes the v2.1 ladder memo: the per-sale ladder (50/55/60/65/70) was
dropped by the owner on 2026-12-02 in favour of a flat commission plus a
milestone bonus.

## 1. Purpose and status

These rules govern the Manavivaha referral program upgrade (plan v2.2, locked
by the owner on 2026-12-02). **Payouts stay OFF until all three gates pass:
(1) payment-gateway approval that explicitly covers referral payouts, (2) CA
sign-off on TDS/GST/wording, (3) the owner's explicit go.** Nothing in the
program may turn on cash payout before then. Until payments are live
(checkout OFF), referrals only track; nothing credits.

## 2. Commission and milestone bonus

- **Commission: flat Rs.50 per paid referral.** No ladder; the amount never
  changes with count.
- **Milestone bonus: +Rs.100 each time the paid-referral count reaches a
  multiple of 5** (5, 10, 15, 20, ...). The bonus is Rs.100 for EACH
  completed block of 5, so the running bonus total is 100, 200, 300 and so
  on. An escalating bonus (100, then 200, then 300 per block) is
  unsustainable (negative margin from 15 referrals) and is NOT planned.
- A "paid referral" is a distinct referred member with a captured,
  non-reversed, first qualifying plan payment
  (`S_99`/`S_199`/`S_299`/`S_499`, amount at least Rs.99).
- Both amounts are code constants (`COMMISSION_HARD_CAP_PAISE`,
  `MILESTONE_BONUS_HARD_CAP_PAISE`). Admin configuration may only **lower**
  them, applies from the next day, and never rewrites past ledger rows.
- Examples: 5 paying friends = Rs.250 + Rs.100 = Rs.350. 10 = Rs.500 +
  Rs.200 = Rs.700. 20 = Rs.1,000 + Rs.400 = Rs.1,400.

### Margin (Rs.99 sale = Rs.83.90 + GST; gateway ~Rs.2.3; net ~Rs.81.6)

Effective cost per paid referral = Rs.50 + Rs.100/5 = Rs.70. Margin stays
about Rs.11.6 per sale at every bonus checkpoint, before payout fees,
refunds and support:

| Paid referrals | Net revenue | Commission | Bonus (cumulative) | Margin | Per sale |
|---|---|---|---|---|---|
| 5 | 408 | 250 | 100 | 58 | 11.6 |
| 10 | 816 | 500 | 200 | 116 | 11.6 |
| 15 | 1,224 | 750 | 300 | 174 | 11.6 |
| 25 | 2,040 | 1,250 | 500 | 290 | 11.6 |
| 50 | 4,080 | 2,500 | 1,000 | 580 | 11.6 |
| 100 | 8,160 | 5,000 | 2,000 | 1,160 | 11.6 |

Between checkpoints the margin is higher, never lower. This thin margin
leaves no room for fraud loss, so every fraud guard in section 9 is
mandatory.

### Levels are badges only

Levels (Starter 0-4, Rising 5-14, Pro 15-39, Elite 40-99, Legend 100+) are
display tiers computed from the ledger. They never change any amount.
Leaderboard and profile frames use them. Copy calls milestones "bonus",
never "level".

### Bonus lifecycle

- The bonus row is created in the SAME transaction as the commission of the
  N-th paid referral (budget reserved there too), and starts PENDING.
- It becomes AVAILABLE only when, inside one writer transaction, all N
  counted sales are re-read as not reversed and each is past T+30 measured
  from its own settlement time. The 20% holdback applies to the bonus too,
  with a stated release date.
- If a counted sale is reversed (before or after release) and the count
  drops below N, the bonus gets a milestone_reversal row (full amount) in
  the same transaction as the payment reversal. The wallet may go negative;
  no new credits or payouts until recovered.
- When the count reaches N again with new valid sales, a NEW generation row
  is created (re-earn). Idempotency key `bonus:{referrer}:{N}:{generation}`;
  a partial unique index allows only one pending/available row per
  (referrer, N).
- One count function feeds badges, bonuses and reconciliation: distinct
  referred members with a qualifying payment that has not been reversed.

## 3. Credit rule

- A registration with a referral code only **tracks** the link.
- Commission is created only by a **signature-verified gateway webhook** for
  a **captured** payment of a first qualifying plan. The webhook handler only
  enqueues; a single consumer mints.
- Failed, abandoned or refunded payments never credit.
- **One commission per referred member.** Repeats and add-ons pay 0.
- The wallet shows commission and bonus instantly as **PENDING** (not
  withdrawable).

## 4. Ledger rules

- Separate SQLite (WAL) database for money. **Integer paise** everywhere.
- **Append-only** rows; balance is derived as a fold of rows, never a stored
  counter. Uniqueness is enforced by DB constraints, not "search then
  append". `BEGIN IMMEDIATE` before reading the count; the unique index is
  the backstop, not the check.
- Row fields: id, user, type, amount_paise, state, idempotency_key (unique),
  ref, level_at_time, rule_version, created_at.
- Types: `referral_commission`, `milestone_bonus`, `reversal`,
  `payout_reserve`, `payout_success`, `payout_return`, `admin_adjust`
  (two-step, alerted).
- Idempotency keys: `commission:{provider}:{payment_id}`,
  `bonus:{referrer}:{N}:{generation}`, `reversal:{refund_id}`,
  `payout:{payout_id}`.
- One entitlement per referred member, enforced by its own unique key.
  Entitlement, count read, budget reservation and ledger row commit in **one
  transaction**.
- Monthly budget Rs.50,000 (about 714 paid referrals at the Rs.70 effective
  cost). Commission and bonus are both reserved atomically in the credit
  transaction. Budget exhausted = no credit and no pending line. Raise it
  deliberately before it runs out.
- The existing R2-R5 reward ledger (JSONL, whole-rupee amounts, shadow flag)
  must be mapped and replaced or migrated by PR 3.

## 5. States and timing

`PENDING` (visible now) → `AVAILABLE` at T+30 after settlement (80% of the
amount; the other 20% holdback releases 30 days later) → `RESERVED` → `PAID`.
Side states: `REVIEW`, `REVERSED`, `REJECTED`.

## 6. Refund and dispute handling

- Refund while PENDING: the row is cancelled.
- Refund after release: a reversal row; a negative balance blocks withdrawal
  and new credits until recovered.
- A late refund event arriving before the credit must still win (store the
  refund, apply when the credit lands).
- Refunded/disputed buyers drop out of the paid count (which can un-hit a
  milestone; see section 2).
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
  bonus aggregated) until a TDS process exists. PAN is collected only then,
  encrypted, not in profile JSON.

## 9. Fraud rules

**BLOCK (no commission, no count):**

- referrer and referred share phone, email root, or device fingerprint;
- referrer's payout VPA/bank equals the referred payer's VPA/card fingerprint
  (with fuzzy name match);
- referred profile not phone-verified, not 18+, deleted, or inactive at
  release time;
- test/staff phones;
- same payer instrument or device across several referred members of one
  referrer FAILS the milestone insert (block, not a review queue);
- reward-funded or discounted purchases do not count.

**REVIEW (held, cannot reach AVAILABLE until cleared):**

- same IP /24 or household cluster (mobile CGNAT and families are real
  customers, so never auto-block);
- more than 5 qualified credits per referrer per day; spike versus 7-day
  average;
- same payout destination used by more than one account;
- a milestone reached with unusually fast or clustered paid referrals;
- early-cohort trigger (section 6).

One milestone schedule per verified person (phone + payout destination +
PAN once known), not per account. Bans follow phone, payout instrument and
payer instrument to new accounts. Site-wide daily mint cap inside the
monthly budget. The old soft "flag but still credit" behavior is removed.

## 10. Influencer rules

Admin approves. Vanity code plus campaign links (`/r/CODE?c=reel1`). The
dashboard shows counts only: clicks, registered, verified, paid,
pending/available commission, progress to the next bonus. No buyer names,
cities or contact data. Same Rs.50 + Rs.100-per-5 rules, same holds, same
fraud rules. KYC (PAN) before first payout.

## 11. Copy rules

- Say "referral commission" and "bonus", never "income", "earn money" or
  "zero loss". Do not call milestones "levels"; levels are badges.
- Under every shown amount: "Total gross rewards earned, not all
  withdrawable yet. Subject to verification, refund checks, holds and
  applicable tax."
- No rupee amounts in WhatsApp/Telegram share text.
- Telugu terms must match the English terms.

## 12. Out of scope / not allowed

- No payout path live before the gates in section 1.
- No welcome cash under this program.
- No chain or upline payout, ever. One hop only.
- No contact-list import.
- No collecting Rs.99 outside an approved gateway.
- No rupee-amount public leaderboard, no user-to-user transfers.

## 13. Legal checklist before payouts

- CA confirmation on TDS (194H/194R, bonus included), GST invoicing
  (commission does not reduce GST on the Rs.99 invoice) and
  commission/bonus wording.
- Counsel review of count-based milestone rewards against money-circulation
  and direct-selling rules (single hop, tied to real paid sales, no entry
  fee).
- Gateway approval must explicitly cover referral payouts.
- Off-box encrypted backup of the money DB, restore-tested, before the
  ledger carries real balances.
