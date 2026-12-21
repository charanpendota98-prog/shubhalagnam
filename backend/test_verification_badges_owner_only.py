"""A member's verification badges are theirs, and staff's: nobody else's.

Before this, GET /api/verification/{tsap_id}/badges answered any caller - no cookie,
no token, no session - with the member's whole badge set: which of photo, selfie,
government ID, education and employment they had proved to staff, with the review
timestamps. Only the `submissions` array was withheld from a non-owner, so a stranger
still learned what the member had verified. Two of those badges (education, employment)
are published on no other surface, so this was a read of member data that no other
route makes.

The route now answers the member, staff, and nobody else, and the refusal is the same
404 an unknown id gets, in the same bytes, so it cannot be used to learn that a member
exists. There is no grant a member can give for their badges; if one is added later it
belongs in the same place the birth and photo grants live.

Synthetic members only, isolated stores, member token header (CI pins
MEMBER_COOKIE_SESSIONS=0).
"""
from __future__ import annotations

import hashlib
import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "prod")
os.environ.setdefault("TSAP_AUTH_SECRET", "u" * 64)
os.environ.setdefault("ADMIN_KEY", "v" * 32)
os.environ.setdefault("STAFF_KEY", "w" * 32)
os.environ.setdefault("TSAP_API_KEY", "x" * 32)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("verification-badges-owner")

import main as M  # noqa: E402
import ecosystem3 as E  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

OWNER = "SYNB1001"
STRANGER = "SYNB1002"
UNKNOWN = "TSAP000000"

passed = 0
failed = 0


def check(label: str, condition: bool, detail: object = "") -> None:
    global passed, failed
    if condition:
        passed += 1
        print(f"PASS {label}")
    else:
        failed += 1
        print(f"FAIL {label}: {str(detail)[:240]}")


M.DB_USERS[:] = [
    {"tsap_id": OWNER, "phone": "9444510001", "full_name": "Badge Owner", "gender": "Bride",
     "status": "approved", "is_approved": True, "is_active": True, "age": 28,
     "district": "Hanamkonda", "caste": "Kapu", "email": "owner@example.invalid",
     "phone_verified": True, "selfie_verified": True, "id_verified": True,
     "education_verified": True, "employment_verified": True, "photo_status": "approved"},
    {"tsap_id": STRANGER, "phone": "9444510002", "full_name": "Badge Stranger", "gender": "Groom",
     "status": "approved", "is_approved": True, "is_active": True, "age": 30,
     "district": "Hanamkonda", "caste": "Kapu", "email": "stranger@example.invalid"},
]
assert M._persist_core_state()

client = TestClient(M.app, raise_server_exceptions=False)
HEADERS = {tid: {"X-TSAP-Token": M.sign_token(tid)} for tid in (OWNER, STRANGER)}
ADMIN_H = {"X-Admin-Key": os.environ["ADMIN_KEY"]}


def fetch(path, headers=None):
    r = client.get(path, headers=headers or {})
    return r, hashlib.sha256(r.content).hexdigest()


owner_row, owner_sha = fetch(f"/api/verification/{OWNER}/badges", HEADERS[OWNER])
check("1. the member reads their own badges", owner_row.status_code == 200, owner_row.status_code)
owner_body = owner_row.json() if owner_row.status_code == 200 else {}
badge_types = {b.get("badge_type") for b in (owner_body.get("badges") or [])}
check("2. the owner's own answer carries the badge set",
      {"photo", "selfie", "government_id", "education", "employment", "phone"} <= badge_types,
      sorted(badge_types))
check("3. the owner's own answer keeps their submissions",
      "submissions" in owner_body, sorted(owner_body))

stranger_row, stranger_sha = fetch(f"/api/verification/{OWNER}/badges", HEADERS[STRANGER])
check("4. another member is refused", stranger_row.status_code == 404, stranger_row.status_code)
anon_row, anon_sha = fetch(f"/api/verification/{OWNER}/badges")
check("5. an anonymous caller is refused", anon_row.status_code == 404, anon_row.status_code)
unknown_row, unknown_sha = fetch(f"/api/verification/{UNKNOWN}/badges", HEADERS[STRANGER])
check("6. an unknown id is refused", unknown_row.status_code == 404, unknown_row.status_code)

check("7. the refusal for a real member is byte-identical to the unknown-id refusal",
      stranger_sha == unknown_sha, f"{stranger_sha[:12]} vs {unknown_sha[:12]}")
check("8. and identical for an anonymous caller",
      anon_sha == unknown_sha, f"{anon_sha[:12]} vs {unknown_sha[:12]}")
check("9. no badge data rides on the refusal",
      b"badge" not in stranger_row.content.lower() and b"education" not in stranger_row.content.lower(),
      stranger_row.content[:120])

admin_row, _ = fetch(f"/api/verification/{OWNER}/badges", ADMIN_H)
check("10. staff still reach the badge set through the moderation path",
      admin_row.status_code == 200, admin_row.status_code)

print(f"RESULT: {passed} passed / {failed} failed")
if failed:
    raise SystemExit(1)
