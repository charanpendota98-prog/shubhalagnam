"""An approval now reaches the member, once per approval event.

The asymmetry this closes: the site emailed a member when their photo was rejected and
never when it was approved, so the only email it ever sent about a photo decision was
bad news.

What must hold:
  * one email per APPROVAL EVENT - approve, un-approve, re-approve is two, a retried
    call for the same event is one;
  * no verified address means no email, and the approval still stands;
  * a provider failure never blocks or reverses an approval.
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
    isolate_test_stores("photo-approve-mail")
    os.environ.update({
        "APP_ENV": "test", "TSAP_AUTH_MODE": "enforce",
        "TSAP_AUTH_SECRET": "pytest-photo-approve-" + "x" * 40,
        "ADMIN_KEY": "pytest-photo-approve-admin-" + "x" * 40,
        "STAFF_KEY": "photo-approve-staff-" + "x" * 40,
    })

from fastapi.testclient import TestClient  # noqa: E402

import hardening as H  # noqa: E402
import main as M  # noqa: E402
import email_channel  # noqa: E402
import photo_approve_mail  # noqa: E402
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
        "gender": "Bride", "full_name": "Approve Mail Probe", "dob": "1998-02-02",
        "age": "28", "height": "5'4\"", "marital_status": "Pelli Kaledu",
        "religion": "Hindu", "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "BTech", "job": "Teacher", "salary": "40k",
        "phone": phone, "password": "ApproveMail123!",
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
    return member


def _row(tsap_id: str) -> dict:
    q = CLIENT.get("/api/admin/photos/pending", headers=ADMIN).json()["queue"]
    return next(i for i in q if i["tsap_id"] == tsap_id)


def _approve(member: dict):
    return CLIENT.post("/api/admin/photos/review", headers=ADMIN, json={
        "tsap_id": member["tsap_id"], "kind": "photo", "decision": "approved",
        "revision": M._photo_review_revision(member, "photo")})


def test_an_approval_emails_the_member_once():
    member = _member("9876520301", email="approve301@example.com", verified=True)
    _row(member["tsap_id"])
    response = _approve(member)
    assert response.status_code == 200, response.text
    assert len(SENT) == 1, SENT
    text = SENT[0]["text"]
    assert SENT[0]["subject"] == photo_approve_mail.approve_subject()
    assert "approve అయ్యింది" in text
    assert "https://manavivaha.in/me" in text and "https://manavivaha.in/en/me" in text
    body = response.json()
    assert body["approve_email"] == "resend_sent", body
    assert body["approve_email_to"] == "a***@example.com", body
    stored = next(u for u in M.DB_USERS if u["tsap_id"] == member["tsap_id"])
    assert stored["photo_status"] == "approved"


def test_each_approval_event_gets_one_email_and_a_retry_gets_none():
    member = _member("9876520302", email="approve302@example.com", verified=True)
    assert _approve(member).status_code == 200
    assert len(SENT) == 1
    # A retry of the same decision is refused by the revision guard, and sends nothing.
    again = _approve(member)
    assert again.status_code in (409, 200), again.text
    assert len(SENT) == 1, "a retry of the same approval must not email twice"
    # Un-approve, then approve again: that is a SECOND approval event and a second email.
    member["photo_status"] = "pending"
    assert _approve(member).status_code == 200
    assert len(SENT) == 2, SENT


def test_no_verified_address_means_no_email_and_the_approval_stands():
    member = _member("9876520303", email="approve303@example.com", verified=False)
    response = _approve(member)
    assert response.status_code == 200, response.text
    assert SENT == []
    stored = next(u for u in M.DB_USERS if u["tsap_id"] == member["tsap_id"])
    assert stored["photo_status"] == "approved", "the approval must not depend on the email"
    assert "not emailed" in response.json()["message_en"]


def test_a_failed_send_does_not_reverse_the_approval():
    member = _member("9876520304", email="approve304@example.com", verified=True)
    original = email_channel.send_email
    email_channel.send_email = lambda to, subject, text: {"ok": False, "detail": "resend_http:500"}
    try:
        response = _approve(member)
    finally:
        email_channel.send_email = original
    assert response.status_code == 200, response.text
    stored = next(u for u in M.DB_USERS if u["tsap_id"] == member["tsap_id"])
    assert stored["photo_status"] == "approved", "an approval must never be undone by an email failure"
    assert "could not be sent" in response.json()["message_en"]
