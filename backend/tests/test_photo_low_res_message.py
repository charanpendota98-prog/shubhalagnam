"""The LOW_RES message carries the minimum the check actually applied.

The selfie route accepts 300 px on the shorter side where the gallery route wants 350.
The message used to be one string with 350 in it, so a member whose 320 px selfie was
refused was told to find a 350 px original that may not exist, for a photo the check
would have accepted. These tests hold the copy to the rule.

    APP_ENV=test /workspace/venv/bin/python tests/test_photo_low_res_message.py
    APP_ENV=test /workspace/venv/bin/python -m pytest tests/test_photo_low_res_message.py -q
"""
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw  # noqa: E402

import photo_validate  # noqa: E402


def _portrait(side):
    """A plausible portrait at a chosen shorter side, with enough detail to clear the
    other floors so that only the resolution rule can fire."""
    im = Image.new("RGB", (side, int(side * 1.25)), (210, 195, 180))
    d = ImageDraw.Draw(im)
    d.ellipse([side * 0.3, side * 0.2, side * 0.7, side * 0.7], fill=(150, 120, 100))
    for i in range(0, side, 3):
        d.line([(i, 0), (i, im.size[1])], fill=(90 + (i % 60), 80, 70), width=1)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=95)
    return buf.getvalue()


class LowResMessageTests(unittest.TestCase):
    def test_a_selfie_below_300_is_told_300(self):
        # A selfie route refuses only under 300, so that is the case where the number in
        # the message used to say 350: a limit the selfie route never applied.
        v = photo_validate.validate_photo(_portrait(280), selfie=True)
        self.assertEqual(v["reason"], "LOW_RES", v)
        self.assertIn("300", v["en"])
        self.assertNotIn("350", v["en"])
        self.assertIn("300", v["te"])

    def test_a_gallery_photo_below_350_is_told_350(self):
        v = photo_validate.validate_photo(_portrait(280), selfie=False)
        self.assertEqual(v["reason"], "LOW_RES", v)
        self.assertIn("350", v["en"])
        self.assertIn("350", v["te"])

    def test_a_320px_selfie_passes_where_a_gallery_photo_is_refused(self):
        # The photo the todo is about: accepted on the selfie route, and told 350 by the
        # gallery route. A member must not be told to find an original that may not exist
        # for a photo the check would have taken.
        self.assertNotEqual(photo_validate.validate_photo(_portrait(320), selfie=True)["reason"],
                            "LOW_RES")
        v = photo_validate.validate_photo(_portrait(320), selfie=False)
        self.assertEqual(v["reason"], "LOW_RES")
        self.assertIn("350", v["en"])

    def test_the_shared_template_still_fills_a_number(self):
        # _fail without an explicit minimum must not leak "{min}" to a member.
        v = photo_validate._fail("LOW_RES", {})
        self.assertIn("350", v["en"])
        self.assertNotIn("{min}", v["en"] + v["te"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
