"""A stranger must not be able to lock a member out of their own account.

The defect, from the code: POST /api/auth/login-password calls _pw_fail(phone) on every wrong
password, and after five the PHONE NUMBER ITSELF is refused with 429 for fifteen minutes,
before the password is even looked at. On this site the phone number is the identifier members
hand to each other, so anyone who knows it can hold a member out of their own account with five
POSTs every fifteen minutes.

This program drives the real ASGI app over a real socket with distinct client addresses, the way
production sees them (TRUSTED_PROXY_CIDRS=127.0.0.1/32, X-Forwarded-For from the local proxy
peer), against an isolated synthetic store. It never touches production and never sends a failed
login anywhere but 127.0.0.1.

  PART 1  attacker on address A fails five passwords on the member's number   -> 401 x5
  PART 2  the member on address B logs in with the RIGHT password             -> must be 200
  PART 3  the attacker's next attempt on address A is throttled               -> must be 429
  PART 4  a second member on address C is unaffected                          -> must be 200
  PART 5  the member can still use their account afterwards                   -> must be 200

PART 2 and PART 5 are the defect: they fail on the unfixed code and pass after the fix.

Run:  python3 test_login_lockout_member_access.py        (from backend/)
"""
import os
import socket
import sys
import threading
import time

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("OTP_DEV_MODE", "true")
# Production shape: the app sits behind a proxy on loopback and reads the forwarded client
# address from it. Without this, every request below would share one "client".
os.environ["TRUSTED_PROXY_CIDRS"] = "127.0.0.1/32"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("login-lockout-member-access")

import httpx  # noqa: E402
import uvicorn  # noqa: E402

import main  # noqa: E402

ATTACKER = "203.0.113.7"      # a stranger, some other network
ATTACKER2 = "203.0.113.9"     # a second stranger address, for the message checks
ATTACKER3 = "203.0.113.11"    # a third, for the per-member message checks
ATTACKER4 = "203.0.113.13"    # a fourth, for the unverified-address member
MEMBER = "198.51.100.9"       # the real member, their own phone
BYSTANDER = "192.0.2.44"      # an unrelated member, to prove no collateral
PHONE = "9876500001"
OTHER_PHONE = "9876500002"
EMAIL_PHONE = "9876500004"    # a member who HAS a verified email
UNVERIFIED_PHONE = "9876500005"  # a member whose address was never verified: the 14-of-21 case
RIGHT_PASSWORD = "correct horse 7"
WRONG_PASSWORD = "not the password 1"

PASS, FAIL, FAILED = 0, 0, []


def check(name, cond, extra=None):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS  {name}")
    else:
        FAIL += 1
        FAILED.append(name)
        print(f"  FAIL  {name} :: {str(extra)[:400]}")


def section(title):
    print(f"\n=== {title} ===")


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _seed_member(phone, name, tsap_id):
    main.DB_USERS.append({
        "tsap_id": tsap_id,
        "phone": phone,
        "full_name": name,
        "gender": "Male",
        "caste": "Test",
        "status": "active",
        "password_hash": main._hash_password(RIGHT_PASSWORD),
        "created": "2026-12-01T00:00:00",
        "dob": "1996-01-01",
        "district": "Hyderabad",
        "state": "Telangana",
    })


