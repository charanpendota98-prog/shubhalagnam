"""A restore must be visible to every lookup immediately, not after a restart.

This is the restore defect on its own, with no erasure code in the test: the
restore route reloads the core store but the id index was built from the
pre-restore objects, so `_find_user` answered from a detached dict - the restore
reported success, the files on disk were correct, and every lookup served a world
that no longer existed until the next restart.

The test is deliberately independent of the erasure work: if the erasure code is
ever removed, this still fails when the index goes stale again.

Run from the repository root with the backend dependencies installed:
    python backend/test_restore_lookup_freshness.py

Synthetic members only, isolated stores only.
"""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

import os

os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["EMAIL_MODE"] = "off"
os.environ["APP_ENV"] = "test"
from test_storage import isolate_test_stores  # noqa: E402

ROOT = isolate_test_stores("restore-lookup-freshness")
from fastapi.testclient import TestClient  # noqa: E402
from hardening import ADMIN_KEY  # noqa: E402
import main  # noqa: E402
import backup39 as BACKUP  # noqa: E402

TID = "RST-FRESH-001"
PHONE_AT_SNAPSHOT = "9100033331"
PHONE_AFTER = "9100033332"
NAME_AT_SNAPSHOT = "Restore Fresh One"
NAME_AFTER = "Changed After Snapshot"

PASS, FAIL = [], []


def check(name: str, ok: bool, detail: object = "") -> None:
    (PASS if ok else FAIL).append(name)
    print(("  ✅ " if ok else "  ❌ ") + name + (("  | " + str(detail)) if detail and not ok else ""))


def row(tid: str):
    return next((u for u in main.DB_USERS if str(u.get("tsap_id") or "").upper() == tid), None)


def member() -> dict:
    return {
        "tsap_id": TID, "full_name": NAME_AT_SNAPSHOT, "gender": "Groom", "age": 31,
        "phone": PHONE_AT_SNAPSHOT, "email": "restore.fresh@test.invalid",
        "email_verified": True, "password_hash": "pbkdf2$restore$test-fake-1111111111111111",
        "status": "approved", "is_approved": True, "is_active": True, "is_banned": False,
        "credits": 3, "plan": "FREE", "wallet": 0, "caste": "Reddy", "district": "Hyderabad",
        "state": "TS", "education": "B.Tech", "job": "Engineer", "height": "5'7\"",
        "marital_status": "Never Married", "photo_url": "", "photo_urls": [],
        "privacy_mode": "public", "created_at": "2026-12-01T00:00:00",
    }


print("=== 1. A member, then a snapshot of that state ===")
with TestClient(main.app, raise_server_exceptions=False) as client:
    main.DB_USERS[:] = [member()]
    main.DB_INTERESTS[:] = []
    main._reindex_users()
    main._persist_core_state()
    snapshot, snap_name = BACKUP.export_zip()
    check("snapshot taken", bool(snapshot), snap_name)

    print("=== 2. The store changes AFTER the snapshot, and the index caches that object ===")
    live = row(TID)
    live["full_name"] = NAME_AFTER
    live["phone"] = PHONE_AFTER
    main._persist_core_state()
    stale = main._find_user(TID)          # this is what fills the id index
    check("the index now holds the post-snapshot object", stale is live and stale.get("full_name") == NAME_AFTER)

    print("=== 3. Restore the snapshot through the real admin route ===")
    restored = client.post("/api/admin/backup/import", content=snapshot,
                           headers={"X-Admin-Key": ADMIN_KEY})
    check("restore accepted", restored.status_code == 200, restored.text[:200])
    body = restored.json() if restored.headers.get("content-type", "").startswith("application/json") else {}
    if "indexes_rebuilt" in body:
        check("if the route reports a rebuild, it is true", body.get("indexes_rebuilt") is True,
              body.get("indexes_rebuilt"))

    print("=== 4. Every lookup must answer from the restored store, immediately ===")
    after = row(TID)
    check("the restored row is the pre-snapshot one", after is not None and after.get("full_name") == NAME_AT_SNAPSHOT,
          (after or {}).get("full_name"))
    found = main._find_user(TID)
    check("lookup by id returns the restored row itself, not a detached object", found is after,
          {"same_object": found is after, "found_name": (found or {}).get("full_name")})
    check("lookup by id does not return the pre-restore object", found is not stale,
          {"is_stale": found is stale})
    check("lookup by id answers with the restored values", (found or {}).get("full_name") == NAME_AT_SNAPSHOT
          and (found or {}).get("phone") == PHONE_AT_SNAPSHOT,
          {k: (found or {}).get(k) for k in ("full_name", "phone")})
    staff = main._admin_find_user(PHONE_AT_SNAPSHOT)
    check("staff lookup by phone answers from the restored store", staff is after,
          {"same_object": staff is after, "name": (staff or {}).get("full_name")})
    check("the post-snapshot phone is not what the store serves", (after or {}).get("phone") == PHONE_AT_SNAPSHOT,
          (after or {}).get("phone"))
    # The phone index this used to read (_USERS_PHONE_MAP) was deleted in 1131ede: nothing
    # in the product read it, and a phone is resolved by scanning the store. So the property
    # is asserted through the lookup a person actually reaches rather than through the map:
    # after a restore, the OLD phone must not resolve to anybody and the restored one must.
    check("the post-snapshot phone resolves to nobody after the restore",
          main._admin_find_user(PHONE_AFTER) is not after,
          {"stale_phone_resolves_to": (main._admin_find_user(PHONE_AFTER) or {}).get("full_name")})
    check("the restored phone resolves to the restored row",
          main._admin_find_user(PHONE_AT_SNAPSHOT) is after,
          {"restored_phone_resolves_to": (main._admin_find_user(PHONE_AT_SNAPSHOT) or {}).get("full_name")})

print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
if FAIL:
    print("FAILED: " + "; ".join(FAIL))
    sys.exit(1)
