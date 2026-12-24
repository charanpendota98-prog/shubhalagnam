"""An erased account must not come back when a pre-erasure snapshot is restored.

The three steps, run here rather than argued:

  1. snapshot the stores while the member exists,
  2. erase the member (the stated date arrives, the sweep runs),
  3. restore that snapshot and replay the erasure ledger,

then look for the person in the stores again. Plus the guard that matters more
than the feature: a ledger id whose row is NEWER than the erasure is a reissued
id, and the replay must refuse loudly instead of erasing a living member.

Run from the repository root with the backend dependencies installed:
    python backend/test_erasure_ledger_restore.py

Synthetic members only, isolated stores only, no external messaging.
"""
from __future__ import annotations

import io
import json
import os
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["EMAIL_MODE"] = "off"
os.environ["APP_ENV"] = "test"
# The destructive branch is gated; this suite is the erasure work that opens it.
os.environ["MANA_VIVAHA_ACCOUNT_ERASURE"] = "1"
from test_storage import isolate_test_stores  # noqa: E402

ROOT = isolate_test_stores("erasure-ledger-restore")
from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token, ADMIN_KEY  # noqa: E402
import main  # noqa: E402
import erasure as ERASURE  # noqa: E402
import erasure_ledger as LEDGER  # noqa: E402
import backup39 as BACKUP  # noqa: E402

TID = "LGR-ERASE-001"
OTHER = "LGR-ERASE-002"
NAME = "Ledger Proof Person"
PHONE = "9100022221"
EMAIL = "ledger.proof@test.invalid"
HASH = "pbkdf2$ledger$test-fake-fedcba9876543210"
NOTE = "SECRET-LEDGER-NOTE"

PASS, FAIL = [], []


def check(name: str, ok: bool, detail: object = "") -> None:
    (PASS if ok else FAIL).append(name)
    print(("  ✅ " if ok else "  ❌ ") + name + (("  | " + str(detail)) if detail and not ok else ""))


def member(tsap_id: str, name: str, gender: str, phone: str) -> dict:
    return {
        "tsap_id": tsap_id, "full_name": name, "gender": gender, "age": 30,
        "phone": phone, "email": EMAIL if tsap_id == TID else "other@test.invalid",
        "email_verified": True, "password_hash": HASH if tsap_id == TID else "pbkdf2$x$test-fake-other",
        "status": "approved", "is_approved": True, "is_active": True, "is_banned": False,
        "credits": 3, "plan": "FREE", "wallet": 0, "caste": "Reddy", "district": "Hyderabad",
        "state": "TS", "education": "B.Tech", "job": "Engineer", "height": "5'7\"",
        "marital_status": "Never Married", "photo_url": "", "photo_urls": [],
        "privacy_mode": "public", "created_at": "2026-12-01T00:00:00",
    }


def auth(tsap_id: str) -> dict:
    return {"Authorization": "Bearer " + sign_token(tsap_id)}


def find(tid: str):
    return next((u for u in main.DB_USERS if str(u.get("tsap_id") or "").upper() == tid), None)


