"""
MANA VIVAHA — REFERRAL RULES v2.2 (constants only)
==================================================
Single source of truth for the referral-program rules locked in plan v2.2
(flat Rs.50 per paid referral + Rs.100 bonus per completed block of 5).
This module defines constants and pure helper functions ONLY:

- no imports from referral.py or any other runtime state
- no file, network, environment or database access
- no side effects at import time

Nothing in this module credits, reserves or pays anything. The payout path
stays OFF until gateway approval, CA sign-off and the owner's explicit go.

All money amounts are integer paise (Rs.1 = 100 paise).
"""
from __future__ import annotations

from typing import List, Optional, Tuple

# ------------------------------------------------------------------ COMMISSION
# Flat commission per paid referral (no ladder). A "paid referral" is a
# distinct referred member with a captured, non-reversed, first qualifying
# plan payment (S_99/S_199/S_299/S_499, amount >= Rs.99).
COMMISSION_PER_PAID_REFERRAL_PAISE = 5000   # Rs.50 flat

# Hard cap on commission per paid referral. CODE CONSTANT: admin config may
# only LOWER it, never raise it; changes apply from the next day and never
# rewrite past ledger rows.
COMMISSION_HARD_CAP_PAISE = 5000

# ------------------------------------------------------------------ MILESTONE BONUS
# +Rs.100 wallet bonus each time the paid-referral count reaches a multiple
# of 5 (5, 10, 15, ...). Cumulative: 10 referrals = +Rs.200 total bonus.
MILESTONE_BLOCK_SIZE = 5
MILESTONE_BONUS_PAISE = 10000               # Rs.100 per completed block
MILESTONE_BONUS_HARD_CAP_PAISE = 10000      # config may lower, never raise

# Idempotency key for a bonus row: N is the multiple of 5; generation starts
# at 1 and increments only after a full bonus reversal, so a re-earned bonus
# never collides with the reversed row. One live row per (referrer, N).
BONUS_KEY_FORMAT = "bonus:{referrer}:{N}:{generation}"

# ------------------------------------------------------------------ ECONOMICS (docs/tests only)
# Effective reward cost per paid referral = 5000 + 10000/5 = 7000 paise.
EFFECTIVE_COST_PER_PAID_REFERRAL_PAISE = 7000
# Approx net revenue per Rs.99 sale (GST 18% inclusive, gateway ~Rs.2.3).
NET_REVENUE_PER_S99_PAISE = 8160

# ------------------------------------------------------------------ BADGES (display only, no money)
# (name, min_paid_referrals, max_paid_referrals). Levels never change amounts.
LEVEL_BADGES: List[Tuple[str, int, Optional[int]]] = [
    ("Starter", 0, 4),
    ("Rising", 5, 14),
    ("Pro", 15, 39),
    ("Elite", 40, 99),
    ("Legend", 100, None),
]

# ------------------------------------------------------- QUALIFYING SALES
QUALIFYING_PLANS = frozenset({"S_99", "S_199", "S_299", "S_499"})
MIN_QUALIFYING_AMOUNT_PAISE = 9900  # Rs.99
ONE_COMMISSION_PER_REFERRED_MEMBER = True

# ------------------------------------------------------- WALLET TIMING
PENDING_TO_AVAILABLE_DAYS = 30      # T+30 after settlement
HOLDBACK_PERCENT = 20               # 80% becomes AVAILABLE at T+30 ...
HOLDBACK_DAYS = 30                  # ... the 20% holdback releases 30 days later

# ------------------------------------------------------- WITHDRAWAL RULES
MIN_PAYOUT_PAISE = 5000             # Rs.50 minimum withdrawal
PAYOUT_FEE_ON_TOP = True            # fee shown and paid by the user on top
MIN_CLEARED_REFERRED_SALES_FOR_FIRST_WITHDRAWAL = 2
PAYOUT_MAX_PER_USER_PER_DAYS = 7
NEW_DESTINATION_COOLDOWN_HOURS = 72

