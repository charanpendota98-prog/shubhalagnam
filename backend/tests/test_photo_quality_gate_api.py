"""PHOTO_QUALITY_V2 gate behaviour at the main.py level. Flag default OFF.

Covers: off/shadow/enforce modes of _photo_quality_gate (single worker run
per request), fail-closed behaviour for malformed worker output, and that an
enforce-mode rejection at the register API never creates a profile or stores
a photo (same invariant as the photo_face rejection test).
Disposable images and stores only.

main is imported inside a fixture AFTER store isolation, never at module
import time: pytest imports every test module during collection, so a
module-level import would bind main to this file's store before the other
suites isolate theirs, breaking them in a combined run. Store assertions
compare before/after state so they hold regardless of which suite's store
main is bound to.
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import photo_quality as Q  # noqa: E402  (light module; main is NOT imported at module level)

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


@pytest.fixture(scope="module")
def M():
    # Header-only harness: uploads through the member API with an X-Tsap-Token header taken from registration.
    # Cookie sessions are on by default everywhere since 2026-12-17, so this
    # module states the mode it actually tests instead of inheriting it.
    os.environ["MEMBER_COOKIE_SESSIONS"] = "0"
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true")
    os.environ.pop("PHOTO_QUALITY_V2", None)
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores
        isolate_test_stores("photo-quality-gate-api")
    import main
    return main


def _ok():
    return {"ok": True, "reason": "OK", "en": "", "te": "",
            "checks": {"face_w_frac": 0.3, "face_h_frac": 0.3, "face_sharp": 321.0}}


def _bad(reason="FACE_BLURRY"):
    en, te = Q._MSG[reason]
    return {"ok": False, "reason": reason, "en": en, "te": te, "checks": {"face_sharp": 3.0}}


def _patch_quality(monkeypatch, verdict):
    calls = []

    def fake(data):
        calls.append(data)
        return verdict

    monkeypatch.setattr(Q, "face_quality", fake)
    return calls


def _patch_face_ok(monkeypatch, M):
    """Bypass the YuNet child process: the gate tests must reach _photo_quality_gate."""
    monkeypatch.setattr(M, "check_photo_face", lambda data: {
        "ok": True, "reason": "FACE_ELIGIBLE",
        "en": "One face detected; staff review is still required.",
        "te": "ఒక ముఖం గుర్తించబడింది.",
        "checks": {"face_eligibility": "one_face_detected", "face_count": 1},
    })


def test_gate_off_by_default_never_calls_quality(M, monkeypatch):
    monkeypatch.delenv("PHOTO_QUALITY_V2", raising=False)
    calls = _patch_quality(monkeypatch, _bad())
    checks = {}
    asyncio.run(M._photo_quality_gate(b"img", checks))
    assert calls == [] and checks == {}


def test_gate_unrecognised_value_is_off(M, monkeypatch):
    monkeypatch.setenv("PHOTO_QUALITY_V2", "yes-please")
    calls = _patch_quality(monkeypatch, _bad())
    checks = {}
    asyncio.run(M._photo_quality_gate(b"img", checks))
    assert calls == [] and checks == {}


def test_gate_shadow_records_but_never_rejects(M, monkeypatch):
    monkeypatch.setenv("PHOTO_QUALITY_V2", "shadow")
    calls = _patch_quality(monkeypatch, _bad())
    checks = {}
    asyncio.run(M._photo_quality_gate(b"img", checks))
    assert len(calls) == 1  # one worker run per request
    assert checks["quality_mode"] == "shadow" and checks["face_sharp"] == 3.0
    assert checks["quality_shadow_reason"] == "FACE_BLURRY"


def test_gate_shadow_unavailable_is_recorded(M, monkeypatch):
    monkeypatch.setenv("PHOTO_QUALITY_V2", "shadow")
    _patch_quality(monkeypatch, _bad("FACE_CHECK_UNAVAILABLE"))
    checks = {}
    asyncio.run(M._photo_quality_gate(b"img", checks))
    assert checks["quality_mode"] == "shadow"
    assert checks["quality_shadow_reason"] == "FACE_CHECK_UNAVAILABLE"


def test_gate_enforce_rejects_blurry_422(M, monkeypatch):
    monkeypatch.setenv("PHOTO_QUALITY_V2", "enforce")
    _patch_quality(monkeypatch, _bad())
    with pytest.raises(M.HTTPException) as ei:
        asyncio.run(M._photo_quality_gate(b"img", {}))
    assert ei.value.status_code == 422 and ei.value.detail["reason"] == "FACE_BLURRY"
    assert ei.value.detail["en"] and ei.value.detail["te"]


def test_gate_enforce_unavailable_passes_with_the_marker(M, monkeypatch):
    """Changed 26 Dec: an unavailable face check no longer refuses the upload (it used to
    be a 503). It passes, marked unjudged, and _photo_approval_gate is what stops that
    photo being approved in the same act as the profile."""
    monkeypatch.setenv("PHOTO_QUALITY_V2", "enforce")
    _patch_quality(monkeypatch, _bad("FACE_CHECK_UNAVAILABLE"))
    checks, hints = {}, {}
    asyncio.run(M._photo_quality_gate(b"img", checks, hints))
    assert checks["face_check"] == "unavailable"
    assert hints["photo_face_check"] == "unavailable"


def test_gate_enforce_ok_records_checks(M, monkeypatch):
    monkeypatch.setenv("PHOTO_QUALITY_V2", "enforce")
    _patch_quality(monkeypatch, _ok())
    checks = {}
    asyncio.run(M._photo_quality_gate(b"img", checks))
    assert checks["quality_mode"] == "enforce" and checks["face_sharp"] == 321.0


def test_non_dict_worker_output_fails_closed(monkeypatch):
    """A worker that emits valid JSON which is not an object must fail closed, not 500."""
    monkeypatch.setattr(Q.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess([], 0, b"[1,2,3]", b""))
    v = Q.face_quality(PORTRAIT)
    assert not v["ok"] and v["reason"] == "FACE_CHECK_UNAVAILABLE"


def _face_payload(**over):
    base = {"faces": 1, "w": 1000, "h": 800, "box": [100, 100, 200, 200], "sharp": 500.0}
    base.update(over)
    return json.dumps(base).encode()


_BAD_NUM = [float("nan"), float("inf"), -float("inf"), "800", "1e9", True, None, 10 ** 400]
_BAD_FACES = [-1, 5001, True, "1", 1.0, None, 10 ** 400]


@pytest.mark.parametrize("payload", [
    b'{"faces":1}',                                            # missing box, w, h
    _face_payload(w=0),                                          # zero width
    _face_payload(box=[0, 0, 0, 10]),                            # zero box width
    _face_payload(box="nope"),                                   # box not a list
    _face_payload(box=[0, 0, 10]),                               # box too short
    _face_payload(box=[0, 0, 1000000, 200]),                     # box wider than the frame
    _face_payload(box=[-5000, 100, 200, 200]),                   # box off-frame (negative x)
    _face_payload(box=[900, 100, 200, 200]),                     # box extends past the frame
    _face_payload(box=[100, 795, 200, 10]),                      # box extends past the bottom edge
    _face_payload(w=0.5),                                        # sub-pixel frame width
    _face_payload(w=1000.5),                                     # non-integer frame width
    _face_payload(h=800.0),                                      # float frame height
    _face_payload(sharp=-0.5),                                   # negative sharpness is impossible
    _face_payload(w=349),                                        # below the worker's frame minimum
    _face_payload(w=12001),                                      # above the worker's frame maximum
    _face_payload(w=12000, h=4200),                              # above the worker's pixel cap
    b'{"faces":2}',                                            # multi-face payload missing w/h
] + [
    _face_payload(**{"faces": bad})                             # bad face counts
    for bad in _BAD_FACES
] + [
    _face_payload(**{field: bad})
    for field in ("w", "h", "sharp")
    for bad in _BAD_NUM
] + [
    _face_payload(box=[100, 100, bad, 200])                      # bad box width
    for bad in _BAD_NUM
] + [
    _face_payload(box=[100, 100, 200, bad])                      # bad box height
    for bad in _BAD_NUM
])
def test_malformed_single_face_payload_fails_closed(monkeypatch, payload):
    """Missing, non-numeric, non-finite, non-positive or geometrically impossible
    box/w/h/sharp must fail closed, not 500 or pass."""
    monkeypatch.setattr(Q.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess([], 0, payload, b""))
    v = Q.face_quality(PORTRAIT)
    assert not v["ok"] and v["reason"] == "FACE_CHECK_UNAVAILABLE"


def _restore_stores(M, users_before, photos_before):
    """Leave main's bound store exactly as found so combined pytest runs stay order-independent."""
    for p in set(Path(M.PHOTO_MEDIA_DIR).glob("*")) - photos_before:
        p.unlink()
    M.DB_USERS[:] = users_before


