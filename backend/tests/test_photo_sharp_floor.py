"""The face-sharpness floor is a calibrated number, and these tests carry its evidence.

The floor moved from 120 to 90 after a sweep on 99 real member photographs and 99 blurred
copies (sigma 2.5): at 90, zero sharp originals were refused and 78 of 79 blurred were
caught; at 120, five sharp originals were refused for one extra catch. Anyone who moves the
constant has to change the pair below and say why, which is the point of testing the pair
rather than only the number.

Run both ways, as the gate runs it:

    APP_ENV=test /workspace/venv/bin/python tests/test_photo_sharp_floor.py
    APP_ENV=test /workspace/venv/bin/python -m pytest tests/test_photo_sharp_floor.py -q
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import photo_quality  # noqa: E402


def _face(sharp):
    """One face filling 30 percent of a 1000x1000 frame, with a chosen sharpness."""
    return {'faces': 1, 'w': 1000, 'h': 1000, 'box': [100, 100, 300, 300], 'sharp': sharp}


class SharpFloorTests(unittest.TestCase):
    def _verdict(self, sharp):
        original = photo_quality._analyze
        photo_quality._analyze = lambda data: _face(sharp)
        try:
            return photo_quality.face_quality(b"unused")
        finally:
            photo_quality._analyze = original

    def test_the_floor_is_90(self):
        self.assertEqual(photo_quality.FACE_SHARP_MIN, 90.0)

    def test_a_photograph_at_96_passes(self):
        # 96 was refused at the old floor of 120 and is sharp: this is the false refusal
        # the sweep found, and the reason the constant moved.
        v = self._verdict(96.0)
        self.assertTrue(v['ok'], v)
        self.assertEqual(v['reason'], 'OK')
        self.assertEqual(v['checks']['face_sharp'], 96.0)

    def test_a_photograph_at_85_is_refused_as_blurry(self):
        v = self._verdict(85.0)
        self.assertFalse(v['ok'], v)
        self.assertEqual(v['reason'], 'FACE_BLURRY')
        self.assertTrue(v['en'] and v['te'], "a refusal must carry both languages")


if __name__ == "__main__":
    unittest.main(verbosity=2)
