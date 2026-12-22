"""Owner-issued password recovery for members with no verified email.

Isolated stack: every store path comes from test_storage.isolate_test_stores(),
so nothing here can read or write a real member record. Members are synthetic
dicts shaped exactly like the registration record (phone, password_hash, email
optional and unverified).

Run: python test_owner_recovery_code.py   (or pytest)
"""
import json
import os
import sys
from datetime import datetime, timedelta

os.environ.setdefault("AUTO_POST_ON_REGISTER", "false")
os.environ.setdefault("WA_ENABLED", "false")
os.environ.setdefault("PAYMENTS_LIVE", "false")
os.environ.setdefault("EMAIL_MODE", "mock")
os.environ.setdefault("APP_ENV", "test")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_storage  # noqa: E402

STORE_ROOT = test_storage.isolate_test_stores("owner-recovery-code")

import main as M  # noqa: E402
import hardening as H  # noqa: E402
import money_audit as MAUD  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(M.app)
ADMIN = {"X-Admin-Key": H.ADMIN_KEY}
OLD_PW = "Str0ng-Member-2026!"
NEW_PW = "N3w-Recovered-2026!"


def make_member(tsap_id, phone, name="Synthetic Member", email="", verified=False):
    u = {
        "tsap_id": tsap_id, "full_name": name, "gender": "Bride", "age": 27,
        "phone": phone, "phone_last4": phone[-4:], "password_hash": M._hash_password(OLD_PW),
        "email": email, "email_verified": verified, "caste": "Reddy",
        "state": "TS", "district": "Hyderabad", "photo_status": "approved",
        "is_approved": True, "is_banned": False, "consent_confirmed": True,
    }
    M.DB_USERS.append(u)
    M._reindex_users()
    return u


def login(phone, password):
    return client.post("/api/auth/login-password", json={"phone": phone, "password": password})


def issue(tsap_id, headers=ADMIN, reason="support ticket 1042"):
    return client.post("/api/admin/members/%s/recovery-code" % tsap_id,
                       json={"reason": reason}, headers=headers)


def complete(code, tsap_id=None, phone=None, password=NEW_PW):
    body = {"code": code, "new_password": password}
    if tsap_id:
        body["tsap_id"] = tsap_id
    if phone:
        body["phone"] = phone
    return client.post("/api/auth/recover-code", json=body)


def check(name, cond, extra=""):
    print(("PASS  " if cond else "FAIL  ") + name + ("" if cond else "  -> %s" % (extra,)))
    assert cond, name


# ---------------------------------------------------------------- baseline
a = make_member("TSAPRC0001", "9000000101", "No Email Member")
b = make_member("TSAPRC0002", "9000000102", "Expiry Member")
c = make_member("TSAPRC0003", "9000000103", "Password Changed Member")
d = make_member("TSAPRC0004", "9000000104", "Rate Limit Member")
e = make_member("TSAPRC0005", "9000000105", "Session Member")
f = make_member("TSAPRC0006", "9000000106", "Replacement Member")

r = login("9000000101", OLD_PW)
check("synthetic member can sign in with phone + password", r.status_code == 200, r.text)
check("member has no verified email", not a.get("email_verified") and not a.get("email"))

r = client.post("/api/auth/forgot-email", json={"email": "nobody@example.com"})
check("email reset path cannot help (generic response, no account email)", r.status_code == 200, r.text)

# ------------------------------------------------- issue: authority + limits
r = issue("TSAPRC0001", headers={})
check("issuing without admin authority is refused", r.status_code == 403, r.text)

r = issue("TSAPNOPE99")
check("unknown member id returns 404", r.status_code == 404, r.text)

r = issue("TSAPRC0001")
check("owner issues a recovery code", r.status_code == 200, r.text)
body = r.json()
code_a = body.get("recovery_code", "")
check("code shape is 4x4 from the unambiguous alphabet",
      len(code_a) == 19 and code_a.count("-") == 3 and not set(code_a) & set("O0I1"), code_a)
check("code is reported as shown once", body.get("shown_once") is True)
check("expiry is short (default 30 min)", body.get("expires_in_minutes") == 30, body.get("expires_in_minutes"))
check("response names the authority honestly", body.get("authority") == "admin-key"
      and "not attributable" in str(body.get("attribution_note", "")), body.get("attribution_note"))
check("response carries no password field", not ({"password", "new_password", "password_hash"} & set(body)))

