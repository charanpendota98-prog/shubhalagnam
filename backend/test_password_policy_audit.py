# 🔐 Audit M1 — password strength policy tests (registration + both reset paths)
import os
os.environ.setdefault("AUTO_POST_ON_REGISTER", "false")
os.environ.setdefault("WA_ENABLED", "false")
os.environ.setdefault("PAYMENTS_LIVE", "false")

import test_storage  # noqa: E402
test_storage.isolate_test_stores("password-policy-audit")

import main as M  # noqa: E402
import hardening as H  # noqa: E402
from testutil_client import TestClient  # noqa: E402

client = TestClient(M.app)

def check(name, cond, info=""):
    status = "PASS" if cond else "FAIL"
    print(f"{status}: {name} {info if not cond else ''}")
    assert cond, f"{name} {info}"

def register(password, phone="9000000011", name="Policy Test Bride"):
    r = client.post("/api/register", data={**{
        "gender": "Bride", "full_name": name, "dob": "1998-05-10",
        "religion": "Hindu", "consent_confirmed": "true", "photo_private": "false",
        "age": 27, "height": "5'4\"",
        "caste": "Reddy", "state": "TS", "district": "Hyderabad", "mandal": "X",
        "phone": phone, "password": password, "marital_status": "Pelli Kaledu",
        "about_myself": "synthetic audit fixture profile created only for isolated password policy testing",
    }, "email": "suite-registration@example.invalid"})
    return r

# 1. short password rejected at registration
r = register("abc123")
check("register rejects <8 chars", r.status_code == 400 and "minimum 8" in str(r.json()), r.status_code)
# 2. common password rejected
r = register("password123")
check("register rejects common password", r.status_code == 400, r.status_code)
# 3. numeric-only rejected
r = register("987654321")
check("register rejects numeric-only", r.status_code == 400, r.status_code)
# 4. phone-as-password rejected
r = register("9000000011", phone="9000000011")
check("register rejects phone-as-password", r.status_code == 400, r.status_code)
# 5. strong password accepted
r = register("Str0ng-Bride-2026!", phone="9000000012")
check("register accepts strong password", r.status_code in (200, 201), r.status_code)
# 6. login still works for strong password
r = client.post("/api/auth/login-password", json={"phone": "9000000012", "password": "Str0ng-Bride-2026!"})
check("login works after strong registration", r.status_code == 200, r.status_code)
# 7. reset path rejects weak new password (needs OTP record)
phone = "9000000013"
r = register("Str0ng-Bride-2026!", phone=phone, name="Policy Reset Bride")
check("second register ok", r.status_code in (200, 201), r.status_code)
M.DB_OTPS[phone] = {"code_hash": M._otp_digest("1234"), "purpose": "reset", "expires": "2999-01-01T00:00:00", "tries": 0}
r = client.post("/api/auth/reset", json={"phone": phone, "code": "1234", "new_password": "qwerty"})
check("reset rejects weak new password", r.status_code == 400, r.status_code)
# 8. reset accepts strong new password
r = client.post("/api/auth/reset", json={"phone": phone, "code": "1234", "new_password": "N3w-Str0ng-Reset!99"})
check("reset accepts strong new password", r.status_code == 200, r.status_code)
r = client.post("/api/auth/login-password", json={"phone": phone, "password": "N3w-Str0ng-Reset!99"})
check("login works with reset password", r.status_code == 200, r.status_code)

print("ALL PASSWORD POLICY AUDIT TESTS PASSED")

# ── Email-recovery reset path (Arena re-review finding 4) ──
import re as _re
import email_channel as _ec
_captured = []
def _mock_send(to, subject, text):
    _captured.append({"to": to, "subject": subject, "text": text})
    return {"ok": True, "channel": "email", "detail": "mock_sent"}
_ec.send_email = _mock_send
_ec.EMAIL_MODE = "mock"

e_phone, e_addr = "9000000014", "policy-audit@example.com"
r = register("Str0ng-Email-2026!", phone=e_phone, name="Policy Email Bride")
assert r.status_code in (200, 201), r.status_code
# add email + mark verified (policy test, not a verification-flow test)
u = next(x for x in M.DB_USERS if x.get("phone") == e_phone)
u["email"] = e_addr
u["email_verified"] = True

r = client.post("/api/auth/forgot-email", json={"email": e_addr})
check("forgot-email accepted", r.status_code == 200, r.status_code)
code = _re.search(r"\b(\d{8})\b", _captured[-1]["text"]).group(1)

# 9. email-recovery reset rejects weak new password
r = client.post("/api/auth/reset-email", json={"email": e_addr, "code": code, "new_password": "password1"})
check("reset-email rejects weak new password", r.status_code == 400, r.status_code)
# 10. email-recovery reset accepts strong new password
r = client.post("/api/auth/reset-email", json={"email": e_addr, "code": code, "new_password": "Em41l-Reset-Str0ng!"})
check("reset-email accepts strong new password", r.status_code == 200, r.status_code)
r = client.post("/api/auth/login-password", json={"phone": e_phone, "password": "Em41l-Reset-Str0ng!"})
check("login works with email-reset password", r.status_code == 200, r.status_code)

print("ALL PASSWORD POLICY AUDIT TESTS PASSED (incl. email-recovery path)")
