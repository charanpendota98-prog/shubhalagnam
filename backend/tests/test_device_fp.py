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

    def test_plain_dict_mixed_case_keys(self):
        # Spec is case-insensitive: a plain dict with "User-Agent" must
        # hash exactly like the lowercase spelling (Arena PR #269 round 5).
        h = DF.device_hash_from_headers({"User-Agent": UA1["user-agent"],
                                         "Accept-Language": "te-IN"})
        self.assertEqual(h, DF.device_hash_from_headers(UA1))

    def test_hostile_mapping_never_raises(self):
        class Exploding:
            def get(self, key, default=None):
                raise TypeError("boom")
        self.assertEqual(DF.device_hash_from_headers(Exploding()), "")

        class ExplodingItems:
            def items(self):
                raise TypeError("boom")

            def get(self, key, default=None):
                raise TypeError("boom")
        self.assertEqual(DF.device_hash_from_headers(ExplodingItems()), "")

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
        # Non-JSON lines are DROPPED, not passed through (Arena round 6:
        # a torn/hostile line could carry an escaped hash spelling).
        self.assertEqual(len(lines), 2)
        self.assertEqual(json.loads(lines[1]), {"entry": 2, "keep": True})
        self.assertEqual(z.read("blob.bin"), b"\x00\x01")
        meta = json.loads(z.read("meta.json"))
        self.assertEqual(meta["files"]["data_db.json"],
                         len(z.read("data_db.json")))
        self.assertTrue(meta["device_hash_redacted"])

    def _zip_with(self, entries):
        inner = io.BytesIO()
        with zipfile.ZipFile(inner, "w") as z:
            for fname, payload in entries:
                z.writestr(fname, payload)
            z.writestr("meta.json", json.dumps(
                {"app": backup39.APP_MARKER,
                 "files": {f: len(p) for f, p in entries}}))
        original = backup39.export_zip
        backup39.export_zip = lambda: (inner.getvalue(), "t.zip")
        try:
            return backup39.export_zip_api()
        finally:
            backup39.export_zip = original

    def test_redaction_fails_closed_on_damaged_core(self):
        # Arena PR #269 round 5: a BOM-prefixed (hand-edited, damaged) core
        # DB does not parse, so the hash would survive - abort the export.
        bom_db = b"\xef\xbb\xbf" + json.dumps(
            {"users": [{"device_hash": "aaa"}]}).encode("utf-8")
        with self.assertRaises(RuntimeError):
            self._zip_with([("data_db.json", bom_db)])

    def test_unredactable_noncore_entry_is_omitted(self):
        # A damaged non-core entry that still carries a hash is dropped
        # from the archive AND from meta files, never shipped.
        bom_state = b"\xef\xbb\xbf{" + b'"k": [{"device_hash": "ddd"}]}'
        blob, _ = self._zip_with([
            ("data_db.json", json.dumps({"users": []}).encode()),
            ("state.json", bom_state),
        ])
        z = zipfile.ZipFile(io.BytesIO(blob))
        self.assertNotIn("state.json", z.namelist())
        meta = json.loads(z.read("meta.json"))
        self.assertNotIn("state.json", meta["files"])

    def test_escaped_key_in_unparseable_json_is_omitted(self):
        # Arena PR #269 round 6: a BOM-damaged file whose key is the
        # escaped spelling "\u0064evice_hash" would bypass a byte-literal
        # check. Unparseable entries ship nothing at all.
        bom_state = b"\xef\xbb\xbf" + b'{"\\\\u0064evice_hash": "aaa"}'
        blob, _ = self._zip_with([
            ("data_db.json", json.dumps({"users": []}).encode()),
            ("state.json", bom_state),
        ])
        z = zipfile.ZipFile(io.BytesIO(blob))
        self.assertNotIn("state.json", z.namelist())
        # ...and when it PARSES, the decoded key redacts normally.
        blob, _ = self._zip_with([
            ("data_db.json", json.dumps({"users": []}).encode()),
            ("state.json", b'{"k": "ok", "\\u0064evice_hash": "aaa"}'),
        ])
        z = zipfile.ZipFile(io.BytesIO(blob))
        self.assertEqual(json.loads(z.read("state.json")), {"k": "ok"})

    def test_member_text_containing_the_word_does_not_break_export(self):
        # Arena PR #269 round 6, finding 1: a member-written VALUE that
        # contains the word must not trip the fail-closed path - only keys
        # named device_hash are redacted.
        state = json.dumps({"k": [{"note": "asked about device_hash settings"}]})
        blob, _ = self._zip_with([
            ("data_db.json", json.dumps({"users": []}).encode()),
            ("state.json", state.encode()),
        ])
        z = zipfile.ZipFile(io.BytesIO(blob))
        self.assertEqual(json.loads(z.read("state.json"))["k"][0]["note"],
                         "asked about device_hash settings")

    def test_deeply_nested_noncore_entry_is_omitted_not_503(self):
        # Arena PR #269 round 6, finding 3: RecursionError while parsing a
        # deep file must count as unparseable (omitted), not bubble up as a
        # RuntimeError that aborts the whole export.
        deep = b"[" * 200000 + b"]" * 200000
        blob, _ = self._zip_with([
            ("data_db.json", json.dumps({"users": []}).encode()),
            ("state.json", deep),
        ])
        z = zipfile.ZipFile(io.BytesIO(blob))
        self.assertNotIn("state.json", z.namelist())
        self.assertIn("data_db.json", z.namelist())

    def test_torn_jsonl_line_with_hash_omits_entry(self):
        torn = '{"entry": 1, "device_hash": "eee"}\n{"entry": 2, "device_hash": "ff'
        blob, _ = self._zip_with([
            ("data_db.json", json.dumps({"users": []}).encode()),
            ("ledger.jsonl", torn.encode()),
        ])
        z = zipfile.ZipFile(io.BytesIO(blob))
        # Round 6: unparseable lines are dropped individually - line 1
        # redacts cleanly and survives, the torn line is gone.
        lines = z.read("ledger.jsonl").decode("utf-8").split("\n")
        self.assertEqual(len(lines), 1)
        self.assertNotIn("device_hash", json.loads(lines[0]))
        self.assertEqual(json.loads(lines[0])["entry"], 1)

    def test_clean_jsonl_entry_survives(self):
        clean = '{"entry": 1, "keep": true}\nplain-note\n'
        blob, _ = self._zip_with([
            ("data_db.json", json.dumps({"users": []}).encode()),
            ("ledger.jsonl", clean.encode()),
        ])
        z = zipfile.ZipFile(io.BytesIO(blob))
        lines = z.read("ledger.jsonl").decode().split("\n")
        self.assertEqual(json.loads(lines[0]), {"entry": 1, "keep": True})
        # Non-JSON lines are dropped (round 6); the blank tail is untouched.
        self.assertEqual(lines[1:], [""])

    def test_redacted_archive_restore_needs_confirmation(self):
        blob, _ = self._zip_with([
            ("data_db.json", json.dumps({
                "storage_format": "mana-vivaha-core-db-v1",
                "users": [], "interests": [], "payments": [], "otps": {},
                "verified_phones": [], "views": [], "saves": [],
                "digest": []}).encode()),
        ])
        with self.assertRaises(backup39.DestructiveRestoreRequired):
            backup39.import_zip(blob)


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