stored = a.get("password_recovery") or {}
check("code is stored only as a salted hash",
      str(stored.get("token_hash", "")).startswith("pbkdf2$") and code_a.replace("-", "") not in json.dumps(a))
check("code is bound to the current password", stored.get("pw_fingerprint") == M._recovery_pw_fingerprint(a["password_hash"]))
check("issued_by records the shared key, not a person", stored.get("issued_by") == "admin-key")
check("response tells the screen when the next issue is allowed",
      bool(body.get("next_issue_allowed_at")) and body.get("issues_remaining_this_hour") == 2, body)

# persisted store must not contain the plain code either
with open(os.environ["TSAP_DB_FILE"], encoding="utf-8") as fh:
    check("plain code is absent from the persisted store", code_a.replace("-", "") not in fh.read())

# ------------------------------------------------------------- completion
r = complete("AAAA-BBBB-CCCC-DDDD", tsap_id="TSAPRC0001")
check("wrong code is refused generically", r.status_code == 400 and "Recovery code" in r.text, r.text)
check("wrong attempt is counted", (a.get("password_recovery") or {}).get("attempts") == 1)

r = complete(code_a, tsap_id="TSAPRC0001", password="short")
check("weak new password is refused", r.status_code == 400, r.text)
check("policy rejection does not consume the code", (a.get("password_recovery") or {}).get("token_id") == stored["token_id"])

r = complete(code_a, tsap_id="TSAPRC0001")
check("member completes the reset with the owner-issued code", r.status_code == 200, r.text)
check("completion signs the member in",
      r.status_code == 200 and (bool(r.json().get("auth_token")) or M.MEMBER_SESSION_COOKIE in r.cookies), r.text[:200])
check("old password no longer works", login("9000000101", OLD_PW).status_code == 401)
check("new password works", login("9000000101", NEW_PW).status_code == 200)
check("recovery code record is gone after use", "password_recovery" not in a)
check("completion timestamp recorded for the member's next sign-in",
      bool(a.get("password_recovery_last_completed_at")))

r = complete(code_a, tsap_id="TSAPRC0001")
check("the same code cannot be used twice", r.status_code == 400, r.text)

r = issue("TSAPRC0001")
check("a new code is refused while the account changed its own password recently",
      r.status_code == 409 and "self-service password change" in r.text, r.text)

a["password_changed_at"] = (datetime.utcnow() - timedelta(hours=25)).isoformat()
r = issue("TSAPRC0001")
check("the recent-reset guard clears by itself after 24 hours", r.status_code == 200, r.text)

r = login("9000000101", NEW_PW)
check("sign-in carries the security notice after a support reset",
      "security_notice_en" in r.json(), r.text[:300])

# --------------------------------------------------------------- expiry
r = issue("TSAPRC0002")
code_b = r.json()["recovery_code"]
b["password_recovery"]["expires_at"] = (datetime.utcnow() - timedelta(minutes=1)).isoformat()
r = complete(code_b, phone="9000000102")
check("expired code is refused", r.status_code == 400 and "expire" in r.text, r.text)
check("expired code is burned", "password_recovery" not in b)
check("password unchanged after expiry", login("9000000102", OLD_PW).status_code == 200)

# ------------------------------------- invalidated by any password change
r = issue("TSAPRC0003")
code_c = r.json()["recovery_code"]
M.DB_OTPS["9000000103"] = {"code_hash": M._otp_digest("1234"), "purpose": "reset",
                           "expires": "2999-01-01T00:00:00", "tries": 0}
r = client.post("/api/auth/reset", json={"phone": "9000000103", "code": "1234", "new_password": "Oth3r-Route-2026!"})
check("password changed by another route", r.status_code == 200, r.text)
r = complete(code_c, tsap_id="TSAPRC0003")
check("outstanding code is dead after a password change", r.status_code == 400, r.text)
check("dead code is burned", "password_recovery" not in c)

# ------------------------------------------------------ sessions revoked
tok_before = M.sign_token("TSAPRC0005")
check("session valid before recovery", M.verify_token(tok_before) is not None)
r = issue("TSAPRC0005")
code_e = r.json()["recovery_code"]
r = complete(code_e, tsap_id="TSAPRC0005")
check("recovery completes", r.status_code == 200, r.text)
check("every older session is revoked", M.verify_token(tok_before) is None)