@pytest.mark.parametrize("payload,reason", [
    (_face_payload(), "OK"),                                     # normal single-face payload
    (_face_payload(box=[0, 0, 1000, 800]), "OK"),                # full-frame box (1px rounding tolerance)
    (_face_payload(faces=2), "SKIPPED"),                          # multi-face: photo_face owns counts
    (_face_payload(faces=0), "SKIPPED"),                          # zero-face: photo_face owns counts
])
def test_valid_worker_payloads_behave(monkeypatch, payload, reason):
    """Real-shaped worker output must not be rejected by the validator."""
    monkeypatch.setattr(Q.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess([], 0, payload, b""))
    v = Q.face_quality(PORTRAIT)
    assert v["ok"] and v["reason"] == reason


def test_api_enforce_rejection_never_creates_profile_or_stores_photo(M, monkeypatch):
    monkeypatch.setenv("PHOTO_QUALITY_V2", "enforce")
    _patch_face_ok(monkeypatch, M)
    _patch_quality(monkeypatch, _bad("FACE_TOO_SMALL"))
    from fastapi.testclient import TestClient
    c = TestClient(M.app)
    users_before = list(M.DB_USERS)
    photos_before = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    try:
        data = dict(_REG, phone="9911001997")
        r = c.post("/api/register", data=data, files={"photo_file": ("fixture.jpg", PORTRAIT, "image/jpeg")})
        assert r.status_code == 422 and r.json()["detail"]["reason"] == "FACE_TOO_SMALL"
        assert M.DB_USERS == users_before
        assert set(Path(M.PHOTO_MEDIA_DIR).glob("*")) == photos_before
    finally:
        _restore_stores(M, users_before, photos_before)


