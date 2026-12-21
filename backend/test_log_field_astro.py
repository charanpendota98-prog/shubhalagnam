"""A read row names the disclosure that actually happened.

The profile surface serves the star, the rasi and the gothram under the default public
mode. It recorded those reads as "birth_details", so the sentence a member read - "They
opened your birth details" - was false in the ordinary case: no date of birth, no birth
time and no birth place had left the server. The share card had the same label for the
same reason. Now the profile and card surfaces record "astro", the bundle records
"birth_details", and the member's own filter accepts both.

Synthetic members only, isolated stores, member token header (CI pins
MEMBER_COOKIE_SESSIONS=0).
"""
from __future__ import annotations

import json
import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "prod")
os.environ.setdefault("TSAP_AUTH_SECRET", "m" * 64)
os.environ.setdefault("ADMIN_KEY", "n" * 32)
os.environ.setdefault("STAFF_KEY", "o" * 32)
os.environ.setdefault("TSAP_API_KEY", "p" * 32)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pathlib import Path  # noqa: E402

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("log-field-astro")

import main as M  # noqa: E402
import profile_grants as G  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

PUBLIC_OWNER = "SYN9101"      # default mode: star, rasi and gothram are openly served
RESTRICTED_OWNER = "SYN9102"  # birth details per viewer
VIEWER = "SYN9103"            # signed in, no grant
GRANTED = "SYN9104"           # holds a birth grant on RESTRICTED_OWNER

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


def member(tid, name, gender, phone, **extra):
    row = {"tsap_id": tid, "phone": phone, "full_name": name, "gender": gender,
           "status": "approved", "is_approved": True, "is_active": True, "age": 29,
           "dob": "1996-04-12", "birth_time": "04:35 AM", "birth_place": "Warangal",
           "star": "Rohini", "rasi": "Vrishabha", "gothram": "Kashyapa",
           "district": "Hanamkonda", "caste": "Kapu",
           "email": f"{tid.lower()}@example.invalid"}
    row.update(extra)
    return row


M.DB_USERS[:] = [
    member(PUBLIC_OWNER, "Synthetic Public Owner", "Bride", "9000091001"),
    member(RESTRICTED_OWNER, "Synthetic Restricted Owner", "Bride", "9000091002"),
    member(VIEWER, "Synthetic Viewer", "Groom", "9000091003"),
    member(GRANTED, "Synthetic Granted Viewer", "Groom", "9000091004"),
]
assert M._persist_core_state()
G.set_setting(RESTRICTED_OWNER, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
G.grant(RESTRICTED_OWNER, GRANTED, G.FIELD_BIRTH)

client = TestClient(M.app, raise_server_exceptions=False)
HEADERS = {tid: {"X-TSAP-Token": M.sign_token(tid)}
           for tid in (PUBLIC_OWNER, RESTRICTED_OWNER, VIEWER, GRANTED)}


def rows():
    G.flush_views()
    path = Path(G.log_path())
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


before = len(rows())

# The profile surface, on a member who kept the default mode: star, rasi, gothram only.
r = client.get(f"/api/search/{PUBLIC_OWNER}", headers=HEADERS[VIEWER])
check("the profile read is served", r.status_code == 200, r.status_code)
check("the payload carried the star and the rasi", "Rohini" in r.text, r.text[:120])
check("the payload carried no date of birth", "1996-04-12" not in r.text)

new_rows = rows()[before:]
profile_rows = [row for row in new_rows if row.get("surface") == "profile"]
check("the profile read wrote a row", bool(profile_rows), new_rows)
check("that row names astro, not birth_details",
      any(row.get("field") == "astro" for row in profile_rows),
      [row.get("field") for row in profile_rows])
check("no row claims birth_details was opened",
      not any(row.get("field") == "birth_details" for row in profile_rows),
      [row.get("field") for row in profile_rows])

# The share card, which renders the star and the rasi. Only a per-viewer member's card
# records a row today: birth_public_visible logs the decision it had to make, and for a
# public member there is no decision to make. That gap is reported rather than fixed
# here, because the fix belongs with the card path change.
mark = len(rows())
card_path = f"/api/og/profile/{RESTRICTED_OWNER}/card.png"
if client.get(card_path, headers=HEADERS[GRANTED]).status_code == 404:
    card_path = f"/api/og/profile/{RESTRICTED_OWNER}.png"
client.get(card_path, headers=HEADERS[GRANTED])
card_rows = [row for row in rows()[mark:] if row.get("surface") == "og_profile"]
check("the share card row names astro", any(row.get("field") == "astro" for row in card_rows),
      [row.get("field") for row in card_rows])

# The birth bundle, which really is the date, the time and the place.
mark = len(rows())
bundle = client.get(f"/api/profile/{RESTRICTED_OWNER}/birth-details", headers=HEADERS[GRANTED])
check("the granted bundle is served", bundle.status_code == 200, bundle.status_code)
check("the bundle carried the date of birth", "1996-04-12" in bundle.text)
bundle_rows = [row for row in rows()[mark:] if row.get("surface") == "birth_details"]
check("the bundle row names birth_details",
      any(row.get("field") == "birth_details" for row in bundle_rows),
      [row.get("field") for row in bundle_rows])

# The member's own filter accepts both, and refuses a name it does not know.
astro_log = client.get(f"/api/profile/{PUBLIC_OWNER}/grants/log?field=astro",
                       headers=HEADERS[PUBLIC_OWNER])
check("the owner can filter for astro", astro_log.status_code == 200, astro_log.status_code)
check("the astro filter returns only astro rows",
      all(row.get("field") == "astro" for row in astro_log.json().get("log", [])),
      [row.get("field") for row in astro_log.json().get("log", [])])
birth_log = client.get(f"/api/profile/{RESTRICTED_OWNER}/grants/log?field=birth_details",
                       headers=HEADERS[RESTRICTED_OWNER])
check("the owner can filter for birth_details", birth_log.status_code == 200, birth_log.status_code)
bogus = client.get(f"/api/profile/{PUBLIC_OWNER}/grants/log?field=nonsense",
                   headers=HEADERS[PUBLIC_OWNER])
check("an unknown field name is refused", bogus.status_code == 400, bogus.status_code)

# Values still never enter the log.
text = Path(G.log_path()).read_text()
check("no log row carries a field value",
      not any(value in text for value in ("1996-04-12", "04:35", "Warangal", "Rohini", "Kashyapa")))

print(f"RESULT: {passed} passed / {failed} failed")
if failed:
    raise SystemExit(1)
