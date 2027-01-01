"""A birth key is emitted only when it has a value, so withheld and never-filled are identical.

The defect, measured 2026-12-23 19:45 and again tonight: a member who filled her birth
details in and set them to named viewers came back ABSENT, while a member who never filled
them in came back PRESENT and empty. One comparison told any caller that this member has a
horoscope and chose to hide it.

The fix is one rule in the serializer: an empty birth key is not sent at all. Then every
non-owner view of every member - filled and withheld, filled and blocked, never filled - is
the same shape, and the note builder omits the line rather than explaining it, because
explaining it would rebuild the same oracle in words.

Red proof: put `u.get(key, "")` back (or drop the pop in interest.safe_user) and the first
case fails on the key sets.
"""
import json
import sys
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

import interest  # noqa: E402
import profile_grants as G  # noqa: E402
import topmatch  # noqa: E402

OWNER_FILLED = "MV-BIRTH-FILLED"
OWNER_BLANK = "MV-BIRTH-BLANK"
VIEWER = "MV-BIRTH-VIEWER"
SENTINELS = {"star": "SENTINEL-STAR", "rasi": "SENTINEL-RASI", "gothram": "SENTINEL-GOTHRAM"}


def _member(tsap_id, birth):
    row = {
        "tsap_id": tsap_id,
        "full_name": "Birth Grant Fixture",
        "gender": "Bride",
        "district": "Hyderabad",
        "state": "TS",
        "age": 27,
        "photo_status": "none",
        "birth_details_visibility": "per_viewer",
    }
    row.update(birth)
    return row


class _Grants:
    """per-viewer, no grant, not blocked: the ordinary viewer the leak was measured from."""

    def __enter__(self):
        self._saved = (G.setting, G.active_grant, G._blocked_pair, G._log_view,
                       G.current_viewer)
        # The filled member restricts to named viewers; the blank member is on the default
        # mode, which is the pairing the oracle was measured on: one row popped by the grant
        # branch, the other passed through with empty keys from u.get(key, "").
        G.setting = lambda owner_id, field: (G.MODE_PER_VIEWER if owner_id == OWNER_FILLED
                                             else "default")
        G.active_grant = lambda owner_id, viewer_id, field: None
        G._blocked_pair = lambda owner, viewer: False
        G._log_view = lambda *a, **k: None
        G.current_viewer = lambda: VIEWER
        return self

    def __exit__(self, *exc):
        (G.setting, G.active_grant, G._blocked_pair, G._log_view,
         G.current_viewer) = self._saved
        return False


class BirthGrantAbsentWhenEmpty(unittest.TestCase):
    def test_a_withheld_member_and_a_blank_member_serialize_identically(self):
        with _Grants():
            withheld = interest.safe_user(_member(OWNER_FILLED, SENTINELS))
            blank = interest.safe_user(_member(OWNER_BLANK, {}))
        for key in G.PUBLIC_BIRTH_KEYS:
            self.assertNotIn(key, withheld,
                             "%r must be ABSENT for a non-owner viewer, not present and empty" % key)
            self.assertNotIn(key, blank, "%r must be ABSENT for a blank member too" % key)
        # Two different members, so identity differs; everything a viewer could compare to
        # infer a horoscope must not.
        withheld_shape = {k: v for k, v in withheld.items() if k not in ("tsap_id", "full_name")}
        blank_shape = {k: v for k, v in blank.items() if k not in ("tsap_id", "full_name")}
        self.assertEqual(
            json.dumps(withheld_shape, sort_keys=True), json.dumps(blank_shape, sort_keys=True),
            "a filled-and-withheld member and a never-filled member must be identical to this "
            "viewer apart from who they are; any other difference is the oracle",
        )
        for value in SENTINELS.values():
            self.assertNotIn(value, json.dumps(withheld), "a withheld sentinel reached the payload")

    def test_the_owner_still_gets_her_own_values(self):
        with _Grants():
            G.current_viewer = lambda: OWNER_FILLED
            own = interest.safe_user(_member(OWNER_FILLED, SENTINELS))
        self.assertEqual({key: own.get(key) for key in G.PUBLIC_BIRTH_KEYS}, SENTINELS,
                         "the owner must still read her own birth details")

    def test_the_comparison_note_omits_the_line_instead_of_explaining_it(self):
        viewer = _member(VIEWER, {"star": "VIEWER-STAR"})
        withheld = _member(OWNER_FILLED, SENTINELS)
        gated = {key: value for key, value in withheld.items()
                 if key not in ("star", "rasi", "gothram", "dosham")}
        raw = topmatch.score_match_v2(viewer, withheld)
        safe = topmatch.score_match_v2(viewer, gated)
        raw_text = json.dumps([raw.get("breakdown"), raw.get("observations"), raw.get("differences")])
        safe_text = json.dumps([safe.get("breakdown"), safe.get("observations"), safe.get("differences")])
        self.assertIn("SENTINEL-STAR", raw_text,
                      "control: scoring the raw record is what quoted the star back")
        for value in SENTINELS.values():
            self.assertNotIn(value, safe_text, "a withheld sentinel reached the comparison prose")
        self.assertNotIn("birth star", safe_text.lower(),
                         "the line is OMITTED when the value is not visible, not replaced with "
                         "an explanation - explaining it would be the same oracle in words")


if __name__ == "__main__":
    unittest.main(verbosity=2)