def test_api_shadow_never_rejects(M, monkeypatch):
    monkeypatch.setenv("PHOTO_QUALITY_V2", "shadow")
    _patch_face_ok(monkeypatch, M)
    _patch_quality(monkeypatch, _bad("FACE_TOO_SMALL"))
    from fastapi.testclient import TestClient
    c = TestClient(M.app)
    users_before = list(M.DB_USERS)
    photos_before = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    try:
        data = dict(_REG, full_name="Quality Shadow Fixture", phone="9911001996")
        r = c.post("/api/register", data=data, files={"photo_file": ("fixture.jpg", PORTRAIT, "image/jpeg")})
        # Whatever the outcome of the rest of registration, the quality gate must not be its cause.
        if r.status_code in (422, 503):
            assert r.json()["detail"].get("reason") not in ("FACE_TOO_SMALL", "FACE_BLURRY", "FACE_CHECK_UNAVAILABLE")
    finally:
        # Shadow registration can succeed and store a photo; always clean up.
        _restore_stores(M, users_before, photos_before)


def test_api_photo_upload_enforce_rejects_and_keeps_old_photo(M, monkeypatch):
    """The /api/photo/upload route must run the quality gate in enforce mode too:
    a rejected replacement upload never overwrites the member's live photo."""
    monkeypatch.setenv("PHOTO_QUALITY_V2", "enforce")
    _patch_face_ok(monkeypatch, M)
    from fastapi.testclient import TestClient
    c = TestClient(M.app)
    users_before = list(M.DB_USERS)
    photos_before = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    try:
        _patch_quality(monkeypatch, _ok())
        data = dict(_REG, full_name="Quality Upload Fixture", phone="9911001995")
        r = c.post("/api/register", data=data, files={"photo_file": ("fixture.jpg", PORTRAIT, "image/jpeg")})
        assert r.status_code == 200, r.text
        tsap_id, token = r.json()["tsap_id"], r.json()["auth_token"]
        u = M._find_user(tsap_id)
        old_photo = u["photo_url"]
        _patch_quality(monkeypatch, _bad("FACE_BLURRY"))
        r2 = c.post("/api/photo/upload", data={"tsap_id": tsap_id},
                    files={"file": ("fixture.jpg", PORTRAIT, "image/jpeg")},
                    headers={"X-Tsap-Token": token})
        assert r2.status_code == 422 and r2.json()["detail"]["reason"] == "FACE_BLURRY"
        assert u["photo_url"] == old_photo and u["photo_status"] == "pending"
        _patch_quality(monkeypatch, _bad("FACE_CHECK_UNAVAILABLE"))
        r3 = c.post("/api/photo/upload", data={"tsap_id": tsap_id},
                    files={"file": ("fixture.jpg", PORTRAIT, "image/jpeg")},
                    headers={"X-Tsap-Token": token})
        # Changed 26 Dec: an unavailable face check passes, so this replacement DOES
        # land - marked unjudged, and still pending, so it is not live on its own. That
        # the member's previous approved photo is replaced here is the cost of the trade,
        # and _photo_approval_gate is what keeps the new one from riding a profile approval.
        assert r3.status_code == 200, r3.text
        assert (u.get("photo_checks") or {}).get("face_check") == "unavailable"
        assert u["photo_status"] == "pending"
        assert u["photo_url"] != old_photo
    finally:
        _restore_stores(M, users_before, photos_before)


