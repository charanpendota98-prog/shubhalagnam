"""Saving preferences merges: a body that carries one answer keeps the rest.

The registration success page asks one question - the age band - and posts only
that. Before this, save_partner_preferences REPLACED the whole preferences
object and filled every absent key from a default, so that one question would
have wiped a member's communities, districts, diet, notes, height and marital
choices, and would have written defaults over the rest for everyone.

Each test below pins one half of the contract:

  * absent key            -> stored value survives
  * absent key, nothing stored -> the default, not an empty record
  * present key, empty    -> the member's new answer (clearing still works)
  * present key, invalid  -> 400, exactly as before
  * stored value invalid  -> an unrelated save still succeeds (legacy safety)
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "enforce")
os.environ.setdefault("TSAP_AUTH_SECRET", "pytest-prefs-merge-" + "s" * 40)
os.environ.setdefault("ADMIN_KEY", "pytest-prefs-merge-" + "a" * 40)

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from fastapi.testclient import TestClient  # noqa: E402

import main as M  # noqa: E402

CLIENT = TestClient(M.app)


def _auth(tsap_id):
    return {"x-tsap-token": M.sign_token(tsap_id)}


def member(tsap_id="T1", **kw):
    base = {"tsap_id": tsap_id, "full_name": "Member " + tsap_id, "gender": "Bride",
            "religion": "Hindu", "age": 27, "caste": "Kamma", "district": "Hyderabad",
            "education": "B.Tech / B.E.", "marital_status": "Never Married",
            "is_approved": True, "is_active": True,
            "created_at": "2026-12-01T10:00:00"}
    base.update(kw)
    return base


def _install(users):
    M.DB_USERS[:] = users
    M.DB_BLOCKS.clear()
    if hasattr(M, "_reindex_users"):
        M._reindex_users()


def _save(payload):
    return CLIENT.post("/api/profile/preferences", json=payload, headers=_auth(payload["tsap_id"]))


FULL = {
    "age_min": 28,
    "age_max": 34,
    "castes": ["Kamma"],
    "districts": ["Guntur"],
    "diet": "Vegetarian",
    "notes": "prefers a Telugu household",
    "height_min": "5'2\"",
    "height_max": "5'9\"",
    "marital_statuses": ["Never Married"],
}


def _stored(tsap_id="T1"):
    return next(u for u in M.DB_USERS if u["tsap_id"] == tsap_id)["partner_preferences"]


def test_a_one_answer_save_keeps_every_other_choice():
    """The success-page card posts only the band. Everything else must survive."""
    _install([member()])
    assert _save({"tsap_id": "T1", **FULL}).status_code == 200

    response = _save({"tsap_id": "T1", "age_min": 27, "age_max": 33})

    assert response.status_code == 200, response.text
    prefs = _stored()
    assert (prefs["age_min"], prefs["age_max"]) == (27, 33)
    assert prefs["castes"] == ["Kamma"]
    assert prefs["districts"] == ["Guntur"]
    assert prefs["diet"] == "Vegetarian"
    assert prefs["notes"] == "prefers a Telugu household"
    assert (prefs["height_min"], prefs["height_max"]) == ("5'2\"", "5'9\"")
    assert prefs["marital_statuses"] == ["Never Married"]


def test_a_one_answer_save_on_an_empty_member_writes_defaults_not_emptiness():
    """Nothing stored: the absent keys get the defaults a full save would write."""
    _install([member()])

    response = _save({"tsap_id": "T1", "age_min": 29, "age_max": 35})

    assert response.status_code == 200, response.text
    prefs = _stored()
    assert (prefs["age_min"], prefs["age_max"]) == (29, 35)
    assert prefs["castes"] == []
    assert prefs["diet"] == "Any"
    assert prefs["marital_statuses"] == ["Never Married"]
    assert prefs["states"] == ["TS", "AP"]


def test_two_one_answer_saves_do_not_undo_each_other():
    """Tap the card twice with different questions: neither answer is lost."""
    _install([member()])
    assert _save({"tsap_id": "T1", "age_min": 26, "age_max": 32}).status_code == 200

    response = _save({"tsap_id": "T1", "diet": "Vegetarian"})

    assert response.status_code == 200, response.text
    prefs = _stored()
    assert (prefs["age_min"], prefs["age_max"]) == (26, 32)
    assert prefs["diet"] == "Vegetarian"


def test_a_present_empty_list_still_clears_the_choice():
    """Merge must not turn into 'cannot unset anything'."""
    _install([member()])
    assert _save({"tsap_id": "T1", **FULL}).status_code == 200

    response = _save({"tsap_id": "T1", "castes": []})

    assert response.status_code == 200, response.text
    assert _stored()["castes"] == []
    # ...and the band is untouched by a save that did not mention it.
    assert (_stored()["age_min"], _stored()["age_max"]) == (28, 34)


def test_a_present_age_is_still_validated():
    _install([member()])
    assert _save({"tsap_id": "T1", "age_min": 17, "age_max": 30}).status_code == 400
    assert _save({"tsap_id": "T1", "age_min": 40, "age_max": 30}).status_code == 400
    assert _save({"tsap_id": "T1", "age_min": "thirty", "age_max": 30}).status_code == 400


def test_a_stored_value_that_would_fail_validation_does_not_block_an_unrelated_save():
    """A legacy record must not make every later save fail."""
    _install([member(partner_preferences={"age_min": "old", "age_max": 34,
                                          "height_min": "tall", "castes": ["Kamma"]})])

    response = _save({"tsap_id": "T1", "diet": "Vegetarian"})

    assert response.status_code == 200, response.text
    prefs = _stored()
    assert prefs["diet"] == "Vegetarian"
    assert prefs["age_min"] == 18          # unusable stored bound falls back to the default
    assert prefs["age_max"] == 34          # usable stored bound is kept
    assert prefs["castes"] == ["Kamma"]


def test_the_band_records_whether_the_member_set_it():
    """The card needs to know whether to say the band was generated for them."""
    _install([member()])
    # A save that carries no bound leaves the flag alone: the band is not theirs.
    assert _save({"tsap_id": "T1", "diet": "Vegetarian"}).status_code == 200
    assert _stored()["age_confirmed"] is False
    # A save that carries a bound is the member's own answer.
    assert _save({"tsap_id": "T1", "age_min": 27, "age_max": 33}).status_code == 200
    assert _stored()["age_confirmed"] is True
    # ...and a later save that does not touch the band does not take it back.
    assert _save({"tsap_id": "T1", "diet": "Any"}).status_code == 200
    assert _stored()["age_confirmed"] is True
