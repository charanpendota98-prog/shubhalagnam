"""A block is not disclosed by the answer to a read.

The defect this closes: a blocked member got 404 "Profile not found" on the birth-details
route and on the profile JSON, while a signed-in stranger got 403 "not shared with you" and
a 200 profile. The difference told the blocked member what the blocker had decided - the
same class of leak as a route that answers "blocked" in words.

What is asserted here is BYTES, not status codes. Two answers that both mean "no" are still
two answers, and the next person to touch either branch will reintroduce the difference
unless a test refuses it.

Synthetic members only, isolated temp store, no real member record.
"""
from pathlib import Path
import sys, os, secrets, json
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_storage import isolate_test_stores

isolate_test_stores("block-indistinguishable")
os.environ.update(TSAP_AUTH_MODE="prod", TSAP_AUTH_SECRET=secrets.token_hex(32), APP_ENV="production",
                  ADMIN_KEY=secrets.token_hex(32), STAFF_KEY=secrets.token_hex(32),
                  TSAP_API_KEY=secrets.token_hex(32))
import main as M
import profile_grants as G
import contact_reveal as CR
from fastapi.testclient import TestClient
from PIL import Image

OWNER, STRANGER, BLOCKED = "SYNBI1", "SYNBI2", "SYNBI3"
PHOTO = "bi-owner.png"


def member(i, **kw):
    d = {"tsap_id": i, "phone": "9449900000", "phone_last4": "4321", "full_name": "Synthetic %s" % i,
         "gender": "Bride", "status": "approved", "is_approved": True, "is_active": True, "age": 28,
         "photo_status": "approved", "photo_private": False, "privacy_mode": "public",
         "star": "Rohini", "rasi": "Vrishabha", "gothram": "Kashyapa",
         "dob": "1998-11-04", "birth_time": "04:15", "birth_place": "Hyderabad"}
    d.update(kw)
    return d


