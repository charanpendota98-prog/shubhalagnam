"""Proof for the Hindu-only field rule on the wire (FLT-05, data half).

Star, rasi, gothram and dosham belong to Hindu profiles only. The client already
refuses to draw them for a record that states another religion, but a client can
only be as right as the payload it is given: the rule has to hold before the
fields leave the server. So a search row and a single-profile payload for a
non-Hindu record must carry none of the four keys, a Hindu record must keep them,
and an owner must still see their own profile as they entered it.

A record that states no religion at all is treated as not Hindu, so the fields
never reach a page for a member whose religion is not stated as Hindu.

Run: pytest test_hindu_only_fields.py -q
"""

import pytest
from fastapi.testclient import TestClient

import main as app_main
from hardening import sign_token

# safe_user() emits gothram, star and rasi, and nothing else from the Hindu-only
# set. dosham is deliberately not here: it never appears in either payload for
# anybody, before or after this patch, so asserting that it "keeps" its value for
# a Hindu record would fail for a reason that has nothing to do with this rule.
# That is its own open item: the client's Manglik row reads profile.dosham, so it
# renders blank for every member today, and the profile form does collect it.
HINDU_ONLY = ("star", "rasi", "gothram")

# The same four values on every record, so a field that survives for a non-Hindu
# record cannot be mistaken for one that was never populated in the first place.
ASTRO = {"star": "Rohini", "rasi": "Vrishabha", "gothram": "Kasyapa", "dosham": "No"}

BASE = {
    "gender": "Female",
    "profile_for": "Bride",
    "age": 27,
    "marital_status": "Never married",
    "district": "Krishna",
    "state": "Andhra Pradesh",
    "caste": "TestCaste",
    "sub_caste": "TestSubCaste",
    "education": "B.Tech",
    "job": "Engineer",
    "company": "TestCo",
    "salary": "900000",
    "height": "5-4",
    "family_type": "Nuclear",
    "is_active": True,
    "is_approved": True,
    "status": "active",
    "is_banned": False,
}


def _record(tsap_id, religion, **extra):
    record = dict(BASE, tsap_id=tsap_id, full_name=f"Member {tsap_id}", **ASTRO, **extra)
    if religion is not None:
        record["religion"] = religion
    return record


HINDU = _record("MV000101", "Hindu")
MUSLIM = _record("MV000102", "Muslim")
UNSTATED = _record("MV000103", None)
VIEWER = _record("MV000900", "Hindu", gender="Male", profile_for="Groom")
RECORDS = {row["tsap_id"]: row for row in (HINDU, MUSLIM, UNSTATED, VIEWER)}


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(app_main, "dev_mode", lambda: False)
    monkeypatch.setattr(app_main, "_find_user", lambda tsap_id: dict(RECORDS.get(str(tsap_id).strip().upper(), {})) or None)
    monkeypatch.setattr(app_main, "_is_synthetic_profile", lambda user: False)
    monkeypatch.setattr(app_main, "DB_USERS", [dict(row) for row in RECORDS.values()])
    monkeypatch.setattr(app_main, "_is_approved_profile", lambda profile: True)
    monkeypatch.setattr(app_main, "_SEARCH_RL", {})
    # Ranking is not what this file proves: return every candidate so the test
    # exercises the projection the endpoint emits.
    monkeypatch.setattr(
        app_main.topmatch,
        "find_top_matches_v2",
        lambda user, profiles, limit=0: [
            {"profile": profile, "observations": [], "observations_te": [],
             "differences": [], "differences_te": [], "preferences": []}
            for profile in profiles
        ],
    )
    return TestClient(app_main.app)


def _auth(tsap_id):
    # sign_token() takes the member id itself; a dict here would sign the literal
    # string "{'tsap_id': ...}" and every request would authenticate as nobody.
    return {"X-Tsap-Token": sign_token(tsap_id)}


