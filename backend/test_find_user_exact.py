"""_find_user is an exact profile-ID lookup; staff phone lookup is exact too.

Before: digit-suffix, phone-substring and name-substring fallbacks let GET /api/search/{id} (public,
ID-guessable) resolve a member from a phone number, a phone fragment or a single letter of a name.
Run with ``python test_find_user_exact.py``.
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "find-user-exact-test-secret-not-for-production")
os.environ.setdefault("OTP_DEV_MODE", "true")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("find-user-exact")

from fastapi.testclient import TestClient  # noqa: E402

import hardening  # noqa: E402
import main  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)
passed = failed = 0


def check(label, ok):
    global passed, failed
    if ok:
        passed += 1
        print("PASS", label)
    else:
        failed += 1
        print("FAIL", label)


def member(tsap_id, name, phone, **extra):
    base = {
        "tsap_id": tsap_id, "full_name": name, "gender": "Groom", "phone": phone, "age": 30,
        "height": "5'8\"", "marital_status": "Pelli Kaledu", "religion": "Hindu", "caste": "Reddy",
        "state": "TS", "district": "Hyderabad", "education": "B.Tech", "job": "Software",
        "status": "active", "approved": True, "is_approved": True, "photo_status": "approved",
        "photo_url": "", "created_at": "2026-01-01T00:00:00", "credits": 3,
    }
    base.update(extra)
    return base


main.DB_USERS.extend([
    member("MVFIND0001", "Ravi Kumar", "9876543210"),
    member("MVFIND0002", "Sita Devi", "9123456780"),
    member("MVFIND0003", "Twin One", "9000011111"),
    member("MVFIND0004", "Twin Two", "9000011111"),
])
main._USERS_ID_MAP.clear()

# --- _find_user: exact only -------------------------------------------------
check("exact id", (main._find_user("MVFIND0001") or {}).get("tsap_id") == "MVFIND0001")
check("lowercase id still works", (main._find_user("mvfind0001") or {}).get("tsap_id") == "MVFIND0001")
check("padded id still works", (main._find_user("  MVFIND0002 ") or {}).get("tsap_id") == "MVFIND0002")
for label, q in [("digit suffix", "0001"), ("MV-prefixed digits", "MV0001"), ("full phone", "9876543210"),
                 ("phone fragment", "987654"), ("name fragment", "RAVI"), ("single letter", "R"),
                 ("name lowercase fragment", "devi"), ("empty", ""), ("spaces", "   ")]:
    check(f"_find_user rejects {label}", main._find_user(q) is None)

# --- public route: GET /api/search/{id} ------------------------------------
check("search: exact id is 200", client.get("/api/search/MVFIND0001").status_code == 200)
check("search: id with other case is 200", client.get("/api/search/mvfind0001").status_code == 200)
# A fragment must never resolve to a person, and since the profile route answers
# every id the same way the assertion is about what comes back rather than a status:
# the same sign-in notice for a phone, a fragment, a letter and a nonexistent id,
# with no profile in it. This used to require a 404; the route now answers 200 with
# nothing in it, which is the stronger promise (no distinction to read at all).
_reference_body = client.get("/api/search/TSAP-F-NOT-A-PROFILE").text
for label, q in [("phone", "9876543210"), ("phone fragment", "987654"), ("digit suffix", "0001"),
                 ("name fragment", "RAVI"), ("single letter", "R")]:
    r = client.get(f"/api/search/{q}")
    check(f"search: {label} answers like any other id", r.status_code == 200 and r.text == _reference_body)
    check(f"search: {label} leaks no profile",
          "profile" not in r.json() and "MVFIND0001" not in r.text and "Ravi" not in r.text)

# --- staff lookup -------------------------------------------------------------
check("admin lookup: exact id", (main._admin_find_user("MVFIND0002") or {}).get("tsap_id") == "MVFIND0002")
check("admin lookup: exact phone", (main._admin_find_user("9876543210") or {}).get("tsap_id") == "MVFIND0001")
check("admin lookup: +91 and spaces", (main._admin_find_user("+91 98765 43210") or {}).get("tsap_id") == "MVFIND0001")
check("admin lookup: phone fragment is None", main._admin_find_user("987654") is None)
check("admin lookup: 9 of 10 digits is None", main._admin_find_user("987654321") is None)
check("admin lookup: name is None", main._admin_find_user("Ravi") is None)
check("admin lookup: ambiguous phone is None", main._admin_find_user("9000011111") is None)
check("admin lookup: unknown is None", main._admin_find_user("MVNOPE9999") is None)

ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}
body = {"plan": "S_99", "method": "ADMIN_COMPLIMENTARY", "notes": "synthetic test comp grant"}
before = [u.get("credits") for u in main.DB_USERS if u["tsap_id"].startswith("MVFIND")]
for label, ident in [("phone fragment", "987654"), ("name", "Ravi Kumar"), ("ambiguous phone", "9000011111")]:
    r = client.post("/api/admin/grant-plan", json={**body, "tsap_id": ident}, headers=ADMIN)
    check(f"grant-plan with {label} is 404 and grants nothing", r.status_code == 404)
after = [u.get("credits") for u in main.DB_USERS if u["tsap_id"].startswith("MVFIND")]
check("no credits changed by near-miss identifiers", before == after)
r = client.post("/api/admin/grant-plan", json={**body, "phone": "9123456780"}, headers=ADMIN)
check("grant-plan by exact phone resolves the member", r.status_code == 200 and
      (main._find_user("MVFIND0002") or {}).get("credits", 0) > 3)

print(f"RESULT: {passed} pass / {failed} fail")
sys.exit(1 if failed else 0)
