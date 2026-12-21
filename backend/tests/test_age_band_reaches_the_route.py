"""The route must filter on the member's age today, not on the band it stored.

The age-band fix lives in _matching_preferences and has its own tests. Those
tests would all stay green if a route stopped calling it - and every route
harness in this suite stubs the function, so a dropped call would be invisible
and members would silently go back to a frozen band.

So this test goes through the real app: no harness, no stub, the actual route,
the actual module state. If the call at the route disappears, this goes red.
"""
import os
import sys
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "enforce")
os.environ.setdefault("TSAP_AUTH_SECRET", "pytest-age-route-" + "s" * 40)
os.environ.setdefault("ADMIN_KEY", "pytest-age-route-" + "a" * 40)

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from fastapi.testclient import TestClient  # noqa: E402

import main as M  # noqa: E402

CLIENT = TestClient(M.app)


def _dob_for_age(age):
    today = date.today()
    return date(today.year - age, today.month, today.day).isoformat()


def member(tsap_id, **kw):
    base = {"tsap_id": tsap_id, "full_name": "Member " + tsap_id, "gender": "Bride",
            "religion": "Hindu", "age": 26, "district": "Hyderabad", "caste": "Kamma",
            "marital_status": "Never Married", "is_approved": True, "is_active": True,
            "created_at": "2026-12-01T10:00:00"}
    base.update(kw)
    return base


def viewer():
    """Registered at 24, 30 today: the stored band is the default for 24."""
    return {"tsap_id": "ME", "full_name": "Viewer", "gender": "Groom", "religion": "Hindu",
            "age": 24,                      # the stored number, frozen at registration
            "dob": _dob_for_age(30),        # the truth today
            "district": "Hyderabad", "caste": "Kamma", "marital_status": "Never Married",
            "is_approved": True, "is_active": True,
            "created_at": (date.today() - timedelta(days=365 * 6)).isoformat() + "T10:00:00",
            "partner_preferences": {"age_min": 18, "age_max": 23,
                                    "confirmed": ["age"], "must_have": []}}


def test_the_partner_preferred_route_filters_on_the_age_the_member_is_today():
    M.DB_USERS[:] = [viewer(), member("B26", age=26), member("B22", age=22)]
    M.DB_BLOCKS.clear()
    if hasattr(M, "_reindex_users"):
        M._reindex_users()

    res = CLIENT.get("/api/matches/partner-preferred?tsap_id=ME",
                     headers={"x-tsap-token": M.sign_token("ME")})
    assert res.status_code == 200, res.text
    shown = {row["tsap_id"] for row in res.json()["matches"]}

    # From the fixture: the member is 30 today, so the band is 24-29.
    assert "B26" in shown, "a 30-year-old must see their own cohort"
    assert "B22" not in shown, "the stored 18-23 band must not still be filtering"
