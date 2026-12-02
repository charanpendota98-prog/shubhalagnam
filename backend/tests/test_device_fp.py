"""Tests for device_hash capture (build step 6b).

Pins: hash stability and distinctness, empty-on-missing-UA, case-insensitive
header mapping support, the order create threading (stored, truncated,
never returned in the client-facing pay_order), and that the referral
gate's same_device axis has data to compare once both members registered
with hashes.
"""
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import backup39  # noqa: E402
import device_fp as DF  # noqa: E402
import paypro as PP  # noqa: E402

UA1 = {"user-agent": "Mozilla/5.0 (Linux; Android 14)", "accept-language": "te-IN"}
UA2 = {"user-agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0)", "accept-language": "en-US"}


class TestDeviceHash(unittest.TestCase):
    def test_stable_and_distinct(self):
        h1 = DF.device_hash_from_headers(UA1)
        self.assertEqual(h1, DF.device_hash_from_headers(dict(UA1)))
        self.assertEqual(len(h1), 24)
        self.assertNotEqual(h1, DF.device_hash_from_headers(UA2))

    def test_client_hints_join_the_material(self):
        with_hint = dict(UA1, **{"sec-ch-ua": '"Chromium";v="130"'})
        self.assertNotEqual(DF.device_hash_from_headers(UA1),
                            DF.device_hash_from_headers(with_hint))

    def test_empty_without_user_agent(self):
        self.assertEqual(DF.device_hash_from_headers({}), "")
        self.assertEqual(DF.device_hash_from_headers(None), "")
        self.assertEqual(DF.device_hash_from_headers({"accept-language": "te"}), "")

    def test_header_mapping_case_insensitive(self):
        class Starletteish(dict):
            def __init__(self, raw):
                super().__init__((k.lower(), v) for k, v in raw.items())

            def get(self, key, default=None):
                return super().get(key.lower(), default)
        h = DF.device_hash_from_headers(Starletteish({"User-Agent": UA1["user-agent"]}))
        self.assertEqual(h, DF.device_hash_from_headers({"user-agent": UA1["user-agent"]}))


class TestBackupRedaction(unittest.TestCase):
    def test_api_export_strips_device_hash_everywhere(self):
        # Arena PR #269 round 2: the admin backup ZIP is an HTTP response,
        # so device_hash must not survive in any JSON file it carries -
        # profiles, payment orders, or anything nested.
        db = {"users": [{"tsap_id": "T1", "name": "x", "device_hash": "aaa"}],
              "pay_orders": [{"order_id": "O1", "device_hash": "bbb",
                              "meta": {"device_hash": "ccc"}}]}
        inner = io.BytesIO()
        with zipfile.ZipFile(inner, "w") as z:
            z.writestr("data_db.json", json.dumps(db))
            z.writestr("state.json", json.dumps({"k": [{"device_hash": "ddd"}]}))
            z.writestr("ledger.jsonl",
                       '{"entry": 1, "device_hash": "eee"}\nnot-json-line\n'
                       '{"entry": 2, "keep": true}\n')
            z.writestr("blob.bin", b"\x00\x01")
            z.writestr("meta.json", json.dumps({"files": {"data_db.json": 1}}))
        original = backup39.export_zip
        backup39.export_zip = lambda: (inner.getvalue(), "t.zip")
        try:
            blob, name = backup39.export_zip_api()
        finally:
            backup39.export_zip = original
        self.assertEqual(name, "t.zip")
        z = zipfile.ZipFile(io.BytesIO(blob))
        out_db = json.loads(z.read("data_db.json"))
        self.assertNotIn("device_hash", out_db["users"][0])
        self.assertEqual(out_db["users"][0]["name"], "x")
        self.assertNotIn("device_hash", out_db["pay_orders"][0])
        self.assertNotIn("device_hash", out_db["pay_orders"][0]["meta"])
        self.assertNotIn("device_hash", json.loads(z.read("state.json"))["k"][0])
        lines = z.read("ledger.jsonl").decode("utf-8").splitlines()
        self.assertNotIn("device_hash", json.loads(lines[0]))       # redacted
        self.assertEqual(lines[1], "not-json-line")                 # preserved
        self.assertEqual(json.loads(lines[2]), {"entry": 2, "keep": True})
        self.assertEqual(z.read("blob.bin"), b"\x00\x01")
        meta = json.loads(z.read("meta.json"))
        self.assertEqual(meta["files"]["data_db.json"],
                         len(z.read("data_db.json")))


class TestOrderCapture(unittest.TestCase):
    def setUp(self):
        self._cfg = PP.pay_config
        PP.pay_config = lambda: {"ok": True, "mode": "manual_upi",
                                 "upi_id": "test@upi", "key_id": ""}
        # Isolate the payment store: create_pay_order persists the full
        # ledger, and the default PERSIST_FILE is the tracked
        # backend/paypro14.json (Arena PR #269 round 1).
        fd, self._tmp = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        os.unlink(self._tmp)
        self._persist_file = PP.PERSIST_FILE
        self._orders = PP.PAY_ORDERS
        PP.PERSIST_FILE = self._tmp
        PP.PAY_ORDERS = []

    def tearDown(self):
        PP.pay_config = self._cfg
        PP.PERSIST_FILE = self._persist_file
        PP.PAY_ORDERS = self._orders
        for suffix in ("", ".tmp", ".bak"):
            try:
                os.remove(self._tmp + suffix)
            except OSError:
                pass

    def test_order_stores_hash_but_never_returns_it(self):
        h = DF.device_hash_from_headers(UA1)
        persisted = []
        real_persist = PP._persist
        PP._persist = lambda: persisted.append(dict(PP.PAY_ORDERS[-1])) or real_persist()
        try:
            r = PP.create_pay_order("TSAP-T-1", "credits", "S_99", device_hash=h)
        finally:
            PP._persist = real_persist
        self.assertTrue(r["success"], r)
        po = PP.PAY_ORDERS[-1]
        self.assertEqual(po["device_hash"], h)
        # The hash must be present AT the persist boundary, not patched on
        # after (Arena PR #269 round 1: assigned-after-save never reaches the
        # payment ledger snapshot).
        self.assertTrue(persisted, "persist was not called")
        self.assertEqual(persisted[0].get("device_hash"), h)
        self.assertNotIn("device_hash", r["pay_order"])  # client view stays clean

    def test_order_without_header_stores_empty(self):
        r = PP.create_pay_order("TSAP-T-1", "credits", "S_99")
        self.assertTrue(r["success"], r)
        self.assertEqual(PP.PAY_ORDERS[-1]["device_hash"], "")


if __name__ == "__main__":
    unittest.main()