def _png_bytes():
    import io
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (1080, 2400), (240, 240, 240)).save(b, format="PNG")
    return b.getvalue()


def test_gate_shadow_records_synthetic_signals_without_rejecting(M, monkeypatch):
    monkeypatch.setenv("PHOTO_QUALITY_V2", "shadow")
    _patch_quality(monkeypatch, _bad())
    checks, staff = {}, {}
    asyncio.run(M._photo_quality_gate(_png_bytes(), checks, staff))
    assert staff["synthetic_signals"]["maybe_screenshot"] is True
    assert "synthetic_signals" not in checks  # never in the member-facing checks


def test_gate_shadow_synthetic_failure_is_swallowed(M, monkeypatch):
    import photo_quality as Q
    monkeypatch.setenv("PHOTO_QUALITY_V2", "shadow")
    _patch_quality(monkeypatch, _bad())
    def boom(data): raise RuntimeError("x")
    monkeypatch.setattr(Q, "synthetic_signals", boom)
    checks, staff = {}, {}
    asyncio.run(M._photo_quality_gate(b"img", checks, staff))
    assert staff == {} and checks["quality_mode"] == "shadow"


def test_gate_enforce_and_off_do_not_record_synthetic_signals(M, monkeypatch):
    import photo_quality as Q
    called = []
    monkeypatch.setattr(Q, "synthetic_signals", lambda d: called.append(1) or {})
    monkeypatch.delenv("PHOTO_QUALITY_V2", raising=False)
    checks, staff = {}, {}
    asyncio.run(M._photo_quality_gate(_png_bytes(), checks, staff))
    monkeypatch.setenv("PHOTO_QUALITY_V2", "enforce")
    _patch_quality(monkeypatch, {"ok": True, "checks": {"face_sharp": 99.0}})
    asyncio.run(M._photo_quality_gate(_png_bytes(), checks, staff))
    assert called == [] and staff == {} and "synthetic_signals" not in checks


