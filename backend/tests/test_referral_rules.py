"""Tests for backend/referral_rules.py (plan v2.2 constants, no behavior change)."""
import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import referral_rules as rr


# ------------------------------------------------------------ commission (flat)
def test_commission_is_flat_5000_for_every_count():
    for n in range(0, 1001):
        assert rr.commission_for(n) == 5000


def test_commission_never_exceeds_hard_cap():
    assert rr.COMMISSION_PER_PAID_REFERRAL_PAISE <= rr.COMMISSION_HARD_CAP_PAISE
    for n in (0, 1, 5, 100, 1000):
        assert rr.commission_for(n) <= rr.COMMISSION_HARD_CAP_PAISE
        assert rr.commission_for(n, config_override=10_000_000) <= rr.COMMISSION_HARD_CAP_PAISE


def test_commission_override_can_lower_but_not_raise():
    assert rr.commission_for(0, config_override=4000) == 4000
    assert rr.commission_for(7, config_override=0) == 0
    assert rr.commission_for(7, config_override=9000) == 5000  # raise ignored


def test_commission_rejects_bad_input():
    with pytest.raises(ValueError):
        rr.commission_for(-1)
    with pytest.raises(TypeError):
        rr.commission_for(1.5)
    with pytest.raises(TypeError):
        rr.commission_for(True)
    with pytest.raises(ValueError):
        rr.commission_for(0, config_override=-1)
    with pytest.raises(TypeError):
        rr.commission_for(0, config_override="5000")


# ------------------------------------------------------------ milestone bonus
@pytest.mark.parametrize(
    "count,expected",
    [
        (0, 0), (1, 0), (2, 0), (3, 0), (4, 0),
        (5, 10000),
        (6, 0), (7, 0), (8, 0), (9, 0),
        (10, 10000), (11, 0), (15, 10000),
        (99, 0), (100, 10000),
    ],
)
def test_milestone_bonus_due(count, expected):
    assert rr.milestone_bonus_due(count) == expected


def test_milestone_bonus_never_exceeds_cap():
    assert rr.MILESTONE_BONUS_PAISE <= rr.MILESTONE_BONUS_HARD_CAP_PAISE
    for n in range(5, 505, 5):
        assert rr.milestone_bonus_due(n) <= rr.MILESTONE_BONUS_HARD_CAP_PAISE
        assert rr.milestone_bonus_due(n, config_override=10_000_000) <= rr.MILESTONE_BONUS_HARD_CAP_PAISE


def test_milestone_bonus_override_can_lower_but_not_raise():
    assert rr.milestone_bonus_due(5, config_override=5000) == 5000
    assert rr.milestone_bonus_due(10, config_override=25000) == 10000
    with pytest.raises(ValueError):
        rr.milestone_bonus_due(5, config_override=-1)


def test_milestone_bonus_rejects_bad_input():
    with pytest.raises(ValueError):
        rr.milestone_bonus_due(-5)
    with pytest.raises(TypeError):
        rr.milestone_bonus_due(5.0)


# ------------------------------------------------------------ bonuses_expected
def test_bonuses_expected_counts_live_rows():
    assert rr.bonuses_expected(0) == 0
    assert rr.bonuses_expected(4) == 0
    assert rr.bonuses_expected(5) == 1
    assert rr.bonuses_expected(9) == 1
    assert rr.bonuses_expected(10) == 2
    assert rr.bonuses_expected(15) == 3
    assert rr.bonuses_expected(100) == 20
    with pytest.raises(ValueError):
        rr.bonuses_expected(-1)


def test_bonus_key_format_has_generation():
    # generation segment means a re-earned bonus after reversal never collides
    key = rr.BONUS_KEY_FORMAT.format(referrer="TSAP1", N=10, generation=2)
    assert key == "bonus:TSAP1:10:2"
    assert "{generation}" in rr.BONUS_KEY_FORMAT


# ------------------------------------------------------------ totals and margin
def test_total_earned_for_checkpoints():
    assert rr.total_earned_for(0) == 0
    assert rr.total_earned_for(4) == 20000
    assert rr.total_earned_for(5) == 35000
    assert rr.total_earned_for(10) == 70000
    assert rr.total_earned_for(15) == 105000
    assert rr.total_earned_for(20) == 140000
    assert rr.total_earned_for(100) == 700000


