#!/usr/bin/env python3
"""
VERIFIED-EMAIL GATE for interests and paid actions (ships DARK).

Spec under test:
1. Default (REQUIRE_VERIFIED_EMAIL unset): nobody is gated.
2. Flag on but EMAIL_MODE off: nobody is gated (nobody could verify).
3. Flag on + EMAIL_MODE mock/resend: a member WITH an email on file that is not verified gets a
   403 {"reason": "email_verification_required"} from interest/send, pay/order, credits/buy,
   boost/buy and unlock.
4. Verified members and members with NO email on file are never gated.
5. Legacy members (created before EMAIL_GATE_LEGACY_BEFORE) are exempt until
   EMAIL_GATE_LEGACY_FROM, then gated. New members are gated immediately.
"""
import os
import random
import sys

# Header-only harness: asserts on the register/login JSON and reuses the owner token in a header.
# Cookie sessions are on by default everywhere since 2026-12-17, so this script
# states the mode it actually tests instead of inheriting it.
os.environ.setdefault("MEMBER_COOKIE_SESSIONS", "0")

os.environ.setdefault("AUTO_POST_ON_REGISTER", "false")
os.environ.setdefault("WA_ENABLED", "false")
os.environ.setdefault("PAYMENTS_LIVE", "false")
os.environ.setdefault("WA_TEST_FAST", "1")
os.environ.setdefault("PAY_UPI_ID", "mana-vivaha-tests@upi")  # lets /api/pay/order create a pending order

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("email-verify-gate")

from testutil_client import TestClient  # noqa: E402
import main  # noqa: E402
import email_channel  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)
PASS = FAIL = 0
FAILED = []


