"""Member media is served to signed-in members, never to the public web.

This is a decision, not a tidy-up (Main, 2026-12-21). Two axes, and they are different
questions:

  * WHO MAY SEE: the member's opt-in decides. Public mode means members may see and hear;
    a per-viewer grant refines it field by field.
  * HOW IT IS DELIVERED: a session is required for any member media, photo and voice
    alike, because a media URL that answers an anonymous caller is a media URL that can be
    harvested at scale, and on a matrimony site the member's media is the asset a scraper
    wants.

Before this patch the voice routes were the exception: GET /api/voice/{tsap_id} answered an
anonymous caller with the clip's URL and /voice/{filename} served the bytes, for any
approved member who had opted in. The photo route already required a session. This file
pins the single sentence the two surfaces now share - a member's photo and voice note are
served to signed-in members when the member has opted in, and to nobody else - and it pins
the part that keeps it honest for a visitor: the anonymous teaser says whether there is a
voice note to hear (has_voice), and never carries the URL.

Synthetic members only, isolated stores, member token header (CI pins
MEMBER_COOKIE_SESSIONS=0).
"""
from __future__ import annotations

import hashlib
import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "prod")
os.environ.setdefault("TSAP_AUTH_SECRET", "o" * 64)
os.environ.setdefault("ADMIN_KEY", "p" * 32)
os.environ.setdefault("STAFF_KEY", "q" * 32)
os.environ.setdefault("TSAP_API_KEY", "r" * 32)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("voice-session-required")

import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

OPEN = "SYNQ1001"      # opted in: members may hear it
PRIVATE = "SYNQ1002"   # kept private
VIEWER = "SYNQ1003"    # signed-in member, no relation to either
BLOCKED = "SYNQ1004"   # blocked by OPEN
MISSING = "SYNQ1005"   # no recording at all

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


def member(tid, name, phone, gender, **extra):
    row = {"tsap_id": tid, "phone": phone, "full_name": name, "gender": gender,
           "status": "approved", "is_approved": True, "is_active": True, "age": 28,
           "district": "Hanamkonda", "caste": "Kapu", "photo_status": "approved",
           "email": f"{tid.lower()}@example.invalid"}
    row.update(extra)
    return row


M.DB_USERS[:] = [
    member(OPEN, "Voice Open", "9444590001", "Bride", voice_url="/voice/open.mp3",
           voice_at="2026-12-20T10:00:00", voice_private=False),
    member(PRIVATE, "Voice Private", "9444590002", "Bride", voice_url="/voice/private.mp3",
           voice_at="2026-12-20T10:00:00", voice_private=True),
    member(VIEWER, "Voice Viewer", "9444590003", "Groom"),
    member(BLOCKED, "Voice Blocked", "9444590004", "Groom"),
    member(MISSING, "Voice Missing", "9444590005", "Bride"),
]
assert M._persist_core_state()
M.DB_BLOCKS[:] = [{"owner": OPEN, "blocked": BLOCKED, "at": "2026-12-20T00:00:00+00:00"}]
from pathlib import Path  # noqa: E402

for name in ("open.mp3", "private.mp3"):
    path = Path(M.VOICE_MEDIA_DIR) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"ID3" + b"\x00" * 4000)

client = TestClient(M.app, raise_server_exceptions=False)
HEADERS = {tid: {"X-TSAP-Token": M.sign_token(tid)} for tid in (OPEN, PRIVATE, VIEWER, BLOCKED)}


def fetch(path, headers=None):
    response = client.get(path, headers=headers or {})
    return response, hashlib.sha256(response.content).hexdigest()


print("--- the metadata route")
anon_open, anon_sha = fetch(f"/api/voice/{OPEN}")
# 404 -> 401: the route used to refuse an anonymous caller itself, with the same 404 a
# missing member gets. The session prologue now refuses the caller before the member id
# is looked up, which is what makes the answer independent of the id rather than an
# answer that has to pretend to be.
check("1. an anonymous caller is refused the metadata", anon_open.status_code == 401, anon_open.status_code)
# 2 used to compare the anonymous refusal byte for byte with a private member's refusal.
# That no longer holds and should not be restored: the two refusals now come from
# different layers for different reasons - the prologue refuses the anonymous caller
# before the lookup, and the route refuses a private recording on its own terms. Byte
# equality was only ever a means to "indistinguishable"; the property that matters is
# that neither refusal lets a caller tell a real id from a fake one, so assert that
# directly instead of asserting that two unrelated refusals happen to match.
anon_missing, anon_missing_sha = fetch(f"/api/voice/{MISSING}")
private_refusal, _ = fetch(f"/api/voice/{PRIVATE}", HEADERS[VIEWER])
check("2. a real id and an absent id get the same refusal, so the status is not an oracle",
      anon_open.status_code == anon_missing.status_code == 401 and anon_sha == anon_missing_sha,
      f"{anon_open.status_code}/{anon_missing.status_code} {anon_sha[:12]} vs {anon_missing_sha[:12]}")
