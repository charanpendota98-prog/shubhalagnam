"""Contact details in long free-text fields: one rule on registration and profile edit.

A phone number in About was rejected at registration, but the same number was
accepted in Expectations and accepted again through /api/profile/update, so the
rule could be bypassed in one edit. These tests pin the single detector and both
call sites, and pin that ordinary bio text still passes.

main is imported inside the fixture AFTER store isolation (see the module
docstring in test_photo_quality_gate_api.py): a module-level import would bind
main to this file's store before other suites isolate theirs.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import trust_signals as TS  # noqa: E402  (pure module; main is NOT imported at module level)


@pytest.fixture(scope="module")
def M():
    # Header-only harness: reads and writes contact fields with an X-Tsap-Token header, not a browser session.
    # Cookie sessions are on by default everywhere since 2026-12-17, so this
    # module states the mode it actually tests instead of inheriting it.
    os.environ["MEMBER_COOKIE_SESSIONS"] = "0"
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce",
                      OTP_DEV_MODE="true", WA_TEST_FAST="0")
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores
        isolate_test_stores("profile-contact-details")
    import main
    return main


@pytest.fixture(scope="module")
def client(M):
    from fastapi.testclient import TestClient
    return TestClient(M.app, raise_server_exceptions=False)


PHOTO = (Path(__file__).parent / "fixtures" / "nasa-astronaut.jpg").read_bytes()


def _form(phone: str, name: str, **extra):
    data = {
        "gender": "Bride", "full_name": name, "dob": "1998-01-15",
        "password": "isolated-test-only", "religion": "Hindu", "caste": "Reddy",
        "state": "TS", "district": "Hyderabad", "phone": phone,
        "family_type": "Nuclear",
        "height": "5'5\"",
        "marital_status": "Pelli Kaledu",
        "job": "Software Engineer",
        "salary": "5-10 Lakh",
        "photo_private": "true", "photo_consent_confirmed": "true",
        "consent_confirmed": "true",
    }
    data.update(extra)
    return data


def _register(client, phone, name, **extra):
    return client.post("/api/register", data=_form(phone, name, **extra),
                       files={"photo_file": ("portrait.jpg", PHOTO, "image/jpeg")})


# --- the detector itself -----------------------------------------------------

@pytest.mark.parametrize("text", [
    "Call me on 9876543210",
    "reach me 98765 43210",
    "number: 98765-43210",
    "+91 98765 43210",
    "mail me at priya@gmail.com",
    "write to priya at gmail dot com",
    "upi priya@okhdfcbank",
    "see https://example.invalid/priya",
])
def test_detector_finds_contact_details(text):
    assert TS.contact_details_in_text(text) is True


@pytest.mark.parametrize("text", [
    "",
    "   ",
    "Looking for a groom with a government job and good family values.",
    "Salary expectation above 12 lakhs per annum.",
    "Born 1990-1995, software engineer in Hyderabad.",
    "సాంప్రదాయ విలువలు గల కుటుంబం, సాఫ్ట్‌వేర్ ఉద్యోగం.",
    "We are a middle class family from Warangal.",
])
def test_detector_leaves_ordinary_text_alone(text):
    assert TS.contact_details_in_text(text) is False


# --- registration ------------------------------------------------------------

def test_registration_rejects_phone_in_expectations(client, M):
    before = len(M.DB_USERS)
    response = _register(client, "9944001001", "Expectations Phone Probe",
                         expectations="Looking for a kind partner. Call me on 98765 43210.")
    assert response.status_code == 400
    assert "Expectations" in str(response.json()["detail"])
    assert len(M.DB_USERS) == before
    assert not any(u.get("phone") == "9944001001" for u in M.DB_USERS)


def test_registration_rejects_email_in_expectations(client, M):
    before = len(M.DB_USERS)
    response = _register(client, "9944001002", "Expectations Email Probe",
                         expectations="Send biodata to priya at gmail dot com please.")
    assert response.status_code == 400
    assert len(M.DB_USERS) == before


def test_registration_still_rejects_phone_in_about(client, M):
    before = len(M.DB_USERS)
    response = _register(client, "9944001003", "About Phone Probe",
                         about_myself="I am a simple family oriented person from Hyderabad. "
                                      "Contact 9876500011 for details about me.")
    assert response.status_code == 400
    assert "About" in str(response.json()["detail"])
    assert len(M.DB_USERS) == before


def test_registration_accepts_clean_free_text(client, M):
    response = _register(client, "9944001004", "Clean Text Probe",
                         about_myself="I am a simple family oriented person from Hyderabad, "
                                      "working as a software engineer and looking for a life partner.",
                         expectations="Looking for a groom with a government job, good family "
                                      "values, and a salary above 12 lakhs per annum.")
    assert response.status_code == 200, response.text[:300]
    stored = M._find_user(response.json()["tsap_id"])
    assert stored is not None and "9876" not in str(stored.get("expectations"))


# --- profile edit ------------------------------------------------------------

def _member(client, M, phone, name):
    response = _register(client, phone, name,
                         about_myself="I am a simple family oriented person from Hyderabad "
                                      "looking for a life partner.")
    assert response.status_code == 200, response.text[:300]
    body = response.json()
    return body["tsap_id"], {"Authorization": f"Bearer {body['auth_token']}"}


def test_profile_edit_rejects_phone_in_about(client, M):
    tsap_id, headers = _member(client, M, "9944001005", "Edit About Probe")
    before = str(M._find_user(tsap_id).get("about_myself"))
    response = client.post("/api/profile/update", headers=headers, json={
        "tsap_id": tsap_id,
        "about_myself": "I am a simple family oriented person from Hyderabad. "
                        "Contact 9876500011 anytime for details.",
    })
    assert response.status_code == 400
    assert "About" in str(response.json().get("detail_en"))
    assert str(M._find_user(tsap_id).get("about_myself")) == before


def test_profile_edit_rejects_phone_in_expectations(client, M):
    tsap_id, headers = _member(client, M, "9944001006", "Edit Expectations Probe")
    response = client.post("/api/profile/update", headers=headers, json={
        "tsap_id": tsap_id,
        "expectations": "Looking for a kind partner. WhatsApp 9876500011",
    })
    assert response.status_code == 400
    assert "Expectations" in str(response.json().get("detail_en"))
    assert not M._find_user(tsap_id).get("expectations")


def test_profile_edit_accepts_clean_text(client, M):
    tsap_id, headers = _member(client, M, "9944001007", "Edit Clean Probe")
    response = client.post("/api/profile/update", headers=headers, json={
        "tsap_id": tsap_id,
        "about_myself": "I am a simple family oriented person from Hyderabad, working as a "
                        "software engineer and looking for a life partner.",
        "expectations": "Looking for a groom with a government job and good family values.",
    })
    assert response.status_code == 200, response.text[:300]
    stored = M._find_user(tsap_id)
    assert "government job" in str(stored.get("expectations"))