# ------------------------------------------------------------ rate limits
r = issue("TSAPRC0004")
check("first code for a member is issued", r.status_code == 200, r.text)
r = issue("TSAPRC0004")
check("immediate second code is refused (cooldown)", r.status_code == 429, r.text)
rec = d["password_recovery"]
rec["issued_at"] = (datetime.utcnow() - timedelta(minutes=5)).isoformat()
rec["history"] = [(datetime.utcnow() - timedelta(minutes=5)).isoformat()]
r = issue("TSAPRC0004")
check("second code inside the hour is allowed", r.status_code == 200, r.text)
rec = d["password_recovery"]
rec["issued_at"] = (datetime.utcnow() - timedelta(minutes=4)).isoformat()
r = issue("TSAPRC0004")
check("third code inside the hour is allowed", r.status_code == 200, r.text)
check("the third code reports no issues left this hour",
      r.json().get("issues_remaining_this_hour") == 0, r.json())
rec = d["password_recovery"]
rec["issued_at"] = (datetime.utcnow() - timedelta(minutes=3)).isoformat()
r = issue("TSAPRC0004")
check("fourth code inside the hour is refused", r.status_code == 429, r.text)

# --------------------------------------- a second code replaces the first
r = issue("TSAPRC0006")
code_f1 = r.json()["recovery_code"]
f["password_recovery"]["issued_at"] = (datetime.utcnow() - timedelta(minutes=2)).isoformat()
f["password_recovery"]["history"] = [f["password_recovery"]["issued_at"]]
r = issue("TSAPRC0006")
check("a second code can be issued after the cooldown", r.status_code == 200, r.text)
code_f2 = r.json()["recovery_code"]
check("the second code is a different code", code_f2 != code_f1)
r = complete(code_f1, tsap_id="TSAPRC0006", password=NEW_PW)
check("the replaced code is refused", r.status_code == 400, r.text)
r = complete(code_f2, tsap_id="TSAPRC0006", password=NEW_PW)
check("the replacement code works", r.status_code == 200, r.text)

# ----------------------------------------------------------------- audit
rows = MAUD.read_audit("password_recovery_issued", limit=100)
check("audit entry exists for the issue action", len(rows) >= 1, len(rows))
entry = rows[-1]
check("audit names the member", entry.get("details", {}).get("tsap_id", "").startswith("TSAPRC"), entry)
check("audit names the authority as the shared key", entry.get("actor") == "admin-key", entry.get("actor"))
check("audit states the attribution limit",
      "shared admin key" in entry.get("details", {}).get("authority", "")
      and "not attributable" in entry.get("details", {}).get("authority", ""), entry)
check("audit records no password material", not ({"password", "new_password", "password_hash"} & set(entry.get("details", {}))), entry)
done = MAUD.read_audit("password_recovery_completed", limit=100)
check("audit entry exists for completion", len(done) >= 1 and done[-1]["details"].get("tsap_id") == "TSAPRC0001", done[-1:])
check("audit links completion to the issuing authority", done[-1]["details"].get("issued_by") == "admin-key", done[-1])


# ------------------------------- the recovery path hashes off the event loop
# #714 moved hashing onto a bounded pool so a login burst cannot freeze the single
# uvicorn worker. A recovery route that quietly reverted to the on-loop hash would
# put the freeze back on the one route a locked-out member has, and nothing else
# would notice: the password would still be correct. So the call path is asserted
# rather than read from the diff.
d = make_member("TSAPRC0009", "9000000109", "Hash Path Member")
issued = client.post("/api/admin/password-recovery/issue", headers=admin_headers(),
                     json={"tsap_id": "TSAPRC0009"}).json()
_orig_blocking, _orig_onloop = M._hash_password_blocking, M._hash_password
CALLS = {"blocking": 0, "onloop": 0}
def _spy_blocking(pw):
    CALLS["blocking"] += 1
    return _orig_blocking(pw)
def _spy_onloop(pw):
    CALLS["onloop"] += 1
    return _orig_onloop(pw)
M._hash_password_blocking, M._hash_password = _spy_blocking, _spy_onloop
try:
    r = client.post("/api/auth/password-recovery/complete",
                    json={"phone": "9000000109", "code": issued.get("code"), "new_password": NEW_PW})
finally:
    M._hash_password_blocking, M._hash_password = _orig_blocking, _orig_onloop
check("recovery completes for the call-path test", r.status_code == 200, r.text)
check("the recovery path hashes through the bounded pool", CALLS["blocking"] >= 1, CALLS)
check("the recovery path never hashes on the event loop", CALLS["onloop"] == 0, CALLS)

print("\nALL CHECKS PASSED — isolated store at %s" % STORE_ROOT)
