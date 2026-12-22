"""The photo review response says what actually happens.

Rejecting a photo stores the reason for the member's own photo screen and, when the
account carries an email address, emails that reason to the member (the send itself
is pinned in tests/test_photo_reject_mail.py). The endpoint used to answer "user కి
reason వెళ్లింది" - the reason went to the user - which was not true, and staff
reading it would believe the member had been told.

The member below has no address on file, so the honest answer is that nothing was
sent and why. This pins that wording, so the claim cannot drift back into a lie in
either direction: not "sent" when it was not, and not silence when it was.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

_TEST_ROOT = Path(isolate_test_stores("photo-review-message"))
os.environ.update({
    "APP_ENV": "test",
    "TSAP_AUTH_MODE": "enforce",
    "TSAP_AUTH_SECRET": "pytest-photo-review-secret-" + "x" * 40,
    "ADMIN_KEY": "pytest-photo-review-admin-" + "x" * 40,
    "STAFF_KEY": "photo-review-staff-" + "x" * 40,
})

from fastapi.testclient import TestClient  # noqa: E402

import hardening as H  # noqa: E402
import main as M  # noqa: E402
from testutil_photos import TEST_PROFILE_PHOTO  # noqa: E402

CLIENT = TestClient(M.app)


@pytest.fixture(scope="module", autouse=True)
def _gate():
    M.check_photo_face = lambda data: {"ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
                                       "checks": {"face_eligibility": "one_face_detected", "face_box": [1, 1, 10, 10]}}
    M.check_photo_text = lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}}
    H.RL_DISABLED = True
    yield


def _registered_member() -> dict:
    response = CLIENT.post("/api/register", data={
        "gender": "Bride", "full_name": "Review Message Probe", "dob": "1998-02-02",
        "age": "28", "height": "5'4\"", "marital_status": "Pelli Kaledu",
        "religion": "Hindu", "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "BTech", "job": "Teacher", "salary": "40k",
        "phone": "9876520001", "password": "ReviewMessage123!",
        "consent_confirmed": "true", "photo_consent_confirmed": "true", "photo_private": "true",
    }, files={"photo_file": ("profile.jpg", TEST_PROFILE_PHOTO, "image/jpeg")})
    assert response.status_code == 200, response.text
    return next(u for u in M.DB_USERS if str(u.get("phone")) == "9876520001")


def test_rejection_response_does_not_claim_a_notification_was_sent():
    member = _registered_member()
    queue = CLIENT.get("/api/admin/photos/pending", headers={"x-admin-key": H.ADMIN_KEY})
    assert queue.status_code == 200, queue.text
    row = next(item for item in queue.json()["queue"] if item["tsap_id"] == member["tsap_id"])
    response = CLIENT.post("/api/admin/photos/review", headers={"x-admin-key": H.ADMIN_KEY},
                           json={"tsap_id": member["tsap_id"], "kind": "photo", "decision": "rejected",
                                 # A reason the reviewer typed, deliberately NOT the shipped
                                 # copy: a fixture that quotes the live sentence becomes a pin
                                 # on it the day that sentence is rewritten, and this test is
                                 # about the email promise, not about the wording.
                                 "revision": row["revision"], "reason": "Face not clear",
                                 "reason_te": "ముఖం స్పష్టంగా లేదు"})
    assert response.status_code == 200, response.text
    body = response.json()
    message = body["message_telugu"]
    assert "వెళ్లింది" not in message, "the response must not claim the reason was sent to the member"
    assert "మెయిల్ లేదు" in message, "it must say plainly that this account has no email address"
    assert "ఏమీ పంపలేదు" in message, "it must say plainly that nothing was sent"
    assert "సేవ్" in message, "it must say where the reason actually goes"
    assert "no email address" in body["message_en"].lower(), "the English answer must say it too"
    assert body["email"] == "no_address", "and the machine-readable field must agree"
    # The reason is stored for the member's own screen, which is what the message promises.
    stored = next(u for u in M.DB_USERS if u["tsap_id"] == member["tsap_id"])
    assert stored["photo_status"] == "rejected"
    assert stored["photo_reason_te"] == "ముఖం స్పష్టంగా లేదు"
