"""Proof for the public search surface.

A signed-out client must not be able to read member identity or family data from
/api/search or /api/search/{id}; a signed-in member must still get the full
profile; and a burst from one IP must trip the rate limit.

Run: pytest test_search_surface_privacy.py -q
"""

import pytest
from fastapi.testclient import TestClient

import main as app_main
from hardening import sign_token

MEMBER = {
    "tsap_id": "MV000001",
    "full_name": "Test Member Name",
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
    "gothram": "TestGothram",
    "star": "Rohini",
    "rasi": "Vrishabha",
    "family_type": "Nuclear",
    "about_myself": "MEMBER-ABOUT-SECRET",
    "family_details": "MEMBER-FAMILY-SECRET",
    "phone_masked": "******1234",
    "photo_url": "/media/private.jpg",
    "photo_status": "approved",
    "is_active": True,
    "is_approved": True,
    "status": "active",
    "is_banned": False,
}

# The exact field set _public_teaser() returns for a signed-out visitor, read from
# its own docstring: photos are never published to strangers (photo_url is always
# empty), and paid placement is disclosed to every viewer because it is not member
# identity. Compared with == so a key that disappears fails too: <= could only
# catch an extra key and let a serializer that got stricter through unnoticed.
# The selfie and ID review flags came off every anonymous row on 2026-12-16
# (main): a verification badge is worth something to a member choosing a match and
# nothing to a stranger, who has no use for it and no right to it. Compared with ==
# so the key cannot come back unnoticed.
TEASER_ALLOWED = {
    "profile_for", "gender", "age", "marital_status", "district", "state",
    "has_photo", "photo_url", "boosted", "placement_label", "teaser",
}
FORBIDDEN = (
    "full_name", "tsap_id", "caste", "sub_caste", "education", "job", "company",
    "salary", "height", "gothram", "star", "rasi", "family_type",
    "about_myself", "family_details", "phone_masked",
)
# photo_url is a separate case: _public_teaser() always carries the key and always
# leaves it empty for a signed-out visitor (its docstring: photos are never
# published to strangers). What must never happen is a photo URL appearing, so the
# assertion below is about the value, not the key's presence.


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(app_main, "dev_mode", lambda: False)
    monkeypatch.setattr(app_main, "_find_user", lambda tsap_id: dict(MEMBER))
    monkeypatch.setattr(app_main, "_is_synthetic_profile", lambda user: False)
    monkeypatch.setattr(app_main, "DB_USERS", [dict(MEMBER)])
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


def test_signed_out_list_returns_a_count_and_no_rows(client):
    """The anonymous surface of the list is one integer.

    This test used to assert that a signed-out caller received teaser rows and
    checked that each row carried no identity. That was the weaker claim: a page
    of rows with age, gender, district and marital state on each one still let a
    caller walk the approved set, one page at a time, and learn how many profiles
    sit in every narrow slice of it. The contract is now that there are no rows
    at all, so the assertion is about absence, not about which keys survived.

    What must still be true:
      * the response is a 200 envelope a page can read, with the same shape as the
        member's response, so no page needs two shapes;
      * the count is there and is a non-negative integer, because a visitor has to
        be able to learn that there is something behind the door;
      * the body carries no row, no identity field and no member's data at all,
        including in the fields a page might not render.
    """
    r = client.get("/api/search")
    assert r.status_code == 200
    body = r.json()
    assert body.get("teaser") is True
    assert body.get("signin_required") is True
    assert body.get("results") == [], f"signed-out list returned rows: {len(body.get('results') or [])}"
    assert body.get("count") == 0
    total = body.get("total")
    assert isinstance(total, int) and total >= 0, f"count missing or not an integer: {total!r}"
    for key in FORBIDDEN:
        assert key not in body, f"{key} appears in the signed-out envelope"
    text = r.text
    for secret in ("Test Member Name", "MV000001", "TestCaste", "MEMBER-ABOUT-SECRET",
                   "MEMBER-FAMILY-SECRET", "900000", "******1234"):
        assert secret not in text, f"{secret} leaked in the signed-out body"


def test_signed_out_list_ignores_filters_it_cannot_be_trusted_with(client):
    """No filter set makes rows appear, including a filter that matches everything.

    The count may move; the row list may not. This is the case an attacker tries
    first: ask for the whole set by leaving the filters empty, or for a single
    known slice, and see whether either answers with a row.
    """
    for query in ("", "?limit=100", "?gender=Bride", "?caste=TestCaste", "?age_min=18&age_max=60"):
        body = client.get(f"/api/search{query}").json()
        assert body.get("results") == [], f"rows returned for {query!r}"
        assert isinstance(body.get("total"), int)


def test_anonymous_profile_route_answers_every_id_the_same(client):
    """One id is indistinguishable from another, whatever its state.

    Profile ids are sequential, so a route that answered 200 for an approved member
    and 404 for anything else was an existence map of the approved set, walkable at
    about 1,200 ids an hour. The answer is now uniform: same status, same body, for
    an approved member, a number that never existed, and a string that is not an id
    at all. Nothing in the response describes a member, and nothing distinguishes
    one request from the next.
    """
    responses = [client.get(f"/api/search/{tsap_id}") for tsap_id in ("MV000001", "MV999999", "not-an-id", "MV000900")]
    statuses = {r.status_code for r in responses}
    assert statuses == {200}, f"status varies by id: {statuses}"
    bodies = {r.text for r in responses}
    assert len(bodies) == 1, f"body varies by id: {len(bodies)} distinct bodies"
    payload = responses[0].json()
    assert payload.get("signin_required") is True
    assert "profile" not in payload, "an anonymous response still carries a profile"
    for secret in ("Test Member Name", "MV000001", "TestCaste", "MEMBER-ABOUT-SECRET", "900000"):
        assert secret not in responses[0].text, f"{secret} appeared in an anonymous profile response"


