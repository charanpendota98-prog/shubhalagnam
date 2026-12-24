"""A withheld birth key comes back EMPTY, never absent.

The decision, made 2026-12-23 19:45 and built here: a member who restricts her birth
details to named viewers must produce a row that is indistinguishable from a member who
never filled them in. If the withheld row drops the keys, then one comparison tells any
signed-in caller "this member has a horoscope and chose to hide it" - which is the sentence
the gate's own comment exists to prevent, and which four surfaces disclosed on 23 Dec.

So the invariant asserted here is the whole row, not a marker:

  * the withheld row and the never-filled row carry the SAME keys, and
  * every birth key is present in both, and
  * every value is the same, including the empty ones.

Asserting only that the keys are present would let a wrong value through; asserting only
that the values match would let an absent key through. Both are asserted, and the red proof
on the unpatched file fails on the keys-then-values comparison rather than on a marker.

The three states that must keep working are asserted too, so nobody can satisfy the
invariant by withholding from everyone: the owner reading her own record, and a viewer she
granted, both still see the real values.
"""
import sys
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

import profile_grants as G  # noqa: E402

OWNER = "MV-BIRTH-OWNER"
VIEWER = "MV-BIRTH-VIEWER"
STRANGER = "MV-BIRTH-STRANGER"

FILLED = {"star": "SENTINEL-STAR", "rasi": "SENTINEL-RASI", "gothram": "SENTINEL-GOTHRAM"}
EMPTY = {"star": "", "rasi": "", "gothram": ""}


def _payload(birth):
    """The shape interest.safe_user builds: birth keys always present, value or empty."""
    row = {
        "tsap_id": OWNER,
        "full_name": "Birth Grant Fixture",
        "district": "Hyderabad",
        "photo_url": "",
        "has_photo": False,
    }
    row.update(birth)
    return row


class _NoAppState:
    """profile_grants reads app state through setting/active_grant/_blocked_pair/_log_view.

    Stubbed so the serializer can be exercised without a database, and so the mode each
    test is about is stated rather than inherited from whatever the process happens to hold.
    """

    def __init__(self, mode, granted=False, blocked=False):
        self.mode = mode
        self.granted = granted
        self.blocked = blocked
        self.logged = []

    def __enter__(self):
        self._saved = (G.setting, G.active_grant, G._blocked_pair, G._log_view)
        G.setting = lambda owner_id, field: self.mode
        G.active_grant = lambda owner_id, viewer_id, field: ({"granted": True} if self.granted else None)
        G._blocked_pair = lambda owner, viewer: self.blocked
        G._log_view = lambda *a, **k: self.logged.append((a, k))
        return self

    def __exit__(self, *exc):
        G.setting, G.active_grant, G._blocked_pair, G._log_view = self._saved
        return False


class BirthGrantAbsentVersusEmpty(unittest.TestCase):
    def test_a_withheld_row_is_identical_to_a_never_filled_row(self):
        with _NoAppState(G.MODE_PER_VIEWER, granted=False):
            withheld = G.view_public_profile(OWNER, STRANGER, _payload(FILLED), surface="safe_user")
        never = G.view_public_profile(OWNER, STRANGER, _payload(EMPTY), surface="safe_user")

        self.assertEqual(
            sorted(withheld.keys()),
            sorted(never.keys()),
            "the withheld row and the never-filled row must carry the same keys; a key that "
            "exists only for a member who filled it in is the oracle",
        )
        for key in G.PUBLIC_BIRTH_KEYS:
            self.assertIn(key, withheld, "%r must be PRESENT and empty on a withheld row" % key)
            self.assertEqual(
                withheld[key],
                never[key],
                "%r must read exactly as it does for a member with nothing on file" % key,
            )
        for value in FILLED.values():
            self.assertNotIn(
                value,
                repr(withheld),
                "a withheld sentinel reached the row: %s" % (repr(withheld),),
            )

    def test_a_blocked_pair_is_also_empty_rather_than_absent(self):
        with _NoAppState(G.MODE_PER_VIEWER, blocked=True):
            blocked = G.view_public_profile(OWNER, STRANGER, _payload(FILLED), surface="safe_user")
        never = G.view_public_profile(OWNER, STRANGER, _payload(EMPTY), surface="safe_user")
        self.assertEqual(sorted(blocked.keys()), sorted(never.keys()),
                         "a blocked viewer must not be able to tell a filled row from an empty one")
        for key in G.PUBLIC_BIRTH_KEYS:
            self.assertEqual(blocked.get(key), never.get(key))

    def test_the_owner_and_a_granted_viewer_still_see_the_real_values(self):
        with _NoAppState(G.MODE_PER_VIEWER, granted=False):
            own = G.view_public_profile(OWNER, OWNER, _payload(FILLED), surface="safe_user")
        self.assertEqual({k: own[k] for k in G.PUBLIC_BIRTH_KEYS}, FILLED,
                         "the owner must still see her own birth details")
        with _NoAppState(G.MODE_PER_VIEWER, granted=True):
            granted = G.view_public_profile(OWNER, VIEWER, _payload(FILLED), surface="safe_user")
        self.assertEqual({k: granted[k] for k in G.PUBLIC_BIRTH_KEYS}, FILLED,
                         "a viewer she granted must still see the real values")

    def test_a_public_mode_member_is_untouched(self):
        with _NoAppState("public"):
            public = G.view_public_profile(OWNER, STRANGER, _payload(FILLED), surface="safe_user")
        self.assertEqual({k: public[k] for k in G.PUBLIC_BIRTH_KEYS}, FILLED)


if __name__ == "__main__":
    unittest.main(verbosity=2)
