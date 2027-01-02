"""A withheld birth field must look exactly like one that was never filled in.

member_intel.profile_insights answers "what is still unknown about this profile" by
reading the other member's record. A member who restricted her star to named viewers
still HAS a star in that record, so the raw read told an ungranted viewer "she has
one" - a grant question answered by a field table. Every other surface goes to the
trouble of making withheld and never-filled identical; this one undid it.
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores('profile-insights-birth')

import member_intel as MI  # noqa: E402
import profile_grants as G  # noqa: E402

VIEWER = {"tsap_id": "MV-PI-VIEWER", "full_name": "Viewer", "gender": "Groom", "star": "Rohini"}


def member(tsap_id, **extra):
    base = {"tsap_id": tsap_id, "full_name": "Member", "gender": "Bride",
            "dob": "1998-11-04", "height": "5'4\"", "marital_status": "Never Married",
            "caste": "Kamma", "state": "TS", "district": "Hyderabad",
            "education": "B.Tech", "job": "Software", "salary": "10 LPA"}
    base.update(extra)
    return base


def star_rows(insights):
    return [row for row in insights["unknown"] if row.get("key") == "star"]


class AWithheldBirthFieldIsNotAProvidedOne(unittest.TestCase):
    def test_a_withheld_star_produces_the_same_rows_as_a_missing_one(self):
        restricted = member("MV-PI-RESTRICTED", star="Ashwini")
        G.set_setting("MV-PI-RESTRICTED", G.FIELD_BIRTH, G.MODE_PER_VIEWER)
        # The comparison member carries the SAME setting and no star, so the only
        # difference between the two is whether a value exists - which is exactly the
        # fact the viewer must not be able to read.
        empty = member("MV-PI-EMPTY")
        G.set_setting("MV-PI-EMPTY", G.FIELD_BIRTH, G.MODE_PER_VIEWER)

        withheld_view = MI.profile_insights(VIEWER, restricted)
        never_filled = MI.profile_insights(VIEWER, empty)

        # The count is the signal that cannot be truncated: "18 of 24 provided" and the
        # missing-fields list are computed over every section, so a withheld birth field
        # that counts as provided is visible here whatever the row list does.
        self.assertEqual(withheld_view["profile_details"]["provided"],
                         never_filled["profile_details"]["provided"])
        self.assertEqual(sorted(withheld_view["profile_details"]["missing_fields"]),
                         sorted(never_filled["profile_details"]["missing_fields"]))
        # The row list is truncated to six, so the star may not appear in either; what
        # must hold is that the two members produce the same rows.
        self.assertEqual(bool(star_rows(withheld_view)), bool(star_rows(never_filled)))

    def test_a_granted_star_is_reported_as_provided_again(self):
        owner = "MV-PI-GRANTED"
        granted = member(owner, star="Ashwini")
        G.set_setting(owner, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
        G.grant(owner, VIEWER["tsap_id"], G.FIELD_BIRTH, days=1)

        view = MI.profile_insights(VIEWER, granted)
        self.assertFalse(star_rows(view), "a granted star is provided, not unknown")
        self.assertNotIn("star", view["profile_details"]["missing_fields"])

    def test_a_public_star_is_unaffected(self):
        view = MI.profile_insights(VIEWER, member("MV-PI-PUBLIC", star="Ashwini"))
        self.assertFalse(star_rows(view))
        self.assertNotIn("star", view["profile_details"]["missing_fields"])

    def test_the_viewers_own_setting_does_not_mark_the_other_side_blank(self):
        """The row is about the other member. The viewer's own birth setting is not a
        reason to tell them their own profile is incomplete."""
        me = dict(VIEWER)
        G.set_setting(me["tsap_id"], G.FIELD_BIRTH, G.MODE_PER_VIEWER)
        view = MI.profile_insights(me, member("MV-PI-OTHER", star="Ashwini"))
        self.assertFalse([r for r in view["unknown"] if r.get("key") == "star"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
