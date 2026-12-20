"""A payload may not advertise a photo the photo route refuses.

A member who sets photo sharing to per-viewer had their file name handed to every member
who opened their profile: /api/search carried "photo_url":"/photos/x.png" with
"has_photo":true, and the route answered that same viewer 404. That is a broken image in
front of someone the member did not grant, and the path sitting in that person's network
tab. The decision lives in profile_grants, and this check pins the two sides together:
for every viewer/owner pair, the payload advertises a photo exactly when the route
serves one.

Synthetic members only, isolated stores, member token header (CI pins
MEMBER_COOKIE_SESSIONS=0, so a cookie-authenticated read would be anonymous there).
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "prod")
os.environ.setdefault("TSAP_AUTH_SECRET", "e" * 64)
os.environ.setdefault("ADMIN_KEY", "f" * 32)
os.environ.setdefault("STAFF_KEY", "g" * 32)
os.environ.setdefault("TSAP_API_KEY", "h" * 32)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pathlib import Path  # noqa: E402

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("photo-url-matches-route")

import main as M  # noqa: E402
import profile_grants as G  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

PUBLIC_BRIDE = "SYN8001"     # default settings: photo public
RESTRICTED_BRIDE = "SYN8002"  # photo shared per viewer only
RESTRICTED_GROOM = "SYN8003"  # same, and of the viewer's gender, for the similar list
VIEWER = "SYN8004"            # signed in, no grant anywhere
GRANTED = "SYN8005"           # holds a photo grant on RESTRICTED_BRIDE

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
           "email": f"{tid.lower()}@example.invalid"}
    row.update(extra)
    return row


M.DB_USERS[:] = [
    member(PUBLIC_BRIDE, "Synthetic Public Bride", "Bride", "9000080001"),
    member(RESTRICTED_BRIDE, "Synthetic Restricted Bride", "Bride", "9000080002"),
    member(RESTRICTED_GROOM, "Synthetic Restricted Groom", "Groom", "9000080003", age=30),
    member(VIEWER, "Synthetic Viewer", "Groom", "9000080004", age=31),
    member(GRANTED, "Synthetic Granted Viewer", "Groom", "9000080005", age=32),
]

Path(M.PHOTO_MEDIA_DIR).mkdir(parents=True, exist_ok=True)
PHOTOS = {PUBLIC_BRIDE: "photo-public-bride.png",
          RESTRICTED_BRIDE: "photo-restricted-bride.png",
          RESTRICTED_GROOM: "photo-restricted-groom.png"}
for tid, filename in PHOTOS.items():
    Image.new("RGB", (23, 23), (30, 120, 40)).save(Path(M.PHOTO_MEDIA_DIR) / filename)
    row = next(u for u in M.DB_USERS if u["tsap_id"] == tid)
    row.update(photo_url="/photos/" + filename, photo_urls=["/photos/" + filename],
               photo_status="approved", photo_private=False, privacy_mode="public")
assert M._persist_core_state()

# The two members' own choices, made through the module the routes call.
for owner in (RESTRICTED_BRIDE, RESTRICTED_GROOM):
    G.set_setting(owner, G.FIELD_PHOTO, G.MODE_PER_VIEWER)
G.grant(RESTRICTED_BRIDE, GRANTED, G.FIELD_PHOTO)

# The viewer opened the restricted bride's profile, so the recently-viewed list has a row.
M.DB_VIEWS[:] = [{"viewer_id": VIEWER, "tsap_id": RESTRICTED_BRIDE, "at": "2026-12-20T10:00:00"}]

client = TestClient(M.app, raise_server_exceptions=False)
HEADERS = {tid: {"X-TSAP-Token": M.sign_token(tid)}
           for tid in (PUBLIC_BRIDE, RESTRICTED_BRIDE, RESTRICTED_GROOM, VIEWER, GRANTED)}


def payload_photo(viewer, owner):
    r = client.get(f"/api/search/{owner}", headers=HEADERS[viewer])
    return r, r.json().get("profile", {}).get("photo_url", "")


def route_serves(viewer, owner):
    r = client.get("/photos/" + PHOTOS[owner], headers=HEADERS[viewer])
    return r.status_code, r.content[:8] == b"\x89PNG\r\n\x1a\n"


print("--- the payload and the route must agree, pair by pair")
for viewer, owner, expected in (
    (VIEWER, RESTRICTED_BRIDE, "withheld"),          # no grant: payload empty, route 404
    (VIEWER, RESTRICTED_GROOM, "withheld"),
    (GRANTED, RESTRICTED_BRIDE, "shared"),           # live grant: both sides allow
    (VIEWER, PUBLIC_BRIDE, "shared"),                # default mode: unchanged
    (RESTRICTED_BRIDE, RESTRICTED_BRIDE, "shared"),  # the owner always sees their own
):
    response, url = payload_photo(viewer, owner)
    status, is_png = route_serves(viewer, owner)
    advertised = bool(url)
    served = status == 200 and is_png
    check(f"{viewer} on {owner}: payload advertises {'a photo' if expected == 'shared' else 'nothing'}",
          advertised == (expected == "shared"), f"url={url!r}")
    check(f"{viewer} on {owner}: route {'serves' if expected == 'shared' else 'refuses'}",
          served == (expected == "shared"), f"status={status}")
    check(f"{viewer} on {owner}: payload and route agree", advertised == served,
          f"advertised={advertised} served={served}")
    check(f"{viewer} on {owner}: has_photo follows the same decision",
          response.json().get("profile", {}).get("has_photo") == advertised,
          response.json().get("profile", {}).get("has_photo"))

print("--- the lists that build their own rows")
similar = client.get(f"/api/profiles/{VIEWER}/similar", headers=HEADERS[VIEWER])
similar_rows = {row.get("tsap_id"): row for row in similar.json().get("profiles", [])}
if RESTRICTED_GROOM in similar_rows:
    check("similar list withholds the restricted groom's photo",
          not similar_rows[RESTRICTED_GROOM].get("photo_url"),
          similar_rows[RESTRICTED_GROOM].get("photo_url"))
else:
    check("similar list returned the restricted groom at all", False, list(similar_rows))

matches = client.get(f"/api/matches/{VIEWER}", headers=HEADERS[VIEWER])
match_rows = {row.get("tsap_id"): row for row in matches.json().get("results", matches.json().get("matches", []))}
restricted_in_matches = [tid for tid in (RESTRICTED_BRIDE, RESTRICTED_GROOM) if tid in match_rows]
check("the matches list returned a restricted member to test against",
      bool(restricted_in_matches), list(match_rows))
for tid in restricted_in_matches:
    check(f"matches list withholds {tid}'s photo", not match_rows[tid].get("photo_url"),
          match_rows[tid].get("photo_url"))

recent = client.get(f"/api/recently-viewed/{VIEWER}", headers=HEADERS[VIEWER])
recent_rows = {row.get("tsap_id"): row for row in recent.json().get("profiles", [])}
if RESTRICTED_BRIDE in recent_rows:
    check("recently-viewed withholds the restricted bride's photo",
          not recent_rows[RESTRICTED_BRIDE].get("photo_url"),
          recent_rows[RESTRICTED_BRIDE].get("photo_url"))
else:
    check("recently-viewed returned the viewed profile at all", False, list(recent_rows))

print("--- no field value in the refusal, and the log stays clean")
r = client.get("/photos/" + PHOTOS[RESTRICTED_BRIDE], headers=HEADERS[VIEWER])
check("the refusal names nothing about the file", r.text == '{"detail":"Photo not found"}', r.text)
G.flush_views()
log_path = Path(G.log_path())
rows = [line for line in log_path.read_text().splitlines() if line.strip()] if log_path.exists() else []
check("no row carries a photo file name", not any(name in "\n".join(rows) for name in PHOTOS.values()))

print(f"RESULT: {passed} passed / {failed} failed")
if failed:
    raise SystemExit(1)