# ------------------------------------------------------- BUDGET AND CAPS
MONTHLY_BUDGET_PAISE = 5_000_000    # Rs.50,000 per month (~714 paid referrals
                                    # at the Rs.70 effective cost), reserved
                                    # atomically in the credit transaction
DAILY_QUALIFIED_CREDITS_PER_REFERRER = 5  # over this -> REVIEW, never auto-block

# ------------------------------------------------------- FRAUD / QUALITY
REFUND_RATE_FREEZE = 0.20           # refund rate over the last N sales -> freeze
LAST_N_SALES = 30
# Early-cohort review trigger (review, not confiscation): this many
# refunds/disputes within a referrer's first EARLY_COHORT_SALES sales.
EARLY_COHORT_SALES = 10
EARLY_COHORT_REFUND_REVIEW_COUNT = 2

# ------------------------------------------------------- TAX STOP-LINE
# Pause payouts at Rs.12,000 per PAN per financial year (commission + bonus
# aggregated) until a TDS process exists.
TDS_PAYOUT_PAUSE_PAISE_PER_FY = 1_200_000


# ------------------------------------------------------- PURE HELPERS
def _check_count(value, name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError("%s must be an int" % name)
    if value < 0:
        raise ValueError("%s must be >= 0" % name)
    return value


def _check_override(value, name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError("%s must be an int" % name)
    if value < 0:
        raise ValueError("%s must be >= 0" % name)
    return value


def commission_for(paid_count_before_sale: int, config_override: Optional[int] = None) -> int:
    """Flat commission in paise for one paid referral.

    ``paid_count_before_sale`` is validated but does not change the amount:
    the commission is flat. ``config_override`` is the admin-configured
    amount, which may only LOWER the code amount and may not be negative;
    nothing may exceed COMMISSION_HARD_CAP_PAISE.
    """
    _check_count(paid_count_before_sale, "paid_count_before_sale")
    base = min(COMMISSION_PER_PAID_REFERRAL_PAISE, COMMISSION_HARD_CAP_PAISE)
    if config_override is None:
        return base
    return min(base, _check_override(config_override, "config_override"))


def milestone_bonus_due(paid_count_after_sale: int, config_override: Optional[int] = None) -> int:
    """Bonus in paise due when a sale brings the count to a multiple of 5.

    Returns MILESTONE_BONUS_PAISE (clamped to the bonus hard cap) when
    ``paid_count_after_sale`` is a positive multiple of MILESTONE_BLOCK_SIZE,
    else 0. ``config_override`` may only lower the amount.
    """
    n = _check_count(paid_count_after_sale, "paid_count_after_sale")
    if n == 0 or n % MILESTONE_BLOCK_SIZE != 0:
        return 0
    base = min(MILESTONE_BONUS_PAISE, MILESTONE_BONUS_HARD_CAP_PAISE)
    if config_override is None:
        return base
    return min(base, _check_override(config_override, "config_override"))


def bonuses_expected(paid_count: int) -> int:
    """Number of live milestone-bonus rows a referrer should have.

    Reconciliation invariant: active bonus rows == bonuses_expected(count).
    """
    return _check_count(paid_count, "paid_count") // MILESTONE_BLOCK_SIZE


def badge_for(paid_count: int) -> str:
    """Display badge name for a paid-referral count. No money attached."""
    n = _check_count(paid_count, "paid_count")
    name = LEVEL_BADGES[0][0]
    for badge, low, high in LEVEL_BADGES:
        if n >= low and (high is None or n <= high):
            name = badge
    return name


def total_earned_for(paid_count: int) -> int:
    """Gross rewards in paise for a paid-referral count (docs/tests only)."""
    n = _check_count(paid_count, "paid_count")
    return (COMMISSION_PER_PAID_REFERRAL_PAISE * n
            + MILESTONE_BONUS_PAISE * (n // MILESTONE_BLOCK_SIZE))
