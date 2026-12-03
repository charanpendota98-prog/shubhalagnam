#!/usr/bin/env python3
"""
ADD-EMAIL for phone-only members (must exist before REQUIRE_VERIFIED_EMAIL is ever flipped).

Spec under test (POST /api/auth/add-email, then the unchanged /api/auth/verify-email):
1. Password re-auth is required: unknown id 404, wrong password 401, nothing is stored.
2. Only an account with NO email can add one; an account that already has one gets 409 and keeps it.
3. A malformed email is 400; an email already VERIFIED on another account is 409 (same rule as register).
4. Success stores the email UNVERIFIED, sends one code, and the unverified email gives no email
   login or recovery (_email_user needs email_verified).
5. verify-email with the emailed code marks it verified.
6. Delivery failure rolls the email back (fail closed) so the member can retry.
7. Gate interplay (REQUIRE_VERIFIED_EMAIL on, EMAIL_MODE mock): a phone-only member is never gated;
   after add-email they are gated until verified; after verify they are not.
8. The per-IP email-auth limit applies.
"""
import os
import random
import re
import sys

os.environ.setdefault("AUTO_POST_ON_REGISTER", "false")
os.environ.setdefault("WA_ENABLED", "false")
os.environ.setdefault("PAYMENTS_LIVE", "false")
os.environ.setdefault("WA_TEST_FAST", "1")
os.environ.setdefault("EMAIL_MODE", "mock")

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("add-email-endpoint")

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


SENT = []
SEND_OK = {"ok": True}


def _send(to, subject, text):
    if not SEND_OK["ok"]:
        return {"ok": False, "channel": "email", "detail": "forced_failure"}
    SENT.append({"to": to, "text": text})
    return {"ok": True, "channel": "email", "detail": "mock_sent"}


email_channel.send_email = _send
email_channel.EMAIL_MODE = "mock"

PW = "AddEmail-test-only-2026!"
_PH = lambda: "9944%06d" % random.randint(0, 999999)
BASE = {"gender": "Bride", "age": "25", "dob": "2001-04-03", "password": PW,
        "consent_confirmed": "true", "height": "5'4\"", "marital_status": "Pelli Kaledu", "caste": "Reddy",
        "sub_caste": "Pakanati Reddy", "education": "BTech", "job": "Software", "salary": "60k",
        "state": "TS", "district": "Hyderabad", "religion": "Hindu"}


def make(name, gender, gothram, email=""):
    r = client.post("/api/register", data=dict(BASE, phone=_PH(), full_name=name, gender=gender,
                                               gothram=gothram, star="Rohini", email=email))
    assert r.status_code == 200, r.text[:200]
    j = r.json()
    u = next(x for x in main.DB_USERS if x["tsap_id"] == j["tsap_id"])
    u["is_approved"] = True
    return u, {"X-Tsap-Token": j.get("auth_token", "")}


def reset_limits():
    main._EMAIL_IP_HITS.clear()
    for k in [k for k in main.DB_OTPS if str(k).startswith("email:") or k == "_email_global"]:
        main.DB_OTPS.pop(k, None)


def add(u, email, password=PW, tid=None):
    return client.post("/api/auth/add-email", json={"tsap_id": tid or u["tsap_id"], "password": password, "email": email})


print("== add-email: phone-only member ==")
alice, ahdr = make("Alice Phone", "Bride", "Kashyapa")
check("0. phone-only member has no email", not alice.get("email"), alice.get("email"))

r = add(alice, "alice.new@example.com", tid="TSAP-NOPE-0000")
check("1a. unknown id -> 404", r.status_code == 404, r.text)
r = add(alice, "alice.new@example.com", password="Wrong-password-1!")
check("1b. wrong password -> 401", r.status_code == 401, r.text)
check("1c. nothing stored after failed re-auth", not alice.get("email") and not SENT, (alice.get("email"), SENT))
r = add(alice, "not-an-email")
check("3a. malformed email -> 400", r.status_code == 400, r.text)
r = add(alice, "x" * 250 + "@example.com")
check("3b. over-long email -> 400", r.status_code == 400, r.text[:80])
check("3c. still nothing stored", not alice.get("email") and not SENT)

# Verified email on another account -> 409 and nothing stored.
bob, _ = make("Bob Mail", "Groom", "Bharadwaja", "bob.verified@example.com")
bob["email_verified"] = True
SENT.clear()  # registration with an email already sent Bob a code
r = add(alice, "Bob.Verified@Example.com")
check("3d. email verified on another account -> 409", r.status_code == 409, r.text)
check("3e. clash stores nothing and sends nothing", not alice.get("email") and not SENT)

# Delivery failure rolls back.
SEND_OK["ok"] = False
r = add(alice, "alice.new@example.com")
check("6a. delivery failure -> 503", r.status_code == 503, r.text)
check("6b. email rolled back, still phone-only", not alice.get("email") and alice.get("email_verified") is not True, alice.get("email"))
SEND_OK["ok"] = True
reset_limits()
SENT.clear()

# Success path.
r = add(alice, "  Alice.New@Example.com ")
check("4a. add-email -> 200 sent", r.status_code == 200 and r.json().get("sent") is True, r.text)
check("4b. one code emailed to the normalized address", len(SENT) == 1 and SENT[0]["to"] == "alice.new@example.com", SENT)
check("4c. email stored UNVERIFIED", alice.get("email") == "alice.new@example.com" and alice.get("email_verified") is False, (alice.get("email"), alice.get("email_verified")))
check("4d. unverified email gives no recovery/login lookup", main._email_user("alice.new@example.com") is None)

# Already has an email -> 409, unchanged.
r = add(alice, "someone.else@example.com")
check("2a. account with an email -> 409", r.status_code == 409, r.text)
check("2b. existing email unchanged", alice.get("email") == "alice.new@example.com")
carol, _ = make("Carol Mail", "Bride", "Atreya", "carol@example.com")
r = add(carol, "carol.other@example.com")
check("2c. registered-with-email member cannot swap via add-email", r.status_code == 409 and carol["email"] == "carol@example.com", r.text)

# Gate interplay.
os.environ["REQUIRE_VERIFIED_EMAIL"] = "true"
dave, _ = make("Dave Phone", "Groom", "Vasishta")
check("7a. flag on: phone-only member is not gated", main._email_gate_applies(dave) is False)
check("7b. flag on: added-but-unverified member IS gated", main._email_gate_applies(alice) is True)

# Verify with the emailed code.
m = re.search(r"\b(\d{8})\b", SENT[0]["text"])
code = m.group(1) if m else "00000000"
r = client.post("/api/auth/verify-email", json={"tsap_id": alice["tsap_id"], "code": code})
check("5a. verify-email with the emailed code -> 200", r.status_code == 200 and r.json().get("email_verified") is True, r.text)
check("5b. member now verified and recoverable by email", alice.get("email_verified") is True and main._email_user("alice.new@example.com") is alice)
check("7c. flag on: verified member is not gated", main._email_gate_applies(alice) is False)
os.environ.pop("REQUIRE_VERIFIED_EMAIL", None)

# Per-IP limit applies (10/hour).
reset_limits()
eve, _ = make("Eve Phone", "Bride", "Gautama")
codes = []
for i in range(11):
    codes.append(add(eve, "bad-address-%d" % i).status_code)
check("8. 11th call from one IP in an hour -> 429", codes[:10] == [400] * 10 and codes[10] == 429, codes)

print(f"\nPASS {PASS}  FAIL {FAIL}")
if FAIL:
    print("FAILED:", FAILED)
    sys.exit(1)