def check(name, cond, evidence=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        FAILED.append(name)
        print(f"  ❌ {name}  | {str(evidence)[:200]}")


_PH = lambda: "9933%06d" % random.randint(0, 999999)
BASE = {"gender": "Bride", "age": "25", "dob": "2001-04-03", "password": "EmailGate-test-only-2026!",
        "consent_confirmed": "true", "height": "5'4\"", "marital_status": "Pelli Kaledu", "caste": "Reddy",
        "sub_caste": "Pakanati Reddy", "education": "BTech", "job": "Software", "salary": "60k",
        "state": "TS", "district": "Hyderabad", "religion": "Hindu"}


def make(name, gender, gothram, email):
    """A member to test the verification gate against.

    Registration requires an email now, so the phone-only member this gate exists for -
    the one with no verified address - cannot be created through the route. That member
    is seeded instead, the way the legacy records exist.
    """
    if not email:
        u = {"tsap_id": f"T-{random.randint(100000, 999999)}", "full_name": name,
             "gender": gender, "phone": _PH(),
             "password_hash": main._hash_password(BASE["password"]),
             "email": "", "email_verified": False, "is_approved": True,
             "status": "approved", "is_banned": False, "gothram": gothram,
             "star": "Rohini", "created_at": "2026-12-01T00:00:00"}
        main.DB_USERS.append(u)
        return u, {}
    r = client.post("/api/register", data=dict(BASE, phone=_PH(), full_name=name, gender=gender,
                                               gothram=gothram, star="Rohini", email=email))
    assert r.status_code == 200, r.text[:200]
    j = r.json()
    u = next(x for x in main.DB_USERS if x["tsap_id"] == j["tsap_id"])
    u["is_approved"] = True
    # Approval is stated in two places now. /api/register writes status "pending"
    # explicitly (it used to be implied by is_approved being False), and
    # _is_approved_profile refuses on status BEFORE it reads is_approved - so a
    # fixture that sets only the flag is a member with status pending, which is not
    # an approved member and is refused at /api/interest/send before the email gate
    # is ever reached. This test means "an approved member", so it says so.
    u["status"] = "approved"
    return u, {"X-Tsap-Token": j.get("auth_token", "")}


def gated(u, hdr, peer, order_id=""):
    """Return the list of endpoints that answer the email-verification 403."""
    tid = u["tsap_id"]
    calls = [
        ("interest", "/api/interest/send", {"from_id": tid, "to_id": peer}),
        ("pay_order", "/api/pay/order", {"tsap_id": tid, "purpose": "credits", "ref": "S_99"}),
        ("credits_buy", "/api/credits/buy", {"tsap_id": tid, "plan": "S_99"}),
        ("boost_buy", "/api/boost/buy", {"tsap_id": tid, "pack": "B_1"}),
        ("unlock", "/api/unlock", {"viewer_id": tid, "target_id": peer}),
        ("contact_token", "/api/contact/token", {"viewer_id": tid, "target_id": peer}),
    ]
    hit = []
    for label, url, body in calls:
        main.hardening._RL_BUCKETS.clear() if hasattr(main, "hardening") else None
        r = client.post(url, json=body, headers=hdr)
        try:
            det = r.json().get("detail")
        except Exception:
            det = None
        if r.status_code == 403 and isinstance(det, dict) and det.get("reason") == "email_verification_required":
            hit.append(label)
    return hit


ALL = ["interest", "pay_order", "credits_buy", "boost_buy", "unlock", "contact_token"]
print("\n📧 VERIFIED-EMAIL GATE")
peer, _ = make("Gate Peer", "Groom", "Kasyapa", "")
mem, H = make("Gate Member", "Bride", "Bharadwaj", "gate.member@example.test")
check("0 fixture: member has an unverified email", mem.get("email") and mem.get("email_verified") is False,
      (mem.get("email"), mem.get("email_verified")))

# Clear the gate env and force delivery off first, so an inherited runner env cannot block fixture setup.
for k in ("REQUIRE_VERIFIED_EMAIL", "EMAIL_GATE_LEGACY_BEFORE", "EMAIL_GATE_LEGACY_FROM"):
    os.environ.pop(k, None)
email_channel.EMAIL_MODE = "off"

# A real pending order, created while the gate is off, so /api/pay/claim has something to claim.
OID = ""
rr = client.post("/api/pay/order", json={"tsap_id": mem["tsap_id"], "purpose": "credits", "ref": "S_99"}, headers=H)
OID = ((rr.json() or {}).get("pay_order") or {}).get("id") or ""
check("0b fixture: pending pay order exists for the claim test", bool(OID), (rr.status_code, rr.text[:160]))

# 1. default off
email_channel.EMAIL_MODE = "mock"
check("1 flag unset: no endpoint is gated", gated(mem, H, peer["tsap_id"], OID) == [], gated(mem, H, peer["tsap_id"], OID))

# 2. flag on, delivery off
os.environ["REQUIRE_VERIFIED_EMAIL"] = "true"
email_channel.EMAIL_MODE = "off"
check("2 flag on + EMAIL_MODE off: no endpoint is gated", gated(mem, H, peer["tsap_id"], OID) == [])

# 3. flag on + delivery on
for mode in ("mock", "resend"):
    email_channel.EMAIL_MODE = mode
    g = gated(mem, H, peer["tsap_id"], OID)
    check(f"3 flag on + EMAIL_MODE {mode}: all 6 endpoints gated", g == ALL, g)

# 4. exemptions
email_channel.EMAIL_MODE = "mock"
mem["email_verified"] = True
check("4a verified member is not gated", gated(mem, H, peer["tsap_id"], OID) == [])
mem["email_verified"] = False
saved = mem["email"]
mem["email"] = ""
check("4b member with no email on file is not gated", gated(mem, H, peer["tsap_id"], OID) == [])
mem["email"] = saved

# 5. legacy window
mem["created_at"] = "2026-01-01T00:00:00"
os.environ["EMAIL_GATE_LEGACY_BEFORE"] = "2026-06-01T00:00:00"
os.environ["EMAIL_GATE_LEGACY_FROM"] = "2999-01-01T00:00:00"
check("5a legacy member exempt before LEGACY_FROM", gated(mem, H, peer["tsap_id"], OID) == [])
os.environ["EMAIL_GATE_LEGACY_FROM"] = "2020-01-01T00:00:00"
check("5b legacy member gated after LEGACY_FROM", gated(mem, H, peer["tsap_id"], OID) == ALL)
os.environ["EMAIL_GATE_LEGACY_FROM"] = "2999-01-01T00:00:00"
mem["created_at"] = "2026-12-02T00:00:00"
check("5c new member gated immediately even inside the legacy window", gated(mem, H, peer["tsap_id"], OID) == ALL)
mem["created_at"] = ""
check("5d unknown created_at counts as legacy", gated(mem, H, peer["tsap_id"], OID) == [])

# Explicitly gated state for 5e: flag on, delivery on, unverified, NOT legacy (positive control first).
os.environ.pop("EMAIL_GATE_LEGACY_BEFORE", None)
os.environ.pop("EMAIL_GATE_LEGACY_FROM", None)
os.environ["REQUIRE_VERIFIED_EMAIL"] = "true"
email_channel.EMAIL_MODE = "mock"
mem["email_verified"] = False
mem["created_at"] = "2026-12-02T00:00:00"
check("5e-0 control: this exact member state IS gated on the other routes", gated(mem, H, peer["tsap_id"], OID) == ALL)
# claim of an order that already exists is NEVER gated: that member may have paid already
r = client.post("/api/pay/claim", json={"order_id": OID, "utr": "123456789012"}, headers=H)
try:
    det = r.json().get("detail")
except Exception:
    det = None
check("5e /api/pay/claim is not gated for an existing order (member may have already paid)",
      r.status_code == 200 and r.json().get("success") is True,
      (r.status_code, r.text[:160]))
check("5f extreme offset timestamps cannot raise out of the gate helper",
      main._iso_to_naive_utc("0001-01-01T00:00:00+14:00") is None
      and main._iso_to_naive_utc("9999-12-31T23:59:59-14:00") is None)

# 6. offsets are converted, not dropped
mem["created_at"] = "2026-05-31T23:30:00-05:00"  # = 2026-06-01T04:30Z, AFTER LEGACY_BEFORE 2026-06-01T00:00Z
os.environ["EMAIL_GATE_LEGACY_BEFORE"] = "2026-06-01T00:00:00"
os.environ["EMAIL_GATE_LEGACY_FROM"] = "2999-01-01T00:00:00"
check("6a offset created_at past the cutoff in UTC is NEW (gated), not legacy",
      gated(mem, H, peer["tsap_id"], OID) == ALL)
mem["created_at"] = "2026-06-01T00:30:00+05:30"  # = 2026-05-31T19:00Z, BEFORE the cutoff
check("6b offset created_at before the cutoff in UTC is legacy (exempt)",
      gated(mem, H, peer["tsap_id"], OID) == [])
os.environ["EMAIL_GATE_LEGACY_BEFORE"] = "2026-06-01T05:30:00+05:30"  # = 2026-06-01T00:00Z
mem["created_at"] = "2026-06-01T00:30:00"
check("6c offset-bearing env cutoff is honored as an instant", gated(mem, H, peer["tsap_id"], OID) == ALL)

print(f"\n{'=' * 72}\nRESULT: {PASS} pass / {FAIL} fail")
if FAILED:
    print("FAILED:", FAILED)
    sys.exit(1)
print("🎉 EMAIL GATE ALL GREEN")
