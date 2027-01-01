"""A face check that could not run must not stop a registration, and must not
produce a photo that anyone can approve without looking at it.

Two halves of one trade:
  * the upload passes, marked `face_check = "unavailable"`, with a staff hint, so a
    model or worker fault is survivable instead of a 503 that blocks the member;
  * the marker keeps that photo out of the same-act profile approval, so the only
    way it goes live is through the photo review queue where the hint is shown.

The approval routes were enumerated before this was written (main.py at 2db2d3b3):
photo_status is written in exactly three places - _approve_photo_in_the_same_act
(:3097), the upload route setting pending (:12393), and the admin photo review route
(:12590) - and _photo_approval_gate has exactly two callers (:1308, :10268). There is
no third path that approves a photo.

Disposable images and stores only; main is imported inside the fixture after store
isolation, matching test_photo_quality_gate_api.py.
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import photo_quality as Q  # noqa: E402

PORTRAIT = (Path(__file__).parent / "fixtures" / "nasa-astronaut.jpg").read_bytes()

_REG = {
    "gender": "Bride",
    "full_name": "Unavailable Face Fixture",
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
        isolate_test_stores("photo-face-unavailable")
    import main
    return main


def _unavailable():
    en, te = Q._MSG["FACE_CHECK_UNAVAILABLE"]
    return {"ok": False, "reason": "FACE_CHECK_UNAVAILABLE", "en": en, "te": te, "checks": {}}


def _face_ok():
    return {"ok": True, "reason": "FACE_ELIGIBLE",
            "en": "One face detected; staff review is still required.",
            "te": "ఒక ముఖం గుర్తించబడింది.",
            "checks": {"face_eligibility": "one_face_detected", "face_count": 1}}


def _patch_quality(monkeypatch, verdict):
    monkeypatch.setattr(Q, "face_quality", lambda data: verdict)


def _restore_stores(M, users_before, photos_before):
    for p in set(Path(M.PHOTO_MEDIA_DIR).glob("*")) - photos_before:
        p.unlink()
    M.DB_USERS[:] = users_before


# --- the gate's new rule -------------------------------------------------------

def test_unjudged_photo_cannot_be_approved_in_the_same_act(M):
    gate = M._photo_approval_gate({
        "photo_status": "pending", "photo_url": "/media/p.jpg",
        "photo_checks": {"face_check": "unavailable", "face_sharp": None},
    })
    assert gate["ok"] is False
    assert gate["reason"] == "PHOTO_FACE_CHECK_UNAVAILABLE"


def test_ordinary_pending_photo_still_rides_along(M):
    """The whole risk of this change is closing the hole and breaking the normal path."""
    gate = M._photo_approval_gate({
        "photo_status": "pending", "photo_url": "/media/p.jpg",
        "photo_checks": {"face_sharp": 321.0, "face_w_frac": 0.31},
    })
    assert gate["ok"] is True and gate["reason"] == ""


def test_missing_photo_checks_is_not_unjudged(M):
    """A profile that never carried checks is not the absence case this rule is for."""
    gate = M._photo_approval_gate({"photo_status": "pending", "photo_url": "/media/p.jpg"})
    assert gate["ok"] is True
    gate2 = M._photo_approval_gate({"photo_status": "pending", "photo_url": "/media/p.jpg",
                                    "photo_checks": None})
    assert gate2["ok"] is True


def test_rejected_photo_reason_is_unchanged(M):
    gate = M._photo_approval_gate({"photo_status": "rejected", "photo_url": "/media/p.jpg",
                                   "photo_checks": {"face_check": "unavailable"}})
    assert gate["reason"] == "PHOTO_FACE_CHECK_UNAVAILABLE"
    gate2 = M._photo_approval_gate({"photo_status": "rejected", "photo_url": "/media/p.jpg",
                                    "photo_checks": {"face_sharp": 10.0}})
    assert gate2["reason"] == "PHOTO_NOT_APPROVABLE"


def test_refusal_message_names_the_photo(M):
    gate = {"reason": "PHOTO_FACE_CHECK_UNAVAILABLE", "photo_status": "pending"}
    en = M._photo_gate_text(gate, "en")
    te = M._photo_gate_text(gate, "te")
    assert "face could not be checked" in en and "own review" in en
    assert te and te != en
    # The old message is still what a rejected photo gets.
    old = M._photo_gate_text({"reason": "PHOTO_NOT_APPROVABLE"}, "en")
    assert old.startswith("This profile cannot be approved without its photo")


# --- the pass-with-hint half --------------------------------------------------

def test_gate_enforce_unavailable_passes_with_marker(M, monkeypatch):
    monkeypatch.setenv("PHOTO_QUALITY_V2", "enforce")
    _patch_quality(monkeypatch, _unavailable())
    checks, hints = {}, {}
    asyncio.run(M._photo_quality_gate(b"img", checks, hints))
    assert checks["face_check"] == "unavailable"
    assert hints["photo_face_check"] == "unavailable"


def test_api_register_face_unavailable_lands_pending_with_marker(M, monkeypatch):
    monkeypatch.delenv("PHOTO_QUALITY_V2", raising=False)
    monkeypatch.setattr(M, "check_photo_face", lambda data: _unavailable())
    from fastapi.testclient import TestClient
    c = TestClient(M.app)
    users_before = list(M.DB_USERS)
    photos_before = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    try:
        data = dict(_REG, phone="9911002981")
        r = c.post("/api/register", data=data, files={"photo_file": ("fixture.jpg", PORTRAIT, "image/jpeg")})
        assert r.status_code == 200, r.text
        u = M._find_user(r.json()["tsap_id"])
        assert u["photo_status"] == "pending"
        assert (u.get("photo_checks") or {}).get("face_check") == "unavailable"
        assert (u.get("photo_staff_hints") or {}).get("photo_face_check") == "unavailable"
        # and the gate holds it back from a profile approval
        assert M._photo_approval_gate(u)["reason"] == "PHOTO_FACE_CHECK_UNAVAILABLE"
    finally:
        _restore_stores(M, users_before, photos_before)


def test_api_upload_face_unavailable_keeps_photo_pending_with_marker(M, monkeypatch):
    monkeypatch.delenv("PHOTO_QUALITY_V2", raising=False)
    monkeypatch.setattr(M, "check_photo_face", lambda data: _face_ok())
    from fastapi.testclient import TestClient
    c = TestClient(M.app)
    users_before = list(M.DB_USERS)
    photos_before = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    try:
        data = dict(_REG, full_name="Unavailable Upload Fixture", phone="9911002982")
        r = c.post("/api/register", data=data, files={"photo_file": ("fixture.jpg", PORTRAIT, "image/jpeg")})
        assert r.status_code == 200, r.text
        tsap_id, token = r.json()["tsap_id"], r.json()["auth_token"]
        monkeypatch.setattr(M, "check_photo_face", lambda data: _unavailable())
        r2 = c.post("/api/photo/upload", data={"tsap_id": tsap_id},
                    files={"file": ("fixture.jpg", PORTRAIT, "image/jpeg")},
                    headers={"X-Tsap-Token": token})
        assert r2.status_code == 200, r2.text
        u = M._find_user(tsap_id)
        assert u["photo_status"] == "pending"
        assert (u.get("photo_checks") or {}).get("face_check") == "unavailable"
    finally:
        _restore_stores(M, users_before, photos_before)


# --- the refusal log line ------------------------------------------------------

def test_refusal_log_line_carries_numbers_and_no_identity(M, caplog):
    with caplog.at_level(logging.INFO, logger="tsap"):
        M._log_photo_refusal("FACE_BLURRY", {"face_sharp": 44.2, "face_w_frac": 0.28,
                                             "blur_var": 130.0, "jpeg_density": 12})
    lines = [r.getMessage() for r in caplog.records if "photo_refused" in r.getMessage()]
    assert len(lines) == 1
    line = lines[0]
    assert "reason=FACE_BLURRY" in line and "face_sharp=44.2" in line and "face_w_frac=0.28" in line
    for forbidden in ("tsap_", "@", ".jpg", "/media/"):
        assert forbidden not in line


# --- a replacement must not degrade an approved photo --------------------------

def test_replacement_with_approved_photo_keeps_it_when_check_unavailable(M, monkeypatch):
    """The two cases are not one case: a first upload has no photo to keep, so an
    unjudged one may land pending. A replacement has an approved photo, and our worker
    failing must not take it out of service."""
    monkeypatch.delenv("PHOTO_QUALITY_V2", raising=False)
    monkeypatch.setattr(M, "check_photo_face", lambda data: _face_ok())
    from fastapi.testclient import TestClient
    c = TestClient(M.app)
    users_before = list(M.DB_USERS)
    photos_before = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    try:
        data = dict(_REG, full_name="Approved Photo Fixture", phone="9911002983")
        r = c.post("/api/register", data=data, files={"photo_file": ("fixture.jpg", PORTRAIT, "image/jpeg")})
        assert r.status_code == 200, r.text
        tsap_id, token = r.json()["tsap_id"], r.json()["auth_token"]
        u = M._find_user(tsap_id)
        u["photo_status"] = "approved"          # the member's live, reviewed photo
        live_photo = u["photo_url"]
        files_before = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
        monkeypatch.setattr(M, "check_photo_face", lambda data: _unavailable())
        r2 = c.post("/api/photo/upload", data={"tsap_id": tsap_id},
                    files={"file": ("fixture.jpg", PORTRAIT, "image/jpeg")},
                    headers={"X-Tsap-Token": token})
        assert r2.status_code == 200, r2.text
        body = r2.json()
        # The structured fields carry the meaning: unchanged, still approved, and the reason
        # names the fault. The copy is checked for being present and for being LOCALIZED, not
        # for any English word - English is not the source of truth here, and a test that pins
        # it fails for the wrong reason when the wording changes (see
        # frontend/scripts/i18n-assertion-guard.test.mjs, which caught exactly that).
        assert body.get("unchanged") is True and body.get("status") == "approved"
        assert body.get("reason") == "FACE_CHECK_UNAVAILABLE"
        assert body.get("message_en") and body.get("message_telugu")
        assert body["message_telugu"] != body["message_en"]
        # Nothing changed: same photo, still approved, and no new file was stored.
        assert u["photo_url"] == live_photo and u["photo_status"] == "approved"
        assert set(Path(M.PHOTO_MEDIA_DIR).glob("*")) == files_before
        # ...and the gate would still have held it if it HAD been stored.
        assert M._photo_approval_gate(u)["ok"] is True
    finally:
        _restore_stores(M, users_before, photos_before)


# --- the admin route, over HTTP ------------------------------------------------

def test_admin_profile_approval_over_http_is_refused_for_an_unjudged_photo(M, monkeypatch):
    """The property is "an admin approving a profile over HTTP is refused". Auth itself is
    stubbed here (require_admin/_control_write_guard), so what this proves is the route,
    the response mapping and the 409 body - not the authentication in front of them."""
    monkeypatch.delenv("PHOTO_QUALITY_V2", raising=False)
    monkeypatch.setattr(M, "check_photo_face", lambda data: _unavailable())
    monkeypatch.setattr(M, "_control_write_guard", lambda request=None, roles=None: {"role": "owner"})
    from fastapi.testclient import TestClient
    c = TestClient(M.app)
    users_before = list(M.DB_USERS)
    photos_before = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    try:
        data = dict(_REG, full_name="Admin Refusal Fixture", phone="9911002984")
        r = c.post("/api/register", data=data, files={"photo_file": ("fixture.jpg", PORTRAIT, "image/jpeg")})
        assert r.status_code == 200, r.text
        tsap_id = r.json()["tsap_id"]
        u = M._find_user(tsap_id)
        assert (u.get("photo_checks") or {}).get("face_check") == "unavailable"
        r2 = c.post(f"/api/control/profile/{tsap_id}/action", json={"action": "approve"})
        assert r2.status_code == 409, r2.text
        detail = r2.json()["detail"]
        assert detail["reason"] == "PHOTO_FACE_CHECK_UNAVAILABLE"
        assert "own review" in detail["message_en"] and detail["message_te"]
        # and the refusal did not half-approve anything
        assert u.get("is_approved") is not True and u["photo_status"] == "pending"
    finally:
        _restore_stores(M, users_before, photos_before)
