"""A rejected selfie reaches the member too, and points at the selfie card on /verify.

The selfie has its own screen: /verify shows the reviewer's reason with a
"Verify with a live selfie" control directly under it. So the email has to send the
member there, and use the words that control carries, or they arrive hunting.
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
    isolate_test_stores("selfie-reject-mail")
    os.environ.update({
        "APP_ENV": "test", "TSAP_AUTH_MODE": "enforce",
        "TSAP_AUTH_SECRET": "pytest-selfie-reject-" + "x" * 40,
        "ADMIN_KEY": "pytest-selfie-reject-admin-" + "x" * 40,
        "STAFF_KEY": "selfie-reject-staff-" + "x" * 40,
    })

from fastapi.testclient import TestClient  # noqa: E402

import hardening as H  # noqa: E402
import main as M  # noqa: E402
import email_channel  # noqa: E402
import selfie_reject_mail  # noqa: E402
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
        return {"ok": True, "channel": "email", "detail": "resend_sent", "id": "test-provider-id"}

    original = email_channel.send_email
    email_channel.send_email = fake_send
    yield
    email_channel.send_email = original


def _member(phone: str, email: str = "", verified: bool = False) -> dict:
    SENT.clear()
    data = {
        "gender": "Bride", "full_name": "Selfie Mail Probe", "dob": "1998-02-02",
        "age": "28", "height": "5'4\"", "marital_status": "Pelli Kaledu",
        "religion": "Hindu", "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "BTech", "job": "Teacher", "salary": "40k",
        "phone": phone, "password": "SelfieMail123!",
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
    # A selfie waiting for review, as the upload path leaves it.
    member["selfie_url"] = "/photos/selfie-probe-%s.jpg" % phone[-4:]
    member["selfie_status"] = "pending"
    return member


def _revision(member: dict) -> str:
    return M._photo_review_revision(member, "selfie")


def _reject(member: dict, reason: str, reason_te: str):
    return CLIENT.post("/api/admin/photos/review", headers=ADMIN, json={
        "tsap_id": member["tsap_id"], "kind": "selfie", "decision": "rejected",
        "revision": _revision(member), "reason": reason, "reason_te": reason_te})


def test_rejected_selfie_emails_the_reason_and_points_at_the_selfie_card():
    member = _member("9876520201", email="selfie201@example.com", verified=True)
    response = _reject(member, "Selfie did not match the profile photo",
                       "సెల్ఫీ ప్రొఫైల్ ఫోటోతో సరిపోలలేదు")
    assert response.status_code == 200, response.text
    assert len(SENT) == 1, SENT
    text = SENT[0]["text"]
    assert SENT[0]["subject"] == selfie_reject_mail.reject_subject()
    assert "సెల్ఫీ ప్రొఫైల్ ఫోటోతో సరిపోలలేదు" in text
    assert "Selfie did not match the profile photo" in text
    # /verify, never /me, and on the card the member will actually see.
    assert "https://manavivaha.in/verify#verify-selfie" in text
    assert "https://manavivaha.in/en/verify#verify-selfie" in text
    assert "/me#me-photo_url" not in text
    # The words of the control they land on, so they recognise what they were told to press.
    assert "లైవ్ సెల్ఫీతో వెరిఫై చేయండి" in text
    assert "Verify with a live selfie" in text
    assert response.json()["email"] == "resend_sent"


def test_approved_selfie_sends_the_approval_email_and_not_a_rejection():
    # An approval is its own message (see test_selfie_approve_mail.py). What this pins
    # here is that the REJECTION copy never fires on an approval.
    member = _member("9876520202", email="selfie202@example.com", verified=True)
    response = CLIENT.post("/api/admin/photos/review", headers=ADMIN, json={
        "tsap_id": member["tsap_id"], "kind": "selfie", "decision": "approved",
        "revision": _revision(member)})
    assert response.status_code == 200, response.text
    assert len(SENT) == 1, SENT
    assert SENT[0]["subject"] != selfie_reject_mail.reject_subject()
    assert "not approved" not in SENT[0]["subject"]
    assert "సరిపోలింది" in SENT[0]["text"]  # the approval body, not the rejection one


def test_selfie_retry_sends_one_email():
    member = _member("9876520203", email="selfie203@example.com", verified=True)
    assert _reject(member, "Face not visible", "ముఖం కనిపించట్లేదు").status_code == 200
    assert len(SENT) == 1
    member["selfie_status"] = "pending"
    again = _reject(member, "Face not visible", "ముఖం కనిపించట్లేదు")
    assert again.status_code == 200, again.text
    assert len(SENT) == 1, SENT
    assert again.json()["email"] == "already_sent"
