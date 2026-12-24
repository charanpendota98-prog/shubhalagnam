"""PHOTO_DUP_GATE wiring at the main.py level. Flag default OFF.
Disposable fixture only. main is imported inside a fixture after store isolation."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import photo_quality as Q  # noqa: E402

PORTRAIT = (Path(__file__).parent / "fixtures" / "nasa-astronaut.jpg").read_bytes()


@pytest.fixture(scope="module")
def M():
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true")
    os.environ.pop("PHOTO_DUP_GATE", None)
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores
        isolate_test_stores("photo-dup-wiring")
    import main
    return main


def _with_known(M, monkeypatch, owner="OTHER-1"):
    h = Q.phash(PORTRAIT)
    monkeypatch.setattr(M, "DB_USERS", [{"tsap_id": owner, "photo_checks": {"phash": format(h, "016x")}}])


def test_flag_off_records_phash_never_rejects(M, monkeypatch):
    monkeypatch.delenv("PHOTO_DUP_GATE", raising=False)
    _with_known(M, monkeypatch)
    checks = {}
    M._photo_dup_check(PORTRAIT, checks)
    assert checks["phash"] == format(Q.phash(PORTRAIT), "016x")


@pytest.mark.parametrize("val", ["", "0", "off", "yes-please", "shadow"])
def test_unrecognised_flag_values_are_off(M, monkeypatch, val):
    monkeypatch.setenv("PHOTO_DUP_GATE", val)
    _with_known(M, monkeypatch)
    M._photo_dup_check(PORTRAIT, {})


@pytest.mark.parametrize("val", ["1", "true", "on", "ON"])
def test_flag_on_rejects_reuse_on_another_profile(M, monkeypatch, val):
    monkeypatch.setenv("PHOTO_DUP_GATE", val)
    _with_known(M, monkeypatch)
    with pytest.raises(M.HTTPException) as ei:
        M._photo_dup_check(PORTRAIT, {})
    d = ei.value.detail
    assert ei.value.status_code == 422 and d["reason"] == "PHOTO_REUSED" and d["en"] and d["te"]


def test_flag_on_own_photo_is_not_a_duplicate(M, monkeypatch):
    monkeypatch.setenv("PHOTO_DUP_GATE", "on")
    _with_known(M, monkeypatch, owner="ME-1")
    checks = {}
    M._photo_dup_check(PORTRAIT, checks, exclude_tid="ME-1")
    assert "phash" in checks


def test_flag_on_no_match_passes_and_bad_stored_hash_ignored(M, monkeypatch):
    monkeypatch.setenv("PHOTO_DUP_GATE", "on")
    monkeypatch.setattr(M, "DB_USERS", [
        {"tsap_id": "A", "photo_checks": {"phash": "zz-not-hex"}},
        {"tsap_id": "B", "photo_checks": None},
        "not-a-dict",
        {"tsap_id": "C", "photo_checks": {"phash": format(~Q.phash(PORTRAIT) & (2**64 - 1), "016x")}},
    ])
    M._photo_dup_check(PORTRAIT, {})


def test_undecodable_bytes_do_not_500(M, monkeypatch):
    monkeypatch.setenv("PHOTO_DUP_GATE", "on")
    checks = {}
    M._photo_dup_check(b"not an image", checks)
    assert "phash" not in checks


# ---- API-level wiring (register and /api/photo/upload) ----
_REG = {
    "gender": "Bride", "full_name": "Dup Gate Fixture", "dob": "1998-01-15",
    "password": "isolated-test-only", "religion": "Hindu", "caste": "Reddy",
    "state": "TS", "district": "Hyderabad", "photo_private": "false",
    "family_type": "Nuclear",
    "height": "5'5\"",
    "marital_status": "Pelli Kaledu",
    "job": "Software Engineer",
    "salary": "5-10 Lakh",
    "photo_consent_confirmed": "true", "consent_confirmed": "true",
}


def _face_ok(monkeypatch, M):
    monkeypatch.setattr(M, "check_photo_face", lambda data: {
        "ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
        "checks": {"face_eligibility": "one_face_detected", "face_count": 1}})


def _register(c, phone, photo=PORTRAIT):
    return c.post("/api/register", data=dict(_REG, phone=phone, full_name="Dup Fixture " + phone[-4:].translate(str.maketrans("0123456789", "abcdefghij"))),
                  files={"photo_file": ("fixture.jpg", photo, "image/jpeg")})


def _upload(c, tsap_id, token, photo=PORTRAIT):
    # A client that also carries a session cookie must send the CSRF token, exactly
    # like a browser. Without this the result depended on whether an earlier test
    # module had switched the global MEMBER_COOKIE_SESSIONS mode on.
    return c.post("/api/photo/upload", data={"tsap_id": tsap_id},
                  files={"file": ("fixture.jpg", photo, "image/jpeg")},
                  headers={"X-Tsap-Token": token,
                           "X-CSRF-Token": c.cookies.get("mv_member_csrf", "")})


def _different_photo():
    import io
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (600, 800), (200, 200, 200))
    d = ImageDraw.Draw(im)
    for i in range(0, 600, 40):
        d.rectangle([i, 0, i + 20, 800], fill=(20 + i % 200, 90, 160))
    b = io.BytesIO()
    im.save(b, format="JPEG", quality=90)
    return b.getvalue()


@pytest.fixture
def api(M, monkeypatch):
    from fastapi.testclient import TestClient
    _face_ok(monkeypatch, M)
    monkeypatch.delenv("PHOTO_DUP_GATE", raising=False)
    monkeypatch.delenv("PHOTO_QUALITY_V2", raising=False)
    import hardening
    # Process-wide limiter: don't consume (or be blocked by) quota shared with other suites.
    monkeypatch.setattr(hardening, "RL_DISABLED", True)
    users_before = list(M.DB_USERS)
    M.DB_USERS[:] = []          # start empty: other suites leave the same portrait on their profiles
    M._reindex_users()
    photos_before = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    yield TestClient(M.app)
    for p in set(Path(M.PHOTO_MEDIA_DIR).glob("*")) - photos_before:
        p.unlink()
    M.DB_USERS[:] = users_before
    M._reindex_users()


def test_api_register_flag_on_rejects_copy_of_another_members_photo(M, api, monkeypatch):
    r = _register(api, "9911002001")
    assert r.status_code == 200, r.text
    assert M._find_user(r.json()["tsap_id"])["photo_checks"]["phash"]
    monkeypatch.setenv("PHOTO_DUP_GATE", "on")
    users = list(M.DB_USERS)
    photos = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    r2 = _register(api, "9911002002")
    assert r2.status_code == 422 and r2.json()["detail"]["reason"] == "PHOTO_REUSED"
    assert M.DB_USERS == users and set(Path(M.PHOTO_MEDIA_DIR).glob("*")) == photos


def test_api_register_flag_off_accepts_copy(M, api):
    assert _register(api, "9911002003").status_code == 200
    assert _register(api, "9911002004").status_code == 200


def test_api_register_flag_on_accepts_a_different_photo(M, api, monkeypatch):
    assert _register(api, "9911002005").status_code == 200
    monkeypatch.setenv("PHOTO_DUP_GATE", "on")
    r = _register(api, "9911002006", _different_photo())
    assert not (r.status_code == 422 and r.json().get("detail", {}).get("reason") == "PHOTO_REUSED")


def test_api_upload_flag_on_own_reupload_ok_but_another_members_copy_rejected(M, api, monkeypatch):
    a = _register(api, "9911002007")
    assert a.status_code == 200, a.text
    monkeypatch.setenv("PHOTO_DUP_GATE", "on")
    a_id, a_tok = a.json()["tsap_id"], a.json()["auth_token"]
    own = _upload(api, a_id, a_tok)
    assert own.status_code == 200, own.text           # owner re-uploading their own photo
    monkeypatch.delenv("PHOTO_DUP_GATE")
    b = _register(api, "9911002008", _different_photo())
    assert b.status_code == 200, b.text
    monkeypatch.setenv("PHOTO_DUP_GATE", "on")
    b_id, b_tok = b.json()["tsap_id"], b.json()["auth_token"]
    ub = M._find_user(b_id)
    before = ub["photo_url"]
    photos = set(Path(M.PHOTO_MEDIA_DIR).glob("*"))
    r = _upload(api, b_id, b_tok)                       # B uploads A's photo
    assert r.status_code == 422 and r.json()["detail"]["reason"] == "PHOTO_REUSED"
    assert ub["photo_url"] == before
    assert set(Path(M.PHOTO_MEDIA_DIR).glob("*")) == photos   # rejected upload writes no file


@pytest.mark.parametrize("dist,rejected", [(0, True), (6, True), (7, False), (64, False)])
def test_threshold_boundary(M, monkeypatch, dist, rejected):
    """Distance 6 is rejected, 7 is not: pins DUP_MAX_DISTANCE and the <= comparison."""
    monkeypatch.setenv("PHOTO_DUP_GATE", "on")
    h = Q.phash(PORTRAIT)
    other = h ^ ((1 << dist) - 1)
    assert Q.hamming(h, other) == dist
    monkeypatch.setattr(M, "DB_USERS", [{"tsap_id": "X", "photo_checks": {"phash": format(other, "016x")}}])
    if rejected:
        with pytest.raises(M.HTTPException):
            M._photo_dup_check(PORTRAIT, {})
    else:
        M._photo_dup_check(PORTRAIT, {})
