# Referral Mint Audit (PR 2)

> **Superseded by v2.3 step 7b.** The legacy mint (`_process_referral_payment_locked`,
> item 1 below) is DELETED - no wallet mint survives outside the signature-verified
> webhook pipeline (`referral_webhook.py` + `referral_bind.py`), which is gated on
> `RAZORPAY_WEBHOOK_SECRET` configured AND `rewards_enabled()`. Grants and seed
> paths can no longer mint by construction. This audit remains as the historical
> record of the write-path survey that motivated the gates.

Goal: with all feature flags OFF, prove no reachable code path in production can
create spendable money, and gate the smallest set of functions so that holds by
construction. Scope: existing R2-R5 reward ledger (`backend/referral.py` +
`backend/rewards_*.py`), payout queue, and every caller. No new features.

Audited commit: `f043e57` (main after PR #259 merge; audit performed against `36e154d`, PR #259 touched no runtime files — docs/constants only — so the mapping is unchanged). File:line references below are the post-gate (this branch) line numbers; the audit itself was read against the pre-gate code, functions shifted only by the added gate lines.

## 1. Money write paths

| # | Function (file:line) | Writes | Callers | Guards today | Flag gate today | Verdict |
|---|---|---|---|---|---|---|
| 1 | `referral.py:_process_referral_payment_locked` (L534) | wallet, lifetime_earned, ledger RC/MB rows, paid_count, referee markers, credits (milestone) | `main.py:961` admin plan activate; `main.py:6380` admin grant plan; `paypro.py:666 _fire_referral_commission` (Razorpay webhook fulfill + `confirm_manual`) | plan/amount/referrer checks; soft fraud flags only | NONE | **P0 — gate with rewards flag** |
| 2 | `referral.py:reverse_referral_payment` (L671) | wallet debit, RV ledger row | `main.py:6194` admin refund; `paypro.refund_order` | admin token / Razorpay refund | NONE (intentional) | OK — clawbacks must never be flag-blocked |
| 3 | `referral.py:payout_request` (L776) | PAYOUTS row, PR ledger row, wallet→pending_payout | `main.py:5477` user route; `main.py:5556` partner route | owner/partner auth, min amount | `payouts_enabled()` (L779) | OK |
| 4 | `referral.py:payout_action` (L850) | wallet→paid_out (PD row) or wallet re-credit (PB row) | `main.py:1237` control finance; `main.py:6145` admin | admin/finance role + token guard | **NONE** | **P1 — gate with `payouts_enabled()`** |
| 5 | `referral.py:pay_wallet_full` (L929) | wallet→0, PA row, payout record | `main.py:6163` admin | admin token | `payouts_enabled()` (L934) | OK |
| 6 | `referral.py:invite_mark_paid` (L1841) | per-person invite reward state | `referral.py:615` inside commission credit | runs only inside a successful commission | inherits caller | OK after #1 gated |
| 7 | ~~`rewards_wiring.on_register/sweep` → `rewards_engine` → `rewards_ledger.post`~~ **RETIRED in PR 3** (modules, hook, sweep loop and `/api/rewards` route removed; replaced by `referral_ledger.py`, and `referral_ledger_migrate.py` archives any shadow file verbatim as non-money) | shadow ledger file (not spendable) | register hook; `_rewards_sweep_loop` (main.py:417, every 900s) | `MANA_VIVAHA_REWARDS_SHADOW=1` per call, default OFF | yes | OK (shadow only, never spendable) |
| 8 | `interest.py:apply_payment` (L195) | interest-request credits only (not wallet/money) | compat purchase route fixture path; paypro fulfill | fixture fail-closed / verified payment | n/a | OK — not money |

## 2. Entry points that reach #1

1. **Admin plan activate** (`main.py:884-961`): operator-recorded payment proof (UTR regex + duplicate check), NO gateway verification. `trigger_referral` defaults true, `is_comped` excluded. An admin activating a "paid" plan for a referred user credits the referrer ₹50 with no real payment. Reachable today.
2. **Admin grant plan** (`main.py:6378-6380`): same shape; `is_comped` excluded, trigger_referral default true.
3. **Razorpay webhook** (`main.py:11996` → `paypro.handle_razorpay_webhook:1004` → fulfill → `_fire_referral_commission:661`): HMAC-SHA256 signature, amount match vs order (paise), currency INR, provider status, idempotent (`duplicate` flag). Real-money backed. Route is live while checkout is OFF, but only fulfills orders present in `PAY_ORDERS` with matching `rzp_order_id`. OK.
4. **Manual UPI confirm** (`main.py` `api_admin_pay_confirm` → `PP.confirm_manual` → fulfill → `_fire_referral_commission`): admin attests a UTR; no provider check. Same trust level as (1).
5. **Legacy webhook** (`/api/payment/webhook`, main.py:4997): retired, 410-style refusal, abuse-logged. OK.
6. **Test/seed routes**: `/api/demo/seed` 410 retired; `/api/auth/demo-token` 410 retired; `/api/admin/seed-launch` retired; compat purchase fixture path requires `dev_mode() AND APP_ENV in {"","test"} AND MANA_VIVAHA_TEST_DATA_DIR AND MANA_TEST_PAYMENT_FIXTURES` — fail-closed in prod. OK.
7. **Cron/startup**: `_rewards_sweep_loop` no-ops with shadow flag OFF; `_startup_publisher`/`_startup_backup39` restore/hygiene only, no wallet writes. OK.

## 3. Flag checks

- `payouts_enabled()` reads `MANA_VIVAHA_PAYOUTS_ENABLED` **per call**, default OFF when missing. Good.
- **No rewards flag exists.** Credit path #1 is live whenever its callers run. This is the PR's main fix: add `rewards_enabled()` (`MANA_VIVAHA_REFERRAL_REWARDS_ENABLED`, per-call read, default OFF) and return early before any write in `process_referral_payment`.
- R4 shadow ledger has its own per-call flag (`MANA_VIVAHA_REWARDS_SHADOW`), default OFF, and never writes spendable state. Two ledger systems exist (legacy `referral_stats` JSON vs R4 shadow); only the legacy one is spendable. They cannot double-credit one event because the shadow engine is a separate file with separate keys and is OFF.

## 4. Known risks (confirmed / refuted)

1. **Soft fraud still credits** — CONFIRMED (`referral.py:539-545`): `_fraud_flags` records a flag and the credit proceeds. Reachable today via entry points 1/2/4. Mitigation in this PR = the rewards flag (nothing credits at all until ON). Hard fraud blocking is plan PR 4+.
2. **Same-phone referral allowed (flag only)** — CONFIRMED (`same_phone_join` soft flag, L422-428). Self-referral blocked by tsap_id comparison only. Deferred (fraud PR).
3. **Thread-lock-only concurrency** — CONFIRMED: `_REF_LOCKS` is a per-process `threading.Lock` dict over a JSON state file. Two uvicorn workers (or a worker + a script) can both pass the dedup check and double-credit, and last-writer-wins can lose a reversal. Demonstrated by test (document, not fixed beyond gating — real fix is the transactional store in plan PR 5).
4. **Idempotency** — first-payment marker `referral_first_qualifying_plan_paid_at` and ledger row are written in memory then persisted by ONE `save_state()` at the end (atomic file write, restore-on-failure). payment_id is recorded on the ledger row but dedup relies on the marker + ledger scan, durable across restarts. The 10-minute bounded dedup at L991 is CLICK funnel only, not money. Acceptable inside one process; still racy across processes (risk 3).
5. **Budget race / no monthly budget** — CONFIRMED: no monthly budget check anywhere in `referral.py` (plan's ₹50,000/month cap is v2.2-only). No code fix here (would be a new feature); mapped to plan PR 6. Flag gate bounds the exposure to zero until then.
6. **Env defaults on production** — `MANA_VIVAHA_MIN_PAYOUT` default 150 (rupees, legacy "rewards spec" note), `MANA_VIVAHA_PAYOUTS_ENABLED` default OFF. Live values: see section 6 (read-only SSH).
7. **Payout queue without admin action** — only `payout_action` (admin/finance) and `pay_wallet_full` (admin) mutate PAYOUTS; no user/cron path marks anything paid. CONFIRMED safe except the missing flag gate on `payout_action` (#4 in table).

## 5. Units warning (for PR 3+)

The live legacy ledger is in **whole rupees** (`FIRST_PAY_COMMISSION = 50`, `MIN_PAYOUT = 150`). The v2.2 rules module is in **integer paise** (5000/10000). Any PR that wires `backend/referral_rules.py` into the live path must convert at exactly one seam and never mix units in one ledger row.

## 6. Live-state verification (read-only, 2026-12-02 ~10:03 IST)

SSH `ubuntu@144.24.144.218`, counts only, no personal data read:

- Live referral store `~/manavivaha-data/stores/referral_state.json` (the file `MANA_VIVAHA_REFERRAL_FILE` points to): **0 users, 0 wallets > 0, wallet sum 0, 0 ledger rows, 0 payout records, paid_out sum 0**. Only content: 7 legacy click events (2026-09-30 to 2026-11-05, sources link/register_direct). Nothing to migrate; outstanding money liability is zero.
- Running backend: pm2 `manavivaha-backend` id 13, script `/home/ubuntu/releases/manavivaha-back-36e154d/backend/serve_production.py`. `pm2 env 13`: only `MANA_VIVAHA_REFERRAL_FILE` among referral/money vars — **no `MANA_VIVAHA_PAYOUTS_ENABLED`, no `MANA_VIVAHA_MIN_PAYOUT`, no `MANA_VIVAHA_REWARDS_SHADOW`, no `MANA_VIVAHA_REFERRAL_REWARDS_ENABLED`** → every gate defaults OFF on live.
- `runtime-env` files likewise contain none of the money flags.
- Consequence: PR 2's deploy changes no live behavior (gates default OFF match today's effective state, with the additional property that the previously ungated paths are now closed by construction).

## 7. Fixes in this PR (smallest possible)

1. `referral.py`: add `rewards_enabled()` — `MANA_VIVAHA_REFERRAL_REWARDS_ENABLED == "1"`, per-call, default OFF.
2. `process_referral_payment`: return early (`rewards_disabled`, no writes) before acquiring locks when OFF.
3. `payout_action`: return early when `not payouts_enabled()`, before any wallet write.
4. Tests: new `backend/tests/test_referral_flags_off.py` (8 tests): with flags OFF, `process_referral_payment` / `payout_request` / `payout_action` / `pay_wallet_full` make no state writes and report the disabled reason; flag ON restores behavior. 8 existing suites that exercise the credit path now set `MANA_VIVAHA_REFERRAL_REWARDS_ENABLED=1` at import (test-only, one line each): test_referral_advanced, test_referral_wallet_suite, test_wave20_full, test_wave21_full, test_wave25_full, test_wave27_assault, test_creator_registration, tests/test_referral_statement_accounting.

Local verification (sandbox, python 3.10): flags-off 8/8, statement_accounting 17/17, r1_payout_closed green, wallet_suite 66/66, wave20 28/28, wave21 31/31, wave25 62/62. test_referral_advanced / test_wave27_assault / test_creator_registration fail locally ONLY on FACE_CHECK_UNAVAILABLE (no face-check service in sandbox) — identical failures on unpatched base, so environmental, and these suites pass in CI where the face check is installed.

Not in this PR (deferred): hard fraud blocking (PR 4), transactional store/BEGIN IMMEDIATE (PR 5), monthly budget reservation (PR 6), milestone bonus engine (PR 7), TDS aggregation (PR 8), units conversion seam (PR 3).
