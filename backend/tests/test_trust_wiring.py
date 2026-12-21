"""Trust-signal wiring at the API level: registration records signals, never
rejects on them, never exposes them to a member, and the staff queue reads them.

Disposable fixtures only: every profile here is synthetic and lives in an
isolated store.
"""
from __future__ import annotations

import io
import os
import random
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "scripts"))

PORTRAIT_DIR = Path(__file__).parent / "fixtures"


def _photo(seed: int = 3) -> bytes:
    """Two visually different synthetic portraits, drawn here, no member data."""
    import calibrate_photo_dup as corpus

    im, _box = corpus.portrait(seed)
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
def M():
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true")
    os.environ.pop("TRUST_SIGNALS", None)
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores

        isolate_test_stores("trust-signals-wiring")
    import main

    main.check_photo_face = lambda data: {
        "ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
        "checks": {"face_eligibility": "one_face_detected", "face_count": 1, "face_box": [120, 90, 180, 220]}}
    main.check_photo_text = lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}}
    return main


@pytest.fixture(scope="module")
def client(M):
    from fastapi.testclient import TestClient

    import hardening

    hardening.RL_DISABLED = True
    return TestClient(M.app, raise_server_exceptions=False)


REG = {
    "gender": "Bride", "dob": "1998-01-15", "password": "isolated-test-only",
    "religion": "Hindu", "caste": "Reddy", "state": "TS", "district": "Hyderabad",
    "photo_private": "false", "photo_consent_confirmed": "true", "consent_confirmed": "true",
}


def _register(client, phone: str, name: str, photo: bytes, email: str = "", extra=None):
    # The route requires an address; a test that is about the address passes its own and this
    # only supplies the one the fixture would otherwise be missing.
    data = dict(REG, phone=phone, full_name=name, **({"email": email or f"trust-wiring-{phone}@example.invalid"}))
    data.update(extra or {})
    return client.post("/api/register", data=data,
                       files={"photo_file": ("fixture.jpg", photo, "image/jpeg")})


def _user(M, phone: str):
    return next((u for u in M.DB_USERS if str(u.get("phone")) == phone), None)


# ---- flag off: a deploy changes nothing ----

def test_flag_off_writes_no_signals(M, client, monkeypatch):
    monkeypatch.delenv("TRUST_SIGNALS", raising=False)
    r = _register(client, "9848013579", "Flag Off Fixture", _photo(101))
    assert r.status_code == 200, r.text
    u = _user(M, "9848013579")
    assert u is not None and "trust" not in u
    assert "photo_dup_match" not in (u.get("photo_checks") or {})
    assert "photo_duplicate" not in (u.get("photo_staff_hints") or {})


# ---- flag on: signals recorded, never a rejection ----

def test_reused_photo_is_recorded_for_staff_and_still_registers(M, client, monkeypatch):
    monkeypatch.setenv("TRUST_SIGNALS", "shadow")
    r1 = _register(client, "9848024680", "Photo Owner Fixture", _photo(103))
    assert r1.status_code == 200, r1.text
    first = _user(M, "9848024680")
    assert first is not None

    r2 = _register(client, "9848035791", "Photo Reuse Fixture", _photo(103))
    assert r2.status_code == 200, "a duplicate photo must not block a genuine member: " + r2.text
    second = _user(M, "9848035791")
    dup = (second.get("photo_staff_hints") or {}).get("photo_duplicate") or {}
    assert dup.get("tsap_id") == first["tsap_id"]
    assert dup.get("verdict") in ("same_file", "near_duplicate")
    # the member-visible checks stay clean
    assert "photo_dup_match" not in (second.get("photo_checks") or {})
    trust = second.get("trust") or {}
    assert "PHOTO_ALREADY_USED" in [r.get("code") for r in trust.get("reasons", [])]
    assert trust.get("band") in ("review", "high")


def test_disposable_email_is_recorded_but_registration_succeeds(M, client, monkeypatch):
    monkeypatch.setenv("TRUST_SIGNALS", "shadow")
    r = _register(client, "9848046802", "Disposable Mail Fixture", _photo(107),
                  email="throwaway123@mailinator.com")
    assert r.status_code == 200, r.text
    trust = (_user(M, "9848046802") or {}).get("trust") or {}
    assert "EMAIL_DISPOSABLE" in [x.get("code") for x in trust.get("reasons", [])]
    assert trust.get("band") in ("review", "high")