def _row(client, tsap_id):
    body = client.get("/api/search", headers=_auth("MV000900")).json()
    for row in body.get("results") or []:
        if str(row.get("tsap_id", "")).strip().upper() == tsap_id:
            return row
    raise AssertionError(f"{tsap_id} missing from the signed-in search rows")


def test_search_row_for_a_non_hindu_record_carries_no_hindu_only_field(client):
    for tsap_id in ("MV000102", "MV000103"):
        row = _row(client, tsap_id)
        leaked = [key for key in HINDU_ONLY if key in row]
        assert not leaked, f"{tsap_id} search row still carries {leaked}"


def test_search_row_for_a_hindu_record_keeps_them(client):
    row = _row(client, "MV000101")
    for key in HINDU_ONLY:
        assert row.get(key) == ASTRO[key], f"Hindu search row lost {key}: {row.get(key)!r}"


def test_profile_payload_for_a_non_hindu_record_carries_no_hindu_only_field(client):
    for tsap_id in ("MV000102", "MV000103"):
        r = client.get(f"/api/search/{tsap_id}", headers=_auth("MV000900"))
        assert r.status_code == 200
        profile = r.json().get("profile") or {}
        leaked = [key for key in HINDU_ONLY if key in profile]
        assert not leaked, f"{tsap_id} profile payload still carries {leaked}"
        for value in ASTRO.values():
            assert value not in r.text, f"{tsap_id} body still contains the value {value!r}"


def test_profile_payload_for_a_hindu_record_keeps_them(client):
    r = client.get("/api/search/MV000101", headers=_auth("MV000900"))
    assert r.status_code == 200
    profile = r.json().get("profile") or {}
    for key in HINDU_ONLY:
        assert profile.get(key) == ASTRO[key], f"Hindu profile payload lost {key}: {profile.get(key)!r}"


def test_owner_still_sees_their_own_profile_as_entered(client):
    """The strip is for other people's eyes. The owner of the MUSLIM record is the
    case that matters: everyone else loses those fields on this profile, and the
    owner must still see what they entered, or the edit form silently blanks it."""
    mine = client.get("/api/search/MV000102", headers=_auth("MV000102"))
    assert mine.status_code == 200
    profile = mine.json().get("profile") or {}
    for key in HINDU_ONLY:
        assert profile.get(key) == ASTRO[key], f"owner lost their own {key}"

    # Same record, a different member: the fields are gone.
    theirs = client.get("/api/search/MV000102", headers=_auth("MV000900"))
    other_view = theirs.json().get("profile") or {}
    for key in HINDU_ONLY:
        assert key not in other_view, f"another member still sees {key} on the Muslim record"


def _prose(body):
    parts = []
    for field in ("observations", "observations_te", "differences", "differences_te"):
        parts.extend(body.get(field) or [])
    for row in body.get("breakdown") or []:
        parts.append(str(row.get("note") or ""))
        parts.append(str(row.get("note_te") or ""))
    return " ".join(parts)


def test_a_non_hindu_pair_never_names_a_hindu_only_field_in_prose(client):
    """Stripping the structured fields is not enough: the engine used to put the
    star name into the observation text, in both languages, so the same fact
    reached the page through the second door."""
    r = client.get("/api/search/MV000102", headers=_auth("MV000900"))
    assert r.status_code == 200
    body = r.json()
    prose = _prose(body)
    for value in ASTRO.values():
        assert value not in prose, f"a non-Hindu pair still names {value!r} in an observation"
        assert value not in r.text, f"a non-Hindu pair still returns {value!r} somewhere in the body"
    # The rule is about those four fields, not about hiding the comparison:
    # the pair must still be told what the two profiles do have in common.
    assert body.get("observations"), "the non-Hindu pair lost every observation, not just the astrology"


def test_a_hindu_pair_still_names_the_birth_star(client):
    r = client.get("/api/search/MV000101", headers=_auth("MV000900"))
    assert r.status_code == 200
    body = r.json()
    assert ASTRO["star"] in _prose(body), "a Hindu pair lost the birth-star observation it should still show"


if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
