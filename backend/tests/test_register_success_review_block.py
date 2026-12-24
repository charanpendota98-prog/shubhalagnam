"""The success screen gets the review gate's own list, not a second one.

A completed quick registration legitimately leaves most of the 8 core fields
empty. The screen that follows it has to say so - N of 8, and which fields - and
it must read the same list the submit gate uses, so a field the gate requires can
never be missing from the screen that explains it.
"""
from __future__ import annotations

import os
import random
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "scripts"))

# What a registration made the way the website form makes one still lacks. Height, marital
# status, family type, job and salary are gone from this set because the fixture now sends
# the five fields the form sends; a fixture that skipped them was testing a registration the
# form cannot produce.
QUICK_REGISTRATION_ABSENT = {"about_myself", "expectations", "education"}


def _photo(seed: int) -> bytes:
    import calibrate_photo_dup as corpus

    im, _ = corpus.portrait(seed)
    rnd = random.Random(seed)
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            n = rnd.randint(-45, 45)
            px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
    return corpus._encode(im, 90)


@pytest.fixture(scope="module")
def client():
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true",
                      MEMBER_COOKIE_SESSIONS="true")
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores

        isolate_test_stores("register-success-review-block")
    import main

    main.check_photo_face = lambda data: {"ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
                                          "checks": {"face_eligibility": "one_face_detected", "face_count": 1}}
    main.check_photo_text = lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}}
    from fastapi.testclient import TestClient

    import hardening

    hardening.RL_DISABLED = True
    return TestClient(main.app, raise_server_exceptions=False)


def test_a_quick_registration_reports_its_own_gaps(client):
    data = {"password": "isolated-test-only", "religion": "Hindu", "caste": "Reddy", "state": "TS",
            "district": "Hyderabad", "photo_private": "false", "photo_consent_confirmed": "true",
            "height": "5'5\"", "marital_status": "Pelli Kaledu",
            "family_type": "Nuclear", "job": "Software Engineer", "salary": "5-10 Lakh",
            "consent_confirmed": "true", "dob": "1996-05-20", "phone": "9848770001",
            "full_name": "Success Screen Fixture", "gender": "Bride"}
    r = client.post("/api/register", data=data,
                    files={"photo_file": ("f.jpg", _photo(801), "image/jpeg")})
    assert r.status_code == 200, r.text
    review = r.json().get("review")
    assert isinstance(review, dict), "the register response must carry the review block"
    assert review["state"] == "draft" and review["can_submit"] is False
    assert review["core_total"] == 8
    # 3, not 7: this fixture now sends the five fields the website form sends, so a
    # registration made the way a member makes one has three core gaps rather than seven.
    # The count still has to agree with the list it summarises.
    assert review["missing_count"] == len(review["missing"])
    assert review["missing_count"] == 3
    keys = {field["key"] for field in review["missing"]}
    assert keys == QUICK_REGISTRATION_ABSENT, keys
    # One list, two readers: the screen renders the same entries the gate enforces.
    assert [field["key"] for field in review["core"]] == [
        "about_myself", "expectations", "height", "marital_status",
        "education", "job", "district", "family_type"]
    assert all(field.get("te") and field.get("en") for field in review["core"])


def test_a_complete_registration_reports_nothing_missing(client):
    data = {"password": "isolated-test-only", "religion": "Hindu", "caste": "Reddy", "state": "TS",
            "district": "Hyderabad", "photo_private": "false", "photo_consent_confirmed": "true",
            "height": "5'5\"", "marital_status": "Pelli Kaledu",
            "family_type": "Nuclear", "job": "Software Engineer", "salary": "5-10 Lakh",
            "consent_confirmed": "true", "dob": "1996-05-20", "phone": "9848770002",
            "full_name": "Complete Screen Fixture", "gender": "Groom",
            "about_myself": "Family oriented, working in Hyderabad, likes music and travelling.", "expectations": "Kind, working partner.",
            "height": "5 ft 9 in", "marital_status": "Never Married", "education": "B.Tech",
            "job": "Software Engineer", "family_type": "Nuclear"}
    r = client.post("/api/register", data=data,
                    files={"photo_file": ("f.jpg", _photo(803), "image/jpeg")})
    assert r.status_code == 200, r.text
    review = r.json()["review"]
    assert review["missing_count"] == 0 and review["can_submit"] is True
    assert review["state"] == "draft", "completeness alone does not submit the profile"
