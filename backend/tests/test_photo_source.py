"""Metadata-only photo source signal.

Synthetic images only: every file here is drawn in this test, no member data.

What the tests hold:
  - a file that names a stock origin reaches a reviewer;
  - a forwarded photo with no metadata at all is NOT a signal, because WhatsApp and
    other messengers strip EXIF and that is the normal shape of a genuine upload;
  - a camera in the EXIF counts as evidence of an original photo and lowers the score;
  - nothing here rejects a registration.
"""
from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import photo_source  # noqa: E402

sys.path.insert(0, str(HERE / "scripts"))


def _portrait(seed: int = 101) -> bytes:
    """A synthetic portrait the photo pipeline accepts: the calibration corpus
    portrait plus per-pixel noise so it is not read as a blurry image. No member
    data and no external file."""
    import random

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


def _jpeg(exif: dict | None = None, size=(600, 800), fmt="JPEG") -> bytes:
    from PIL import Image

    im = Image.new("RGB", size, (180, 150, 130))
    buf = io.BytesIO()
    if exif:
        e = Image.Exif()
        for tag, value in exif.items():
            e[tag] = value
        im.save(buf, format=fmt, exif=e)
    else:
        im.save(buf, format=fmt)
    return buf.getvalue()


CAMERA = {271: "samsung", 272: "SM-A325F", 306: "2026:11:02 18:41:00"}
EDITED = {271: "samsung", 272: "SM-A325F", 305: "Adobe Photoshop 25.0"}


def test_a_camera_photo_is_not_flagged():
    sig = photo_source.signals(_jpeg(CAMERA), "IMG_20261102.jpg")
    assert sig["band"] == "clear"
    assert "CAMERA_EXIF" in [r["code"] for r in sig["reasons"]]
    assert sig["score"] == 0


def test_a_forwarded_photo_with_no_metadata_is_not_a_signal():
    """WhatsApp strips EXIF; that must never read as a fake photo."""
    sig = photo_source.signals(_jpeg(None), "IMG-20261102-WA0003.jpg")
    assert sig["band"] == "clear"
    assert "NO_EXIF" in [r["code"] for r in sig["reasons"]]
    assert sig["score"] == 0


def test_a_stock_filename_reaches_a_reviewer():
    sig = photo_source.signals(_jpeg(None), "shutterstock_1234567890.jpg")
    assert sig["band"] == "review"
    assert "STOCK_FILENAME" in [r["code"] for r in sig["reasons"]]


def test_a_stock_copyright_field_reaches_a_reviewer():
    sig = photo_source.signals(_jpeg({**CAMERA, 33432: "(c) Getty Images"}), "portrait.jpg")
    assert sig["band"] == "review"
    assert "STOCK_COPYRIGHT" in [r["code"] for r in sig["reasons"]]


def test_editing_your_own_camera_photo_is_not_a_signal():
    """A phone photo touched up in an editor is ordinary: the camera in the EXIF
    is stronger evidence than the editor tag, so the score stays at clear."""
    sig = photo_source.signals(_jpeg(EDITED), "IMG_20261102.jpg")
    assert sig["band"] == "clear"
    codes = [r["code"] for r in sig["reasons"]]
    assert "EDITING_SOFTWARE" in codes and "CAMERA_EXIF" in codes


def test_editing_software_without_a_camera_is_a_weak_signal():
    sig = photo_source.signals(_jpeg({305: "GIMP 2.10"}), "portrait.jpg")
    assert sig["band"] == "watch"
    assert "EDITING_SOFTWARE" in [r["code"] for r in sig["reasons"]]


def test_a_web_container_alone_stays_below_the_counting_threshold():
    """PNG with no metadata is a screenshot as often as a stock download, so the
    fact is recorded and the band stays clear rather than filling the counter."""
    sig = photo_source.signals(_jpeg(None, fmt="PNG"), "photo.png")
    assert sig["band"] == "clear"
    assert "WEB_CONTAINER" in [r["code"] for r in sig["reasons"]]


def test_unreadable_bytes_never_raise():
    sig = photo_source.signals(b"not an image", "IMG_1.jpg")
    assert sig["band"] in ("clear", "watch")
    assert isinstance(sig["facts"], dict)