def main_run():
    section("SETUP")
    _seed_member(PHONE, "Ravi Test", "TSAP-TEST01")
    _seed_member(OTHER_PHONE, "Sita Test", "TSAP-TEST02")
    _seed_member(EMAIL_PHONE, "Lakshmi Test", "TSAP-TEST04")
    next(x for x in main.DB_USERS if x["phone"] == EMAIL_PHONE).update(
        {"email": "lakshmi@example.invalid", "email_verified": True})
    # The fourth member is the shape that made recovery circular: an address on the
    # record that was never verified, so the old rule refused to send a code to it.
    _seed_member(UNVERIFIED_PHONE, "Anil Test", "TSAP-TEST05")
    next(x for x in main.DB_USERS if x["phone"] == UNVERIFIED_PHONE).update(
        {"email": "anil@example.invalid", "email_verified": False})
    check("four synthetic members seeded in the isolated store", len(main.DB_USERS) == 4, len(main.DB_USERS))

    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    server = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=port,
                                           log_level="warning", access_log=False, workers=1))
    threading.Thread(target=server.run, daemon=True).start()
    deadline = time.time() + 90
    ready = False
    while time.time() < deadline:
        try:
            if httpx.get(base + "/api/health", timeout=1.0).status_code == 200:
                ready = True
                break
        except Exception:
            time.sleep(0.3)
    check("app is serving on loopback", ready)
    if not ready:
        return

    def login(phone, password, ip):
        return httpx.post(base + "/api/auth/login-password",
                          json={"phone": phone, "password": password},
                          headers={"X-Forwarded-For": ip}, timeout=30.0)

    try:
        section("PART 1  the attacker burns five wrong passwords on the member's number")
        codes = [login(PHONE, WRONG_PASSWORD, ATTACKER).status_code for _ in range(5)]
        check("five wrong passwords from the attacker's address are refused 401", codes == [401] * 5, codes)

        section("PART 2  the member logs in with the RIGHT password from their own address")
        r = login(PHONE, RIGHT_PASSWORD, MEMBER)
        body = {}
        try:
            body = r.json()
        except Exception:
            body = {"raw": r.text[:200]}
        check("the real member is NOT denied by someone else's failed logins",
              r.status_code == 200 and body.get("success") is True,
              {"status": r.status_code, "body": body})

        section("PART 3  the attacker's next attempt is still throttled")
        r = login(PHONE, WRONG_PASSWORD, ATTACKER)
        check("attacker gets 429 on their own address", r.status_code == 429,
              {"status": r.status_code, "body": r.text[:200]})

        section("PART 4  an unrelated member is untouched")
        r = login(OTHER_PHONE, RIGHT_PASSWORD, BYSTANDER)
        check("second member logs in normally", r.status_code == 200,
              {"status": r.status_code, "body": r.text[:200]})

        section("PART 6  the wrong-password count agrees with the throttle")
        # The fifth wrong password is the one that throttles the pair. A count printed
        # there must not claim a fresh budget, and the fourth must still name 1.
        texts = [login(OTHER_PHONE, WRONG_PASSWORD, ATTACKER2).json().get("detail", "") for _ in range(5)]
        check("the fourth wrong password says 1 remaining", "1)" in texts[3] and "మిగిలిన ప్రయత్నాలు" in texts[3], texts[3])
        check("the fifth does not print a remaining count", "మిగిలిన ప్రయత్నాలు" not in texts[4], texts[4])
        check("the fifth says the throttle is now in force", "15 నిమిషాల" in texts[4], texts[4])
        r = login(OTHER_PHONE, WRONG_PASSWORD, ATTACKER2)
        check("the sixth attempt is refused 429", r.status_code == 429, r.status_code)

        section("PART 7  the refusal is written for THIS member, in both languages")
        # Two members, one route: one phone-only, one with a verified email. The email
        # reset may only be offered to the member who can actually use it.
        for _ in range(5):
            login(PHONE, WRONG_PASSWORD, ATTACKER3)
        plain = login(PHONE, RIGHT_PASSWORD, ATTACKER3).json().get("detail")
        for _ in range(5):
            login(EMAIL_PHONE, WRONG_PASSWORD, ATTACKER3)
        mailed = login(EMAIL_PHONE, RIGHT_PASSWORD, ATTACKER3).json().get("detail")
        check("both refusals carry a structured detail", isinstance(plain, dict) and isinstance(mailed, dict), (plain, mailed))
        # A plain-string detail (the old shape) is read as its Telugu text, so the
        # language checks below test the message that was actually sent.
        plain = plain if isinstance(plain, dict) else {"message_te": str(plain or ""), "message_en": ""}
        mailed = mailed if isinstance(mailed, dict) else {"message_te": str(mailed or ""), "message_en": ""}
        plain_te, plain_en = str(plain.get("message_te") or ""), str(plain.get("message_en") or "")
        mailed_te, mailed_en = str(mailed.get("message_te") or ""), str(mailed.get("message_en") or "")
        wait = plain.get("wait_minutes")
        check("the wait is a real number of minutes", isinstance(wait, int) and wait > 0, wait)
        check("both languages state that number", str(wait) in plain_te and str(wait) in plain_en, (plain_te, plain_en))
        check("the Telugu is real Telugu script", any(0x0C00 <= ord(ch) <= 0x0C7F for ch in plain_te), plain_te)
        check("a phone-only member is NOT told to reset by email (Telugu)",
              "ఈమెయిల్" not in plain_te and "email" not in plain_te.lower(), plain_te)
        check("a phone-only member is NOT told to reset by email (English)",
              "email" not in plain_en.lower(), plain_en)
        check("a phone-only member is NOT told to use a phone OTP",
              "OTP" not in plain_te and "OTP" not in plain_en, (plain_te, plain_en))
        check("a phone-only member is given a route that exists (Help)",
              "Help" in plain_te and "Help" in plain_en, (plain_te, plain_en))
        check("a member WITH a verified email IS offered the email reset (Telugu)",
              "ఈమెయిల్" in mailed_te, mailed_te)
        check("a member WITH a verified email IS offered the email reset (English)",
              "email" in mailed_en.lower(), mailed_en)
        check("the two messages differ", plain_te != mailed_te, (plain_te, mailed_te))
        # 26 Dec: recovery no longer needs the address VERIFIED, so the lockout message
        # must offer the email route to a member whose address was never verified. The
        # rule changed here, and so does this test: sending them to Help would send them
        # to a door that now opens.
        for _ in range(5):
            login(UNVERIFIED_PHONE, WRONG_PASSWORD, ATTACKER4)
        unverified = login(UNVERIFIED_PHONE, RIGHT_PASSWORD, ATTACKER4).json().get("detail")
        unverified = unverified if isinstance(unverified, dict) else {"message_te": str(unverified or ""), "message_en": ""}
        unv_te, unv_en = str(unverified.get("message_te") or ""), str(unverified.get("message_en") or "")
        check("a member with an UNVERIFIED address IS offered the email reset (Telugu)",
              "ఈమెయిల్" in unv_te, unv_te)
        check("a member with an UNVERIFIED address IS offered the email reset (English)",
              "email" in unv_en.lower(), unv_en)
        check("and is not sent to Help instead",
              "Help" not in unv_te and "Help" not in unv_en, (unv_te, unv_en))

        section("PART 8  flooding the pair table cannot evict a live lock")
        saved_cap = main.PW_FAIL_MAX_PAIRS
        saved_pairs = dict(main.PW_PAIRS)
        main.PW_FAIL_MAX_PAIRS = 3
        main.PW_PAIRS.clear()   # a clean table, so the cap is the only pressure
        try:
            for _ in range(5):
                main._pw_fail("9000000001", "10.0.0.1")
            locked = bool(main._pw_locked("9000000001", "10.0.0.1"))
            for i in range(20):
                main._pw_fail("90000001%02d" % i, "10.0.0.%d" % (i + 2))
            still = bool(main._pw_locked("9000000001", "10.0.0.1"))
            check("a live lock survives a flood of fresh pairs", locked and still, (locked, still))
            check("the flood is counted against the client instead",
                  any(k.startswith("*|") for k in main.PW_PAIRS), list(main.PW_PAIRS)[:6])
        finally:
            main.PW_FAIL_MAX_PAIRS = saved_cap
            main.PW_PAIRS.clear()
            main.PW_PAIRS.update(saved_pairs)

        section("PART 5  the member can still get in after the attack continues")
        for _ in range(5):
            login(PHONE, WRONG_PASSWORD, ATTACKER)
        r = login(PHONE, RIGHT_PASSWORD, MEMBER)
        check("member still gets in while the attacker keeps failing on their number",
              r.status_code == 200, {"status": r.status_code, "body": r.text[:200]})
    finally:
        server.should_exit = True
        time.sleep(0.5)


if __name__ == "__main__":
    main_run()
    print(f"\n{PASS} passed, {FAIL} failed")
    if FAILED:
        print("failed:", "; ".join(FAILED))
    sys.exit(1 if FAIL else 0)
