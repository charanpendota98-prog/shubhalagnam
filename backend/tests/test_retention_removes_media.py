"""A swept member's files must go with the record.

The sweep archived the profile and removed it from the live store, but the photo, the
card, the voice intro and the jathakam stayed on disk. So the site stopped showing a
departed member while their photograph sat in storage - and a file that was never deleted
cannot be un-leaked, which is why this belongs on the sweep and not on a later cleanup.

Both halves are asserted: the swept member's files are gone, and a member who was not
swept keeps theirs. Without the second half the test would pass on a function that deleted
the whole media directory.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("retention-media")
os.environ["APP_ENV"] = "test"
os.environ["TSAP_AUTH_MODE"] = "enforced"
os.environ["STATUS_REFRESH_SECONDS"] = "0"

import main  # noqa: E402


def _member(tsap_id: str, phone: str) -> dict:
    return {
        "tsap_id": tsap_id,
        "full_name": f"Member {tsap_id}",
        "phone": phone,
        "gender": "Female",
        "age": 30,
        "caste": "Reddy",
        "district": "Hyderabad",
        "state": "TS",
        "status": "approved",
        "is_approved": True,
        "account_status": "active",
        "photo_status": "approved",
        "photo_url": f"/photos/{tsap_id}.jpg",
        "photo_urls": [f"/photos/{tsap_id}.jpg"],
        "voice_url": f"/voice/{tsap_id}.webm",
        "jathakam_url": f"/jathakam/{tsap_id}.pdf",
        "credits": 0,
        "wallet": 0,
        "plan": "FREE",
        "created_at": "2020-01-01T00:00:00",
    }


def _touch(directory: str, name: str) -> str:
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, name)
    with open(path, "wb") as fh:
        fh.write(b"x")
    return path


def test_a_swept_member_takes_their_files_with_them():
    old = _member("GONE1", "9500000001")
    keep = _member("STAY1", "9500000002")
    keep["created_at"] = "2026-12-01T00:00:00"
    main.DB_USERS[:] = [old, keep]

    files = {
        "gone_photo": _touch(main.PHOTO_MEDIA_DIR, "GONE1.jpg"),
        "gone_voice": _touch(main.VOICE_MEDIA_DIR, "GONE1.webm"),
        "gone_jathakam": _touch(main.JATHAKAM_MEDIA_DIR, "GONE1.pdf"),
        "gone_card": _touch(main.CARD_MEDIA_DIR, "GONE1.png"),
        "stay_photo": _touch(main.PHOTO_MEDIA_DIR, "STAY1.jpg"),
        "stay_card": _touch(main.CARD_MEDIA_DIR, "STAY1.png"),
    }
    for path in files.values():
        assert os.path.isfile(path)

    result = main._retention_cycle(years=3)

    assert result["deleted"] == 1, result
    for name in ("gone_photo", "gone_voice", "gone_jathakam", "gone_card"):
        assert not os.path.exists(files[name]), (
            f"{name} must be deleted with the record: a file that was never deleted cannot "
            "be un-leaked"
        )
    for name in ("stay_photo", "stay_card"):
        assert os.path.isfile(files[name]), f"{name} belongs to a member who was not swept"
