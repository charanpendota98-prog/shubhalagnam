# Referral Rules v2.1 (rules memo)

Status: rules written down before any money logic is built. Constants live in
`backend/referral_rules.py`. This PR changes no runtime behavior.

## 1. Purpose and status

These rules govern the Manavivaha referral program upgrade (plan v2.1, locked
by the owner on 2026-12-02). **Payouts stay OFF until all three gates pass:
(1) payment-gateway approval that explicitly covers referral payouts, (2) CA
sign-off on TDS/GST/wording, (3) the owner's explicit go.** Nothing in the
program may turn on cash payout before then. Until payments are live
(checkout OFF), referrals only track; nothing credits.

## 2. Commission ladder

Levels count **paid referrals only** (distinct referred members with a
captured, non-reversed qualifying payment).

| Level | Name | Paid referrals | Commission per paid referral |
|---|---|---|---|
| L1 | Starter | 0–4 | Rs.50 |
| L2 | Rising | 5–14 | Rs.55 |
| L3 | Pro | 15–39 | Rs.60 |
| L4 | Elite | 40–99 | Rs.65 |
| L5 | Legend | 100+ | Rs.70 (hard cap) |

- Level is computed from the ledger at credit time. The sale that crosses a
  threshold pays at the **old** level.
- No cash level-up bonus. Level-up recognition is badge/frame/leaderboard
  only.
- Rs.70 is a code constant (`COMMISSION_HARD_CAP_PAISE`). Admin configuration
  may only **lower** amounts, applies from the next day, and never rewrites
  past ledger rows.

## 3. Credit rule

- A registration with a referral code only **tracks** the link.
- Commission is created only by a **signature-verified gateway webhook** for a
  **captured** payment of a first qualifying plan
  (`S_99`/`S_199`/`S_299`/`S_499`, amount at least Rs.99).
- Failed, abandoned or refunded payments never credit.
- **One commission per referred member.** Repeats and add-ons pay 0.
- The referrer sees the commission in the wallet instantly as **PENDING**
  (not withdrawable).

## 4. Ledger rules

- Separate SQLite (WAL) database for money. **Integer paise** everywhere.
- **Append-only** rows; balance is derived as a fold of rows, never a stored
  counter. Uniqueness is enforced by DB constraints, not "search then append".
- Row fields: id, user, type, amount_paise, state, idempotency_key (unique),
  ref, level_at_time, rule_version, created_at.
- Types: `referral_commission`, `reversal`, `payout_reserve`,
  `payout_success`, `payout_return`, `admin_adjust` (two-step, alerted).
- Idempotency keys: `commission:{provider}:{payment_id}`,
  `reversal:{refund_id}`, `payout:{payout_id}`.
- One entitlement per referred member, enforced by its own unique key.
  Entitlement, level pick, budget reservation and ledger row commit in **one
  transaction**.
- Monthly budget Rs.50,000, reserved atomically in the credit transaction.
  Budget exhausted = no credit and no pending line. Raise it deliberately.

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
- Refunded/disputed buyers drop out of the paid count. If the refund rate
  over the last 30 qualified sales exceeds 20%, the referrer's level freezes
  and goes to review.

## 7. Withdrawal rules

- Minimum withdrawal Rs.50; the payout fee is shown and paid by the user **on
  top** (balance must cover amount + fee).
- At least 2 referred payments must have reached AVAILABLE before the first
  withdrawal.
- One payout per user per 7 days. First payout to a new destination has a 72h
  cooldown. UPI/bank destination with name match.
- PhonePe payout, daily batch at a fixed IST time (server clock is UTC;
  convert explicitly). The kill switch is re-read on every run.
- Withdrawal writes `payout_reserve` and the payout_id **before** any provider
  call (outbox row in the same transaction).

## 8. Payout failure semantics

- Only a **provider-confirmed** failure releases the reserve (once).
- Timeout, transport error or ambiguous response: the payout stays RESERVED
  as UNKNOWN, is polled with the same payout_id, is never resubmitted, and
  funds are never returned automatically.
- User copy never promises "zero loss". Say the balance is safe and a failed
  transfer is retried after confirmation.
- TDS: payouts pause at Rs.12,000 per PAN per financial year until a TDS
  process exists. PAN is collected only then, encrypted, not in profile JSON.

## 9. Fraud rules

**BLOCK (no commission):**

- referrer and referred share phone, email root, or device fingerprint;
- referrer's payout VPA/bank equals the referred payer's VPA/card fingerprint
  (with fuzzy name match);
- referred profile not phone-verified, not 18+, deleted, or inactive at
  release time;
- test/staff phones.

**REVIEW (commission held, cannot reach AVAILABLE until cleared):**

- same IP /24 or household cluster (mobile CGNAT and families are real
  customers, so never auto-block);
- more than 5 qualified credits per referrer per day; spike versus 7-day
  average;
- same payout destination used by more than one account.

Bans follow phone, payout instrument and payer instrument to new accounts.
Site-wide daily mint cap inside the monthly budget.

## 10. Influencer rules

Admin approves. Vanity code plus campaign links (`/r/CODE?c=reel1`). The
dashboard shows counts only: clicks, registered, verified, paid,
pending/available commission, level progress. No buyer names, cities or
contact data. Same ladder, same holds, same fraud rules. KYC (PAN) before
first payout.

## 11. Copy rules

- Say "referral commission", never "income", "earn money" or "zero loss".
- No rupee amounts in WhatsApp/Telegram share text.
- Telugu terms must match the English terms.

## 12. Out of scope / not allowed

- No payout path live before the gates in section 1.
- No welcome cash under this program.
- No chain or upline payout, ever. One hop only.
- No contact-list import.
- No collecting Rs.99 outside an approved gateway.

## 13. Legal checklist before payouts

- CA confirmation on TDS (194H/194R), GST invoicing (commission does not
  reduce GST on the Rs.99 invoice) and commission wording.
- Gateway approval must explicitly cover referral payouts.
- Off-box encrypted backup of the money DB, restore-tested, before the ledger
  carries real balances.
