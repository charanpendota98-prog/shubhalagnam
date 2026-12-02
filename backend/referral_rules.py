"""
MANA VIVAHA — REFERRAL RULES v2.1 (constants only)
==================================================
Single source of truth for the referral-program rules locked in plan v2.1.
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

# ------------------------------------------------------------------ LADDER
# (level, name, min_paid_referrals, max_paid_referrals, commission_paise)
# Levels count PAID referrals only: distinct referred members with a captured,
# non-reversed qualifying payment. The sale that crosses a threshold pays at
# the OLD level (the level is computed from the ledger at credit time, before
# that sale is counted).
LEVELS: List[Tuple[int, str, int, Optional[int], int]] = [
    (1, "Starter", 0, 4, 5000),
    (2, "Rising", 5, 14, 5500),
    (3, "Pro", 15, 39, 6000),
    (4, "Elite", 40, 99, 6500),
    (5, "Legend", 100, None, 7000),
]

# Hard cap on commission per paid referral (Rs.70). This is a CODE CONSTANT:
# admin configuration may only LOWER amounts, never raise them, and any change
# applies from the next day forward — past ledger rows are never rewritten.
COMMISSION_HARD_CAP_PAISE = 7000

# ------------------------------------------------------- QUALIFYING SALES
# First qualifying consumer-plan payment per referred member only.
# Repeats, add-ons and non-consumer payments pay 0.
QUALIFYING_PLANS = frozenset({"S_99", "S_199", "S_299", "S_499"})
MIN_QUALIFYING_AMOUNT_PAISE = 9900  # Rs.99
ONE_COMMISSION_PER_REFERRED_MEMBER = True

# ------------------------------------------------------- WALLET TIMING
# Commission is visible instantly as PENDING (not withdrawable).
PENDING_TO_AVAILABLE_DAYS = 30      # after settlement (T+30)
HOLDBACK_PERCENT = 20               # 80% becomes AVAILABLE at T+30 ...
HOLDBACK_DAYS = 30                  # ... the 20% holdback releases 30 days later

# ------------------------------------------------------- WITHDRAWAL RULES
MIN_PAYOUT_PAISE = 5000             # Rs.50 minimum withdrawal
PAYOUT_FEE_ON_TOP = True            # fee shown and paid by the user on top;
                                    # balance must cover amount + fee
MIN_CLEARED_REFERRED_SALES_FOR_FIRST_WITHDRAWAL = 2
PAYOUT_MAX_PER_USER_PER_DAYS = 7    # one payout per user per 7 days
NEW_DESTINATION_COOLDOWN_HOURS = 72  # first payout to a new destination

# ------------------------------------------------------- BUDGET AND CAPS
MONTHLY_BUDGET_PAISE = 5_000_000    # Rs.50,000 per month, reserved atomically
                                    # in the credit transaction; exhausted =
                                    # no credit and no pending line
DAILY_QUALIFIED_CREDITS_PER_REFERRER = 5  # over this -> REVIEW, never auto-block

# ------------------------------------------------------- FRAUD / QUALITY
# If the refund rate over the last N qualified sales exceeds this rate, the
# referrer's level freezes and goes to review.
REFUND_RATE_FREEZE = 0.20
REFUND_RATE_WINDOW_SALES = 30

# ------------------------------------------------------- TAX STOP-LINE
# Pause payouts at Rs.12,000 per PAN per financial year until a TDS process
# exists. PAN is collected only then, encrypted, never in profile JSON.
TDS_PAYOUT_PAUSE_PAISE_PER_FY = 1_200_000


# ------------------------------------------------------- PURE HELPERS
def level_for(paid_count: int) -> int:
    """Return the level number for a paid-referral count (0+)."""
    if not isinstance(paid_count, int) or isinstance(paid_count, bool):
        raise TypeError("paid_count must be an int")
    if paid_count < 0:
        raise ValueError("paid_count must be >= 0")
    for number, _name, low, high, _amount in LEVELS:
        if paid_count >= low and (high is None or paid_count <= high):
            return number
    raise ValueError("no level configured for paid_count=%r" % (paid_count,))


def commission_for(level: int, configured_paise: Optional[int] = None) -> int:
    """Commission in paise for a level, never above COMMISSION_HARD_CAP_PAISE.

    ``configured_paise`` is the admin-configured amount for that level, which
    may only LOWER the code amount. A configured value above the level's code
    amount is ignored (config cannot raise), and nothing may exceed the hard
    cap.
    """
    for number, _name, _low, _high, amount in LEVELS:
        if number == level:
            base = min(amount, COMMISSION_HARD_CAP_PAISE)
            if configured_paise is None:
                return base
            if configured_paise < 0:
                raise ValueError("configured_paise must be >= 0")
            return min(base, configured_paise)
    raise ValueError("unknown level %r" % (level,))
