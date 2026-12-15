"""Photo duplicate detection: proven with true positives, false-positive guards
and one documented false negative.

The corpus is the same synthetic generator the calibration script uses, so the
numbers in these tests are the numbers in the calibration report.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest
from PIL import Image

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "scripts"))

import calibrate_photo_dup as corpus  # noqa: E402
import photo_dup  # noqa: E402


def _fp(im, box):
    return photo_dup.fingerprint(corpus._encode(im), box)


@pytest.fixture(scope="module")
def people():
    im, box = corpus.portrait(3)
    return {"im": im, "box": box, "fp": _fp(im, box)}


def _verdict(data, box, reference):
    return photo_dup.compare(reference, photo_dup.fingerprint(data, box))


# ---- true positives: the same photo, re-shared the way members re-share it ----

def test_identical_file_is_flagged(people):
    assert _verdict(corpus._encode(people["im"]), people["box"], people["fp"])["verdict"] == "same_file"


@pytest.mark.parametrize("label", ["reencoded_q55", "resized_60", "crop_8pct", "bright_12", "blur_1"])
def test_transformed_copy_of_same_photo_is_near_duplicate(people, label):
    data, box = corpus.variants(people["im"], people["box"])[label]
    result = _verdict(data, box, people["fp"])
    assert result["verdict"] == "near_duplicate", (label, result)


# ---- false-positive guards: different people must not be flagged ----

def test_different_people_are_not_flagged():
    a, box_a = corpus.portrait(3)
    b, box_b = corpus.portrait(7)
    assert photo_dup.compare(_fp(a, box_a), _fp(b, box_b))["verdict"] == "different"


def test_different_people_in_one_studio_are_not_flagged():
    """The worst false-positive case: same backdrop, same pose, same crop."""
    a, box_a = corpus.portrait(41, studio=1)
    b, box_b = corpus.portrait(42, studio=1)
    result = photo_dup.compare(_fp(a, box_a), _fp(b, box_b))
    assert result["verdict"] != "near_duplicate", result


def test_a_genuine_member_reuploading_their_own_photo_matches_themselves():
    """Re-registering with the same photo is a duplicate-account signal, not a
    fake-photo signal; best_match must still name the account, and excluding the
    member's own id must clear it."""
    im, box = corpus.portrait(11)
    fp = _fp(im, box)
    known = {"MV1001": fp}
    owner, match = photo_dup.best_match(photo_dup.fingerprint(corpus._encode(im), box), known)
    assert owner == "MV1001" and match["verdict"] == "same_file"
    owner2, match2 = photo_dup.best_match(fp, known, exclude="MV1001")
    assert owner2 is None and match2 is None


# ---- documented false negative ----

def test_mirrored_photo_is_not_detected_and_that_is_known():
    """A left-right flipped copy is a real evasion this detector misses: the
    calibration script reports it, and the design answer is a face-embedding
    model, not a looser hash threshold (which would flag different people)."""
    im, box = corpus.portrait(5)
    mirrored = im.transpose(Image.FLIP_LEFT_RIGHT)
    result = photo_dup.compare(_fp(im, box), _fp(mirrored, box))
    assert photo_dup.rank(result["verdict"]) < 2, result


# ---- robustness ----

def test_undecodable_bytes_raise_and_never_crash_the_caller():
    with pytest.raises(ValueError):
        photo_dup.fingerprint(b"not an image")


def test_malformed_fingerprints_compare_as_unknown():
    assert photo_dup.compare({}, {})["verdict"] == "unknown"
    assert photo_dup.compare({"dh": "x"}, {"dh": [1, 2, 3]})["verdict"] == "unknown"
    assert photo_dup.compare(None, {"dh": [1, 2, 3]})["verdict"] == "unknown"


def test_unusual_but_valid_upload_does_not_raise(people):
    """A square, a panorama and a tiny-but-legal image must not throw."""
    for size in ((600, 600), (1600, 400), (64, 64)):
        im = people["im"].resize(size)
        assert photo_dup.fingerprint(corpus._encode(im), None)["dh"]


def test_fingerprint_stays_small():
    """Stored on every profile: the JSON has to stay small in the core store."""
    fp = photo_dup.fingerprint(corpus._encode(corpus.portrait(2)[0]), None)
    assert len(str(fp)) < 1200
