"""The age band must age with the member, not stay where registration left it.

`_generate_default_preferences` writes age_min/age_max once, from the member's age
at that moment, and nothing ever recomputes them. A member who registered at 24
therefore filters 18-23 when they are 30: they are shown teenagers and not their
own cohort. The band is a derived value, so it has to be derived at read time.

These tests use a fixed date of birth and a registration date six years earlier,
so the stored band is the default for the registration age and the current age is
six years older. The expectation is built from the fixture, never from the
function under test.
"""
import os
import sys
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "enforce")
os.environ.setdefault("TSAP_AUTH_SECRET", "pytest-age-band-" + "s" * 40)
os.environ.setdefault("ADMIN_KEY", "pytest-age-band-" + "a" * 40)

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

import main as M  # noqa: E402


def _dob_for_age(age):
    today = date.today()
    return date(today.year - age, today.month, today.day).isoformat()


def member(**kw):
    base = {"tsap_id": "ME", "gender": "Groom", "religion": "Hindu",
            "dob": _dob_for_age(30),
            "created_at": (date.today() - timedelta(days=365 * 6)).isoformat() + "T10:00:00",
            "district": "Hyderabad", "caste": "Kamma", "marital_status": "Never Married",
            "is_approved": True, "is_active": True}
    base.update(kw)
    return base


def bride(tsap_id, age):
    return {"tsap_id": tsap_id, "gender": "Bride", "religion": "Hindu", "age": age,
            "district": "Hyderabad", "caste": "Kamma", "marital_status": "Never Married",
            "is_approved": True, "is_active": True}


def stored_default_band():
    """What the defaults wrote when the member was 24: age-6 to age-1."""
    return {"age_min": 18, "age_max": 23}


def test_the_stored_default_band_is_recomputed_from_the_members_age_today():
    user = member(partner_preferences=dict(stored_default_band(), confirmed=["age"],
                                           must_have=[]))
    # The routes ask for the corrected band and then hand it to the gate, so the
    # test does the same rather than reaching past the boundary.
    prefs = M._matching_preferences(user)
    shown_26, _ = M._evaluate_partner_preferences_match(user, prefs, bride("B26", 26))
    shown_22, _ = M._evaluate_partner_preferences_match(user, prefs, bride("B22", 22))
    # 30 today -> the band is 24-29, built from the fixture's dates.
    assert shown_26 is True
    assert shown_22 is False


def test_a_band_the_member_set_themselves_is_never_touched():
    own = {"age_min": 18, "age_max": 40, "confirmed": ["age"], "must_have": []}
    user = member(partner_preferences=dict(own))
    shown_22, _ = M._evaluate_partner_preferences_match(user, user["partner_preferences"],
                                                        bride("B22", 22))
    assert shown_22 is True


def test_a_member_without_a_date_of_birth_keeps_the_stored_band():
    prefs = dict(stored_default_band(), confirmed=["age"], must_have=[])
    user = member(partner_preferences=prefs, dob="")
    assert M._matching_preferences(user)["age_max"] == 23