check("3. and neither refusal carries a member id or a URL",
      b"/voice/" not in anon_open.content and b"has_voice" not in anon_open.content
      and OPEN.encode() not in anon_open.content
      and PRIVATE.encode() not in private_refusal.content
      and b"/voice/" not in private_refusal.content,
      anon_open.content[:120])

signed_open, _ = fetch(f"/api/voice/{OPEN}", HEADERS[VIEWER])
check("4. a signed-in member gets the metadata for an opted-in member",
      signed_open.status_code == 200, signed_open.status_code)
check("5. and it carries the URL and has_voice, but not the private flag",
      signed_open.json().get("has_voice") is True and bool(signed_open.json().get("voice_url"))
      and "voice_private" not in signed_open.json(), signed_open.text[:160])
signed_private, _ = fetch(f"/api/voice/{PRIVATE}", HEADERS[VIEWER])
check("6. a signed-in member is still refused a private recording",
      signed_private.status_code == 404, signed_private.status_code)
owner, _ = fetch(f"/api/voice/{PRIVATE}", HEADERS[PRIVATE])
check("7. the owner sees their own metadata and the private flag",
      owner.status_code == 200 and owner.json().get("voice_private") is True, owner.text[:160])

print("--- the media route")
anon_media, anon_media_sha = fetch("/voice/open.mp3")
check("8. an anonymous caller is refused the bytes", anon_media.status_code == 404, anon_media.status_code)
_, missing_sha = fetch("/voice/nothing-here.mp3", HEADERS[VIEWER])
check("9. and the refusal is the same bytes a missing file gets", anon_media_sha == missing_sha,
      f"{anon_media_sha[:12]} vs {missing_sha[:12]}")

signed_media, _ = fetch("/voice/open.mp3", HEADERS[VIEWER])
check("10. a signed-in member hears an opted-in recording",
      signed_media.status_code == 200 and len(signed_media.content) > 1000, signed_media.status_code)
check("11. and it is never shared-cacheable",
      signed_media.headers.get("cache-control") == "private, no-store",
      signed_media.headers.get("cache-control"))
check("12. a signed-in member is refused a private recording",
      fetch("/voice/private.mp3", HEADERS[VIEWER])[0].status_code == 404)
check("13. the owner hears their own private recording",
      fetch("/voice/private.mp3", HEADERS[PRIVATE])[0].status_code == 200)
check("14. a blocked member is refused even when the member opted in",
      fetch("/voice/open.mp3", HEADERS[BLOCKED])[0].status_code == 404)
staff = fetch("/voice/private.mp3", {"X-Admin-Key": os.environ["ADMIN_KEY"]})[0]
check("15. staff still reach a private recording through the moderation path",
      staff.status_code == 200, staff.status_code)

print("--- what an anonymous visitor is told")
teaser = client.get(f"/api/search/{OPEN}")
check("16. the anonymous profile is served", teaser.status_code == 200, teaser.status_code)
row = (teaser.json() or {}).get("profile") or {}
check("17. it carries the voice opt-in state", row.get("has_voice") is True, row.get("has_voice"))
check("18. and no voice URL anywhere in the answer",
      "/voice/" not in teaser.text and "voice_url" not in teaser.text, teaser.text[:160])
private_row = (client.get(f"/api/search/{PRIVATE}").json() or {}).get("profile") or {}
check("19. a private recording reads has_voice false to a visitor",
      private_row.get("has_voice") is False, private_row.get("has_voice"))
missing_row = (client.get(f"/api/search/{MISSING}").json() or {}).get("profile") or {}
check("20. and so does a member with no recording", missing_row.get("has_voice") is False,
      missing_row.get("has_voice"))

print(f"RESULT: {passed} passed / {failed} failed")
if failed:
    raise SystemExit(1)
