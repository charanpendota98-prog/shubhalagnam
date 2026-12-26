"""A card and a filter must show the member's age today, not the age at registration.

The stored ``age`` is written at registration and on an explicit DOB edit and is
never recomputed, so a member who registered at 24 still reads 24 years later while
``dob`` says otherwise. Both the card and the age filters read that stored number,
so they agreed with each other and drifted from the truth together.

The fixture is a member whose stored age is deliberately stale by six years.
Expectations are built from the date of birth, never from the function under test.
"""
import os
import sys
from datetime import date
from pathlib import Path

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "enforce")
os.environ.setdefault("TSAP_AUTH_SECRET", "pytest-member-age-" + "s" * 40)
os.environ.setdefault("ADMIN_KEY", "pytest-member-age-" + "a" * 40)

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

import interest  # noqa: E402
import main as M  # noqa: E402

TODAY = date.today()
REAL_AGE = 30
STALE_AGE = 24


def _dob_for_age(age):
    return date(TODAY.year - age, TODAY.month, TODAY.day).isoformat()


def stale_member(**kw):
    base = {"tsap_id": "STALE01", "full_name": "Stale Member", "gender": "Groom",
            "religion": "Hindu", "caste": "Kamma", "district": "Hyderabad", "state": "TS",
            "marital_status": "Never Married", "height": "5.6", "education": "B.Tech",
            "job": "Engineer", "salary": "8L", "is_approved": True, "is_active": True,
            "dob": _dob_for_age(REAL_AGE), "age": STALE_AGE}
    base.update(kw)
    return base


def test_member_age_derives_from_dob():
    assert interest.member_age(stale_member()) == REAL_AGE, "the reader still returns the stored age"


def test_member_age_falls_back_to_the_stored_value():
    assert interest.member_age({"age": STALE_AGE}) == STALE_AGE, "a record with no dob lost its age"
    assert interest.member_age({"dob": "", "age": STALE_AGE}) == STALE_AGE
    assert interest.member_age({"dob": "not-a-date", "age": STALE_AGE}) == STALE_AGE


def test_member_age_is_blank_when_neither_is_set():
    assert interest.member_age({}) == "\u2014", "a record with no age at all must stay blank"


def test_card_row_carries_todays_age():
    row = interest.safe_user(stale_member())
    assert row["age"] == REAL_AGE, "the card shows %r, not today's age %r" % (row["age"], REAL_AGE)


def test_filter_reads_todays_age():
    age_num = M._member_age_num
    assert age_num(stale_member()) == REAL_AGE, "the filter still reads the stored age"
    assert 29 <= age_num(stale_member()) <= 31, "a band around today's age must admit the member"
    assert age_num({"dob": _dob_for_age(REAL_AGE), "age": STALE_AGE}) == REAL_AGE


def test_filter_keeps_blank_as_unknown():
    age_num = M._member_age_num
    assert age_num({"dob": "", "age": STALE_AGE}) == STALE_AGE, "a record with no dob changed"
    assert age_num({"age": ""}) == 0, "a blank age must still read as unknown, not as today"


def test_the_logged_out_teaser_card_shows_the_age_today():
    """The public teaser is a member-facing card: it must not publish the stored age.

    A signed-out visitor is shown age on the search teaser and on no other surface, so
    this is the one card where a stale registration age would reach someone who is not
    even a member.
    """
    import main

    stale = {"tsap_id": "MVAGE0001", "dob": "1999-01-15", "age": 24,
             "full_name": "Stale Record", "gender": "Bride", "photo_status": "approved"}
    expected = main.interest_rules.member_age(stale)
    assert expected != 24, "fixture is not stale; the test would prove nothing"
    assert main._public_teaser(stale)["age"] == expected


def test_a_record_without_a_usable_dob_keeps_its_stored_age_on_the_teaser():
    import main

    plain = {"tsap_id": "MVAGE0002", "age": 31, "full_name": "No Dob", "gender": "Groom"}
    assert main._public_teaser(plain)["age"] == 31


def test_safe_user_uses_empty_public_values_for_missing_biodata_fields():
    row = interest.safe_user({"tsap_id": "LEGACY-EMPTY-BIODATA"})
    for field in ("full_name", "age", "gender", "caste", "education", "job", "salary",
                  "height", "marital_status", "district"):
        assert row[field] == "", f"{field} must be empty, not a UI marker"
    assert "dob" not in row
