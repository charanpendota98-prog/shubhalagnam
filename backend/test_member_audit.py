"""Who removed a member, who put them back, and when: the trail and the rule it protects.

Run from the repository root with the backend dependencies installed:
    python backend/test_member_audit.py

What is asserted, and why each one matters:
  1. a member's own hide and restore each write one row, with the actor recorded as
     the member and the route it came through,
  2. the rows survive a fresh process, because an in-process list is not a record,
  3. a staff-initiated removal is recorded as staff, not as the member,
  4. a member cannot undo a staff removal of themselves; staff can, and both are in
     the trail,
  5. one member's trail contains that member's rows and nobody else's,
  6. the read route answers "what happened to this member" for a staff caller and
     refuses a caller who is not staff,
  7. a failed audit write does not block the member's action, and the failure is
     counted on the operational health payload instead of disappearing.

Synthetic members only, isolated stores only, no external messaging.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ["TSAP_AUTH_MODE"] = "enforce"
# A real control account, so the staff path is exercised the way production uses
# it (a session), not only through the operator key.
CONTROL_USER = "owner"
CONTROL_PASSWORD = "Owner@MemberAudit2026!"
CONTROL_WORKER = "reviewer"
CONTROL_WORKER_PASSWORD = "Reviewer@MemberAudit2026!"
import control_auth  # noqa: E402
os.environ["CONTROL_OWNER_USERNAME"] = CONTROL_USER
os.environ["CONTROL_OWNER_PASSWORD_HASH"] = control_auth.password_hash(CONTROL_PASSWORD)
os.environ["CONTROL_WORKER_USERNAME"] = CONTROL_WORKER
os.environ["CONTROL_WORKER_PASSWORD_HASH"] = control_auth.password_hash(CONTROL_WORKER_PASSWORD)
# The destructive intent is gated and OFF by default in the product. This test
# exercises the staff door that already exists (an operator-key call to
# /api/user/delete-account), so the gate is opened here the same way every other
# erasure test opens it. Leaving it closed would make this test assert that the
# door is unreachable rather than that it is attributable, which is the opposite
# of what the trail is for.
os.environ["MANA_VIVAHA_ACCOUNT_ERASURE"] = "1"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["EMAIL_MODE"] = "off"
os.environ["APP_ENV"] = "test"
from test_storage import isolate_test_stores  # noqa: E402

ROOT = isolate_test_stores("member-audit")
from fastapi.testclient import TestClient  # noqa: E402
import hardening as H  # noqa: E402
from hardening import sign_token  # noqa: E402
import main  # noqa: E402
import member_audit as MEMBER_AUDIT  # noqa: E402

PASS: list[str] = []
FAIL: list[str] = []


def check(name: str, condition: bool, detail: object = "") -> None:
    (PASS if condition else FAIL).append(name)
    print(("  ✅ " if condition else "  ❌ ") + name + (("  | " + str(detail)) if detail and not condition else ""))


A = "AUDIT-MEMBER-001"
B = "AUDIT-MEMBER-002"
STAFF = {"X-Admin-Key": H.ADMIN_KEY}


def member(tsap_id: str, name: str, phone: str) -> dict:
    return {
        "tsap_id": tsap_id, "full_name": name, "gender": "Bride", "age": 29,
        "phone": phone, "email": f"{tsap_id.lower()}@test.invalid", "email_verified": True,
        "status": "approved", "is_approved": True, "is_active": True, "is_banned": False,
        "credits": 3, "plan": "FREE", "wallet": 0, "caste": "Reddy", "district": "Hyderabad",
        "state": "TS", "education": "B.Tech", "job": "Engineer", "height": "5'6\"",
        "marital_status": "Never Married", "photo_url": "", "photo_urls": [], "photo_status": "approved",
        "photo_private": False, "privacy_mode": "public", "created_at": datetime.now(timezone.utc).isoformat(),
    }


MEMBER_A = member(A, "Audit Member One", "9100088801")
MEMBER_B = member(B, "Audit Member Two", "9100088802")


def auth(tsap_id: str) -> dict:
    return {"Authorization": f"Bearer {sign_token(tsap_id)}"}


with TestClient(main.app, raise_server_exceptions=False) as client:
    main.DB_USERS[:] = [MEMBER_A, MEMBER_B]
    main.DB_INTERESTS[:] = []
    main.DB_SAVES[:] = []
    main.DB_BLOCKS[:] = []
    main.WA_QUEUE.clear()
    main._reindex_users()
    MEMBER_AUDIT.reset_counters()

    print("=== 1. A member hides and restores themselves ===")
    hidden = client.post("/api/user/delete-account",
                         json={"tsap_id": A, "reason": "privacy_other"}, headers=auth(A))
    check("the member's own hide succeeds", hidden.status_code == 200, hidden.text[:200])
    rows = MEMBER_AUDIT.trail(A)
    check("one row is written", len(rows) == 1, rows)
    row = rows[0] if rows else {}
    check("the action is hide, not delete", row.get("action") == "hide", row.get("action"))
    check("the actor is the member themselves",
          row.get("actor_kind") == "member" and row.get("actor_id") == A,
          {k: row.get(k) for k in ("actor_kind", "actor_id")})
    check("the route is recorded", str(row.get("route", "")).endswith("/api/user/delete-account"),
          row.get("route"))
    check("the status change is recorded",
          row.get("from_status") == "approved" and row.get("to_status") == "deleted",
          {k: row.get(k) for k in ("from_status", "to_status")})
    check("the member's chosen reason is recorded",
          (row.get("details") or {}).get("reason") == "privacy_other", row.get("details"))
    check("the row carries the departure time explicitly",
          bool((row.get("details") or {}).get("deleted_at")), row.get("details"))
    check("the time is UTC with a Z", str(row.get("at", "")).endswith("Z"), row.get("at"))

    restored = client.post("/api/user/restore-visibility", json={"tsap_id": A}, headers=auth(A))
    check("the member's own restore succeeds", restored.status_code == 200, restored.text[:200])
    rows = MEMBER_AUDIT.trail(A)
    check("a second row is written", len(rows) == 2, rows)
    check("newest first: restore, then hide",
          [r.get("action") for r in rows] == ["restore", "hide"], [r.get("action") for r in rows])
    check("the restore records the member as the actor",
          rows[0].get("actor_kind") == "member" and rows[0].get("to_status") == "approved",
          {k: rows[0].get(k) for k in ("actor_kind", "to_status")})
    # The restore route pops deleted_at from the member row, so the trail is the only
    # place the departure survives. That is the fact this row exists to keep.
    check("the restore removed deleted_at from the member record",
          not MEMBER_A.get("deleted_at"), MEMBER_A.get("deleted_at"))
    check("the trail still holds the departure time after the restore",
          any((r.get("details") or {}).get("deleted_at") for r in rows if r.get("action") == "hide"),
          [r.get("details") for r in rows])

    print("=== 2. The rows survive a fresh process ===")
    probe = (
        "import json,sys;sys.path.insert(0,%r);import member_audit as m;"
        "print(json.dumps([(r['action'],r['actor_kind']) for r in m.trail(%r)]))" % (str(BACKEND_DIR), A)
    )
    fresh = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True,
                           env=dict(os.environ), timeout=60)
    check("a new process reads the same two rows",
          fresh.returncode == 0 and json.loads(fresh.stdout.strip() or "[]") == [["restore", "member"], ["hide", "member"]],
          (fresh.stdout or fresh.stderr)[:300])

    print("=== 3. Staff remove a member: the row says staff, not member ===")
    staff_removal = client.post(f"/api/user/delete-account",
                                json={"tsap_id": B, "reason": "policy_violation", "intent": "delete"},
                                headers=STAFF)
    check("a staff removal through the same route succeeds", staff_removal.status_code == 200,
          staff_removal.text[:200])
    b_rows = MEMBER_AUDIT.trail(B)
    check("the staff removal is recorded", len(b_rows) == 1, b_rows)
    check("a removal with intent delete is recorded as delete",
          b_rows and b_rows[0].get("action") == "delete", b_rows[0].get("action") if b_rows else None)
    check("the actor kind is staff", b_rows and b_rows[0].get("actor_kind") == "staff",
          b_rows[0].get("actor_kind") if b_rows else None)
    check("the actor id names the control identity, not the member",
          b_rows and str(b_rows[0].get("actor_id", "")).startswith("control:"),
          b_rows[0].get("actor_id") if b_rows else None)

    print("=== 4. A member cannot undo a staff removal; staff can ===")
    refused = client.post("/api/user/restore-visibility", json={"tsap_id": B}, headers=auth(B))
    check("the member's own restore is refused", refused.status_code == 403, refused.status_code)
    refusal_detail = refused.json().get("detail") if refused.status_code == 403 else {}
    refusal_detail = refusal_detail if isinstance(refusal_detail, dict) else {}
    check("the refusal says why, in both languages",
          refusal_detail.get("reason") == "removed_by_staff" and bool(refusal_detail.get("message_te")),
          refused.text[:200])
    check("the refusal writes no row", len(MEMBER_AUDIT.trail(B)) == 1, MEMBER_AUDIT.trail(B))

    staff_restore = client.post("/api/user/restore-visibility", json={"tsap_id": B}, headers=STAFF)
    check("staff can restore what staff removed", staff_restore.status_code == 200, staff_restore.text[:200])
    b_rows = MEMBER_AUDIT.trail(B)
    check("the staff restore is recorded as staff",
          len(b_rows) == 2 and b_rows[0].get("action") == "restore" and b_rows[0].get("actor_kind") == "staff",
          [(r.get("action"), r.get("actor_kind")) for r in b_rows])

    print("=== 4b. The staff door: restore yes, delete no ===")
    login = client.post("/api/control/login", json={"username": CONTROL_USER, "password": CONTROL_PASSWORD})
    check("a control session can sign in", login.status_code == 200, login.text[:160])
    me = client.get("/api/control/me").json() if login.status_code == 200 else {}
    csrf = str(me.get("csrf") or "")
    staff_session = {"x-control-csrf": csrf}

    C = "AUDIT-MEMBER-003"
    main.DB_USERS.append(member(C, "Audit Member Three", "9100088803"))
    main._reindex_users()
    # Staff removal through the operator key, which is a door that already existed.
    staff_delete_c = client.post("/api/user/delete-account",
                                 json={"tsap_id": C, "reason": "policy_violation", "intent": "delete"},
                                 headers=STAFF)
    check("a staff removal is still possible through the existing operator path",
          staff_delete_c.status_code == 200, staff_delete_c.text[:200])
    c_rows = MEMBER_AUDIT.trail(C)
    check("that removal is recorded as staff, not as the member",
          c_rows and c_rows[0].get("actor_kind") == "staff", c_rows[0].get("actor_kind") if c_rows else None)

    # The new door on restore: a control session, with CSRF.
    no_csrf = client.post("/api/user/restore-visibility", json={"tsap_id": C}, headers={})
    check("a control session without the CSRF header cannot restore a member",
          no_csrf.status_code in (401, 403), no_csrf.status_code)
    with_csrf = client.post("/api/user/restore-visibility", json={"tsap_id": C}, headers=staff_session)
    check("a control session with the CSRF header can restore a member",
          with_csrf.status_code == 200, with_csrf.text[:200])
    c_rows = MEMBER_AUDIT.trail(C)
    check("the restore row names the control account, not a bare admin",
          c_rows[0].get("action") == "restore" and str(c_rows[0].get("actor_id", "")).endswith(CONTROL_USER),
          c_rows[0].get("actor_id") if c_rows else None)

    # No new door on delete: a non-owner control session cannot remove a member.
    worker_login = client.post("/api/control/login",
                               json={"username": CONTROL_WORKER, "password": CONTROL_WORKER_PASSWORD})
    worker_me = client.get("/api/control/me").json() if worker_login.status_code == 200 else {}
    worker_headers = {"x-control-csrf": str(worker_me.get("csrf") or "")}
    D = "AUDIT-MEMBER-004"
    main.DB_USERS.append(member(D, "Audit Member Four", "9100088804"))
    main._reindex_users()
    worker_delete = client.post("/api/user/delete-account",
                                json={"tsap_id": D, "reason": "policy_violation", "intent": "delete"},
                                headers=worker_headers)
    check("a non-owner control session cannot remove a member",
          worker_delete.status_code in (401, 403), worker_delete.status_code)
    check("no row is written for a refused removal", MEMBER_AUDIT.trail(D) == [], MEMBER_AUDIT.trail(D))

    print("=== 4c. An erased account cannot be restored by anyone ===")
    E = "AUDIT-MEMBER-005"
    erased_row = member(E, "Audit Member Five", "9100088805")
    main.DB_USERS.append(erased_row)
    main._reindex_users()
    erasure_report = main._erase_account_now(E, source="test")
    check("the member is erased", erasure_report.get("state") == "erased", erasure_report)
    check("erasure leaves the record at status deleted, which a status-only guard would accept",
          erased_row.get("status") == "deleted", erased_row.get("status"))
    erase_rows = MEMBER_AUDIT.trail(E)
    check("the erase row is in the trail, written by the system",
          bool(erase_rows) and erase_rows[0].get("action") == "erase" and erase_rows[0].get("actor_kind") == "system",
          erase_rows)
    member_restore = client.post("/api/user/restore-visibility", json={"tsap_id": E}, headers=auth(E))
    check("the member cannot restore their own erased account", member_restore.status_code == 409,
          member_restore.status_code)
    check("the refusal names the erased account",
          str((member_restore.json().get("detail") or {}).get("error")) == "account_erased",
          member_restore.text[:200])
    staff_restore_erased = client.post("/api/user/restore-visibility", json={"tsap_id": E}, headers=STAFF)
    check("staff cannot restore an erased account either", staff_restore_erased.status_code == 409,
          staff_restore_erased.status_code)
    check("no restore row is written for a refused restore",
          all(r.get("action") != "restore" for r in MEMBER_AUDIT.trail(E)), MEMBER_AUDIT.trail(E))

    print("=== 5. One member's trail holds only that member's rows ===")
    check("A's trail has no B rows", all(r.get("member_id") == A for r in MEMBER_AUDIT.trail(A)),
          [r.get("member_id") for r in MEMBER_AUDIT.trail(A)])
    check("B's trail has no A rows", all(r.get("member_id") == B for r in MEMBER_AUDIT.trail(B)),
          [r.get("member_id") for r in MEMBER_AUDIT.trail(B)])

    print("=== 6. The read route answers for staff and refuses everyone else ===")
    read = client.get(f"/api/control/member-audit/{B}", headers=STAFF)
    body = read.json() if read.status_code == 200 else {}
    check("staff can read one member's trail", read.status_code == 200 and body.get("count") == 2,
          read.text[:200])
    check("the rows come back newest first",
          [r.get("action") for r in body.get("rows", [])] == ["restore", "delete"],
          [r.get("action") for r in body.get("rows", [])])
    check("the read route says which event is which when both exist",
          (body.get("summary") or {}).get("removed_at") and (body.get("summary") or {}).get("restored_at")
          and (body.get("summary") or {}).get("current_state") == "restored",
          body.get("summary"))
    check("each row carries a readable label",
          [r.get("label") for r in body.get("rows", [])] == ["restored", "removed"],
          [r.get("label") for r in body.get("rows", [])])
    # A fresh client: the shared one still carries the control session cookie from
    # 4b, and a browser that holds both sessions is staff for this purpose.
    fresh_client = TestClient(main.app, raise_server_exceptions=False)
    member_read = fresh_client.get(f"/api/control/member-audit/{B}", headers=auth(B))
    check("a member cannot read the trail route", member_read.status_code in (401, 403),
          member_read.status_code)

    print("=== 7. A failed audit write fails open, and is counted ===")
    MEMBER_AUDIT.reset_counters()
    good_path = os.environ.get("MANA_VIVAHA_MEMBER_AUDIT_FILE", "")
    os.environ["MANA_VIVAHA_MEMBER_AUDIT_FILE"] = "/proc/member-audit-not-writable/trail.jsonl"
    try:
        again = client.post("/api/user/delete-account", json={"tsap_id": A, "reason": "privacy_other"},
                            headers=auth(A))
        check("the member's hide still succeeds when the trail cannot be written",
              again.status_code == 200, again.text[:200])
        health = MEMBER_AUDIT.health()
        check("the failure is counted, not swallowed", health.get("failures", 0) >= 1, health)
        check("the health payload carries the counter",
              (main._operational_health_payload().get("member_audit") or {}).get("failures", 0) >= 1,
              main._operational_health_payload().get("member_audit"))
    finally:
        os.environ["MANA_VIVAHA_MEMBER_AUDIT_FILE"] = good_path

# 8. the default path follows the state directory, and still falls back to the source tree.
#    The release that starts without MANA_VIVAHA_MEMBER_AUDIT_FILE must not write a member
#    trail into a directory the next flip replaces, and a checkout with no state dir at all
#    must keep working rather than raising.
import member_audit as _ma
_saved = {k: os.environ.get(k) for k in ("MANA_VIVAHA_MEMBER_AUDIT_FILE", "MANA_VIVAHA_STATE_DIR")}
try:
    os.environ.pop("MANA_VIVAHA_MEMBER_AUDIT_FILE", None)
    os.environ["MANA_VIVAHA_STATE_DIR"] = "/tmp/member-audit-state-dir-probe"
    check("8a. no explicit file + STATE_DIR set -> the trail lives under the state dir",
          _ma.path() == "/tmp/member-audit-state-dir-probe/member_audit.jsonl", _ma.path())
    os.environ.pop("MANA_VIVAHA_STATE_DIR", None)
    check("8b. neither set -> the old beside-the-source default, not an exception",
          _ma.path() == _ma.DEFAULT_FILE and _ma.path().endswith("member_audit.jsonl"), _ma.path())
    os.environ["MANA_VIVAHA_MEMBER_AUDIT_FILE"] = "/tmp/member-audit-explicit-probe.jsonl"
    check("8c. an explicit file still wins over both",
          _ma.path() == "/tmp/member-audit-explicit-probe.jsonl", _ma.path())
finally:
    for k, v in _saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v

print()
print(f"{len(PASS)} passed, {len(FAIL)} failed")
if FAIL:
    for name in FAIL:
        print("  FAILED:", name)
    sys.exit(1)
