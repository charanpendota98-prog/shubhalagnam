"""The registration response does not tell a member they submitted when they did not.

Registration hard-sets review_state to draft (main.py register endpoint), and the
submit-for-review route is the only thing that changes it. The response used to say
"మీ ప్రొఫైల్ రివ్యూ కోసం పంపబడింది" - your profile has been sent for review - to every
member, which is the same false claim the success screen made, in the payload the
browser receives.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

_TEST_ROOT = Path(isolate_test_stores("register-message-truth"))
os.environ.update({
    "APP_ENV": "test",
    "TSAP_AUTH_MODE": "enforce",
    "TSAP_AUTH_SECRET": "pytest-register-message-secret-" + "x" * 40,
    "ADMIN_KEY": "pytest-register-message-admin-" + "x" * 40,
    "STAFF_KEY": "register-message-staff-" + "x" * 40,
})

from fastapi.testclient import TestClient  # noqa: E402

import hardening as H  # noqa: E402
import main as M  # noqa: E402
import review_gate  # noqa: E402
from testutil_photos import TEST_PROFILE_PHOTO  # noqa: E402

CLIENT = TestClient(M.app)
SENT = "పంపబడింది"      # "was sent"
NOT_SENT = "పంపలేదు"    # "has not sent"


@pytest.fixture(scope="module", autouse=True)
def _gate():
    M.check_photo_face = lambda data: {"ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
                                       "checks": {"face_eligibility": "one_face_detected", "face_box": [1, 1, 10, 10]}}
    M.check_photo_text = lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}}
    H.RL_DISABLED = True
    yield


def _register(phone: str) -> dict:
    response = CLIENT.post("/api/register", data={
        "gender": "Bride", "full_name": "Message Truth Probe", "dob": "1998-02-02",
        "age": "28", "height": "5'4\"", "marital_status": "Pelli Kaledu",
        "religion": "Hindu", "caste": "Reddy", "district": "Hyderabad", "state": "TS",
        "education": "BTech", "job": "Teacher", "salary": "40k",
        "phone": phone, "password": "MessageTruth123!",
        "email": f"message-truth-{phone}@example.invalid",
        "consent_confirmed": "true", "photo_consent_confirmed": "true", "photo_private": "true",
    }, files={"photo_file": ("profile.jpg", TEST_PROFILE_PHOTO, "image/jpeg")})
    assert response.status_code == 200, response.text
    return response.json()


def test_a_draft_registration_is_not_told_it_was_sent_for_review():
    body = _register("9876540001")
    message = body["message_telugu"]
    assert NOT_SENT in message
    assert SENT not in message, "the response still claims the profile was sent for review"
    assert body["review"]["state"] == "draft"
    # The same claim in list form: a draft profile is not waiting on a review.
    assert "Profile review (timing may vary)" not in body["next_steps"]



def test_the_review_line_returns_only_for_a_submitted_profile():
    assert M._next_steps_review_line({"review_state": "draft"}) == []
    complete = {field["key"]: "x" for field in review_gate.CORE_REVIEW_FIELDS}
    assert M._next_steps_review_line({**complete, "review_state": review_gate.SUBMITTED}) == ["Profile review (timing may vary)"]


def test_the_sent_wording_is_kept_for_a_profile_the_gate_calls_submitted():
    complete = {field["key"]: "x" for field in review_gate.CORE_REVIEW_FIELDS}
    complete["review_state"] = review_gate.SUBMITTED
    message = M._registration_message_te("TSAP-TEST", 3, "", complete)
    assert SENT in message
    assert NOT_SENT not in message
