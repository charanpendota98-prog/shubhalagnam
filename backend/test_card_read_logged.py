"""A public-mode card read writes a row, and the row names the viewer, never the values.

The biodata card at GET /cards/{tsap_id}.png renders the member's star, gothram and rasi.
A per-viewer member's read already wrote a row, because birth_public_visible records the
decision it had to make - allowed or denied. A member in the default public mode had no
decision to make, so the card was served with no row at all, while the profile surface
wrote an astro row for the same disclosure. A member asking "who saw my star and rasi" was
answered with the profile reads and nothing about the card.

What this pins:
  * a public-mode card read by another member writes exactly one row: view_allowed, field
    astro, surface card, naming the owner and the viewer;
  * that row carries no field VALUE - asserted by content, not by trusting the call: the
    member's date of birth, birth time, birth place, star, rasi, gothram, name, education
    and salary must not appear anywhere in the stored row or in the API answer;
  * a per-viewer read writes exactly one row too (allowed with a grant, denied without),
    so the public case was added without double-recording the per-viewer one;
  * the owner's own card, an anonymous request, and the refused OG card write nothing.

The honest limit of the fix, recorded here because a log is easy to mistake for a control:
public mode means a signed-in member can fetch the card as a PNG and save it. This makes
that disclosure visible to the member. It does not prevent it.

Synthetic members only, isolated stores.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "prod")
os.environ.setdefault("TSAP_AUTH_SECRET", "g" * 64)
os.environ.setdefault("ADMIN_KEY", "h" * 32)
os.environ.setdefault("STAFF_KEY", "i" * 32)
os.environ.setdefault("TSAP_API_KEY", "j" * 32)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("card-read-logged")

import main as M  # noqa: E402
import profile_grants as G  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

PUBLIC = "SYNC2001"
RESTRICTED = "SYNC2002"
GRANTED = "SYNC2003"
VIEWER = "SYNC2004"

VALUES = ("1996-04-12", "04:35 AM", "Warangal", "Rohini", "Vrishabha", "Kashyapa",
          "Card Public", "B.Tech", "900000")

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


def member(tid, name, phone, gender="Bride"):
    return {"tsap_id": tid, "phone": phone, "full_name": name, "gender": gender,
            "status": "approved", "is_approved": True, "is_active": True, "age": 28,
            "dob": "1996-04-12", "birth_time": "04:35 AM", "birth_place": "Warangal",
            "star": "Rohini", "rasi": "Vrishabha", "gothram": "Kashyapa",
            "district": "Hanamkonda", "caste": "Kapu", "education": "B.Tech",
            "salary": "900000", "photo_status": "approved", "photo_private": False,
            "email": f"{tid.lower()}@example.invalid"}


M.DB_USERS[:] = [
    member(PUBLIC, "Card Public", "9444570001"),
    member(RESTRICTED, "Card Restricted", "9444570002"),
    member(GRANTED, "Card Granted", "9444570003", gender="Groom"),
    member(VIEWER, "Card Viewer", "9444570004", gender="Groom"),
]
assert M._persist_core_state()
G.set_setting(RESTRICTED, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
G.set_setting(RESTRICTED, G.FIELD_PHOTO, G.MODE_PER_VIEWER)
G.grant(RESTRICTED, GRANTED, G.FIELD_BIRTH)
G.grant(RESTRICTED, GRANTED, G.FIELD_PHOTO)
for tid in (PUBLIC, RESTRICTED):
    path = Path(M.CARD_MEDIA_DIR) / f"{tid}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (40, 60), (200, 30, 30)).save(path)

client = TestClient(M.app, raise_server_exceptions=False)
HEADERS = {tid: {"X-TSAP-Token": M.sign_token(tid)} for tid in (PUBLIC, RESTRICTED, GRANTED, VIEWER)}
LOG_PATH = Path(G.log_path())


def rows():
    G.flush_views()
    if not LOG_PATH.exists():
        return []
    return [json.loads(line) for line in LOG_PATH.read_text().splitlines() if line.strip()]


def fetch(path, as_user=None):
    before = len(rows())
    response = client.get(path, headers=HEADERS[as_user] if as_user else {})
    return response, rows()[before:]


card, new = fetch(f"/cards/{PUBLIC}.png", VIEWER)
check("1. a public-mode card is served to a signed-in member", card.status_code == 200, card.status_code)
check("2. exactly one row is written", len(new) == 1, new)
row = new[0] if new else {}
check("3. the row records an allowed read of astro on the card surface",
      row.get("event") == "view_allowed" and row.get("field") == "astro" and row.get("surface") == "card",
      row)
check("4. the row names the owner and the viewer",
      row.get("owner_id") == PUBLIC and row.get("viewer_id") == VIEWER, row)
check("5. the row carries no field value (asserted by content)",
      not any(value in json.dumps(row, ensure_ascii=False) for value in VALUES), row)
check("6. the row has no key beyond the log's own shape",
      set(row) <= {"id", "at", "event", "owner_id", "viewer_id", "field", "surface"}, sorted(row))

# The member-facing answer: the owner reads their own log and sees the card row, and that
# answer carries no value either.
log_response, _ = fetch(f"/api/profile/{PUBLIC}/grants", PUBLIC)
check("7. the owner can read their log", log_response.status_code == 200, log_response.status_code)
log_rows = (log_response.json() or {}).get("log") or []
card_rows = [r for r in log_rows if r.get("surface") == "card"]
check("8. the owner's log shows the card read", bool(card_rows), log_rows[:3])
check("9. and that answer carries no field value (asserted by content)",
      not any(value in log_response.text for value in VALUES), log_response.text[:200])

restricted, restricted_rows = fetch(f"/cards/{RESTRICTED}.png", VIEWER)
check("10. a per-viewer card is still refused", restricted.status_code == 404, restricted.status_code)
check("11. and the refusal writes exactly one denied row, as before",
      len(restricted_rows) == 1 and restricted_rows[0].get("event") == "view_denied",
      restricted_rows)

granted, granted_rows = fetch(f"/cards/{RESTRICTED}.png", GRANTED)
check("12. a granted viewer is served the per-viewer card", granted.status_code == 200, granted.status_code)
# A granted card discloses two things - the star bundle and the photo - so it writes two
# rows, one per field. What must not happen is the astro row appearing twice because the
# public-mode row was added without checking the mode first.
check("13. the per-viewer read is recorded once per disclosed field, and astro only once",
      sorted(r.get("field") for r in granted_rows) == ["astro", "photo"]
      and all(r.get("event") == "view_allowed" for r in granted_rows), granted_rows)

owner_card, owner_rows = fetch(f"/cards/{PUBLIC}.png", PUBLIC)
check("14. the owner's own card is served", owner_card.status_code == 200, owner_card.status_code)
check("15. and writes no row", owner_rows == [], owner_rows)

anon_card, anon_rows = fetch(f"/cards/{PUBLIC}.png")
check("16. an anonymous request is refused", anon_card.status_code == 404, anon_card.status_code)
check("17. and writes no row", anon_rows == [], anon_rows)

og, og_rows = fetch(f"/api/og/profile/{PUBLIC}/card.png", VIEWER)
check("18. the refused OG card is still refused", og.status_code == 404, og.status_code)
check("19. and writes no row, because it serves nothing", og_rows == [], og_rows)

print(f"RESULT: {passed} passed / {failed} failed")
if failed:
    raise SystemExit(1)
