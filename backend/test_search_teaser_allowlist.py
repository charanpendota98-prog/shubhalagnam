"""What a signed-out caller gets from /api/search/{id} is a named list, not a shrug.

The anonymous branch used to return a dict literal built where it stood, so the shape a
stranger received was whatever that branch happened to contain. Seven keys reached a
signed-out caller without ever appearing in the guard inventory's approved field list:
teaser, profile.teaser, boosted, placement_label, signin_cta, signin_cta_telugu and
signin_required. None of them is member data - they are envelope and placement flags -
but a public surface that returns keys nobody approved is one edit away from returning
one that is.

The branch now assembles both the envelope and the profile row from two tuples in
main.py (SEARCH_ANON_ENVELOPE, SEARCH_TEASER_ROW), so a key added to the branch cannot
reach a stranger without someone writing it there. This file pins:
  * the exact key set a signed-out caller receives, top level and inside the row;
  * that a key injected by the row builder is dropped rather than passed through (the
    failing direction: the old branch returned whatever the builder produced);
  * that the same seven keys are now in the inventory's approved list for this route,
    so the guard test can see the signed-out shape too;
  * that a signed-in member still gets the full approved shape.

Synthetic members only, isolated stores.
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "prod")
os.environ.setdefault("TSAP_AUTH_SECRET", "4" * 64)
os.environ.setdefault("ADMIN_KEY", "5" * 32)
os.environ.setdefault("STAFF_KEY", "6" * 32)
os.environ.setdefault("TSAP_API_KEY", "7" * 32)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts"))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("search-teaser-allowlist")

import main as M  # noqa: E402
import member_endpoint_inventory as inv  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

OWNER = "SYNB3001"
VIEWER = "SYNB3002"
ROUTE = "/api/search/{tsap_id}"

passed = 0
failed = 0


def check(label: str, condition: bool, detail: object = "") -> None:
    global passed, failed
    if condition:
        passed += 1
        print(f"PASS {label}")
    else:
        failed += 1
        print(f"FAIL {label}: {str(detail)[:300]}")


M.DB_USERS[:] = [
    {"tsap_id": OWNER, "phone": "9444530001", "full_name": "Teaser Owner", "gender": "Bride",
     "status": "approved", "is_approved": True, "is_active": True, "age": 28,
     "marital_status": "Never married", "district": "Hanamkonda", "state": "TS",
     "caste": "Kapu", "photo_status": "approved", "email": "owner@example.invalid",
     "boost_until": "2027-01-01T00:00:00"},
    {"tsap_id": VIEWER, "phone": "9444530002", "full_name": "Teaser Viewer", "gender": "Groom",
     "status": "approved", "is_approved": True, "is_active": True, "age": 30,
     "district": "Hanamkonda", "caste": "Kapu", "email": "viewer@example.invalid"},
]
assert M._persist_core_state()
M._SEARCH_RL.clear()

client = TestClient(M.app, raise_server_exceptions=False)
VIEWER_H = {"X-TSAP-Token": M.sign_token(VIEWER)}

anon = client.get(f"/api/search/{OWNER}")
check("1. a signed-out caller is served", anon.status_code == 200, anon.status_code)
body = anon.json() if anon.status_code == 200 else {}
check("2. the envelope is exactly the allowlist",
      set(body) == set(M.SEARCH_ANON_ENVELOPE), sorted(set(body) ^ set(M.SEARCH_ANON_ENVELOPE)))
row = body.get("profile") or {}
check("3. the profile row is exactly the allowlist",
      set(row) == set(M.SEARCH_TEASER_ROW), sorted(set(row) ^ set(M.SEARCH_TEASER_ROW)))
check("4. the row still says it is a teaser and carries no identity",
      row.get("teaser") is True and not any(k in row for k in ("full_name", "tsap_id", "caste")),
      sorted(row))
check("5. the envelope still tells the visitor to sign in",
      body.get("signin_required") is True and bool(body.get("signin_cta")),
      {k: body.get(k) for k in ("signin_required", "signin_cta")})

# The failing direction: a key the row builder invents must not reach the stranger. The
# old branch returned the builder's dict as-is, so this key would have been published.
original_teaser = M._search_teaser


def noisy(record):
    row_out = dict(original_teaser(record))
    row_out["phone"] = str(record.get("phone") or "")
    row_out["family_details"] = "MEMBER-FAMILY-SECRET"
    return row_out


M._search_teaser = noisy
try:
    rogue = client.get(f"/api/search/{OWNER}")
finally:
    M._search_teaser = original_teaser
rogue_row = (rogue.json() or {}).get("profile") or {}
check("6. a key the row builder invents is dropped, not passed through",
      set(rogue_row) == set(M.SEARCH_TEASER_ROW), sorted(set(rogue_row) - set(M.SEARCH_TEASER_ROW)))
check("7. and none of its values reach the stranger",
      "9444530001" not in rogue.text and "MEMBER-FAMILY-SECRET" not in rogue.text,
      rogue.text[:160])

# The inventory has to approve the signed-out shape too, or the guard test that reads
# PUBLIC_FIELDS is only checking the signed-in one.
approved = inv.PUBLIC_FIELDS.get(ROUTE) or set()
missing = (set(M.SEARCH_ANON_ENVELOPE) | {"profile." + k for k in M.SEARCH_TEASER_ROW}) - set(approved)
check("8. every signed-out key is in the inventory's approved list for this route",
      not missing, sorted(missing))

signed_in = client.get(f"/api/search/{OWNER}", headers=VIEWER_H)
check("9. a signed-in member still gets the full profile", signed_in.status_code == 200,
      signed_in.status_code)
full = signed_in.json() if signed_in.status_code == 200 else {}
check("10. and the full shape is the approved one",
      full.get("can_view_profile") is True and (full.get("profile") or {}).get("full_name") == "Teaser Owner",
      {k: full.get(k) for k in ("can_view_profile",)})
extra = set(full) - set(approved)
check("11. the signed-in envelope carries nothing outside the approved list", not extra, sorted(extra))

print(f"RESULT: {passed} passed / {failed} failed")
if failed:
    raise SystemExit(1)
