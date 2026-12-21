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
9. Fail closed and no clobbering: a failed send never persists the new email; a failed bind save restores only
   email/email_verified (a concurrent edit to another field survives); two concurrent add-email calls for one
   member produce exactly one code and one binding.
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
    """A member to attach an email to.

    Registration requires an email now, so a phone-only member cannot be created through
    the route any more - and that is exactly the state these tests are about. Those
    members are seeded here instead, the way the thirteen legacy records exist: no email,
    a real password hash, nothing pending.
    """
    if not email:
        u = {
            "tsap_id": f"T-{random.randint(100000, 999999)}",
            "full_name": name, "gender": gender, "phone": _PH(),
            "password_hash": main._hash_password(PW),
            "email": "", "email_verified": False, "is_approved": True,
            "status": "approved", "is_banned": False, "gothram": gothram,
            "star": "Rohini", "created_at": "2026-12-01T00:00:00",
        }
        main.DB_USERS.append(u)
        return u, {}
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

# --- 9: transactional behavior ---
import threading
import time

reset_limits()
SENT.clear()
fay, _ = make("Fay Phone", "Bride", "Kaushika")

# 9a: a failed send never persists the new email (spy on every durable save during the call)
real_persist = main._persist_core_state
saw_email = []


def _spy_persist():
    saw_email.append(bool(str(fay.get("email", "")).strip()))
    return real_persist()


main._persist_core_state = _spy_persist
SEND_OK["ok"] = False
r = add(fay, "fay.new@example.com")
SEND_OK["ok"] = True
main._persist_core_state = real_persist
check("9a. failed send -> 503", r.status_code == 503, r.text)
check("9b. no durable save ever carried the new email", saw_email and not any(saw_email), saw_email)
check("9c. record has no email afterwards", not fay.get("email"), fay.get("email"))

# 9d: failed bind save restores only email fields; a concurrent edit to another field survives
reset_limits()
SENT.clear()


def _send_with_concurrent_edit(to, subject, text):
    fay["full_name"] = "Fay Edited Concurrently"
    SENT.append({"to": to, "text": text})
    return {"ok": True, "channel": "email", "detail": "mock_sent"}


def _persist_fails_when_bound():
    if str(fay.get("email", "")).strip():
        return False
    return real_persist()


email_channel.send_email = _send_with_concurrent_edit
main._persist_core_state = _persist_fails_when_bound
r = add(fay, "fay.new@example.com")
main._persist_core_state = real_persist
email_channel.send_email = _send
check("9d. failed bind save -> 503", r.status_code == 503, r.text)
check("9e. email fields restored", not fay.get("email") and fay.get("email_verified") is not True, (fay.get("email"), fay.get("email_verified")))
check("9f. concurrent edit to another field survives the rollback", fay.get("full_name") == "Fay Edited Concurrently", fay.get("full_name"))

# 9h: two concurrent add-email calls -> one 200, one 409, one code
reset_limits()
SENT.clear()
gus, _ = make("Gus Phone", "Groom", "Bhrigu")
SENT.clear()


def _slow_send(to, subject, text):
    time.sleep(0.4)
    SENT.append({"to": to, "text": text})
    return {"ok": True, "channel": "email", "detail": "mock_sent"}


email_channel.send_email = _slow_send
results = []


def _worker(addr):
    results.append(add(gus, addr).status_code)


ts = [threading.Thread(target=_worker, args=(a,)) for a in ("gus.one@example.com", "gus.two@example.com")]
[t.start() for t in ts]
[t.join() for t in ts]
email_channel.send_email = _send
check("9h. concurrent add-email: exactly one 200 and one 409", sorted(results) == [200, 409], results)
check("9i. exactly one code sent and the bound email is the one that got it", len(SENT) == 1 and gus.get("email") == SENT[0]["to"], (SENT, gus.get("email")))

print(f"\nPASS {PASS}  FAIL {FAIL}")
if FAIL:
    print("FAILED:", FAILED)
    sys.exit(1)
