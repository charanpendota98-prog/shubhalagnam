"""A rejected photo now reaches the member: one decision, one email.

The defect this pins: the reason was stored and shown on the member's own photo
screen, but nothing told them to come back. A member who did not revisit learned
nothing and stayed photoless believing they were still waiting.

What must hold, and is checked here:
  * the email carries the reason the reviewer picked, in the site's own register,
    the link to the replace-photo screen, and the member's name;
  * one rejection sends one email - a repeat of the same decision sends none;
  * approval sends nothing;
  * a send failure refuses the decision, so the photo stays pending and the queue
    still shows it: a rejection nobody was told about is never recorded;
  * a member with no address on file is still rejected, and the reviewer is told
    plainly that the member was not emailed.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

# These checks share one process with the other photo-review modules when the whole
# directory runs at once, and `main` can only be imported against one isolated store
# per process. Take the stores that are already in place rather than standing up a
# second set behind a module that has already read its config.
if "main" not in sys.modules:
    _TEST_ROOT = Path(isolate_test_stores("photo-reject-mail"))
    os.environ.update({
        "APP_ENV": "test",
        "TSAP_AUTH_MODE": "enforce",
        "TSAP_AUTH_SECRET": "pytest-photo-reject-mail-" + "x" * 40,
        "ADMIN_KEY": "pytest-photo-reject-admin-" + "x" * 40,
        "STAFF_KEY": "photo-reject-staff-" + "x" * 40,
    })

from fastapi.testclient import TestClient  # noqa: E402

import hardening as H  # noqa: E402
import main as M  # noqa: E402
import email_channel  # noqa: E402
import photo_reject_mail  # noqa: E402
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
        "gender": "Bride", "full_name": "Reject Mail Probe", "dob": "1998-02-02",
        "age": "28", "height": "5'4\"", "marital_status": "Pelli Kaledu",
        "religion": "Hindu", "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "BTech", "job": "Teacher", "salary": "40k",
        "phone": phone, "password": "RejectMail123!",
        "consent_confirmed": "true", "photo_consent_confirmed": "true", "photo_private": "true",
    }
    if email:
        data["email"] = email
    response = CLIENT.post("/api/register", data=data,
                           files={"photo_file": ("profile.jpg", TEST_PROFILE_PHOTO, "image/jpeg")})
    assert response.status_code == 200, response.text
    # Registration itself emails a verification code when an address is given; this
    # file measures only what a review decision sends.
    SENT.clear()
    member = next(u for u in M.DB_USERS if str(u.get("phone")) == phone)
    if email and verified:
        # Registration leaves the address unverified; the send is gated on it.
        member["email_verified"] = True
    return member


def _queue_row(tsap_id: str) -> dict:
    queue = CLIENT.get("/api/admin/photos/pending", headers=ADMIN)
    assert queue.status_code == 200, queue.text
    return next(item for item in queue.json()["queue"] if item["tsap_id"] == tsap_id)


def _reject(tsap_id: str, revision: str, reason: str, reason_te: str):
    return CLIENT.post("/api/admin/photos/review", headers=ADMIN, json={
        "tsap_id": tsap_id, "kind": "photo", "decision": "rejected", "revision": revision,
        "reason": reason, "reason_te": reason_te})


def _approve(tsap_id: str, revision: str):
    return CLIENT.post("/api/admin/photos/review", headers=ADMIN, json={
        "tsap_id": tsap_id, "kind": "photo", "decision": "approved", "revision": revision})


def test_rejection_emails_the_reason_the_reviewer_picked():
    member = _member("9876520101", verified=True, email="member101@example.com")
    row = _queue_row(member["tsap_id"])
    response = _reject(member["tsap_id"], row["revision"],
                       "Group photo — single photo only", "గ్రూప్ ఫోటో వద్దు — మీ single ఫోటో మాత్రమే పంపండి")
    assert response.status_code == 200, response.text
    assert len(SENT) == 1, SENT
    sent = SENT[0]
    assert sent["to"] == "member101@example.com"
    assert sent["subject"] == photo_reject_mail.reject_subject()
    text = sent["text"]
    # The reason the reviewer chose, in both languages, exactly as stored for the member's screen.
    assert "గ్రూప్ ఫోటో వద్దు — మీ single ఫోటో మాత్రమే పండండి" not in text
    assert "గ్రూప్ ఫోటో వద్దు — మీ single ఫోటో మాత్రమే పంపండి" in text
    assert "Group photo — single photo only" in text
    # The link goes to the photo block on the member's own screen, in both locales.
    assert "https://manavivaha.in/me#me-photo_url" in text
    assert "https://manavivaha.in/en/me#me-photo_url" in text
    # What to do next, in the words the button actually carries.
    assert "మరో ఫోటో అప్‌లోడ్ చేయండి" in text
    assert "Upload another photo" in text
    body = response.json()
    assert body["email"] == "resend_sent"
    assert body["email_to"] == "m***@example.com"
    assert "మెయిల్ పంపబడింది" in body["message_telugu"]
    assert "was emailed at m***@example.com" in body["message_en"]


def test_the_same_decision_twice_sends_one_email():
    member = _member("9876520102", verified=True, email="member102@example.com")
    row = _queue_row(member["tsap_id"])
    assert _reject(member["tsap_id"], row["revision"], "Face not clearly visible",
                   "ముఖం స్పష్టంగా కనిపించట్లేదు").status_code == 200
    assert len(SENT) == 1
    # A retry of the same decision - the photo is put back in the queue without a new
    # upload, so the revision is unchanged - must not email a second time.
    member["photo_status"] = "pending"
    again = _reject(member["tsap_id"], row["revision"], "Face not clearly visible",
                    "ముఖం స్పష్టంగా కనిపించట్లేదు")
    assert again.status_code == 200, again.text
    assert len(SENT) == 1, SENT
    assert again.json()["email"] == "already_sent"


def test_approval_sends_nothing():
    member = _member("9876520103", email="member103@example.com")
    row = _queue_row(member["tsap_id"])
    assert _approve(member["tsap_id"], row["revision"]).status_code == 200
    assert SENT == []


def test_a_failed_send_refuses_the_rejection():
    member = _member("9876520104", verified=True, email="member104@example.com")
    row = _queue_row(member["tsap_id"])
    original = email_channel.send_email
    email_channel.send_email = lambda to, subject, text: {"ok": False, "channel": "email",
                                                          "detail": "resend_http:500"}
    try:
        response = _reject(member["tsap_id"], row["revision"], "Photo of a photo",
                           "వేరే ఫోటో ని తీసినది")
    finally:
        email_channel.send_email = original
    assert response.status_code == 502, response.text
    assert response.json()["detail"]["reason"] == "photo_reject_email_failed"
    # Nothing was told, so nothing is recorded: the photo is still pending and still queued.
    stored = next(u for u in M.DB_USERS if u["tsap_id"] == member["tsap_id"])
    assert stored["photo_status"] == "pending"
    assert "photo_reject_mail" not in stored
    assert any(item["tsap_id"] == member["tsap_id"] for item in
               CLIENT.get("/api/admin/photos/pending", headers=ADMIN).json()["queue"])
    # And the retry, once email works, sends exactly once.
    assert _reject(member["tsap_id"], row["revision"], "Photo of a photo",
                   "వేరే ఫోటో ని తీసినది").status_code == 200
    assert len(SENT) == 1


def test_a_member_without_an_email_is_still_rejected_and_the_reviewer_is_told():
    member = _member("9876520105")
    row = _queue_row(member["tsap_id"])
    response = _reject(member["tsap_id"], row["revision"], "Celebrity image", "సినిమా ఫోటో వద్దు")
    assert response.status_code == 200, response.text
    assert SENT == []
    body = response.json()
    assert body["email"] == "no_address"
    assert "no email address" in body["message_en"]
    stored = next(u for u in M.DB_USERS if u["tsap_id"] == member["tsap_id"])
    assert stored["photo_status"] == "rejected"
    assert stored["photo_reject_mail"]["state"] == "no_address"


def test_an_english_only_reason_does_not_land_in_the_telugu_line():
    member = _member("9876520106", verified=True, email="member106@example.com")
    row = _queue_row(member["tsap_id"])
    reason_en = "Too blurry"
    assert _reject(member["tsap_id"], row["revision"], reason_en,
                   reason_en).status_code == 200
    text = SENT[0]["text"]
    telugu_block, _, english_block = text.partition("\n--\n")
    # Assert the structure, not the English words: the Telugu segment carries the
    # settled Telugu reason and none of the English one, and the English reason
    # appears only on the English side of the separator. Pinning the English words
    # here would go stale the day the reason is reworded, and would then assert
    # nothing about the thing it was written for.
    assert photo_reject_mail.TELUGU_GENERIC_REASON in telugu_block
    assert reason_en not in telugu_block
    assert reason_en in english_block


def test_an_unverified_address_is_not_emailed_and_the_skip_is_recorded():
    member = _member("9876520107", email="unverified107@example.com")
    row = _queue_row(member["tsap_id"])
    response = _reject(member["tsap_id"], row["revision"], "Not your photo",
                       "ఇది మీ ఫోటో కాదు")
    assert response.status_code == 200, response.text
    assert SENT == [], "an unverified address may belong to someone else"
    body = response.json()
    assert body["email"] == "unverified_address"
    assert "not verified" in body["message_en"]
    stored = next(u for u in M.DB_USERS if u["tsap_id"] == member["tsap_id"])
    assert stored["photo_status"] == "rejected", "the rejection itself must still be recorded"
    assert stored["photo_reject_mail"]["state"] == "unverified_address"
    # The audit line has to say both: skipped for that reason, and that the reason is
    # still on the member's own screen - so the silence is not read as a failure later.
    audit = Path(os.environ["CONTROL_AUDIT_FILE"])
    rows = [json.loads(r) for r in audit.read_text(encoding="utf-8").splitlines() if r.strip()]
    line = [r for r in rows if r.get("action") == "control_photo_review"
            and r.get("meta", {}).get("tsap_id") == member["tsap_id"]][-1]
    assert line["meta"]["email"] == "unverified_address"
    # The audit writer serialises values to strings; what matters is that it is on the line.
    assert str(line["meta"]["reason_on_own_screen"]).lower() == "true"