print("=== 1. A member exists, and a snapshot is taken while they do ===")
with TestClient(main.app, raise_server_exceptions=False) as client:
    main.DB_USERS[:] = [member(TID, NAME, "Groom", PHONE), member(OTHER, "Ledger Counterparty", "Bride", "9100022222")]
    main.DB_INTERESTS[:] = [{
        "request_id": "REQ-LGR-1", "from_id": TID, "to_id": OTHER, "from_name": NAME,
        "to_name": "Ledger Counterparty", "note": NOTE, "observations": [], "status": "accepted",
        "contact_shared": True, "credit_spent": 1, "credit_refunded": False,
        "created_at": "2026-12-01T00:00:00"}]
    main.DB_PAYMENTS[:] = [{"order_id": "ORD-LGR-1", "tsap_id": TID, "plan": "S_99", "amount": 200,
                            "status": "paid", "full_name": NAME, "phone": PHONE,
                            "created_at": "2026-12-01T00:00:00"}]
    main._reindex_users()
    main._persist_core_state()
    snapshot, snap_name = BACKUP.export_zip()
    with zipfile.ZipFile(io.BytesIO(snapshot)) as zf:
        inside = zf.read("data_db.json").decode("utf-8")
    check("the snapshot really holds the member (a restore would bring them back)", NAME in inside, snap_name)

    print("=== 2. DELETE MY ACCOUNT, then the stated date arrives ===")
    deleted = client.post("/api/user/delete-account",
                          json={"tsap_id": TID, "reason": "privacy_other", "intent": "delete"},
                          headers=auth(TID))
    check("delete accepted", deleted.status_code == 200, deleted.text[:160])
    due = str((find(TID) or {}).get("erasure_due_at") or "")
    check("a due date was stated", bool(due), due)
    sweep = main._erasure_cycle(datetime.fromisoformat(due) + timedelta(minutes=1))
    check("the sweep erased the account", sweep.get("due") == 1 and sweep["results"][0]["state"] == "erased", sweep)
    row = find(TID) or {}
    check("no person left in the row", NAME not in json.dumps(row) and PHONE not in json.dumps(row))

    print("=== 3. The ledger exists, and a restore cannot see it ===")
    described = LEDGER.describe()
    check("the ledger is outside the backup's reach", described["outside_backup"] is True, described)
    check("the ledger has the erasure", described["entries"] == 1, described)
    with zipfile.ZipFile(io.BytesIO(snapshot)) as zf:
        names = zf.namelist()
    check("no ledger member in the snapshot", not any("ledger" in n for n in names), names)
    entry = LEDGER.entries()[0]
    check("the ledger line holds the id and the time, nothing else",
          set(entry) >= {"tsap_id", "erased_at"} and NAME not in json.dumps(entry)
          and PHONE not in json.dumps(entry), entry)

    print("=== 4. Restore the pre-erasure snapshot through the real route ===")
    restored = client.post("/api/admin/backup/import", content=snapshot,
                           headers={"X-Admin-Key": ADMIN_KEY})
    body = restored.json() if restored.headers.get("content-type", "").startswith("application/json") else {}
    check("restore accepted", restored.status_code == 200, restored.text[:200])
    check("the restore replayed the ledger", int((body.get("erasure_replay") or {}).get("replayed") or 0) == 1,
          body.get("erasure_replay"))
    # The response has to carry the denominator as well as the numerator. "replayed: 0" on its
    # own is indistinguishable from a restore that had nothing to replay, which is how a replay
    # can pass while doing nothing; a caller has to be able to assert replayed == ledger_entries
    # from the response alone, without the boot line and without this file.
    check("the response carries the ledger count",
          int((body.get("erasure_replay") or {}).get("ledger_entries") or 0) == 1,
          body.get("erasure_replay"))

    print("=== 5. Look for the person again ===")
    after = find(TID) or {}
    blob = json.dumps(after)
    check("the member did not come back", NAME not in blob and PHONE not in blob and EMAIL not in blob
          and HASH not in blob, {k: after.get(k) for k in ("tsap_id", "full_name", "phone", "email", "status")})
    check("the row is marked erased", after.get("erasure_state") == "erased", after.get("erasure_state"))
    csv = client.get("/api/admin/export/users.csv", headers={"X-Admin-Key": ADMIN_KEY}).text
    check("no row in the admin CSV", TID not in csv, [l for l in csv.splitlines() if TID in l])
    signin = client.post("/api/auth/login-password", json={"phone": PHONE, "password": "x"})
    check("sign-in refused", signin.status_code in (401, 403, 404), signin.status_code)
    inbox = client.get("/api/interest/inbox/" + OTHER, headers=auth(OTHER)).json()
    names = [r.get("requester", {}).get("full_name") for r in inbox.get("received", [])]
    check("the counterparty still sees 'Removed member'", names == ["Removed member"], names)
    check("the interest note did not come back",
          all(NOTE not in json.dumps(r) for r in main.DB_INTERESTS), main.DB_INTERESTS)

    print("=== 6. A reissued id must stop the replay instead of erasing a living member ===")
    REUSED = "LGR-REUSED-001"
    LEDGER.record(REUSED, erased_at="2026-12-10T00:00:00", source="test")
    living = member(REUSED, "Living Member On A Reused Id", "Groom", "9100022229")
    living["created_at"] = "2026-12-15T00:00:00"   # five days AFTER the recorded erasure
    main.DB_USERS.append(living)
    main._reindex_users()
    result = LEDGER.replay(main.DB_USERS, main._erase_account_now, source="test")
    check("the replay refused the reissued id",
          any(c["tsap_id"] == REUSED for c in result["conflicts"]), result["conflicts"])
    check("the reissued id was not erased",
          not any(r["tsap_id"] == REUSED for r in result["replayed"]), result["replayed"])
    check("the living member is untouched",
          living.get("full_name") == "Living Member On A Reused Id" and living.get("is_active") is True
          and "erasure_state" not in living, living.get("status"))
    check("the refusal was recorded", os.path.exists(LEDGER.conflicts_path())
          and REUSED in Path(LEDGER.conflicts_path()).read_text(encoding="utf-8"), LEDGER.conflicts_path())

    print("=== 7. A row with no readable creation time fails closed the same way ===")
    living.pop("created_at", None)
    result = LEDGER.replay(main.DB_USERS, main._erase_account_now, source="test")
    check("unreadable creation time is refused",
          any(c["tsap_id"] == REUSED for c in result["conflicts"]), result["conflicts"])
    check("still untouched", living.get("full_name") == "Living Member On A Reused Id"
          and "erasure_state" not in living, living.get("status"))

print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
if FAIL:
    print("FAILED: " + "; ".join(FAIL))
    sys.exit(1)