def test_a_clean_profile_is_not_flagged(M, client, monkeypatch):
    monkeypatch.setenv("TRUST_SIGNALS", "shadow")
    r = _register(client, "9848057913", "Clean Profile Fixture", _photo(109), email="clean.fixture@gmail.com")
    assert r.status_code == 200, r.text
    trust = (_user(M, "9848057913") or {}).get("trust") or {}
    assert trust.get("band") in ("clear", "watch"), trust


def test_profile_edit_is_rescored_and_still_saves(M, client, monkeypatch):
    """A bio that was clean at registration can be edited into a money request.

    The edit carries no phone number on purpose: contact details in free text are
    refused on both paths now, so the scorer is exercised with the wording alone.
    """
    monkeypatch.setenv("TRUST_SIGNALS", "shadow")
    reg = _register(client, "9848068024", "Edited Bio Fixture", _photo(113))
    assert reg.status_code == 200, reg.text
    u = _user(M, "9848068024")
    token = (reg.json().get("auth_token") or u.get("auth_token") or "")
    r = client.post("/api/profile/update",
                    json={"tsap_id": u["tsap_id"],
                          "about_myself": "Please send money for my visa fee by UPI. I need help urgently."},
                    headers={"X-Tsap-Token": token,
                             "X-CSRF-Token": client.cookies.get("mv_member_csrf", "")})
    assert r.status_code == 200, r.text
    assert "text_checks" not in (r.json().get("profile") or {})
    checks = u.get("text_checks") or {}
    assert checks.get("band") in ("review", "high")
    assert "money_request" in checks.get("categories", [])
    queue = M._trust_queue(50)
    assert any(i["kind"] == "profile_text" and i["tsap_id"] == u["tsap_id"] for i in queue["items"])


# ---- signals never reach a member ----

def test_public_serializer_has_no_trust_fields(M):
    u = _user(M, "9848035791")
    public = M.safe_user(u)
    for key in ("trust", "text_checks", "message_checks", "photo_checks", "photo_staff_hints"):
        assert key not in public


def test_owner_profile_view_hides_staff_signals(M, client):
    u = _user(M, "9848035791")
    import hardening

    r = client.get("/api/profile/" + u["tsap_id"], headers={"X-Tsap-Token": u.get("auth_token", "")})
    if r.status_code != 200:
        r = client.get("/api/profile/" + u["tsap_id"], headers={"X-Admin-Key": hardening.ADMIN_KEY})
    assert r.status_code == 200, r.text
    body = r.json()
    for key in ("trust", "text_checks", "message_checks"):
        assert key not in body


# ---- the staff queue ----

def test_trust_queue_requires_staff(M, client):
    assert client.get("/api/trust/queue").status_code in (401, 403)


def test_trust_queue_lists_the_evidence(M, client):
    import hardening

    r = client.get("/api/trust/queue", headers={"X-Admin-Key": hardening.ADMIN_KEY})
    assert r.status_code == 200, r.text
    body = r.json()
    kinds = {item["kind"] for item in body["items"]}
    assert "photo_duplicate" in kinds
    row = next(i for i in body["items"] if i["kind"] == "photo_duplicate")
    assert row["tsap_id"] and row["band"] == "review" and row["reasons"]
    assert "human reviewer" in body["note"]


# ---- interest-message wording ----

def test_scam_wording_on_an_interest_message_is_recorded(M, monkeypatch):
    monkeypatch.setenv("TRUST_SIGNALS", "shadow")
    rec = {"request_id": "R1", "from_id": "MV9001", "to_id": "MV9002",
           "note": "Please send money for my visa fee by UPI, whatsapp me on 9848013579"}
    M.DB_INTERESTS.append(rec)
    try:
        M._attach_message_signals(rec, rec["note"], "MV9001")
        checks = rec.get("message_checks") or {}
        assert checks.get("band") in ("review", "high")
        assert "money_request" in (checks.get("text") or {}).get("categories", [])
        queue = M._trust_queue(50)
        assert any(i["kind"] == "interest_message" for i in queue["items"])
    finally:
        M.DB_INTERESTS.remove(rec)


def test_ordinary_interest_note_is_not_queued(M, monkeypatch):
    monkeypatch.setenv("TRUST_SIGNALS", "shadow")
    rec = {"request_id": "R2", "from_id": "MV9001", "to_id": "MV9003",
           "note": "మీ ప్రొఫైల్ చాలా బాగుంది, మా కుటుంబం మాట్లాడాలనుకుంటోంది."}
    M.DB_INTERESTS.append(rec)
    try:
        M._attach_message_signals(rec, rec["note"], "MV9001")
        assert "message_checks" not in rec
    finally:
        M.DB_INTERESTS.remove(rec)
