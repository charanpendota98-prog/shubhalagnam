#!/usr/bin/env python3
"""Prove the review-queue approve and reject buttons complete, on throwaway members.

Nobody has driven these two paths end to end: the queue verifier marked them Blocked because
approving or rejecting changes member state, which was the right call for a verifier and leaves
the question open for the 20 real members waiting in that queue.

This runs entirely on isolated stores with synthetic members. It records, for each path:
the member's state before and after, the audit record, what the member is told, and what
happens on a second approve and on an approve after a reject. The throwaways are removed at
the end and the count is printed.
"""

import copy
import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "approve-reject-proof-secret")
os.environ["ADMIN_KEY"] = "dev-admin-key-approve-reject-proof"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import control_auth  # noqa: E402

OWNER_USERNAME = "owner"
OWNER_PASSWORD = "Owner@Proof2026!"
os.environ["CONTROL_OWNER_USERNAME"] = OWNER_USERNAME
os.environ["CONTROL_OWNER_PASSWORD_HASH"] = control_auth.password_hash(OWNER_PASSWORD)

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("approve-reject-proof")

import main as M  # noqa: E402
import hardening as H  # noqa: E402
import money_audit as MAUD  # noqa: E402
from testutil_photos import TEST_PROFILE_PHOTO  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)
H.RL_DISABLED = True


def owner_session():
    r = client.post("/api/control/login", json={"username": OWNER_USERNAME, "password": OWNER_PASSWORD})
    assert r.status_code == 200, r.text
    me = client.get("/api/control/me").json()
    return {"X-Control-CSRF": me["csrf"]}


def register(phone, name):
    data = {
        "gender": "Bride", "full_name": name, "dob": "1997-03-04", "phone": phone,
        "password": "synthetic-proof-only", "religion": "Hindu", "caste": "Reddy",
        "state": "TS", "district": "Hyderabad", "photo_private": "false",
        "photo_consent_confirmed": "true", "consent_confirmed": "true",
        "height": "5 ft 3 in", "marital_status": "Never Married", "education": "B.Tech",
        "job": "Analyst", "family_type": "Nuclear",
        "about_myself": "Synthetic member created only to prove the review buttons complete.",
        "expectations": "Synthetic expectations, written only for this proof.",
    }
    r = client.post("/api/register", data=data, files={"photo_file": ("p.jpg", TEST_PROFILE_PHOTO, "image/jpeg")})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    return r.json()["tsap_id"]


def state_of(tsap_id):
    user = next(u for u in M.DB_USERS if u.get("tsap_id") == tsap_id)
    member_view = client.get(f"/api/profile/{tsap_id}", headers={"X-Tsap-Token": H.sign_token(tsap_id)})
    public = client.get(f"/api/search/{tsap_id}")
    return {
        "status": user.get("status"),
        "is_approved": user.get("is_approved"),
        "photo_status": user.get("photo_status"),
        "reject_note": user.get("reject_note"),
        "rejected_at": user.get("rejected_at"),
        "approved_at": user.get("approved_at"),
        "card_url": bool(user.get("card_url")),
        "member_view": member_view.status_code,
        "member_view_status": (member_view.json().get("status") if member_view.status_code == 200 else None),
        "member_view_reject_note": (member_view.json().get("reject_note") if member_view.status_code == 200 else None),
        "public_search": public.status_code,
    }


def action(tsap_id, act, note="", headers=None):
    return client.post(f"/api/control/profile/{tsap_id}/action",
                       json={"action": act, "note": note},
                       headers=headers or session)


def audit_rows(tsap_id):
    rows = MAUD.read_audit(event="profile_approve", limit=50)
    mine = [r for r in rows if str(r).find(tsap_id) >= 0]
    return mine


session = owner_session()
before_users = len(M.DB_USERS)

print("=" * 70)
print("APPROVE PATH")
a = register("9900011101", "Synthetic Approve Proof")
print("  registered:", a)
print("  before:", state_of(a))
r = action(a, "approve")
print("  approve ->", r.status_code, r.json().get("status"), "|", r.json().get("message"))
print("  after :", state_of(a))
print("  audit :", audit_rows(a)[:2])

print("=" * 70)
print("DOUBLE APPROVE")
r2 = action(a, "approve")
print("  second approve ->", r2.status_code, r2.json().get("status") if r2.status_code < 400 else r2.json())
print("  state :", state_of(a))
print("  audit rows now:", len(audit_rows(a)))

print("=" * 70)
print("REJECT PATH")
b = register("9900011102", "Synthetic Reject Proof")
print("  registered:", b)
print("  before:", state_of(b))
note = "The photo is a group picture. Send one clear photo of yourself alone."
r = action(b, "reject", note)
print("  reject ->", r.status_code, r.json().get("status"), "|", r.json().get("message"))
print("  after :", state_of(b))

print("=" * 70)
print("REJECT WITHOUT A NOTE")
c = register("9900011103", "Synthetic No-Note Proof")
r = action(c, "reject", "")
print("  reject with no note ->", r.status_code, r.json())

print("=" * 70)
print("APPROVE AFTER REJECT")
r = action(b, "approve")
print("  approve after reject ->", r.status_code, r.json().get("status") if r.status_code < 400 else r.json())
print("  state :", state_of(b))
print("  reject_note still on the record:", (state_of(b)["reject_note"] or "")[:60])

print("=" * 70)
print("AUDIT SHAPE")
rows = MAUD.read_audit(event="profile_approve", limit=5)
print("  profile_approve rows:", len(rows))
if rows:
    print("  newest row keys:", sorted(rows[-1].keys()))
    print("  newest row:", {k: rows[-1][k] for k in list(rows[-1])[:8]})

print("=" * 70)
print("CLEANUP")
M.DB_USERS[:] = [u for u in M.DB_USERS if u.get("tsap_id") not in {a, b, c}]
print("  members before:", before_users, "after:", len(M.DB_USERS))
