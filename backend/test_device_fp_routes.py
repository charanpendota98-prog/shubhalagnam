"""Route-level device_hash leak regression (Arena PR #269 round 5, finding 7).

Unit coverage lives in tests/test_device_fp.py; this suite drives the real
HTTP surface: register with device headers, then prove no device_hash can
leave through /api/register, /api/pay/status, /api/admin/payments,
/api/profile/{tsap_id}, or the /api/admin/backup/export archive.

Run:  WA_TEST_FAST=1 python3 test_device_fp_routes.py   (backend/ nunchi)
"""
import io
import json
import os
import sys
import zipfile

os.environ.setdefault("WA_TEST_FAST", "1")
os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ.setdefault("WA_LONG_PAUSE_CHANCE", "0")
os.environ.setdefault("OTP_CHANNELS", "none")
os.environ.setdefault("PAY_UPI_ID", "mana-vivaha-tests@upi")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("device-fp-routes")

# Shared adapter: auto-attaches one synthetic photo so the photo-required
# registration rule passes (same as the other route suites).
from testutil_client import TestClient  # noqa: E402
import hardening as H  # noqa: E402
import main as M  # noqa: E402
import paypro as PP  # noqa: E402

# The face check needs the cv2 worker + model; the leak assertions target
# the serializers, not photo eligibility, so stub the verdict (the real
# check is covered by the registration/photo suites).
M.check_photo_face = lambda data: {"ok": True, "reason": "FACE_ELIGIBLE",
                                   "en": "stub", "te": "stub",
                                   "checks": {"face_eligibility": "one_face_detected",
                                              "face_count": 1}}

client = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": H.ADMIN_KEY}
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) RouteLeak/1.0",
      "Accept-Language": "te-IN"}

PASS, FAIL = 0, 0


def check(name, cond, extra=None):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS {name}")
    else:
        FAIL += 1
        print(f"  FAIL {name}" + (f" | {str(extra)[:200]}" if extra is not None else ""))


# 1. Register with device headers: stored on the profile, never echoed.
r = client.post("/api/register", data={**{
    "gender": "male", "dob": "1992-02-02", "marital_status": "Pelli Kaledu",
    "caste": "Reddy", "religion": "Hindu", "education": "BTech",
    "job": "Software", "state": "TS", "district": "Hyderabad",
    "phone": "9257770001", "full_name": "Route Leak Probe",
    "password": "registration-password",
    "consent_confirmed": "true", "photo_consent_confirmed": "true",
    "photo_private": "false", "registration_key": "route-leak-key-0001",
}, "email": "suite-registration@example.invalid"}, headers=UA)
check("register accepted", r.status_code in (200, 201), (r.status_code, r.text[:200]))
check("register response carries no device_hash", "device_hash" not in r.text)
user = M.DB_USERS[-1]
tid = user["tsap_id"]
check("hash stored on the member profile", bool(user.get("device_hash")))
dh = user.get("device_hash")   # the stored VALUE: responses must not carry it either
check("register response carries no hash value", dh not in r.text)

def noleak(label, resp):
    check(label + " carries no device_hash", "device_hash" not in resp.text)
    check(label + " carries no hash value", dh not in resp.text)

tok = H.sign_token(tid)
AUTH = dict(UA)
AUTH["X-TSAP-Token"] = tok

# 2. Order create + pay status.
o = client.post("/api/pay/order",
                json={"tsap_id": tid, "purpose": "credits", "ref": "S_99"},
                headers=AUTH)
check("order created", o.status_code == 200, (o.status_code, o.text[:200]))
noleak("order payload", o)
oid = PP.PAY_ORDERS[-1]["id"]
check("hash stored on the payment order",
      PP.PAY_ORDERS[-1].get("device_hash") == user.get("device_hash"),
      PP.PAY_ORDERS[-1])
s = client.get(f"/api/pay/status/{oid}", headers=AUTH)
check("pay status 200", s.status_code == 200, (s.status_code, s.text[:150]))
noleak("pay status", s)

# 3. Admin payments ledger view.
ap = client.get("/api/admin/payments", headers=ADMIN)
check("admin payments 200", ap.status_code == 200, (ap.status_code, ap.text[:150]))
noleak("admin payments", ap)

# 4. Owner profile view.
p = client.get(f"/api/profile/{tid}", headers=AUTH)
check("profile 200", p.status_code == 200, (p.status_code, p.text[:150]))
noleak("profile", p)

# 5. Admin backup export archive.
b = client.get("/api/admin/backup/export", headers=ADMIN)
check("backup export 200", b.status_code == 200, b.status_code)
z = zipfile.ZipFile(io.BytesIO(b.content))
# meta.json legitimately names the device_hash_redacted flag; scan the
# archived state files themselves.
leaks = [n for n in z.namelist() if n != "meta.json" and b"device_hash" in z.read(n)]
check("backup archive carries no device_hash", not leaks, leaks)
value_leaks = [n for n in z.namelist() if n != "meta.json" and dh.encode() in z.read(n)]
check("backup archive carries no hash value", not value_leaks, value_leaks)

print(f"\nRESULT: {PASS} pass / {FAIL} fail")
sys.exit(1 if FAIL else 0)
