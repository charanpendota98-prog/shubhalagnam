"""A member-scoped route must not return rows that ignore the member's own filter.

GET /api/matches/{tsap_id} filtered on approval, blocks, self and its query
parameters, then handed the pool to the ranker. With the matching engine flag
off - production today - the ranker never reads `partner_preferences`, so a
member whose saved choices said 60-70 was shown a 27-year-old and had no way to
tell the filter had not been applied. The filter looked present and did nothing.

These tests pin the three outcomes that must stay distinct:

  * no saved preferences           -> the pool, by recency, and the response says so
  * saved preferences              -> the pool they admit, by recency, and says so
  * preferences that admit nobody  -> empty, with the excluding choice named
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "enforce")
os.environ.setdefault("TSAP_AUTH_SECRET", "pytest-route-prefs-" + "s" * 40)
os.environ.setdefault("ADMIN_KEY", "pytest-route-prefs-" + "a" * 40)

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from fastapi.testclient import TestClient  # noqa: E402

import main as M  # noqa: E402

CLIENT = TestClient(M.app)


def _auth(tsap_id):
    return {"x-tsap-token": M.sign_token(tsap_id)}


def bride(tsap_id, **kw):
    base = {"tsap_id": tsap_id, "full_name": "Member " + tsap_id, "gender": "Bride",
            "religion": "Hindu", "age": 27, "caste": "Kamma", "district": "Hyderabad",
            "education": "B.Tech / B.E.", "marital_status": "Never Married",
            "is_approved": True, "is_active": True,
            "created_at": "2026-12-01T10:00:00"}
    base.update(kw)
    return base


def groom(**kw):
    base = {"tsap_id": "ME", "full_name": "Viewer", "gender": "Groom", "religion": "Hindu",
            "age": 29, "caste": "Kamma", "district": "Hyderabad",
            "is_approved": True, "is_active": True,
            "created_at": "2026-11-01T10:00:00"}
    base.update(kw)
    return base


def _install(users):
    M.DB_USERS[:] = users
    M.DB_BLOCKS.clear()
    if hasattr(M, "_reindex_users"):
        M._reindex_users()


def test_saved_preferences_now_filter_the_route_with_the_engine_off(monkeypatch):
    monkeypatch.setenv("MANA_VIVAHA_MATCH_FIT_ENABLED", "0")
    me = groom(partner_preferences={"age_min": 60, "age_max": 70, "confirmed": ["age"],
                                    "must_have": []})
    _install([me, bride("B1", age=27)])
    body = CLIENT.get("/api/matches/ME", headers=_auth("ME")).json()
    assert body["matches"] == []
    assert body["total_found"] == 0
    assert body["preferences_applied"] is True
    assert body["ranking_basis"] == "saved_preferences_then_recency"


def test_a_member_with_no_saved_preferences_still_sees_the_pool(monkeypatch):
    monkeypatch.setenv("MANA_VIVAHA_MATCH_FIT_ENABLED", "0")
    _install([groom(), bride("B1"), bride("B2")])
    body = CLIENT.get("/api/matches/ME", headers=_auth("ME")).json()
    assert {row["tsap_id"] for row in body["matches"]} == {"B1", "B2"}
    # "No choices" and "choices that admit nobody" must not look the same.
    assert body["preferences_applied"] is False
    assert body["ranking_basis"] == "creation_time_descending"


def test_an_empty_list_is_empty_and_says_the_choices_were_applied(monkeypatch):
    """The filter excluded everyone, and the response says so rather than looking
    like a member who never set a preference. Naming WHICH choice did it needs
    match_fit.empty_state, which is not on this tree; that naming lands with the
    engine series, and until then the route does not guess a cause."""
    monkeypatch.setenv("MANA_VIVAHA_MATCH_FIT_ENABLED", "0")
    me = groom(partner_preferences={"castes": ["Reddy"], "caste_no_bar": False,
                                    "confirmed": ["castes"], "must_have": []})
    _install([me, bride("B1", caste="Kamma"), bride("B2", caste="Kamma")])
    body = CLIENT.get("/api/matches/ME", headers=_auth("ME")).json()
    assert body["matches"] == []
    assert body["preferences_applied"] is True
    assert body["ranking_basis"] == "saved_preferences_then_recency"


def test_query_parameters_still_narrow_on_top_of_saved_preferences(monkeypatch):
    monkeypatch.setenv("MANA_VIVAHA_MATCH_FIT_ENABLED", "0")
    me = groom(partner_preferences={"age_min": 24, "age_max": 32, "confirmed": ["age"],
                                    "must_have": []})
    _install([me, bride("B1", district="Hyderabad"), bride("B2", district="Warangal")])
    body = CLIENT.get("/api/matches/ME?district=Warangal", headers=_auth("ME")).json()
    assert {row["tsap_id"] for row in body["matches"]} == {"B2"}
    assert body["preferences_applied"] is True
