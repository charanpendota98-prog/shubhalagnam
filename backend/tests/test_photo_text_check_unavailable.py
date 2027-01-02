"""A text screen that could not run must not leave a photo nobody has judged.

The defer half already existed: under contention `check_photo_text` returns
`_defer()` with ok=True and writes `checks["text_screen"] = "deferred"` and
`needs_review: True`, so registration and upload both accept the photo. What was
missing is a reader. Nothing in the backend or the frontend read either field, so
the defer was invisible: the text screen silently did not run, the photo went
pending, and no staff queue entry and no log line said so.

This file pins the reader: a deferred text screen is a marker the approval gate
reads beside the face marker, and one line per defer names the reason only.

Order matters and is pinned here too: when a photo is unjudged by BOTH checks, the
face reason is the one the staff member reads, because that is the branch that runs
first in `_photo_approval_gate`. If that order ever changes, this test says so
instead of the second marker being silently dropped.

Disposable images and stores only; main is imported inside the fixture after store
isolation, matching test_photo_face_check_unavailable.py.
"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

PORTRAIT = (Path(__file__).parent / "fixtures" / "nasa-astronaut.jpg").read_bytes()

_REG = {
    "gender": "Bride",
    "full_name": "Deferred Text Fixture",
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


@pytest.fixture(scope="module")
def M():
    os.environ["MEMBER_COOKIE_SESSIONS"] = "0"
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true")
    os.environ.pop("PHOTO_QUALITY_V2", None)
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores
        isolate_test_stores("photo-text-unavailable")
    import main
    return main


def _defer():
    import photo_text
    return photo_text._defer("input_or_busy")


def _text_ok():
    return {"ok": True, "reason": "OK", "en": "", "te": "",
            "checks": {"text_screen": "done", "text_regions": 0}}


def _face_ok():
    return {"ok": True, "reason": "FACE_ELIGIBLE",
            "en": "One face detected; staff review is still required.",
            "te": "ఒక ముఖం గుర్తించబడింది.",
            "checks": {"face_eligibility": "one_face_detected", "face_count": 1}}


def _restore_stores(M, users_before, photos_before):
    for p in set(Path(M.PHOTO_MEDIA_DIR).glob("*")) - photos_before:
        p.unlink()
    M.DB_USERS[:] = users_before


# --- the gate's new rule -------------------------------------------------------

def test_deferred_text_screen_keeps_the_photo_out_of_same_act_approval(M):
    gate = M._photo_approval_gate({
        "photo_status": "pending", "photo_url": "/media/p.jpg",
        "photo_checks": {"text_screen": "deferred", "needs_review": True},
    })
    assert gate["ok"] is False
    assert gate["reason"] == "PHOTO_TEXT_CHECK_UNAVAILABLE"


def test_ordinary_pending_photo_still_rides_along(M):
    """The risk of this change is closing the hole and breaking the normal path."""
    gate = M._photo_approval_gate({
        "photo_status": "pending", "photo_url": "/media/p.jpg",
        "photo_checks": {"text_screen": "done", "text_regions": 0},
    })
    assert gate["ok"] is True and gate["reason"] == ""


def test_missing_checks_is_not_the_defer_case(M):
    gate = M._photo_approval_gate({"photo_status": "pending", "photo_url": "/media/p.jpg"})
    assert gate["ok"] is True
    gate2 = M._photo_approval_gate({"photo_status": "pending", "photo_url": "/media/p.jpg",
                                    "photo_checks": None})
    assert gate2["ok"] is True


def test_face_marker_is_still_read_and_wins_when_both_are_set(M):
    face = M._photo_approval_gate({
        "photo_status": "pending", "photo_url": "/media/p.jpg",
        "photo_checks": {"face_check": "unavailable"},
    })
    assert face["reason"] == "PHOTO_FACE_CHECK_UNAVAILABLE"
    both = M._photo_approval_gate({
        "photo_status": "pending", "photo_url": "/media/p.jpg",
        "photo_checks": {"face_check": "unavailable", "text_screen": "deferred"},
    })
    assert both["reason"] == "PHOTO_FACE_CHECK_UNAVAILABLE"


def test_defer_message_names_the_text_check(M):
    gate = {"reason": "PHOTO_TEXT_CHECK_UNAVAILABLE", "photo_status": "pending"}
    en = M._photo_gate_text(gate, "en")
    te = M._photo_gate_text(gate, "te")
    assert "text" in en.lower() and "review" in en.lower()
    assert te and te != en


# --- the two call sites --------------------------------------------------------

def test_api_register_deferred_text_lands_pending_with_marker(M, monkeypatch):
    monkeypatch.setattr(M, "check_photo_face", lambda data: _face_ok())
    monkeypatch.setattr(M, "check_photo_text", lambda data: _defer())
    from fastapi.testclient import TestClient
    c = TestClient(M.app)
    users_before = list(M.DB_USERS)
    photos_before = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    try:
        data = dict(_REG, phone="9911002991")
        r = c.post("/api/register", data=data, files={"photo_file": ("fixture.jpg", PORTRAIT, "image/jpeg")})
        assert r.status_code == 200, r.text
        u = M._find_user(r.json()["tsap_id"])
        assert (u.get("photo_checks") or {}).get("text_screen") == "deferred"
        assert (u.get("photo_staff_hints") or {}).get("photo_text_screen") == "deferred"
        assert M._photo_approval_gate(u)["reason"] == "PHOTO_TEXT_CHECK_UNAVAILABLE"
    finally:
        _restore_stores(M, users_before, photos_before)


def test_api_upload_deferred_text_lands_pending_with_marker(M, monkeypatch):
    monkeypatch.setattr(M, "check_photo_face", lambda data: _face_ok())
    monkeypatch.setattr(M, "check_photo_text", lambda data: _text_ok())
    from fastapi.testclient import TestClient
    c = TestClient(M.app)
    users_before = list(M.DB_USERS)
    photos_before = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    try:
        data = dict(_REG, full_name="Deferred Text Upload Fixture", phone="9911002992")
        r = c.post("/api/register", data=data, files={"photo_file": ("fixture.jpg", PORTRAIT, "image/jpeg")})
        assert r.status_code == 200, r.text
        tsap_id, token = r.json()["tsap_id"], r.json()["auth_token"]
        monkeypatch.setattr(M, "check_photo_text", lambda data: _defer())
        r2 = c.post("/api/photo/upload", data={"tsap_id": tsap_id},
                    files={"file": ("fixture.jpg", PORTRAIT, "image/jpeg")},
                    headers={"X-Tsap-Token": token})
        assert r2.status_code == 200, r2.text
        u = M._find_user(tsap_id)
        assert (u.get("photo_checks") or {}).get("text_screen") == "deferred"
        assert M._photo_approval_gate(u)["reason"] == "PHOTO_TEXT_CHECK_UNAVAILABLE"
    finally:
        _restore_stores(M, users_before, photos_before)


# --- the log line --------------------------------------------------------------

def test_defer_log_line_names_the_reason_and_no_identity(M, caplog):
    with caplog.at_level(logging.INFO, logger="tsap"):
        M._log_photo_defer({"deferred_reason": "input_or_busy", "text_screen": "deferred"})
    lines = [r.getMessage() for r in caplog.records if "photo_text_deferred" in r.getMessage()]
    assert len(lines) == 1
    line = lines[0]
    assert "reason=input_or_busy" in line
    for forbidden in ("tsap_", "@", ".jpg", "/media/"):
        assert forbidden not in line