def test_gate_synthetic_runs_in_threadpool(M, monkeypatch):
    """B2: the ~200 ms decode must not run on the event loop."""
    import threading
    import photo_quality as Q
    monkeypatch.setenv("PHOTO_QUALITY_V2", "shadow")
    _patch_quality(monkeypatch, _ok())
    seen = {}

    async def go():
        seen["loop"] = threading.get_ident()
        def fake(data):
            seen["worker"] = threading.get_ident()
            return {"maybe_screenshot": False}
        monkeypatch.setattr(Q, "synthetic_signals", fake)
        await M._photo_quality_gate(b"img", {}, {})

    asyncio.run(go())
    assert seen["worker"] != seen["loop"]


def test_api_synthetic_signals_staff_only(M, monkeypatch):
    """B1: neither the upload response, the register response nor the owner GET
    carries synthetic_signals; the stored staff record and the admin queue do."""
    monkeypatch.setenv("PHOTO_QUALITY_V2", "shadow")
    _patch_face_ok(monkeypatch, M)
    _patch_quality(monkeypatch, _ok())
    monkeypatch.setattr(Q, "synthetic_signals", lambda d: {"maybe_screenshot": True, "maybe_illustration": False})
    from fastapi.testclient import TestClient
    c = TestClient(M.app)
    users_before = list(M.DB_USERS)
    photos_before = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    try:
        data = dict(_REG, full_name="Quality Staff Fixture", phone="9911001996")
        r = c.post("/api/register", data=data, files={"photo_file": ("fixture.jpg", PORTRAIT, "image/jpeg")})
        assert r.status_code == 200, r.text
        assert "synthetic_signals" not in r.text
        tsap_id, token = r.json()["tsap_id"], r.json()["auth_token"]
        hdr = {"X-Tsap-Token": token}
        # R2-B1: a new member views their profile right after registering, before any upload.
        r1 = c.get(f"/api/profile/{tsap_id}", headers=hdr)
        assert r1.status_code == 200, r1.text
        assert "synthetic_signals" not in r1.text and "photo_staff_hints" not in r1.text
        assert "synthetic_signals" not in M._find_user(tsap_id)["photo_checks"]
        assert M._find_user(tsap_id)["photo_staff_hints"]["synthetic_signals"]["maybe_screenshot"] is True
        r2 = c.post("/api/photo/upload", data={"tsap_id": tsap_id},
                    files={"file": ("fixture.jpg", PORTRAIT, "image/jpeg")}, headers=hdr)
        assert r2.status_code == 200, r2.text
        assert "synthetic_signals" not in r2.text and "maybe_screenshot" not in r2.text
        r3 = c.get(f"/api/profile/{tsap_id}", headers=hdr)
        assert r3.status_code == 200, r3.text
        assert "synthetic_signals" not in r3.text and "photo_staff_hints" not in r3.text
        u = M._find_user(tsap_id)
        assert u["photo_staff_hints"]["synthetic_signals"]["maybe_screenshot"] is True
        assert "synthetic_signals" not in u["photo_checks"]
        monkeypatch.setattr(M, "require_admin", lambda *a, **k: None)
        out = M.admin_photos_pending(None)
        items = out.get("queue") or out.get("items") or out.get("pending") or []
        mine = [x for x in items if x.get("tsap_id") == tsap_id and x.get("kind") == "photo"]
        assert mine and mine[0]["checks"]["synthetic_signals"]["maybe_screenshot"] is True
    finally:
        _restore_stores(M, users_before, photos_before)


def test_off_mode_register_stores_no_staff_hints_key(M, monkeypatch):
    monkeypatch.delenv("PHOTO_QUALITY_V2", raising=False)
    _patch_face_ok(monkeypatch, M)
    from fastapi.testclient import TestClient
    c = TestClient(M.app)
    users_before = list(M.DB_USERS)
    photos_before = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    try:
        data = dict(_REG, full_name="Quality Off Fixture", phone="9911001997")
        r = c.post("/api/register", data=data, files={"photo_file": ("fixture.jpg", PORTRAIT, "image/jpeg")})
        assert r.status_code == 200, r.text
        assert "photo_staff_hints" not in M._find_user(r.json()["tsap_id"])
    finally:
        _restore_stores(M, users_before, photos_before)
