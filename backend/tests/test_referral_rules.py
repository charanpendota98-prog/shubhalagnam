"""Tests for backend/referral_rules.py (plan v2.1 constants, no behavior change)."""
import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import referral_rules as rr


# ------------------------------------------------------------ level ladder
@pytest.mark.parametrize(
    "paid_count,expected",
    [
        (0, 1),
        (4, 1),
        (5, 2),
        (14, 2),
        (15, 3),
        (39, 3),
        (40, 4),
        (99, 4),
        (100, 5),
        (10_000, 5),
    ],
)
def test_level_for_boundaries(paid_count, expected):
    assert rr.level_for(paid_count) == expected


def test_level_for_rejects_negative_and_non_int():
    with pytest.raises(ValueError):
        rr.level_for(-1)
    with pytest.raises(TypeError):
        rr.level_for(1.5)
    with pytest.raises(TypeError):
        rr.level_for(True)


def test_levels_cover_every_count_without_gaps():
    for n in range(0, 200):
        assert rr.level_for(n) in {1, 2, 3, 4, 5}


# ------------------------------------------------------------ commission
def test_commission_for_each_level_matches_ladder():
    assert rr.commission_for(1) == 5000
    assert rr.commission_for(2) == 5500
    assert rr.commission_for(3) == 6000
    assert rr.commission_for(4) == 6500
    assert rr.commission_for(5) == 7000


def test_commission_never_exceeds_hard_cap():
    for level, _name, _lo, _hi, _amt in rr.LEVELS:
        assert rr.commission_for(level) <= rr.COMMISSION_HARD_CAP_PAISE
        # even if a raised config is passed in
        assert rr.commission_for(level, configured_paise=10_000_000) <= rr.COMMISSION_HARD_CAP_PAISE


def test_config_can_lower_but_not_raise():
    # lowering applies
    assert rr.commission_for(1, configured_paise=4000) == 4000
    assert rr.commission_for(5, configured_paise=6500) == 6500
    # raising above the level's code amount is ignored
    assert rr.commission_for(1, configured_paise=6000) == 5000
    assert rr.commission_for(5, configured_paise=9000) == 7000
    # zero is a valid lowering
    assert rr.commission_for(3, configured_paise=0) == 0


def test_commission_rejects_unknown_level_and_negative_config():
    with pytest.raises(ValueError):
        rr.commission_for(6)
    with pytest.raises(ValueError):
        rr.commission_for(1, configured_paise=-1)


# ------------------------------------------------------------ constants
def test_ladder_amounts_and_thresholds_locked():
    assert rr.LEVELS == [
        (1, "Starter", 0, 4, 5000),
        (2, "Rising", 5, 14, 5500),
        (3, "Pro", 15, 39, 6000),
        (4, "Elite", 40, 99, 6500),
        (5, "Legend", 100, None, 7000),
    ]
    assert rr.COMMISSION_HARD_CAP_PAISE == 7000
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
    assert rr.REFUND_RATE_WINDOW_SALES == 30
    assert rr.TDS_PAYOUT_PAUSE_PAISE_PER_FY == 1_200_000


def test_helpers_are_pure():
    # repeated calls return identical results and do not mutate module state
    snapshot = list(rr.LEVELS)
    for _ in range(3):
        assert rr.level_for(7) == rr.level_for(7)
        assert rr.commission_for(2, configured_paise=100) == rr.commission_for(2, configured_paise=100)
    assert rr.LEVELS == snapshot


def test_import_has_no_side_effects(tmp_path, monkeypatch):
    # Importing the module in a clean interpreter must not read or write any
    # file, so run it with the working directory swapped to an empty tmp dir
    # and assert nothing appears there.
    import subprocess

    code = "import sys; sys.path.insert(0, %r); import referral_rules" % str(
        Path(__file__).resolve().parent.parent
    )
    subprocess.run([sys.executable, "-c", code], cwd=tmp_path, check=True, timeout=60)
    assert list(tmp_path.iterdir()) == []


def test_module_reloads_cleanly():
    importlib.reload(rr)
    assert rr.commission_for(5) == 7000
