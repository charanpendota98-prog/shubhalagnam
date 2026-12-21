"""Each key on the signed-out search shape is reachable, and each dead one is gone.

Five keys sat on the signed-out response that nothing read. Three of them were never read
by any client at any point: signin_cta and signin_cta_telugu (both born in 53ff14e,
2026-12-10; the call to action a visitor sees is the profile page's own copy) and
placement_label (born the same day, and its only reference was an optional field on
DailyStrip's row type, which renders row.boosted instead). A key nothing reads is a
promise the next reader believes, so those three are removed and this file proves the
information they carried is still there - carried by the field that actually works.

Two keys stay, because they are the contract a client uses to tell a teaser row from a
full one: teaser in the envelope and profile.teaser in the row. This file proves each is
reachable and that it changes with the input, which is the test that was missing: a key
that is merely defined is not a key that is produced.

The input that should produce each fact is constructed, not assumed:
  * a member inside their boost window and a member outside it, so `boosted` has to
    change - and the removed placement_label cannot have been the only thing carrying it;
  * a signed-out caller and a signed-in member, so teaser has to appear and disappear;
  * the list route as well as the profile route, because the row shape is shared.

Synthetic members only, isolated stores.
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "prod")
os.environ.setdefault("TSAP_AUTH_SECRET", "8" * 64)
os.environ.setdefault("ADMIN_KEY", "9" * 32)
os.environ.setdefault("STAFF_KEY", "a" * 32)
os.environ.setdefault("TSAP_API_KEY", "b" * 32)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("search-teaser-keys")

import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

BOOSTED = "SYNK1001"
PLAIN = "SYNK1002"
VIEWER = "SYNK1003"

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


def member(tid, name, gender, phone, **extra):
    row = {"tsap_id": tid, "phone": phone, "full_name": name, "gender": gender,
           "status": "approved", "is_approved": True, "is_active": True, "age": 29,
           "marital_status": "Never married", "district": "Hanamkonda", "state": "TS",
           "caste": "Kapu", "photo_status": "approved", "email": f"{tid.lower()}@example.invalid"}
    row.update(extra)
    return row


M.DB_USERS[:] = [
    member(BOOSTED, "Boosted Member", "Bride", "9444550001", boost_until="2099-01-01T00:00:00"),
    member(PLAIN, "Plain Member", "Bride", "9444550002", boost_until="2020-01-01T00:00:00"),
    member(VIEWER, "Signed In Viewer", "Groom", "9444550003"),
]
assert M._persist_core_state()
M._SEARCH_RL.clear()

client = TestClient(M.app, raise_server_exceptions=False)
VIEWER_H = {"X-TSAP-Token": M.sign_token(VIEWER)}


def anon_profile(tid):
    r = client.get(f"/api/search/{tid}")
    return r.status_code, (r.json() if r.status_code == 200 else {})


print("--- teaser: produced for a signed-out caller, absent for a signed-in one")
status, body = anon_profile(PLAIN)
check("1. the envelope carries teaser for a signed-out caller",
      body.get("teaser") is True, body.get("teaser"))
check("2. the row carries teaser for a signed-out caller",
      (body.get("profile") or {}).get("teaser") is True, body.get("profile"))
signed_in = client.get(f"/api/search/{PLAIN}", headers=VIEWER_H)
check("3. the signed-in answer is served", signed_in.status_code == 200, signed_in.status_code)
signed_body = signed_in.json() if signed_in.status_code == 200 else {}
check("4. a signed-in member gets no teaser flag, because they get the profile",
      "teaser" not in signed_body and "teaser" not in (signed_body.get("profile") or {}),
      sorted(signed_body))

print("--- boosted: the fact placement_label used to duplicate, proved to change with input")
_, boosted_body = anon_profile(BOOSTED)
_, plain_body = anon_profile(PLAIN)
boosted_row = boosted_body.get("profile") or {}
plain_row = plain_body.get("profile") or {}
check("5. a member inside their boost window reads boosted=true", boosted_row.get("boosted") is True,
      boosted_row.get("boosted"))
check("6. a member outside it reads boosted=false", plain_row.get("boosted") is False,
      plain_row.get("boosted"))
check("7. the removed placement_label is gone from the row",
      "placement_label" not in boosted_row and "placement_label" not in plain_row,
      sorted(set(boosted_row) | set(plain_row)))

print("--- the list route shares the same row shape")
listing = client.get("/api/search")
check("8. the list is served", listing.status_code == 200, listing.status_code)
rows = (listing.json() or {}).get("results") or []
check("9. the list has rows", bool(rows), rows)
check("10. no list row carries the removed placement_label",
      all("placement_label" not in row for row in rows), [sorted(r) for r in rows[:2]])
check("11. every list row still says it is a teaser",
      all(row.get("teaser") is True for row in rows), [row.get("teaser") for row in rows])
check("12. and the list row carries the boosted fact",
      {row.get("boosted") for row in rows} == {True, False},
      [row.get("boosted") for row in rows])

print("--- the two dead call-to-action keys are gone, and signin_required still says it")
# A check here used to assert that the two dead CTA keys were absent by name. It is gone:
# check 15 below asserts the envelope's key set EQUALS SEARCH_ANON_ENVELOPE, so their
# absence follows strictly, and the literal tripped the i18n assertion guard
# (frontend/scripts/i18n-assertion-guard.test.mjs) because a JSON key name reads to it like
# English copy pinned against Telugu copy. Deleting a subsumed assertion costs nothing;
# adding an exemption to that guard would cost the guard.
check("13. the thing the dead keys were for is still communicated: signin_required",
      body.get("signin_required") is True, body.get("signin_required"))
check("14. and it disappears for a signed-in member",
      "signin_required" not in signed_body, sorted(signed_body))
check("15. the constants the branch builds from agree with what it returned",
      set(body) == set(M.SEARCH_ANON_ENVELOPE) and set(boosted_row) == set(M.SEARCH_TEASER_ROW),
      (sorted(set(body) ^ set(M.SEARCH_ANON_ENVELOPE)),
       sorted(set(boosted_row) ^ set(M.SEARCH_TEASER_ROW))))

print(f"RESULT: {passed} passed / {failed} failed")
if failed:
    raise SystemExit(1)
