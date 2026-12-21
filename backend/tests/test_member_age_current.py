"""A card and a filter must show the member's age today, not the age at registration.

The stored ``age`` is written at registration and on an explicit DOB edit and is
never recomputed, so a member who registered at 24 still reads 24 years later while
``dob`` says otherwise. Both the card and the age filters read that stored number,
so they agreed with each other and drifted from the truth together.

The fixture below is a member whose stored age is deliberately stale by six years.
Expectations are built from the date of birth, never from the function under test.
"""
import os
import sys
from datetime import date, timedelta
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


# 1. the shared reader: dob wins, the stored number is only a fallback
assert interest.member_age(stale_member()) == REAL_AGE, "the card still reads the stored age"
assert interest.member_age({"age": STALE_AGE}) == STALE_AGE, "a record with no dob lost its age"
assert interest.member_age({"dob": "", "age": STALE_AGE}) == STALE_AGE
assert interest.member_age({"dob": "not-a-date", "age": STALE_AGE}) == STALE_AGE
assert interest.member_age({}) == "\u2014", "a record with no age at all must stay blank"
print("1 ok member_age derives from dob and falls back to the stored value")

# 2. the card row every surface renders
row = interest.safe_user(stale_member())
assert row["age"] == REAL_AGE, "the card shows %r, not today's age %r" % (row["age"], REAL_AGE)
print("2 ok the card row carries today's age")

# 3. the age filter admits and rejects on today's age, not the stored one
def _filters(m, **over):
    u = stale_member(**over)
    import copy
    return copy.deepcopy(u)


# the filter is a closure inside advanced_search; exercise the same arithmetic the
# route uses by calling the route with a viewer whose band brackets REAL_AGE only.
# The route's own filter helper, not a copy of it: a test that reimplements the
# arithmetic cannot notice the route going back to the stored number.
_age_num = M._member_age_num

assert _age_num(stale_member()) == REAL_AGE, "the filter still reads the stored age"
assert 29 <= _age_num(stale_member()) <= 31, "a band around today's age must admit the member"
assert _age_num({"dob": _dob_for_age(REAL_AGE), "age": STALE_AGE}) == REAL_AGE
assert _age_num({"dob": "", "age": STALE_AGE}) == STALE_AGE, "a record with no dob changed"
assert _age_num({"age": ""}) == 0, "a blank age must still read as unknown, not as today"
print("3 ok the age filter's arithmetic uses today's age and keeps blank as unknown")
