"""Register success-quota wiring at the API level: 12 successful registrations per IP per hour,
rejections do not consume it. Disposable fixture only; main is imported inside a fixture after
store isolation, and the process-wide limiter is replaced per test so no shared state leaks."""
from __future__ import annotations

import os
import sys
from collections import defaultdict
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

PORTRAIT = (Path(__file__).parent / "fixtures" / "nasa-astronaut.jpg").read_bytes()
_REG = {
    "gender": "Bride", "dob": "1998-01-15", "password": "isolated-test-only", "religion": "Hindu",
    "caste": "Reddy", "state": "TS", "district": "Hyderabad", "photo_private": "false",
    "photo_consent_confirmed": "true", "consent_confirmed": "true",
}


@pytest.fixture(scope="module")
def M():
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true")
    os.environ.pop("PHOTO_QUALITY_V2", None)
    os.environ.pop("PHOTO_DUP_GATE", None)
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores
        isolate_test_stores("register-quota-api")
    import main
    return main


@pytest.fixture
def api(M, monkeypatch):
    import hardening
    from fastapi.testclient import TestClient
    monkeypatch.setattr(hardening, "RL_DISABLED", False)
    monkeypatch.setattr(hardening, "dev_mode", lambda: False)
    monkeypatch.setattr(hardening, "_RL_BUCKETS", defaultdict(__import__("collections").deque))
    monkeypatch.setattr(M, "check_photo_face", lambda data: {
        "ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
        "checks": {"face_eligibility": "one_face_detected", "face_count": 1}})
    users_before = list(M.DB_USERS)
    photos_before = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    yield TestClient(M.app)
    for p in set(Path(M.PHOTO_MEDIA_DIR).glob("*")) - photos_before:
        p.unlink()
    M.DB_USERS[:] = users_before
    M._reindex_users()


def _name(i: int) -> str:
    return "Quota Fixture " + str(i).translate(str.maketrans("0123456789", "abcdefghij"))


def _register(c, i, consent="true"):
    data = dict(_REG, full_name=_name(i), phone=f"99110{i:05d}", consent_confirmed=consent)
    return c.post("/api/register", data=data, files={"photo_file": ("fixture.jpg", PORTRAIT, "image/jpeg")})


def test_13th_successful_registration_from_one_ip_is_429_with_no_side_effects(M, api):
    for i in range(12):
        r = _register(api, 3000 + i)
        assert r.status_code == 200, (i, r.text)
    users = list(M.DB_USERS)
    photos = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    r = _register(api, 3012)
    assert r.status_code == 429 and r.json()["detail"]["reason"] == "REGISTER_QUOTA"
    assert int(r.headers["Retry-After"]) > 0
    assert M.DB_USERS == users and set(Path(M.PHOTO_MEDIA_DIR).glob("*")) == photos


def test_rejected_registrations_do_not_consume_the_success_quota(M, api):
    for i in range(20):   # under the 40/hour attempt cap; every one is rejected for missing consent
        assert _register(api, 3100 + i, consent="false").status_code == 400
    for i in range(12):
        r = _register(api, 3200 + i)
        assert r.status_code == 200, (i, r.text)
    assert _register(api, 3299).status_code == 429


def test_attempt_cap_still_applies_to_rejections(M, api):
    codes = [_register(api, 3300 + i, consent="false").status_code for i in range(41)]
    assert codes[:40] == [400] * 40 and codes[40] == 429
