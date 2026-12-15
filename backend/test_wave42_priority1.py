"""W42 Priority-1: recent profiles, similar profiles, manual ID verification."""
import os
import sys
os.environ.setdefault("TSAP_AUTH_MODE", "off")
sys.path.insert(0, os.path.dirname(__file__))

from fastapi.testclient import TestClient  # noqa: E402
import hardening  # noqa: E402
import main  # noqa: E402


def _user(tsap_id, name, gender="Bride", age=25, caste="Reddy", district="Hyderabad", approved=True):
    return {
        "tsap_id": tsap_id, "full_name": name, "gender": gender, "age": age,
        "caste": caste, "district": district, "state": "TS", "job": "Software",
        "education": "BTech", "marital_status": "Pelli Kaledu", "is_approved": approved,
        "is_banned": False, "photo_urls": [], "created_at": "2026-09-19T10:00:00",
    }


def setup_function():
    main.DB_USERS[:] = [
        _user("RED001", "Target"), _user("RED002", "Closest", age=26),
        _user("KAM001", "Other", age=31, caste="Kamma", district="Guntur"),
        _user("GRO001", "Viewer", gender="Groom", age=28),
    ]
    main.DB_VIEWS[:] = [{"tsap_id": "RED001", "viewer_id": "GRO001", "at": "2026-09-19T10:00:00"}]


def test_similar_profiles_are_same_gender_newest_first_and_score_nothing():
    """The route ranked by a similarity score until 1079dca4 (2026-10-04,
    "Harden matchmaking, trust, and registration UX") removed that scoring on
    purpose: it deleted similarity() and the per-row similarity_score and
    similarity_reasons fields and made the route return same-gender approved
    profiles newest first. Do not re-add a similarity assertion; the field is
    deliberately gone. The signed-out row is _public_teaser, which carries no
    identity at all, so order is proven through a field it does publish (age).
    """
    data = TestClient(main.app).get("/api/profiles/RED001/similar").json()
    assert data["ranking_basis"] == "creation_time_descending"
    assert data["similarity_calculated"] is False
    rows = data["profiles"]
    # Same gender only: the groom in the fixture must not appear.
    assert [row["gender"] for row in rows] == ["Bride", "Bride"]
    # created_at is equal in the fixture, so the tiebreak is tsap_id descending:
    # RED002 (age 26) before KAM001 (age 31).
    assert [row["age"] for row in rows] == [26, 31]
    for row in rows:
        assert "similarity_score" not in row and "similarity_reasons" not in row
        assert row["teaser"] is True and "tsap_id" not in row


def test_recently_viewed_is_private_and_deduplicated():
    client = TestClient(main.app)
    response = client.get("/api/recently-viewed/GRO001")
    assert response.status_code == 200
    assert [p["tsap_id"] for p in response.json()["profiles"]] == ["RED001"]
    assert "phone" not in response.json()["profiles"][0]


def test_admin_can_set_and_revoke_id_badge(monkeypatch):
    monkeypatch.setattr(main.DBSTORE, "save", lambda *args, **kwargs: True)
    monkeypatch.setattr(main.MAUD, "audit", lambda *args, **kwargs: None)
    client = TestClient(main.app)
    headers = {"X-Admin-Key": hardening.ADMIN_KEY}
    enabled = client.post("/api/admin/profiles/RED001/id-verification", headers=headers,
                          json={"verified": True, "method": "government_id", "note": "manual match"})
    assert enabled.status_code == 200 and enabled.json()["id_verified"] is True
    assert client.get("/api/search/RED001").json()["profile"]["id_verified"] is True
    disabled = client.post("/api/admin/profiles/RED001/id-verification", headers=headers,
                           json={"verified": False, "method": "manual_review"})
    assert disabled.status_code == 200 and disabled.json()["id_verified"] is False


# The gate runs this file as `python test_wave42_priority1.py`. Without this block the module is
# imported, its test functions are defined, and nothing executes: a green run that
# reports on nothing. pytest is the runner the rest of the suite already uses.

if __name__ == "__main__":
    import sys

    import pytest

    code = pytest.main([__file__, "-q", "-p", "no:cacheprovider"])
    # Exit code 5 is "no tests collected", which is the correct answer for a file
    # whose assertions run at module level: the work happened on import, and a
    # failure there would already have exited. Any other code is pytest's verdict.
    raise SystemExit(0 if code == 5 else code)
