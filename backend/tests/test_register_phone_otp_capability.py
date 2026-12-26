"""The register response carries the phone-OTP capability, from the same expression
/api/auth/capabilities returns.

Why it is in the response at all: the result screen showed the unverified chip only where
the member could act on it, and it got that answer from a second fetch. When that fetch
failed the chip was hidden, so a genuinely unverified member was told nothing. Carrying the
answer on the response the member is already waiting for removes the unknown state instead
of choosing a fallback for it.

The test that matters is the one that proves the route READS the policy: a hardcoded False
would pass a "the field exists" check and be wrong the day the policy changes.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

PORTRAIT = (Path(__file__).parent / "fixtures" / "nasa-astronaut.jpg").read_bytes()

_REG = {
    "gender": "Bride", "full_name": "Capability Flag Fixture", "dob": "1998-01-15",
    "password": "isolated-test-only", "religion": "Hindu", "caste": "Reddy",
    "state": "TS", "district": "Hyderabad", "photo_private": "false",
    "photo_consent_confirmed": "true", "consent_confirmed": "true",
}


@pytest.fixture(scope="module")
def M():
    os.environ["MEMBER_COOKIE_SESSIONS"] = "0"
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true")
    os.environ.pop("PHOTO_QUALITY_V2", None)
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores
        isolate_test_stores("register-phone-otp-capability")
    import main
    return main


def _face_ok():
    return {"ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
            "checks": {"face_eligibility": "one_face_detected", "face_count": 1}}


def _restore_stores(M, users_before, photos_before):
    for p in set(Path(M.PHOTO_MEDIA_DIR).glob("*")) - photos_before:
        p.unlink()
    M.DB_USERS[:] = users_before


def _register(M, monkeypatch, phone):
    from fastapi.testclient import TestClient
    monkeypatch.setattr(M, "check_photo_face", lambda data: _face_ok())
    c = TestClient(M.app)
    users_before = list(M.DB_USERS)
    photos_before = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    try:
        r = c.post("/api/register", data=dict(_REG, phone=phone),
                   files={"photo_file": ("fixture.jpg", PORTRAIT, "image/jpeg")})
        assert r.status_code == 200, r.text
        return r.json()
    finally:
        _restore_stores(M, users_before, photos_before)


def _patch_capability(M, monkeypatch, value):
    real = M.AUTH_POLICY.capabilities

    def fake(env):
        payload = dict(real(env))
        payload["phone_otp"] = value
        return payload

    monkeypatch.setattr(M.AUTH_POLICY, "capabilities", fake)


def test_response_carries_phone_otp_as_a_boolean(M, monkeypatch):
    body = _register(M, monkeypatch, "9911002985")
    assert isinstance(body.get("phone_otp"), bool)


def test_response_follows_the_policy_rather_than_a_constant(M, monkeypatch):
    """A hardcoded False passes an "exists" check and is wrong the day the policy flips."""
    _patch_capability(M, monkeypatch, True)
    body = _register(M, monkeypatch, "9911002986")
    assert body["phone_otp"] is True
    _patch_capability(M, monkeypatch, False)
    body2 = _register(M, monkeypatch, "9911002987")
    assert body2["phone_otp"] is False


def test_response_flag_agrees_with_the_capabilities_route(M, monkeypatch):
    """Same expression, so the two surfaces cannot disagree - the chip's whole premise."""
    from fastapi.testclient import TestClient
    _patch_capability(M, monkeypatch, True)
    body = _register(M, monkeypatch, "9911002988")
    route = TestClient(M.app).get("/api/auth/capabilities").json()
    assert body["phone_otp"] == route["phone_otp"] is True
