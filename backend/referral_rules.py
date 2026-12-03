"""
MANA VIVAHA — REFERRAL RULES v2.3 (constants only)
==================================================
Single source of truth for the referral-program rules locked in plan v2.3
(flat Rs.50 per paid referral at every level + one-time achievement bonuses
at 5/10/15/25/50/100 paid referrals). This module defines constants and pure
helper functions ONLY:

- no imports from referral.py or any other runtime state
- no file, network, environment or database access
- no side effects at import time

Nothing in this module credits, reserves or pays anything. The payout path
stays OFF until gateway approval, CA sign-off and the owner's explicit go.
The signup-credit and shop-QR surfaces are constants only here and ship
behind their own flags, OFF by default.

All money amounts are integer paise (Rs.1 = 100 paise).
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

# ------------------------------------------------------------------ COMMISSION
# Flat commission per paid referral at EVERY level (no ladder, no step-up).
# A "paid referral" is a distinct referred member with a captured,
# non-reversed, first qualifying plan payment
# (S_99/S_199/S_299/S_499, amount >= Rs.99).
COMMISSION_PER_PAID_REFERRAL_PAISE = 5000   # Rs.50 flat

# Hard cap on commission per paid referral. CODE CONSTANT: admin config may
# only LOWER it, never raise it; changes apply from the next day and never
# rewrite past ledger rows.
COMMISSION_HARD_CAP_PAISE = 5000

# ------------------------------------------------------------------ ACHIEVEMENTS
# ONE-TIME wallet bonus when the paid-referral count first reaches each
# threshold. One achievement per threshold per verified person. No repeating
# bonus; nothing beyond 100 unless a new tier is added later.
ACHIEVEMENTS_PAISE: Dict[int, int] = {
    5: 10000,      # Rs.100
    10: 15000,     # Rs.150
    15: 20000,     # Rs.200
    25: 30000,     # Rs.300
    50: 50000,     # Rs.500
    100: 100000,   # Rs.1,000
}

# Hard caps per threshold. CODE CONSTANTS: admin config may only LOWER a
# threshold's amount, never raise it, and may never add thresholds.
ACHIEVEMENT_HARD_CAPS_PAISE: Dict[int, int] = dict(ACHIEVEMENTS_PAISE)

# Idempotency key for an achievement row: N is the threshold; generation
# starts at 1 and increments only after a full bonus reversal, so a
# re-earned bonus never collides with the reversed row. One live row per
# (referrer, N), enforced by a partial unique index on pending/available.
ACHIEVEMENT_KEY_FORMAT = "achievement:{referrer}:{N}:{generation}"

# ------------------------------------------------------------------ ECONOMICS (docs/tests only)
# Approx net revenue per Rs.99 sale (GST 18% inclusive, gateway ~Rs.2.3).
NET_REVENUE_PER_S99_PAISE = 8160

# ------------------------------------------------------------------ BADGES (display only, no money)
# (name, min_paid_referrals, max_paid_referrals). Levels never change amounts.
# Badges unlock at the same counts as achievements (5, 15, 25, 100);
# 10 and 50 are bonus-only celebrations.
LEVEL_BADGES: List[Tuple[str, int, Optional[int]]] = [
    ("Starter", 0, 4),
    ("Rising", 5, 14),
    ("Pro", 15, 24),
    ("Elite", 25, 99),
    ("Legend", 100, None),
]

# ------------------------------------------------------- SIGNUP CREDIT (flag OFF)
# Random Rs.10-Rs.20 wallet credit on phone-verified registration, shown as
# PENDING, withdrawable only together with the member's first PAID referral
# commission after that sale clears T+30. Ships behind its own flag, OFF by
# default, as a capped pilot with a holdout group.
SIGNUP_CREDIT_MIN_PAISE = 1000          # Rs.10
SIGNUP_CREDIT_MAX_PAISE = 2000          # Rs.20
SIGNUP_CREDIT_KEY_FORMAT = "signup:{member_id}:{generation}"
SIGNUP_CREDIT_EXPIRY_DAYS = 90
SIGNUP_CREDIT_VESTS_WITH_FIRST_PAID_REFERRAL = True
SIGNUP_CREDIT_STANDALONE_WITHDRAWABLE = False
# Separate issuance cap on awards per month; charged to the main budget only
# when the credit crystallizes (at the first paid referral).
SIGNUP_CREDIT_MONTHLY_EXPOSURE_CAP_PAISE = 1_000_000   # Rs.10,000
SIGNUP_CREDIT_FEATURE_FLAG_DEFAULT = False

# ------------------------------------------------------- SHOP QR (flag OFF)
# Offline shops are admin-approved partners on the influencer track: same
# commission and achievement constants, same holds and fraud rules.
SHOP_REFERRAL_TRACK = "influencer"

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
MONTHLY_BUDGET_PAISE = 5_000_000    # Rs.50,000 per month (~600 paid referrals
                                    # at the worst-case Rs.81.33 cost),
                                    # reserved atomically in the credit txn
DAILY_MINT_CAP_PAISE = 500_000      # Rs.5,000 per UTC day, site-wide: stops a
                                    # fraud burst draining the month in a day.
                                    # Exhaustion HOLDS the queue (retry next
                                    # day), never blocks minting permanently.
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
# + crystallized signup credit aggregated) until a TDS process exists.
TDS_PAYOUT_PAUSE_PAISE_PER_FY = 1_200_000


# ------------------------------------------------------- PURE HELPERS
def _check_count(value, name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError("%s must be an int" % name)
    if value < 0:
        raise ValueError("%s must be >= 0" % name)
    return value


def commission_for(paid_count_before_sale: int, config_override: Optional[int] = None) -> int:
    """Flat commission in paise for one paid referral.

    ``paid_count_before_sale`` is validated but does not change the amount:
    the commission is flat at every level. ``config_override`` is the
    admin-configured amount, which may only LOWER the code amount and may
    not be negative; nothing may exceed COMMISSION_HARD_CAP_PAISE.
    """
    _check_count(paid_count_before_sale, "paid_count_before_sale")
    base = min(COMMISSION_PER_PAID_REFERRAL_PAISE, COMMISSION_HARD_CAP_PAISE)
    if config_override is None:
        return base
    if not isinstance(config_override, int) or isinstance(config_override, bool):
        raise TypeError("config_override must be an int")
    if config_override < 0:
        raise ValueError("config_override must be >= 0")
    return min(base, config_override)


def _achievement_amount(threshold: int, config_override: Optional[Dict[int, int]]) -> int:
    base = min(ACHIEVEMENTS_PAISE[threshold], ACHIEVEMENT_HARD_CAPS_PAISE[threshold])
    if config_override is None:
        return base
    # Config may only LOWER a known threshold, never raise, never add one.
    override = config_override.get(threshold)
    if override is None:
        return base
    if not isinstance(override, int) or isinstance(override, bool):
        raise TypeError("config_override amounts must be ints")
    if override < 0:
        raise ValueError("config_override amounts must be >= 0")
    return min(base, override)


def achievement_due(paid_count_after_sale: int,
                    config_override: Optional[Dict[int, int]] = None) -> int:
    """One-time achievement bonus in paise due at an exact threshold.

    Returns the achievement amount (clamped to that threshold's hard cap)
    when ``paid_count_after_sale`` is exactly one of the achievement
    thresholds, else 0.
    """
    n = _check_count(paid_count_after_sale, "paid_count_after_sale")
    if n not in ACHIEVEMENTS_PAISE:
        return 0
    return _achievement_amount(n, config_override)


def achievements_expected(paid_count: int) -> List[int]:
    """Thresholds a referrer should have live achievement rows for.

    Reconciliation invariant: live achievement rows per referrer ==
    achievements_expected(paid_count).
    """
    n = _check_count(paid_count, "paid_count")
    return [t for t in sorted(ACHIEVEMENTS_PAISE) if t <= n]


def total_bonus_for(paid_count: int) -> int:
    """Cumulative one-time achievement bonuses in paise up to a count."""
    return sum(ACHIEVEMENTS_PAISE[t] for t in achievements_expected(paid_count))


def total_earned_for(paid_count: int) -> int:
    """Gross rewards in paise for a paid-referral count (docs/tests only)."""
    n = _check_count(paid_count, "paid_count")
    return COMMISSION_PER_PAID_REFERRAL_PAISE * n + total_bonus_for(n)


def next_achievement(paid_count: int) -> Optional[Tuple[int, int]]:
    """(threshold, bonus_paise) of the next unhit achievement, else None.

    Drives the "x of N to your next Rs.B bonus" progress bar.
    """
    n = _check_count(paid_count, "paid_count")
    for t in sorted(ACHIEVEMENTS_PAISE):
        if t > n:
            return (t, ACHIEVEMENTS_PAISE[t])
    return None


def badge_for(paid_count: int) -> str:
    """Display badge name for a paid-referral count. No money attached."""
    n = _check_count(paid_count, "paid_count")
    name = LEVEL_BADGES[0][0]
    for badge, low, high in LEVEL_BADGES:
        if n >= low and (high is None or n <= high):
            name = badge
    return name


def signup_credit_amount(rand_int: int) -> int:
    """Clamp a CSPRNG draw to the signup-credit range, whole rupees.

    The draw itself (server-side CSPRNG, exactly once per verified person)
    lives in a later PR; this helper only enforces the bounds: the result is
    always within [SIGNUP_CREDIT_MIN_PAISE, SIGNUP_CREDIT_MAX_PAISE] and a
    whole-rupee multiple of 100 paise.
    """
    if not isinstance(rand_int, int) or isinstance(rand_int, bool):
        raise TypeError("rand_int must be an int")
    clamped = max(SIGNUP_CREDIT_MIN_PAISE, min(SIGNUP_CREDIT_MAX_PAISE, rand_int))
    return clamped - (clamped % 100)


def worst_case_lifetime_cost_paise(paid_count: int) -> int:
    """Worst-case reward cost of one referrer over their lifetime, in paise.

    Commission + one-time achievements + the maximum signup credit (the
    credit is drawn at most once per verified person and only crystallizes
    with a first paid referral). Zero before the first paid referral.
    """
    n = _check_count(paid_count, "paid_count")
    if n < 1:
        return 0
    return total_earned_for(n) + SIGNUP_CREDIT_MAX_PAISE
