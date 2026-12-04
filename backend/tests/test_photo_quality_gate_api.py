"""PHOTO_QUALITY_V2 gate behaviour at the main.py level. Flag default OFF.

Covers: off/shadow/enforce modes of _photo_quality_gate, and that an
enforce-mode rejection at the register API never creates a profile or
stores a photo (same invariant as the photo_face rejection test).
Disposable images and stores only.
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("photo-quality-gate-api")
os.environ.update(
    {
        "APP_ENV": "test",
        "ENV": "test",
        "TSAP_AUTH_MODE": "enforce",
        "OTP_DEV_MODE": "true",
        "TSAP_AUTH_SECRET": "pytest-quality-gate-secret-" + "x" * 40,
    }
)
os.environ.pop("PHOTO_QUALITY_V2", None)

from fastapi.testclient import TestClient  # noqa: E402

import main as M  # noqa: E402
import photo_quality as Q  # noqa: E402

PORTRAIT = (Path(__file__).parent / "fixtures" / "nasa-astronaut.jpg").read_bytes()

_REG = {
    "gender": "Bride",
    "full_name": "Quality Gate Fixture",
    "dob": "1998-01-15",
    "password": "isolated-test-only",
    "religion": "Hindu",
    "caste": "Reddy",
    "state": "TS",
    "district": "Hyderabad",
    "photo_private": "false",
    "photo_consent_confirmed": "true",
    "consent_confirmed": "true",
}


def _ok():
    return {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {"face_sharp": 321.0}}


def _bad(reason="FACE_BLURRY"):
    en, te = Q._MSG[reason]
    return {"ok": False, "reason": reason, "en": en, "te": te, "checks": {"face_sharp": 3.0}}


def _patch_face_ok(monkeypatch):
    """Bypass the YuNet child process: the gate tests must reach _photo_quality_gate."""
    monkeypatch.setattr(M, "check_photo_face", lambda data: {
        "ok": True, "reason": "FACE_ELIGIBLE",
        "en": "One face detected; staff review is still required.",
        "te": "\u0c12\u0c15 \u0c2e\u0c41\u0c16\u0c02 \u0c17\u0c41\u0c30\u0c4d\u0c24\u0c3f\u0c02\u0c1a\u0c2c\u0c21\u0c3f\u0c02\u0c26\u0c3f.",
        "checks": {"face_eligibility": "one_face_detected", "face_count": 1},
    })


def _patch_quality(monkeypatch, verdict):
    calls = []

    def fake(data):
        calls.append(data)
        return verdict

    monkeypatch.setattr(Q, "face_box_ok", fake)
    monkeypatch.setattr(Q, "face_sharpness", fake)
    return calls


def test_gate_off_by_default_never_calls_quality(monkeypatch):
    monkeypatch.delenv("PHOTO_QUALITY_V2", raising=False)
    calls = _patch_quality(monkeypatch, _bad())
    checks = {}
    asyncio.run(M._photo_quality_gate(b"img", checks))
    assert calls == [] and checks == {}


def test_gate_unrecognised_value_is_off(monkeypatch):
    monkeypatch.setenv("PHOTO_QUALITY_V2", "yes-please")
    calls = _patch_quality(monkeypatch, _bad())
    checks = {}
    asyncio.run(M._photo_quality_gate(b"img", checks))
    assert calls == [] and checks == {}


def test_gate_shadow_records_but_never_rejects(monkeypatch):
    monkeypatch.setenv("PHOTO_QUALITY_V2", "shadow")
    calls = _patch_quality(monkeypatch, _bad())
    checks = {}
    asyncio.run(M._photo_quality_gate(b"img", checks))
    assert len(calls) == 2
    assert checks["quality_mode"] == "shadow" and checks["face_sharp"] == 3.0


def test_gate_enforce_rejects_blurry_422(monkeypatch):
    monkeypatch.setenv("PHOTO_QUALITY_V2", "enforce")
    _patch_quality(monkeypatch, _bad())
    with pytest.raises(M.HTTPException) as ei:
        asyncio.run(M._photo_quality_gate(b"img", {}))
    assert ei.value.status_code == 422 and ei.value.detail["reason"] == "FACE_BLURRY"
    assert ei.value.detail["en"] and ei.value.detail["te"]


def test_gate_enforce_unavailable_is_503_not_a_photo_claim(monkeypatch):
    monkeypatch.setenv("PHOTO_QUALITY_V2", "enforce")
    _patch_quality(monkeypatch, _bad("FACE_CHECK_UNAVAILABLE"))
    with pytest.raises(M.HTTPException) as ei:
        asyncio.run(M._photo_quality_gate(b"img", {}))
    assert ei.value.status_code == 503 and ei.value.detail["reason"] == "FACE_CHECK_UNAVAILABLE"
    assert "form is still here" in ei.value.detail["en"].lower()


def test_gate_enforce_ok_records_checks(monkeypatch):
    monkeypatch.setenv("PHOTO_QUALITY_V2", "enforce")
    _patch_quality(monkeypatch, _ok())
    checks = {}
    asyncio.run(M._photo_quality_gate(b"img", checks))
    assert checks["face_sharp"] == 321.0


def test_api_enforce_rejection_never_creates_profile_or_stores_photo(monkeypatch):
    monkeypatch.setenv("PHOTO_QUALITY_V2", "enforce")
    _patch_face_ok(monkeypatch)
    _patch_quality(monkeypatch, _bad("FACE_TOO_SMALL"))
    c = TestClient(M.app)
    before = list(M.DB_USERS)
    data = dict(_REG, phone="9911001997")
    r = c.post("/api/register", data=data, files={"photo_file": ("fixture.jpg", PORTRAIT, "image/jpeg")})
    assert r.status_code == 422 and r.json()["detail"]["reason"] == "FACE_TOO_SMALL"
    assert M.DB_USERS == before and not list(Path(M.PHOTO_MEDIA_DIR).glob("*"))


def test_api_shadow_never_rejects(monkeypatch):
    monkeypatch.setenv("PHOTO_QUALITY_V2", "shadow")
    _patch_face_ok(monkeypatch)
    _patch_quality(monkeypatch, _bad("FACE_TOO_SMALL"))
    c = TestClient(M.app)
    data = dict(_REG, full_name="Quality Shadow Fixture", phone="9911001996")
    r = c.post("/api/register", data=data, files={"photo_file": ("fixture.jpg", PORTRAIT, "image/jpeg")})
    # Whatever the outcome of the rest of registration, the quality gate must not be its cause.
    if r.status_code in (422, 503):
        assert r.json()["detail"].get("reason") not in ("FACE_TOO_SMALL", "FACE_BLURRY", "FACE_CHECK_UNAVAILABLE")
