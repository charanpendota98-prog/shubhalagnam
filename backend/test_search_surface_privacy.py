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
# The selfie and ID review flags came off every anonymous row on 2026-12-17: a
# verification badge is worth something to a member choosing a match and nothing
# to a stranger, who has no use for it and no right to it. Members keep both on
# the signed-in row.
TEASER_ALLOWED = {
    "profile_for", "gender", "age", "marital_status", "district", "state",
    "has_photo", "photo_url", "boosted", "has_voice",
    # The voice note's opt-in state, added 2026-12-21 with the session rule for member
    # media: an anonymous visitor is told there is something to hear once they sign in,
    # and the URL itself is only served to a signed-in member.
    "placement_label", "teaser",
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


GROOM = {
    "tsap_id": "MV000002",
    "full_name": "Groom Member Name",
    "gender": "Male",
    "profile_for": "Groom",
    "age": 30,
    "marital_status": "Never married",
    "district": "Krishna",
    "state": "Andhra Pradesh",
    "caste": "TestCaste",
    "sub_caste": "TestSubCaste",
    "education": "B.Tech",
    "job": "Engineer",
    "company": "TestCo",
    "salary": "900000",
    "height": "5-10",
    "about_myself": "GROOM-ABOUT",
    "family_details": "GROOM-FAMILY",
    "phone_masked": "******5678",
    "photo_url": "/media/groom.jpg",
    "photo_status": "approved",
    "status": "approved",
    "is_approved": True,
}


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(app_main, "dev_mode", lambda: False)
    monkeypatch.setattr(app_main, "_find_user", lambda tsap_id: dict(GROOM) if tsap_id == "MV000002" else dict(MEMBER))
    monkeypatch.setattr(app_main, "_is_synthetic_profile", lambda user: False)
    monkeypatch.setattr(app_main, "DB_USERS", [dict(MEMBER), dict(GROOM)])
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


def test_signed_out_list_returns_teaser_rows_only(client):
    r = client.get("/api/search")
    assert r.status_code == 200
    body = r.json()
    assert body.get("teaser") is True
    assert body.get("signin_required") is True
    assert body.get("results"), "expected at least one teaser row"
    for row in body["results"]:
        assert set(row) == TEASER_ALLOWED, f"unexpected keys: {set(row) ^ TEASER_ALLOWED}"
        for key in FORBIDDEN:
            assert key not in row
        assert not row.get("photo_url"), "a signed-out row carried a photo URL"


def test_signed_out_profile_returns_teaser_without_identity(client):
    r = client.get("/api/search/MV000001")
    assert r.status_code == 200
    body = r.json()
    assert body.get("signin_required") is True
    profile = body["profile"]
    assert set(profile) == TEASER_ALLOWED, f"unexpected keys: {set(profile) ^ TEASER_ALLOWED}"
    text = r.text
    for secret in ("Test Member Name", "MV000001", "TestCaste", "MEMBER-ABOUT-SECRET",
                   "MEMBER-FAMILY-SECRET", "900000", "******1234"):
        assert secret not in text, f"{secret} leaked in the signed-out body"


def test_signed_out_cannot_recover_identity_from_error_body(client, monkeypatch):
    monkeypatch.setattr(app_main, "_find_user", lambda tsap_id: None)
    r = client.get("/api/search/MV009999")
    assert r.status_code == 404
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


# ---------------------------------------------------------------------------
# The search route's gender default. A member browses the side they registered
# for, so a signed-in Bride gets Grooms without setting a filter; a member who
# sets a side explicitly gets that side, including their own.
# ---------------------------------------------------------------------------


def test_a_bride_with_no_gender_filter_is_shown_grooms(client):
    headers = {"X-Tsap-Token": sign_token({"tsap_id": "MV000001"})}
    body = client.get("/api/search", headers=headers).json()
    assert body["filters"]["gender"] == "Groom", body["filters"]
    ids = [row.get("tsap_id") for row in body.get("results") or []]
    assert "MV000002" in ids, f"the bride was shown no groom: {ids}"


def test_the_default_is_stated_in_an_empty_list_rather_than_silently_zero(client, monkeypatch):
    """A member whose side has nobody must be able to tell that from a failed read.

    The page's own empty state owns the copy; what the route must not do is answer an
    indistinguishable zero. The signals asserted here are the ones the route actually
    carries: the applied side in filters, a count of zero, and a message that says so.
    """
    monkeypatch.setattr(app_main, "DB_USERS", [dict(MEMBER)])   # the bride has no groom
    headers = {"X-Tsap-Token": sign_token({"tsap_id": "MV000001"})}
    body = client.get("/api/search", headers=headers).json()
    assert body["filters"]["gender"] == "Groom", body["filters"]
    assert body["total"] == 0 and not body.get("results"), body
    message = str(body.get("message_telugu") or "")
    assert "0 profiles" in message, f"an empty list with nothing that says it is empty: {message!r}"


def test_an_explicit_side_overrides_the_default(client):
    """The default must never override a member who says which side they want."""
    headers = {"X-Tsap-Token": sign_token({"tsap_id": "MV000001"})}
    body = client.get("/api/search", params={"gender": "any"}, headers=headers).json()
    assert body["filters"]["gender"] in (None, "", "Any"), body["filters"]
    ids = [row.get("tsap_id") for row in body.get("results") or []]
    assert "MV000001" in ids, f"gender=any did not return the member's own side: {ids}"
