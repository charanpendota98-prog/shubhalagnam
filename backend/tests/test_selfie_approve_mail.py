"""A verified selfie now tells the member, once per approval event.

The selfie side had the same asymmetry as the photo: rejection emailed, approval silent.
The body has to say what the badge MEANS and what it does not, because unlike a profile
photo there is nothing new to see on the profile afterwards.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

if "main" not in sys.modules:
    isolate_test_stores("selfie-approve-mail")
    os.environ.update({
        "APP_ENV": "test", "TSAP_AUTH_MODE": "enforce",
        "TSAP_AUTH_SECRET": "pytest-selfie-approve-" + "x" * 40,
        "ADMIN_KEY": "pytest-selfie-approve-admin-" + "x" * 40,
        "STAFF_KEY": "selfie-approve-staff-" + "x" * 40,
    })

from fastapi.testclient import TestClient  # noqa: E402

import hardening as H  # noqa: E402
import main as M  # noqa: E402
import email_channel  # noqa: E402
import selfie_approve_mail  # noqa: E402
from testutil_photos import TEST_PROFILE_PHOTO  # noqa: E402

CLIENT = TestClient(M.app)
ADMIN = {"x-admin-key": H.ADMIN_KEY}
SENT: list[dict] = []


@pytest.fixture(scope="module", autouse=True)
def _gate():
    M.check_photo_face = lambda data: {"ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
                                       "checks": {"face_eligibility": "one_face_detected",
                                                  "face_box": [1, 1, 10, 10]}}
    M.check_photo_text = lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}}
    H.RL_DISABLED = True

    def fake_send(to, subject, text):
        SENT.append({"to": to, "subject": subject, "text": text})
        return {"ok": True, "channel": "email", "detail": "resend_sent", "id": "test-id"}

    original = email_channel.send_email
    email_channel.send_email = fake_send
    yield
    email_channel.send_email = original


def _member(phone: str, email: str = "", verified: bool = False) -> dict:
    SENT.clear()
    data = {
        "gender": "Bride", "full_name": "Selfie Approve Probe", "dob": "1998-02-02",
        "age": "28", "height": "5'4\"", "marital_status": "Pelli Kaledu",
        "religion": "Hindu", "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "BTech", "job": "Teacher", "salary": "40k",
        "phone": phone, "password": "SelfieApprove123!",
        "consent_confirmed": "true", "photo_consent_confirmed": "true", "photo_private": "true",
    }
    if email:
        data["email"] = email
    r = CLIENT.post("/api/register", data=data,
                    files={"photo_file": ("profile.jpg", TEST_PROFILE_PHOTO, "image/jpeg")})
    assert r.status_code == 200, r.text
    SENT.clear()
    member = next(u for u in M.DB_USERS if str(u.get("phone")) == phone)
    if email and verified:
        member["email_verified"] = True
    member["selfie_url"] = "/photos/selfie-approve-%s.jpg" % phone[-4:]
    member["selfie_status"] = "pending"
    return member


def _approve(member: dict):
    return CLIENT.post("/api/admin/photos/review", headers=ADMIN, json={
        "tsap_id": member["tsap_id"], "kind": "selfie", "decision": "approved",
        "revision": M._photo_review_revision(member, "selfie")})


def test_a_verified_selfie_emails_what_the_badge_means():
    member = _member("9876520401", email="selfie401@example.com", verified=True)
    response = _approve(member)
    assert response.status_code == 200, response.text
    assert len(SENT) == 1, SENT
    text = SENT[0]["text"]
    assert SENT[0]["subject"] == selfie_approve_mail.approve_subject()
    assert "లైవ్ సెల్ఫీ సరిపోలిక" in text          # the badge name the member will see
    assert "గుర్తింపు (identity) తనిఖీ కాదు" in text  # and what it does NOT claim
    assert "https://manavivaha.in/verify#verify-selfie" in text
    assert "not an identity check" in text
    stored = next(u for u in M.DB_USERS if u["tsap_id"] == member["tsap_id"])
    assert stored["selfie_status"] == "approved"


def test_one_email_per_approval_event():
    member = _member("9876520402", email="selfie402@example.com", verified=True)
    assert _approve(member).status_code == 200
    assert len(SENT) == 1
    member["selfie_status"] = "pending"
    assert _approve(member).status_code == 200
    assert len(SENT) == 2, "two approval events, two emails"


def test_unverified_address_means_no_email_and_the_badge_still_lands():
    member = _member("9876520403", email="selfie403@example.com", verified=False)
    response = _approve(member)
    assert response.status_code == 200, response.text
    assert SENT == []
    stored = next(u for u in M.DB_USERS if u["tsap_id"] == member["tsap_id"])
    assert stored["selfie_status"] == "approved"
    assert stored["selfie_verified"] is True
