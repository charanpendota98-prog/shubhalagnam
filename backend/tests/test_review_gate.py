"""A profile is a draft until the core set is filled; only then can it be submitted."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import review_gate as RG  # noqa: E402


@pytest.fixture(scope="module")
def M():
    # Header-only harness: drives the review gate with an X-Tsap-Token header and asserts on JSON status codes.
    # Cookie sessions are on by default everywhere since 2026-12-17, so this
    # module states the mode it actually tests instead of inheriting it.
    os.environ["MEMBER_COOKIE_SESSIONS"] = "0"
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce",
                      OTP_DEV_MODE="true", WA_TEST_FAST="0")
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores
        isolate_test_stores("review-gate")
    import main
    return main


@pytest.fixture(scope="module")
def client(M):
    from fastapi.testclient import TestClient
    return TestClient(M.app, raise_server_exceptions=False)


PHOTO = (Path(__file__).parent / "fixtures" / "nasa-astronaut.jpg").read_bytes()
CORE = {
    "about_myself": "I am a simple family oriented person from Hyderabad looking for a life partner.",
    "expectations": "Looking for a groom with a government job and good family values.",
    "height": "5'4\"",
    "marital_status": "Pelli Kaledu",
    "education": "B.Tech",
    "job": "Software engineer",
    "family_type": "Middle Class",
}


def _register(client, phone, name):
    return client.post("/api/register", data={
        "gender": "Bride", "full_name": name, "dob": "1998-01-15",
        "password": "isolated-test-only", "religion": "Hindu", "caste": "Reddy",
        "state": "TS", "district": "Hyderabad", "phone": phone,
        "height": "5'5\"",
        "marital_status": "Pelli Kaledu",
        "photo_private": "true", "photo_consent_confirmed": "true", "consent_confirmed": "true",
    }, files={"photo_file": ("portrait.jpg", PHOTO, "image/jpeg")})


def test_missing_core_names_every_field():
    block = RG.state_block({})
    assert block["state"] == "draft" and block["can_submit"] is False
    assert {m["key"] for m in block["missing"]} == {f["key"] for f in RG.CORE_REVIEW_FIELDS}


def test_phone_verified_is_not_part_of_the_bar():
    assert "phone_verified" not in {f["key"] for f in RG.CORE_REVIEW_FIELDS}


def test_registration_creates_a_draft(client, M):
    r = _register(client, "9955001001", "Draft Probe")
    assert r.status_code == 200, r.text[:300]
    u = M._find_user(r.json()["tsap_id"])
    assert RG.review_state(u) == "draft"


def test_submit_is_refused_until_the_core_set_is_filled(client, M):
    r = _register(client, "9955001002", "Submit Probe")
    assert r.status_code == 200, r.text[:300]
    body = r.json()
    headers = {"Authorization": f"Bearer {body['auth_token']}"}
    refused = client.post(f"/api/profile/{body['tsap_id']}/submit-for-review", headers=headers)
    assert refused.status_code == 400
    detail = refused.json()["detail"]
    assert detail["reason"] == "PROFILE_INCOMPLETE"
    assert {m["key"] for m in detail["review"]["missing"]} >= {"about_myself", "expectations", "family_type"}

    filled = client.post("/api/profile/update", headers=headers,
                         json={"tsap_id": body["tsap_id"], **CORE})
    assert filled.status_code == 200, filled.text[:300]
    ok = client.post(f"/api/profile/{body['tsap_id']}/submit-for-review", headers=headers)
    assert ok.status_code == 200, ok.text[:300]
    assert ok.json()["review"]["state"] == "submitted"
    assert M._find_user(body["tsap_id"])["review_state"] == "submitted"


def test_quality_endpoint_reports_the_review_state(client, M):
    r = _register(client, "9955001003", "Quality Probe")
    body = r.json()
    headers = {"Authorization": f"Bearer {body['auth_token']}"}
    q = client.get(f"/api/profile/{body['tsap_id']}/quality", headers=headers)
    assert q.status_code == 200
    assert q.json()["review"]["state"] == "draft"
    assert q.json()["review"]["missing_count"] > 0


def test_block_carries_the_whole_core_set_not_only_the_missing():
    """A member blocked on one field must see that field, and the panel renders its
    preview from the same list, so the bar and the preview cannot disagree."""
    user = {k: "filled" for k in ("about_myself", "expectations", "height", "education",
                                  "job", "district", "family_type")}
    block = RG.state_block(user)
    assert block["missing_count"] == 1
    assert [m["key"] for m in block["missing"]] == ["marital_status"]
    assert {c["key"] for c in block["core"]} == {f["key"] for f in RG.CORE_REVIEW_FIELDS}
    assert any(c["key"] == "marital_status" and c["te"] and c["en"] for c in block["core"])
