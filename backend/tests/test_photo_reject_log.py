"""A refusal leaves exactly one row; an acceptance leaves none.

A refused upload is never stored, so the photo directory only ever holds survivors and
a directory audit can only count what got through. This log is the record of what did
not - the reason code, the focus and compression scores, and the declared size, with no
image, no filename and no member identifier.
"""
from __future__ import annotations

import io
import json
import os
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

if "main" not in sys.modules:
    isolate_test_stores("photo-reject-log")
    os.environ.update({
        "APP_ENV": "test", "TSAP_AUTH_MODE": "enforce",
        "TSAP_AUTH_SECRET": "pytest-reject-log-" + "x" * 40,
        "ADMIN_KEY": "pytest-reject-log-admin-" + "x" * 40,
        "STAFF_KEY": "reject-log-staff-" + "x" * 40,
    })

LOG = Path(os.environ["TMPDIR"] if os.environ.get("TMPDIR") else "/tmp") / "photo_rejects_test.jsonl"
os.environ["PHOTO_REJECT_LOG"] = str(LOG)

from fastapi.testclient import TestClient  # noqa: E402

import hardening as H  # noqa: E402
import main as M  # noqa: E402

CLIENT = TestClient(M.app)


@pytest.fixture(autouse=True)
def _fresh_log():
    LOG.write_text("", encoding="utf-8")
    M.check_photo_face = lambda data: {"ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
                                       "checks": {"face_eligibility": "one_face_detected",
                                                  "face_box": [1, 1, 10, 10]}}
    M.check_photo_text = lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}}
    H.RL_DISABLED = True
    yield


def _rows() -> list[dict]:
    if not LOG.exists():
        return []
    return [json.loads(line) for line in LOG.read_text(encoding="utf-8").splitlines() if line.strip()]


def _jpeg(image: Image.Image, quality: int = 95) -> bytes:
    buf = io.BytesIO()
    image.save(buf, "JPEG", quality=quality)
    return buf.getvalue()


def _flat_photo() -> bytes:
    """One colour: no detail at all, so the validator refuses it."""
    return _jpeg(Image.new("RGB", (900, 1200), (200, 200, 200)))


def _good_photo() -> bytes:
    """A face-ish portrait with texture, the shape the validator accepts."""
    w, h = 900, 1200
    img = Image.new("RGB", (w, h), (214, 178, 150))
    d = ImageDraw.Draw(img)
    d.ellipse((w * 0.22, h * 0.10, w * 0.78, h * 0.62), fill=(226, 188, 158))
    d.rectangle((0, h * 0.72, w, h), fill=(90, 40, 60))
    d.ellipse((w * 0.10, h * 0.02, w * 0.90, h * 0.28), fill=(30, 22, 20))
    for i in range(140):
        x = w * 0.10 + i * (w * 0.80) / 140
        d.line((x, h * 0.03, x + 8, h * 0.26), fill=(70, 55, 50), width=2)
    return _jpeg(img)


def _upload(data: bytes):
    # An unattached upload is an admin operation, so the request carries the admin key;
    # that gets the file to the validator, which is what this test is about.
    return CLIENT.post("/api/photo/upload",
                       files={"file": ("probe.jpg", data, "image/jpeg")},
                       data={"tsap_id": ""},
                       headers={"x-admin-key": H.ADMIN_KEY})


def test_a_refusal_writes_exactly_one_row():
    response = _upload(_flat_photo())
    assert response.status_code == 422, response.text
    rows = _rows()
    assert len(rows) == 1, rows
    row = rows[0]
    assert row["reason"], row
    assert row["stage"] == "validate"
    assert set(row) == {"at", "stage", "reason", "blur_score", "jpeg_density", "w", "h", "kb", "reject_cause"}
    # No image, no filename, no member: the row must be safe to read in a report.
    assert "filename" not in row and "tsap_id" not in row and "image" not in row
    assert row["w"] == 900 and row["h"] == 1200


def test_an_acceptance_writes_no_row():
    response = _upload(_good_photo())
    # Whether the upload is allowed for an anonymous caller is not this test's subject;
    # what matters is that nothing was refused, so nothing was logged.
    assert response.status_code != 422, response.text
    assert _rows() == []


def test_the_row_carries_the_scores_that_decide_focus_and_compression():
    _upload(_flat_photo())
    row = _rows()[0]
    assert "blur_score" in row and "jpeg_density" in row
    # A flat image is refused before the density check runs, so density is honestly null
    # rather than invented.
    assert row["reason"] == "FLAT"