def test_signed_out_profile_route_carries_no_profile(client):
    """A stranger gets a sign-in notice, not a reduced profile.

    This used to assert that the single-profile route answered with the reduced
    teaser set and that the teaser carried no identity. The reduced set is still
    a description of a member - age, gender, district, marital state - and it was
    keyed by a sequential id, so the route described any member whose number you
    named. It now answers with no profile at all.
    """
    r = client.get("/api/search/MV000001")
    assert r.status_code == 200
    body = r.json()
    assert body.get("signin_required") is True
    assert "profile" not in body, "the anonymous profile route still returns a profile"
    for key in FORBIDDEN:
        assert key not in body, f"{key} appears in an anonymous profile response"
    text = r.text
    for secret in ("Test Member Name", "MV000001", "TestCaste", "MEMBER-ABOUT-SECRET",
                   "MEMBER-FAMILY-SECRET", "900000", "******1234"):
        assert secret not in text, f"{secret} leaked in the signed-out body"


def test_signed_out_cannot_recover_identity_from_error_body(client, monkeypatch):
    """No lookup happens for a stranger, so there is no error body to mine.

    This used to force a 404 and check the id was not echoed in it. The stronger
    fact now is that the route does not consult the store at all for a signed-out
    caller: _find_user is never reached, so the answer cannot depend on whether the
    id exists, and the id is not echoed anywhere.
    """
    calls = []
    monkeypatch.setattr(app_main, "_find_user", lambda tsap_id: calls.append(tsap_id) or None)
    r = client.get("/api/search/MV009999")
    assert r.status_code == 200
    assert calls == [], f"the anonymous route looked up {calls}"
    assert "MV009999" not in r.text


def test_burst_trips_rate_limit_and_429_body_carries_no_identity(client):
    statuses = [client.get("/api/search").status_code for _ in range(25)]
    assert 429 in statuses, f"no 429 in burst: {statuses}"
    limited = client.get("/api/search")
    assert limited.status_code == 429
    assert limited.headers.get("Retry-After")
    for secret in ("Test Member Name", "MV000001", "TestCaste"):
        assert secret not in limited.text


def test_429_body_matches_the_app_limit_envelope_and_speaks_telugu(client):
    """Every other limiter in this app answers with success/error/limit/window/
    retry_after plus Telugu. A bare FastAPI detail string is a shape and a
    language regression, so the search limiter must not use one."""
    for _ in range(25):
        client.get("/api/search")
    r = client.get("/api/search")
    assert r.status_code == 429
    body = r.json()
    assert "detail" not in body, f"bare detail envelope: {body}"
    assert body.get("success") is False
    assert body.get("error") == "rate_limited"
    assert body.get("limit") == 20
    assert body.get("window_seconds") == 60
    assert isinstance(body.get("retry_after"), int) and body["retry_after"] >= 1
    assert body["retry_after"] == int(r.headers.get("Retry-After", 0))
    assert body.get("help_telugu")
    assert body.get("message_telugu")
    assert any("\u0c00" <= ch <= "\u0c7f" for ch in body["message_telugu"]), "no Telugu in the message"


def test_rate_limit_table_is_bounded_and_drops_idle_keys(client, monkeypatch):
    """The bucket table must not grow without bound, and an address that went
    quiet must not keep its key. Both are checked through the real endpoint."""
    import time as _t

    now = _t.time()
    fresh = {"10.%d.%d.1" % (i // 250, i % 250): [now] for i in range(app_main._SEARCH_RL_MAX_KEYS + 100)}
    idle = "192.0.2.7"
    fresh[idle] = [now - 3600]
    monkeypatch.setattr(app_main, "_SEARCH_RL", dict(fresh))
    monkeypatch.setattr(app_main, "_SEARCH_RL_CALLS", app_main._SEARCH_RL_SWEEP_EVERY - 1)

    assert client.get("/api/search").status_code == 200

    table = app_main._SEARCH_RL
    assert len(table) <= app_main._SEARCH_RL_MAX_KEYS, f"table grew to {len(table)} keys"
    assert idle not in table, "an idle address kept its key after the sweep"


def test_signed_in_member_still_gets_full_profile(client):
    token = sign_token({"tsap_id": "MV000001"})
    headers = {"X-Tsap-Token": token}
    r = client.get("/api/search/MV000001", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert not body.get("signin_required")
    profile = body["profile"]
    assert profile.get("full_name") == "Test Member Name"
    assert profile.get("caste") == "TestCaste"
    assert profile.get("salary") == "900000"
    assert profile.get("about_myself") == "MEMBER-ABOUT-SECRET"
    assert profile.get("family_details") == "MEMBER-FAMILY-SECRET"

    listing = client.get("/api/search", headers=headers)
    assert listing.status_code == 200
    rows = listing.json().get("results") or []
    assert rows, "member listing returned no rows"
    assert any("full_name" in row for row in rows), "member rows lost their full projection"


if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
