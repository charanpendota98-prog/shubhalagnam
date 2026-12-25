"""The distribution tool, proved on synthetic fixtures only.

No member photo may enter this repository, so the tool is proved on images built
from the public-domain fixture the other photo tests already use. What the test
pins is the tool's behaviour, not a distribution: the table's columns, the two
size rules disagreeing on the same face, the sharpness counts, the unreadable
row, and the promise that the store is not written to.
"""
from __future__ import annotations

import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
TOOL = REPO / "deploy" / "ci" / "photo-sharp-distribution.py"
FIXTURE = HERE / "fixtures" / "nasa-astronaut.jpg"

# No skipif on the tool's presence: a test that goes green because the thing it
# tests is missing is the failure mode this repository keeps paying for. If the
# tool moves, these fail and say so.


def _jpeg(im, quality=92):
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality)
    return buf.getvalue()


def _portrait_2x():
    """The fixture at 2x: the same face with about 179 px of width."""
    src = Image.open(io.BytesIO(FIXTURE.read_bytes())).convert("RGB")
    return src.resize((1024, 1024), Image.LANCZOS)


def _blurred_face():
    im = _portrait_2x()
    w, h = im.size
    box = (int(w * .29), int(h * .08), int(w * .59), int(h * .40))
    im.paste(im.crop(box).filter(ImageFilter.GaussianBlur(2.5)), box)
    return im


def _tall_canvas():
    """A large face in a tall frame: passes a pixel width, fails a width-or-height
    fraction. This is the shape the real member store showed, and the reason the
    two rules are compared in one run."""
    canvas = Image.new("RGB", (1024, 2000), (240, 240, 240))
    canvas.paste(_portrait_2x(), (0, 0))
    return canvas


@pytest.fixture()
def store_and_media(tmp_path):
    media = tmp_path / "photos"
    media.mkdir()
    (media / "MV9001-aaaa.jpg").write_bytes(_jpeg(_portrait_2x()))
    (media / "MV9002-bbbb.jpg").write_bytes(_jpeg(_blurred_face()))
    (media / "MV9004-cccc.jpg").write_bytes(_jpeg(_tall_canvas()))
    store = {
        "users": [
            {"tsap_id": "MV9001", "photo_url": "/photos/MV9001-aaaa.jpg",
             "photo_checks": {"blur_score": 500.0, "w": 1024, "h": 1024}},
            {"tsap_id": "MV9002", "photo_url": "/photos/MV9002-bbbb.jpg",
             "photo_checks": {"blur_score": 300.0, "w": 1024, "h": 1024}},
            {"tsap_id": "MV9003", "photo_url": "/photos/MV9003-missing.jpg",
             "photo_checks": {}},
            {"tsap_id": "MV9004", "photo_url": "/photos/MV9004-cccc.jpg",
             "photo_checks": {"w": 1024, "h": 2000}},
        ]
    }
    path = tmp_path / "store.json"
    path.write_text(json.dumps(store, indent=1))
    return path, media


def _run(store, media, *extra):
    return subprocess.run(
        [sys.executable, str(TOOL), "--store", str(store), "--media", str(media),
         "--backend", str(REPO / "backend"), *extra],
        capture_output=True, text=True, timeout=300, check=False)


def test_tool_reports_each_photo_and_does_not_write_the_store(store_and_media):
    store, media = store_and_media
    before = hashlib.sha256(store.read_bytes()).hexdigest()
    listing_before = sorted(p.name for p in store.parent.iterdir())

    proc = _run(store, media, "--json")
    assert proc.returncode == 0, proc.stderr

    after = hashlib.sha256(store.read_bytes()).hexdigest()
    assert after == before, "the tool must not modify the store"
    assert sorted(p.name for p in store.parent.iterdir()) == listing_before, "the tool wrote next to the store"

    data = json.loads(proc.stdout)
    rows = {r["tsap_id"]: r for r in data["rows"]}
    assert set(rows) == {"MV9001", "MV9002", "MV9003", "MV9004"}

    # A sharp portrait is measured, and its face box is reported in pixels.
    assert rows["MV9001"]["verdict"] == "OK"
    assert rows["MV9001"]["face_w_px"] >= 100
    assert rows["MV9001"]["face_sharp"] >= 120

    # A blurred face is refused for sharpness, not size, and the number is recorded.
    assert rows["MV9002"]["verdict"] == "FACE_BLURRY"
    assert rows["MV9002"]["face_sharp"] < 120

    # A member whose file is missing is a row with a reason, not a crash.
    assert rows["MV9003"]["error"] and rows["MV9003"]["face_sharp"] is None

    # The tall frame: refused by the fraction rule, accepted by the pixel rule.
    assert rows["MV9004"]["verdict"] == "FACE_TOO_SMALL"
    assert rows["MV9004"]["face_w_px"] >= 100


def test_tool_summarises_both_size_rules_and_the_sharpness_band(store_and_media):
    store, media = store_and_media
    proc = _run(store, media, "--json", "--floor", "90", "--face-px", "100", "--frac", "0.12")
    assert proc.returncode == 0, proc.stderr
    s = json.loads(proc.stdout)["summary"]

    assert s["photos"] == 4
    assert s["measured"] == 3
    assert s["unreadable"] == 1
    assert s["refused_at_shipped_floor"] == 1          # the blurred one
    assert s["between_the_two_floors"] == 0            # nothing in the 90..120 band

    # The two size rules disagree on exactly one photo, and the summary says which.
    assert s["size_refused_by_fraction"] == ["MV9004"]
    assert s["size_refused_by_pixels"] == []
    assert s["rescued_by_pixels"] == ["MV9004"]
    assert s["newly_refused_by_pixels"] == []


def test_tool_prints_the_code_it_measured_with(store_and_media):
    """A number without the code that produced it is not evidence, so the tool
    names the sha256 of the photo_quality.py it imported."""
    store, media = store_and_media
    proc = _run(store, media)
    assert proc.returncode == 0, proc.stderr
    assert "photo_quality.py sha256" in proc.stdout
    assert "store sha256" in proc.stdout
    expected = hashlib.sha256((REPO / "backend" / "photo_quality.py").read_bytes()).hexdigest()
    assert expected in proc.stdout


def test_tool_refuses_a_store_or_media_path_that_is_not_there(tmp_path):
    proc = _run(tmp_path / "nope.json", tmp_path)
    assert proc.returncode != 0
    assert "no store at" in (proc.stdout + proc.stderr)