def test_effective_cost_invariant_at_checkpoints():
    for k in range(1, 201):
        assert rr.total_earned_for(5 * k) == rr.EFFECTIVE_COST_PER_PAID_REFERRAL_PAISE * 5 * k


def test_margin_never_negative_before_fees():
    for k in range(1, 201):
        assert rr.total_earned_for(5 * k) < rr.NET_REVENUE_PER_S99_PAISE * 5 * k


# ------------------------------------------------------------ badges (display only)
@pytest.mark.parametrize(
    "count,expected",
    [
        (0, "Starter"), (4, "Starter"),
        (5, "Rising"), (14, "Rising"),
        (15, "Pro"), (39, "Pro"),
        (40, "Elite"), (99, "Elite"),
        (100, "Legend"), (10_000, "Legend"),
    ],
)
def test_badge_boundaries(count, expected):
    assert rr.badge_for(count) == expected


def test_badge_rejects_bad_input():
    with pytest.raises(ValueError):
        rr.badge_for(-1)
    with pytest.raises(TypeError):
        rr.badge_for("5")


# ------------------------------------------------------------ constants locked
def test_constants_locked():
    assert rr.COMMISSION_PER_PAID_REFERRAL_PAISE == 5000
    assert rr.COMMISSION_HARD_CAP_PAISE == 5000
    assert rr.MILESTONE_BLOCK_SIZE == 5
    assert rr.MILESTONE_BONUS_PAISE == 10000
    assert rr.MILESTONE_BONUS_HARD_CAP_PAISE == 10000
    assert rr.EFFECTIVE_COST_PER_PAID_REFERRAL_PAISE == 7000
    assert rr.NET_REVENUE_PER_S99_PAISE == 8160
    assert rr.LEVEL_BADGES == [
        ("Starter", 0, 4), ("Rising", 5, 14), ("Pro", 15, 39),
        ("Elite", 40, 99), ("Legend", 100, None),
    ]
    assert rr.QUALIFYING_PLANS == frozenset({"S_99", "S_199", "S_299", "S_499"})
    assert rr.MIN_QUALIFYING_AMOUNT_PAISE == 9900
    assert rr.ONE_COMMISSION_PER_REFERRED_MEMBER is True
    assert rr.PENDING_TO_AVAILABLE_DAYS == 30
    assert rr.HOLDBACK_PERCENT == 20
    assert rr.HOLDBACK_DAYS == 30
    assert rr.MIN_PAYOUT_PAISE == 5000
    assert rr.PAYOUT_FEE_ON_TOP is True
    assert rr.MIN_CLEARED_REFERRED_SALES_FOR_FIRST_WITHDRAWAL == 2
    assert rr.PAYOUT_MAX_PER_USER_PER_DAYS == 7
    assert rr.NEW_DESTINATION_COOLDOWN_HOURS == 72
    assert rr.MONTHLY_BUDGET_PAISE == 5_000_000
    assert rr.DAILY_QUALIFIED_CREDITS_PER_REFERRER == 5
    assert rr.REFUND_RATE_FREEZE == 0.20
    assert rr.LAST_N_SALES == 30
    assert rr.EARLY_COHORT_SALES == 10
    assert rr.EARLY_COHORT_REFUND_REVIEW_COUNT == 2
    assert rr.TDS_PAYOUT_PAUSE_PAISE_PER_FY == 1_200_000


def test_helpers_are_pure():
    for _ in range(3):
        assert rr.commission_for(9) == rr.commission_for(9)
        assert rr.milestone_bonus_due(10) == rr.milestone_bonus_due(10)
        assert rr.badge_for(40) == rr.badge_for(40)
        assert rr.total_earned_for(15) == rr.total_earned_for(15)


def test_import_has_no_side_effects(tmp_path):
    import subprocess

    code = "import sys; sys.path.insert(0, %r); import referral_rules" % str(
        Path(__file__).resolve().parent.parent
    )
    subprocess.run([sys.executable, "-c", code], cwd=tmp_path, check=True, timeout=60)
    assert list(tmp_path.iterdir()) == []


def test_module_reloads_cleanly():
    importlib.reload(rr)
    assert rr.commission_for(0) == 5000
    assert rr.milestone_bonus_due(5) == 10000
