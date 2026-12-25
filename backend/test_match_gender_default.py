"""The list a member opens is the other side of the marriage they registered on.

A site that asks every registrant whether they are a bride or a groom already knows
which side to show them. Before this, DEFAULT gender was empty, so a bride's list
alternated men and women and the first row was herself.

`gender=any` is the explicit opt-out the chips send when a member clears them, and
it has to stay distinguishable from "no gender argument", which means "use my
default". Same for an anonymous search: no session, no default.

Run: python3 test_match_gender_default.py (from backend/)
"""
import os
import sys

os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ["WA_ENABLED"] = "false"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["OTP_CHANNELS"] = "none"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("match-gender-default")
import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from unittest.mock import patch  # noqa: E402

c = TestClient(M.app)
PASS, FAILED = 0, []


def check(name, cond, *extra):
    global PASS
    if cond:
        PASS += 1
        print(f"  ok {name}")
    else:
        FAILED.append(name)
        print(f"  FAIL {name} -> {extra!r}")


def member(tsap, gender, age, caste, district, created):
    return {"tsap_id": tsap, "full_name": tsap, "phone": "9" + tsap[-6:].rjust(9, "0"),
            "gender": gender, "age": age, "caste": caste, "religion": "Hindu",
            "district": district, "state": "TS", "mother_tongue": "Telugu",
            "marital_status": "Never Married", "status": "approved", "is_approved": True,
            "account_status": "active", "created_at": created}


M.DB_USERS[:] = [
    member("BRIDE1", "Bride", 26, "Reddy", "Hyderabad", "2026-12-01T09:00:00+00:00"),
    member("GROOM1", "Groom", 29, "Reddy", "Hyderabad", "2026-12-02T09:00:00+00:00"),
    member("GROOM2", "Groom", 31, "Kamma", "Guntur", "2026-12-03T09:00:00+00:00"),
    member("BRIDE2", "Bride", 27, "Kamma", "Guntur", "2026-12-04T09:00:00+00:00"),
    member("GROOM3", "Groom", 33, "Balija", "Warangal", "2026-12-05T09:00:00+00:00"),
]


def ids(response):
    return [row.get("tsap_id") for row in (response.json().get("results") or [])]


with patch.object(M, "token_from_request", lambda request: {"tsap_id": "BRIDE1"}):
    default = c.get("/api/search?limit=20")
    check("D1 a bride with no gender argument sees grooms only",
          set(ids(default)) == {"GROOM1", "GROOM2", "GROOM3"}, ids(default))
    check("D2 and never herself", "BRIDE1" not in ids(default), ids(default))

    both = c.get("/api/search?limit=20&gender=any")
    check("D3 gender=any is the opt-out and shows both sides",
          {"BRIDE2", "GROOM1", "GROOM2", "GROOM3"} <= set(ids(both)) and "BRIDE1" not in ids(both),
          ids(both))

    brides = c.get("/api/search?limit=20&gender=Bride")
    check("D4 an explicit Bride still wins over the default",
          set(ids(brides)) == {"BRIDE2"}, ids(brides))

with patch.object(M, "token_from_request", lambda request: {"tsap_id": "GROOM1"}):
    groom_default = c.get("/api/search?limit=20")
    check("D5 a groom with no gender argument sees brides only",
          set(ids(groom_default)) == {"BRIDE1", "BRIDE2"}, ids(groom_default))

# One side, two vocabularies. Registration writes Bride/Groom, and a record that came
# from an import or a hand edit can carry Female/Male. A filter that only knew the
# canonical word hid that member from every list with no error to notice.
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "GROOM1"}):
    M.DB_USERS.append(member("LEGACY1", "Female", 25, "Reddy", "Hyderabad", "2026-12-06T09:00:00+00:00"))
    legacy = c.get("/api/search?limit=20")
    check("D5a a member stored as Female is on the bride side, not hidden",
          "LEGACY1" in ids(legacy), ids(legacy))
    M.DB_USERS.pop()

with patch.object(M, "token_from_request", lambda request: None):
    anon = c.get("/api/search?limit=20")
    # Anonymous visitors get the teaser envelope: the cards carry no profile ids, so
    # the assertion is on the count - all five members, both sides, no default.
    anon_body = anon.json()
    check("D6 an anonymous search is unchanged: both sides, no default",
          anon_body.get("total") == 5, anon_body.get("total"))

print(f"\nMATCH GENDER DEFAULT: {PASS} passed, {len(FAILED)} failed")
if FAILED:
    print("FAILED:", FAILED)
    sys.exit(1)
print("ALL GREEN")
