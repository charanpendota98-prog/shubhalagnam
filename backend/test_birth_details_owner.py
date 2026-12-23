"""The owner always sees their own birth bundle, before any grant logic runs.

The route used to make the owner's access a branch of the grant logic: it resolved the
caller through the grants router's own identity helper, then only reached the bundle if
that resolution produced an id equal to the owner's. Anything that stopped that
resolution - a cookie session the helper did not read, an identity the helper did not
recognise - answered the owner with 401 "Sign in to view this profile" on their own
record. A member is never a stranger to their own data, so the owner branch now comes
first and builds the bundle from the member row itself: no grant table, no block list,
no visibility check and no grants module between the owner and their own bundle.

The four cases are here because "the owner is served" alone can be satisfied by opening
the route to everyone:
  * the owner is served, with the full bundle, and told it is their own record;
  * the owner is still served when the grant module cannot answer at all (that is the
    failing direction: the old route raised or refused);
  * a stranger and a blocked viewer get the same 403 in the same bytes;
  * an anonymous caller gets 401 and no bundle.

Synthetic members only, isolated stores, member token header (CI pins
MEMBER_COOKIE_SESSIONS=0).
"""
from __future__ import annotations

import hashlib
import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "prod")
os.environ.setdefault("TSAP_AUTH_SECRET", "y" * 64)
os.environ.setdefault("ADMIN_KEY", "z" * 32)
os.environ.setdefault("STAFF_KEY", "2" * 32)
os.environ.setdefault("TSAP_API_KEY", "3" * 32)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("birth-details-owner")

import main as M  # noqa: E402
import profile_grants as G  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

OWNER = "SYNB2001"
GRANTED = "SYNB2002"
STRANGER = "SYNB2003"
BLOCKED = "SYNB2004"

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


def member(tid, name, gender, phone):
    return {"tsap_id": tid, "phone": phone, "full_name": name, "gender": gender,
            "status": "approved", "is_approved": True, "is_active": True, "age": 28,
            "dob": "1996-04-12", "birth_time": "04:35 AM", "birth_place": "Warangal",
            "star": "Rohini", "rasi": "Vrishabha", "gothram": "Kashyapa",
            "district": "Hanamkonda", "caste": "Kapu", "email": f"{tid.lower()}@example.invalid"}


M.DB_USERS[:] = [
    member(OWNER, "Birth Owner", "Bride", "9444520001"),
    member(GRANTED, "Birth Granted", "Groom", "9444520002"),
    member(STRANGER, "Birth Stranger", "Groom", "9444520003"),
    member(BLOCKED, "Birth Blocked", "Groom", "9444520004"),
]
M._reindex_users()
assert M._persist_core_state()
G.set_setting(OWNER, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
G.grant(OWNER, GRANTED, G.FIELD_BIRTH)
M.DB_BLOCKS[:] = [{"owner": OWNER, "blocked": BLOCKED, "at": "2026-12-20T00:00:00+00:00"}]

client = TestClient(M.app, raise_server_exceptions=False)
HEADERS = {tid: {"X-TSAP-Token": M.sign_token(tid)} for tid in (OWNER, GRANTED, STRANGER, BLOCKED)}
PATH = f"/api/profile/{OWNER}/birth-details"


def fetch(headers=None):
    r = client.get(PATH, headers=headers or {})
    return r, hashlib.sha256(r.content).hexdigest()


owner, _ = fetch(HEADERS[OWNER])
check("1. the owner reads their own birth bundle", owner.status_code == 200, owner.status_code)
body = owner.json() if owner.status_code == 200 else {}
bundle = body.get("birth_details") or {}
check("2. the bundle carries the date, the time and the place",
      bundle.get("dob") == "1996-04-12" and bundle.get("birth_time") == "04:35 AM"
      and bundle.get("birth_place") == "Warangal", bundle)
check("3. the owner is told this is their own record",
      body.get("shared_with_viewer") is False, body.get("shared_with_viewer"))

# The failing direction: with the grant module unable to answer, the owner's own read must
# still work. The old route called into that module on the owner's path, so this case came
# back 500 or 403 instead of the owner's own bundle.
original = G.birth_details_for


def broken(*args, **kwargs):
    raise RuntimeError("grant store unavailable")


G.birth_details_for = broken
try:
    broken_owner, _ = fetch(HEADERS[OWNER])
finally:
    G.birth_details_for = original
check("4. the owner is still served when the grant module cannot answer",
      broken_owner.status_code == 200, f"{broken_owner.status_code} {broken_owner.text[:120]}")
check("5. and the bundle is still theirs",
      (broken_owner.json().get("birth_details") or {}).get("dob") == "1996-04-12",
      broken_owner.text[:120])

granted, _ = fetch(HEADERS[GRANTED])
check("6. a granted viewer is served", granted.status_code == 200, granted.status_code)
check("7. and told it was shared with them",
      granted.json().get("shared_with_viewer") is True, granted.json().get("shared_with_viewer"))

stranger, stranger_sha = fetch(HEADERS[STRANGER])
check("8. an ungranted member is refused", stranger.status_code == 403, stranger.status_code)
blocked, blocked_sha = fetch(HEADERS[BLOCKED])
check("9. a blocked member is refused with the same bytes as a stranger",
      blocked.status_code == 403 and blocked_sha == stranger_sha,
      f"{blocked.status_code} {blocked_sha[:12]} vs {stranger_sha[:12]}")
anon, _ = fetch()
check("10. an anonymous caller is refused before anything else", anon.status_code == 401, anon.status_code)
check("11. and no bundle rides on any refusal",
      b"1996-04-12" not in stranger.content and b"Warangal" not in blocked.content,
      stranger.content[:120])

print(f"RESULT: {passed} passed / {failed} failed")
if failed:
    raise SystemExit(1)