def test_review_row_carries_staff_facing_text_only():
    sig = photo_source.signals(_jpeg(None), "istockphoto-42.jpg")
    row = photo_source.review_row("TSAP-FIXTURE", sig)
    assert row["kind"] == "photo_source"
    assert row["band"] == "review"
    assert row["kind_label_en"] and row["kind_label_te"]
    assert row["tsap_id"] == "TSAP-FIXTURE"
    # Nothing in the row is member-facing copy or a phone number.
    assert "phone" not in row


# ---- wiring: recorded for staff, never a rejection ----

@pytest.fixture(scope="module")
def M():
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true")
    os.environ.pop("TRUST_SIGNALS", None)
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores

        isolate_test_stores("photo-source-wiring")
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
    "family_type": "Nuclear",
    "height": "5'5\"",
    "marital_status": "Pelli Kaledu",
    "job": "Software Engineer",
    "salary": "5-10 Lakh",
    "photo_private": "false", "photo_consent_confirmed": "true", "consent_confirmed": "true",
}


def test_a_stock_photo_registers_and_is_recorded_for_staff(M, client, monkeypatch):
    monkeypatch.setenv("TRUST_SIGNALS", "shadow")
    data = dict(REG, phone="9848046813", full_name="Stock Photo Fixture")
    r = client.post("/api/register", data=data,
                    files={"photo_file": ("shutterstock_987654321.jpg", _portrait(211), "image/jpeg")})
    assert r.status_code == 200, "a metadata signal must never block a registration: " + r.text
    user = next((u for u in M.DB_USERS if str(u.get("phone")) == "9848046813"), None)
    assert user is not None
    recorded = (user.get("photo_staff_hints") or {}).get("photo_source") or {}
    assert recorded.get("band") == "review"
    assert "STOCK_FILENAME" in [r.get("code") for r in recorded.get("reasons", [])]
    # Staff-only: never in the member-readable checks.
    assert "photo_source" not in (user.get("photo_checks") or {})


def test_a_clean_photo_records_a_clear_result(M, client, monkeypatch):
    """A clean result must be stored, not dropped: absent has to mean "never ran"."""
    monkeypatch.setenv("TRUST_SIGNALS", "shadow")
    data = dict(REG, phone="9848048111", full_name="Clean Photo Fixture")
    r = client.post("/api/register", data=data,
                    files={"photo_file": ("IMG_20261219.jpg", _portrait(215), "image/jpeg")})
    assert r.status_code == 200, r.text
    user = next((u for u in M.DB_USERS if str(u.get("phone")) == "9848048111"), None)
    assert user is not None
    recorded = (user.get("photo_staff_hints") or {}).get("photo_source") or {}
    assert recorded.get("band") == "clear", recorded
    assert isinstance(recorded.get("reasons"), list)
    assert "note" in recorded
    # Still staff-only: never in the member-readable checks.
    assert "photo_source" not in (user.get("photo_checks") or {})


def test_a_rejected_upload_records_no_origin_signal(M, client, monkeypatch):
    """The origin check runs after the quality gate, so a file the pipeline refuses
    must leave nothing behind - not an empty hint, and not a misleading one."""
    monkeypatch.setenv("TRUST_SIGNALS", "shadow")
    monkeypatch.setattr(M, "check_photo_face", lambda data: {
        "ok": False, "reason": "FACE_BLURRY", "en": "blurry", "te": "blurry", "checks": {}})
    before = len(M.DB_USERS)
    data = dict(REG, phone="9848048222", full_name="Rejected Photo Fixture")
    r = client.post("/api/register", data=data,
                    files={"photo_file": ("shutterstock_111222333.jpg", _portrait(217), "image/jpeg")})
    assert r.status_code == 422, r.text
    assert len(M.DB_USERS) == before, "a rejected upload must not create a profile record"
    assert not any(str(u.get("phone")) == "9848048222" for u in M.DB_USERS)
    assert not any((u.get("photo_staff_hints") or {}).get("photo_source")
                   for u in M.DB_USERS if str(u.get("phone")) == "9848048222")


def test_the_flag_off_writes_nothing(M, client, monkeypatch):
    monkeypatch.delenv("TRUST_SIGNALS", raising=False)
    data = dict(REG, phone="9848047924", full_name="Flag Off Photo Fixture")
    r = client.post("/api/register", data=data,
                    files={"photo_file": ("shutterstock_555000111.jpg", _portrait(213), "image/jpeg")})
    assert r.status_code == 200, r.text
    user = next((u for u in M.DB_USERS if str(u.get("phone")) == "9848047924"), None)
    assert user is not None
    assert "photo_source" not in (user.get("photo_staff_hints") or {})