M.DB_USERS[:] = [
    member(OWNER, phone="9449900001", photo_url="/photos/" + PHOTO, photo_urls=["/photos/" + PHOTO]),
    member(STRANGER, phone="9449900002", gender="Groom"),
    member(BLOCKED, phone="9449900003", gender="Groom"),
]
assert M._persist_core_state()
p = Path(M.PHOTO_MEDIA_DIR) / PHOTO
p.parent.mkdir(parents=True, exist_ok=True)
Image.new("RGB", (24, 24), (10, 90, 190)).save(p)
M.CMS.list_pages = lambda *_: []
M.CMS.list_stories = lambda *_: []
M.DB_BLOCKS[:] = [{"tsap_id": OWNER, "block_id": BLOCKED, "owner": OWNER, "blocked": BLOCKED}]
G.set_setting(OWNER, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
G.flush_views()
client = TestClient(M.app, raise_server_exceptions=False)

STRANGER_H = {"X-TSAP-Token": M.sign_token(STRANGER)}
BLOCKED_H = {"X-TSAP-Token": M.sign_token(BLOCKED)}
OWNER_H = {"X-TSAP-Token": M.sign_token(OWNER)}
rows = []


def check(name, ok, detail=""):
    rows.append({"case": name, "pass": bool(ok), "detail": detail})


def pair(path):
    return (client.get(path, headers=BLOCKED_H), client.get(path, headers=STRANGER_H))


# ── 1. birth details: the blocked answer is the stranger answer, byte for byte ──
b_blocked, b_stranger = pair("/api/profile/%s/birth-details" % OWNER)
check("1a. birth details: blocked and stranger are the same status",
      b_blocked.status_code == b_stranger.status_code, (b_blocked.status_code, b_stranger.status_code))
check("1b. birth details: blocked and stranger are the same bytes",
      b_blocked.content == b_stranger.content,
      {"blocked": b_blocked.content[:80], "stranger": b_stranger.content[:80]})
check("1c. the refusal never says blocked", b"block" not in b_blocked.content.lower(),
      b_blocked.content[:80])
check("1d. the owner still gets the bundle",
      client.get("/api/profile/%s/birth-details" % OWNER, headers=OWNER_H).status_code == 200
      and client.get("/api/profile/%s/birth-details" % OWNER, headers=OWNER_H).json()
      ["birth_details"].get("star") == "Rohini")
check("1e. an anonymous caller is told to sign in, which says nothing about a block",
      client.get("/api/profile/%s/birth-details" % OWNER).status_code == 401)

# ── 2. the profile JSON: the same rule, on the read every list uses ────────────
s_blocked, s_stranger = pair("/api/search/%s" % OWNER)
check("2a. profile JSON: blocked and stranger are the same status",
      s_blocked.status_code == s_stranger.status_code, (s_blocked.status_code, s_stranger.status_code))
# CHANGED 2026-12-21 by decision: a block now withholds the photo as well as the birth
# fields, and it is decided before the grant. The old assertion here pinned the opposite -
# that the blocked and stranger payloads were the same bytes - which held only while the
# payload still advertised a photo the photo route answers 404 for. It does not any more:
# the route refuses a blocked viewer, so the payload must not carry the path either, and a
# payload that carries it is a broken image plus a member's file name in the wrong
# person's network tab. What still holds is the rule that matters: the blocked payload
# carries nothing the stranger's does not, so a block cannot be used to read a field.
blocked_profile = s_blocked.json().get("profile") or {}
stranger_profile = s_stranger.json().get("profile") or {}
PHOTO_KEYS = {"photo_url", "photo_urls", "has_photo"}
same_apart_from_photo = ({k: v for k, v in blocked_profile.items() if k not in PHOTO_KEYS}
                         == {k: v for k, v in stranger_profile.items() if k not in PHOTO_KEYS})
check("2b. profile JSON: the blocked payload adds no field the stranger's does not have",
      same_apart_from_photo
      and not blocked_profile.get("photo_urls") and not blocked_profile.get("has_photo")
      and bool(stranger_profile.get("photo_urls")),
      {"blocked_len": len(s_blocked.content), "stranger_len": len(s_stranger.content),
       "blocked_photo": blocked_profile.get("photo_url"),
       "stranger_photo": stranger_profile.get("photo_url")})
check("2b2. the withheld photo is one the route would refuse, so withholding it costs nothing",
      client.get("/photos/" + PHOTO, headers=BLOCKED_H).status_code == 404,
      client.get("/photos/" + PHOTO, headers=BLOCKED_H).status_code)
check("2c. the blocked viewer still does not receive the birth fields",
      (s_blocked.json().get("profile") or {}).get("star") is None,
      (s_blocked.json().get("profile") or {}).get("star"))
check("2d. the owner still does",
      (client.get("/api/search/%s" % OWNER, headers=OWNER_H).json().get("profile") or {})
      .get("star") == "Rohini")

# ── 3. the block itself still holds where it can act ──────────────────────────
check("3a. a blocked member cannot be granted access",
      client.post("/api/profile/%s/grants" % OWNER, headers=OWNER_H,
                  json={"viewer_id": BLOCKED, "field": "birth_details"}).status_code == 400)
check("3b. contact reveal still answers a blocked pair as it answers an invalid token",
      CR.message("blocked") == CR.message("bad_token"))
_interest = client.post("/api/interest/send", headers=BLOCKED_H,
                        json={"from_id": BLOCKED, "to_id": OWNER})
check("3c. an interest from the blocked member is refused as a profile that does not exist",
      _interest.status_code == 404 and b"blocked" not in _interest.content.lower(),
      (_interest.status_code, _interest.text[:80]))

# ── 4. photos: identical in the gated mode, and the public-mode difference recorded ──
G.set_setting(OWNER, G.FIELD_PHOTO, G.MODE_PER_VIEWER)
G.flush_views()
p_blocked, p_stranger = pair("/photos/" + PHOTO)
check("4a. gated photo: blocked and stranger are the same bytes",
      p_blocked.content == p_stranger.content and p_blocked.status_code == p_stranger.status_code,
      {"blocked": (p_blocked.status_code, len(p_blocked.content)),
       "stranger": (p_stranger.status_code, len(p_stranger.content))})
G.set_setting(OWNER, G.FIELD_PHOTO, G.MODE_PUBLIC)
G.flush_views()
p_blocked, p_stranger = pair("/photos/" + PHOTO)
# DECIDED (main, 2026-12-19): the block holds on photos even though that makes the block
# inferable here. The photograph is the asset a block is most often about, and serving it to
# the person the member blocked in order to keep the block secret would trade the member's
# safety for the comfort of not being noticed. This is a deliberate asymmetry between birth
# details and photos, not an unfinished edge - do not "fix" it by serving the image.
check("4b. DECIDED: the block holds on photos, so a public photo is refused to a blocked "
      "member while a signed-in stranger gets it",
      p_blocked.status_code == 404 and p_stranger.status_code == 200
      and b"block" not in p_blocked.content.lower(),
      {"blocked": p_blocked.status_code, "stranger": p_stranger.status_code})

failed = [r for r in rows if not r["pass"]]
print(json.dumps({"count": len(rows), "pass": len(rows) - len(failed), "fail": failed}, indent=1))
assert not failed, failed
