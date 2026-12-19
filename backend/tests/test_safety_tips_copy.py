"""Every safety tip ships readable English, and the English is English.

The /en/safety page rendered all six tip cards in Telugu until this was fixed: the API
carried title_en/en for every tip and the page never used them. This pins the payload
side, so a tip added later without English copy fails here rather than on a page a
member cannot read.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import safety  # noqa: E402

TELUGU_BLOCK = range(0x0C00, 0x0C80)


def _has_telugu(text: str) -> bool:
    return any(ord(ch) in TELUGU_BLOCK for ch in text)


def test_every_tip_carries_both_languages():
    tips = safety.safety_tips()
    assert len(tips) == 6
    for tip in tips:
        for field in ("title", "telugu", "title_en", "en"):
            assert str(tip.get(field, "")).strip(), f"{field} is missing on {tip.get('title_en') or tip.get('title')}"


def test_the_english_side_has_no_telugu_script():
    for tip in safety.safety_tips():
        assert not _has_telugu(tip["title_en"]), tip["title_en"]
        assert not _has_telugu(tip["en"]), tip["en"]


def test_the_telugu_side_is_telugu():
    for tip in safety.safety_tips():
        assert _has_telugu(tip["title"]), tip["title"]
        assert _has_telugu(tip["telugu"]), tip["telugu"]


def test_the_six_english_tips_are_six_different_instructions():
    assert len({tip["en"] for tip in safety.safety_tips()}) == 6
    assert len({tip["title_en"] for tip in safety.safety_tips()}) == 6
