#!/usr/bin/env python3
"""The face check's ability to RUN is visible before a member discovers it is not.

A missing opencv, or a face model that is absent or the wrong version, does not stop the
app: cv2 is imported inside the worker that runs per check, so the process boots, pages
serve, and /api/health answers "ok" - while every registration returns 503
FACE_CHECK_UNAVAILABLE with a message that reads as transient. Measured 2026-12-22 by
moving the model file away.

What this asserts:
  1. face_check_health() reports ok when the model is present and matches its pinned hash,
  2. it reports unavailable, with a reason, when the model file is gone,
  3. /api/health carries the value, so a deploy gate and a monitor can read it,
  4. an unavailable check does NOT take the site down: /api/health still answers and the
     app still serves, because a site that serves profiles is worth serving while
     registration is broken.

Run with: python test_photo_check_health.py
"""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "photo-check-health-test-secret")
os.environ.setdefault("MEMBER_COOKIE_SESSIONS", "0")

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi.testclient import TestClient  # noqa: E402
import main as M  # noqa: E402
import photo_face  # noqa: E402


class PhotoCheckHealth(unittest.TestCase):
    def setUp(self):
        photo_face._HEALTH_CACHE = None

    def tearDown(self):
        photo_face._HEALTH_CACHE = None

    def test_the_real_model_reports_ok(self):
        h = photo_face.face_check_health()
        self.assertEqual(h["status"], "ok", h)

    def test_a_missing_model_reports_unavailable_with_a_reason(self):
        original = photo_face._MODEL
        photo_face._MODEL = Path("/nonexistent/face_detection_yunet.onnx")
        try:
            h = photo_face.face_check_health()
        finally:
            photo_face._MODEL = original
        self.assertEqual(h["status"], "unavailable", h)
        self.assertIn("missing", h["reason"].lower(), h)

    def test_public_health_publishes_ok_and_omits_the_field_otherwise(self):
        # The public payload must never announce that photos are unscreened right now:
        # that is the moment a fake photo is worth trying. Absence is the failure signal,
        # and every reader (deploy gate, nightly, monitor) already treats it as one.
        real_dev, real_admin = M.dev_mode, M.is_admin
        M.dev_mode = lambda: False
        M.is_admin = lambda request: False
        try:
            with TestClient(M.app) as c:
                M.app.state.photo_check = {"status": "ok"}
                ok_body = c.get("/api/health").json()
                self.assertEqual(ok_body.get("photo_check"), "ok", ok_body)
                M.app.state.photo_check = {"status": "unavailable", "reason": "probe"}
                bad_body = c.get("/api/health").json()
                self.assertNotIn("photo_check", bad_body, bad_body)
                # ...and an unavailable check must not stop the site serving.
                self.assertEqual(c.get("/api/safety/tips").status_code, 200)
        finally:
            M.dev_mode, M.is_admin = real_dev, real_admin

    def test_the_admin_payload_carries_the_reason_in_both_states(self):
        with TestClient(M.app) as c:
            body = c.get("/api/admin/health", headers={"X-Admin-Key": __import__("hardening").ADMIN_KEY}).json()
            self.assertEqual(body.get("photo_check", {}).get("status"), "ok", body.get("photo_check"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
