#!/usr/bin/env python3
"""The flip's store-reload route: one route, three statuses, three different meanings.

WHY THIS FILE EXISTS
mv-flip.sh has called ``POST /api/admin/store/reload`` since 2026-12-22 and nothing served it,
so every flip paid a cold restart of the new colour inside Caddy's 15 s lb_try_duration instead
of a store re-read. The route is what makes that gap small, and the flip branches on its status
code, so the contract under test is not "the route answers" but "each status means what the
caller thinks it means".

Three statuses, and only one of them is the guard working:

* ``200``  the store was re-read into this process. The caller counts that as a reload.
* ``409``  ``reload_refused_member_served``. This process has answered a member, so its memory
           may be newer than the store. The flip treats this as FATAL: a member-authenticated
           request reached a colour the flip believed was idle, so the flip's assumption broke.
* ``503``  ``reload_failed``. The read or the rebind failed. This is the only case where the
           caller falls back to a restart.

A test that asserted merely "it refused" would pass on the wrong one, so each refusal is
asserted with its own code, and each is asserted to leave the store alone.

Run with ``python test_store_reload_route_contract.py``.
"""

import os
import sys
import unittest

os.environ["SECRET_KEY"] = "dev-secret-key-store-reload"
os.environ["ADMIN_KEY"] = "dev-admin-key-store-reload"
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ["PUBLISH_DRY_RUN"] = "true"
os.environ["WA_ENABLED"] = "false"
os.environ["PAYMENTS_LIVE"] = "false"
os.environ["PAYMENT_AUTO_APPROVE"] = "false"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("store-reload-route-contract")

import main as M  # noqa: E402
from testutil_client import TestClient  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)

URL = "/api/admin/store/reload"
ADMIN = {"X-Admin-Key": os.environ["ADMIN_KEY"]}
PROBE = {"X-MV-Flip-Probe": "1"}
MEMBER = {"Authorization": "Bearer not-a-real-member-token"}
# A public route that reads the store: the flip's preflight exercises routes like this one, so a
# request to it carrying a member credential is exactly the case the guard has to catch.
STORE_READING_ROUTE = "/api/ads/list"


def _ids():
    return [str((u or {}).get("tsap_id", "")) for u in M.DB_USERS]


class StoreReloadRouteContract(unittest.TestCase):
    def setUp(self):
        # The guard is per-process and never cleared by the app itself, so every case starts
        # from the state a freshly booted colour is in. Read with getattr rather than by
        # attribute access: without the route there is no guard state, and this file has to
        # fail on the route being absent (a 404 in test_1), not on a missing attribute here.
        self._users = list(M.DB_USERS)
        self._traffic = getattr(M, "_MEMBER_TRAFFIC", None)
        if self._traffic is not None:
            self._traffic["served"] = False

    def tearDown(self):
        M.DB_USERS[:] = self._users
        if self._traffic is not None:
            self._traffic["served"] = False

    def test_1_the_route_exists_and_is_owner_only(self):
        for method in ("get", "post"):
            resp = getattr(client, method)(URL)
            self.assertEqual(
                resp.status_code, 403,
                "%s %s without a key answered %s, not 403: a 404 here means the route the flip "
                "calls is missing" % (method.upper(), URL, resp.status_code))

    def test_2_the_preflight_answers_and_changes_nothing(self):
        before = _ids()
        resp = client.get(URL, headers=ADMIN)
        self.assertEqual(resp.status_code, 200, resp.text[:300])
        body = resp.json()
        self.assertTrue(body["would_reload"], body)
        self.assertFalse(body["member_requests_served"], body)
        self.assertEqual(_ids(), before, "the GET preflight changed the member store")
        self.assertFalse(M._MEMBER_TRAFFIC["served"],
                         "the GET preflight armed the refusal the POST would then hit")

    def test_3_the_post_really_re_reads_the_store_into_this_process(self):
        payload = M.DBSTORE.load()
        self.assertIsInstance(payload, dict, "the store did not load as a mapping")
        rows = list(payload.get("users") or [])
        rows.append({
            "tsap_id": "MVRELOAD1",
            "full_name": "Synthetic Reload Fixture",
            "gender": "Bride",
            "caste": "Reddy",
            "phone": "9000000099",
            "status": "pending",
            "is_approved": False,
            "created_at": "2026-12-24T00:00:00",
        })
        payload["users"] = rows
        self.assertTrue(M.DBSTORE.save(payload, force=True), "could not write the store fixture")
        self.assertNotIn("MVRELOAD1", _ids(), "the fixture was already in memory: the case proves nothing")

        resp = client.post(URL, headers=ADMIN)
        self.assertEqual(resp.status_code, 200, resp.text[:400])
        body = resp.json()
        self.assertTrue(body["reloaded"], body)
        self.assertEqual(body["counts"]["users"], len(rows),
                         "the answer's count is not the store's count")
        self.assertIn("MVRELOAD1", _ids(),
                      "the route answered 200 but this process still holds the old members")
        self.assertIsInstance(body["file_mtime"], float, "file_mtime is the caller's warning signal")

    def test_4_409_is_the_guard_and_says_so(self):
        client.get(STORE_READING_ROUTE, headers=MEMBER)
        self.assertTrue(M._MEMBER_TRAFFIC["served"],
                        "a request carrying a member credential did not arm the guard")
        before = _ids()
        resp = client.post(URL, headers=ADMIN)
        self.assertEqual(resp.status_code, 409, resp.text[:400])
        self.assertEqual(resp.json()["detail"]["code"], "reload_refused_member_served",
                         "409 must carry the guard's code, not the failure's")
        self.assertEqual(_ids(), before, "a refusal changed the member store")

    def test_5_503_is_a_failed_reload_and_is_not_the_guard(self):
        real = M._rebind_core_from_store

        def _boom():
            raise RuntimeError("store read exploded")

        M._rebind_core_from_store = _boom
        try:
            resp = client.post(URL, headers=ADMIN)
        finally:
            M._rebind_core_from_store = real
        self.assertEqual(resp.status_code, 503, resp.text[:400])
        self.assertEqual(resp.json()["detail"]["code"], "reload_failed")
        self.assertNotEqual(resp.status_code, 409,
                            "a failed read is a fallback-to-restart case, not the guard")

    def test_6_a_probe_tagged_request_does_not_arm_its_own_refusal(self):
        client.get(STORE_READING_ROUTE, headers=dict(MEMBER, **PROBE))
        self.assertFalse(M._MEMBER_TRAFFIC["served"],
                         "a probe-tagged request armed the guard: the flip's own preflight would "
                         "disqualify the reload it is about to ask for")
        resp = client.get(URL, headers=ADMIN)
        self.assertTrue(resp.json()["would_reload"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
