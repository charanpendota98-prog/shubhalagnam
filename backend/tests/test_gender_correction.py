"""Gender is the member's own record, and the member can correct it.

Found 2026-12-20: /api/profile/update ignored the gender field, so a member
stored with the wrong one had no way to fix it and no way to notice. A wrong
tap on a two-card registration control is not something the data can tell apart
from a real choice, so the member is the only one who can correct it - the
registration question is now unambiguous and the account form edits the value.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))


@pytest.fixture(scope="module")
def M():
    # Header tokens, so the assertions are about the route and not about CSRF.
    os.environ["MEMBER_COOKIE_SESSIONS"] = "0"
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce",
                      OTP_DEV_MODE="true", WA_TEST_FAST="0")
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores
        isolate_test_stores("gender-and-status")
    import main
    return main


@pytest.fixture(scope="module")
def client(M):
    from fastapi.testclient import TestClient
    return TestClient(M.app, raise_server_exceptions=False)


PHOTO = (Path(__file__).parent / "fixtures" / "nasa-astronaut.jpg").read_bytes()


def _register(client, phone, name, gender="Bride"):
    r = client.post("/api/register", data={
        "gender": gender, "full_name": name, "dob": "1995-01-15",
        "password": "isolated-test-only", "religion": "Hindu", "caste": "Reddy",
        "state": "TS", "district": "Hyderabad", "phone": phone,
        "photo_private": "true", "photo_consent_confirmed": "true", "consent_confirmed": "true",
    }, files={"photo_file": ("portrait.jpg", PHOTO, "image/jpeg")})
    assert r.status_code == 200, r.text
    body = r.json()
    return body["tsap_id"], r.headers.get("x-tsap-token") or body.get("auth_token") or ""


def _auth(token):
    return {"X-Tsap-Token": token, "Authorization": f"Bearer {token}"}


def test_a_member_can_correct_their_gender(client):
    tsap, token = _register(client, "9848770101", "Gender Correct Member")
    r = client.post("/api/profile/update", json={"tsap_id": tsap, "gender": "Groom"}, headers=_auth(token))
    assert r.status_code == 200, r.text
    me = client.get(f"/api/profile/{tsap}", headers=_auth(token))
    assert me.json()["profile"]["gender"] == "Groom"


def test_gender_is_normalised_and_junk_is_refused(client):
    tsap, token = _register(client, "9848770102", "Gender Junk Member")
    ok = client.post("/api/profile/update", json={"tsap_id": tsap, "gender": "male"}, headers=_auth(token))
    assert ok.status_code == 200, ok.text
    assert client.get(f"/api/profile/{tsap}", headers=_auth(token)).json()["profile"]["gender"] == "Groom"
    bad = client.post("/api/profile/update", json={"tsap_id": tsap, "gender": "unspecified"}, headers=_auth(token))
    assert bad.status_code == 400
    assert client.get(f"/api/profile/{tsap}", headers=_auth(token)).json()["profile"]["gender"] == "Groom"


def test_the_gender_correction_is_never_blocked_by_an_occupation(client):
    """The door has to open: a wrong gender is the defect, an empty job is a prompt."""
    tsap, token = _register(client, "9848770103", "Gender Occupation Member")
    client.post("/api/profile/update", json={"tsap_id": tsap, "job": "Housewife / Homemaker"}, headers=_auth(token))
    fixed = client.post("/api/profile/update", json={"tsap_id": tsap, "gender": "Groom"}, headers=_auth(token))
    assert fixed.status_code == 200, fixed.text
    body = fixed.json()
    assert body["profile"]["gender"] == "Groom"
    assert body["profile"]["job"] == "", body["profile"].get("job")
    assert "occupation" in body["message_en"].lower()
    assert "గృహిణి" in body["message_telugu"]
