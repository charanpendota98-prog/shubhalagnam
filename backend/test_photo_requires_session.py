"""A member's photograph is not a public file, and a member-data image is not public cache.

Before this test, GET /photos/<file> answered 200 to a caller with no cookie, no token and
no session, with Cache-Control: public, max-age=300, for any approved member whose photo
was approved and not private. The profile JSON and the card PNG both require a session, and
the site tells visitors that a photo comes after free registration, so the file route was
the one anonymous path and it disagreed with both.

Four cases, because "anonymous is refused" on its own can also be achieved by breaking the
route for everyone: anonymous refused, a signed-in approved member still served, a private
photo still refused, a pending member's photo still refused - and the success case's cache
header no longer public.

Two sibling images are covered because they carry the same mistake: the OG profile preview
(member name, community, education, profession) was sent with a public cache directive, and
the biodata card printed the member's phone last-four beside a label promising they arrive
after payment, for every signed-in member.

Section 7 covers the voice route, which served an opted-in voice intro to an anonymous
caller under the same one-route-over pattern. A recording is at least as identifying as a
photograph, so the class is closed here rather than in a later patch.

Synthetic members only, isolated temp store, no real member record or photograph.
"""
from pathlib import Path
import sys, os, secrets

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_storage import isolate_test_stores

isolate_test_stores("photo-requires-session")
os.environ.update(TSAP_AUTH_MODE="prod", TSAP_AUTH_SECRET=secrets.token_hex(32), APP_ENV="production",
                  ADMIN_KEY=secrets.token_hex(32), STAFF_KEY=secrets.token_hex(32),
                  TSAP_API_KEY=secrets.token_hex(32))
import main as M
import card_pro
from fastapi.testclient import TestClient
from PIL import Image

PUB, PRIV, PEND, VIEWER = "SYNPH1", "SYNPH2", "SYNPH3", "SYNPH4"
def member(i, **kw):
    d = {"tsap_id": i, "phone": "9444400000", "phone_last4": "4321", "full_name": "Synthetic %s" % i,
         "gender": "Bride", "status": "approved", "is_approved": True, "is_active": True, "age": 28,
         "photo_status": "approved", "photo_private": False, "privacy_mode": "public",
         "caste": "Reddy", "education": "B.Tech", "job": "Engineer", "district": "Hyderabad"}
    d.update(kw); return d
M.DB_USERS[:] = [
    member(PUB, phone="9444400001", photo_url="/photos/p-public.png", photo_urls=["/photos/p-public.png"]),
    member(PRIV, phone="9444400002", photo_url="/photos/p-private.png", photo_urls=["/photos/p-private.png"],
           photo_private=True, privacy_mode="private"),
    member(PEND, phone="9444400003", photo_url="/photos/p-pending.png", photo_urls=["/photos/p-pending.png"],
           status="pending", is_approved=False),
    member(VIEWER, phone="9444400004", gender="Groom"),
]
assert M._persist_core_state()
for name in ("p-public.png", "p-private.png", "p-pending.png", "p-cms.png"):
    p = Path(M.PHOTO_MEDIA_DIR) / name
    p.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (24, 24), (10, 90, 190)).save(p)
M.CMS.list_pages = lambda *_: [{"photos": ["/photos/p-cms.png"]}]
M.CMS.list_stories = lambda *_: []

client = TestClient(M.app, raise_server_exceptions=False)
viewer_headers = {"X-TSAP-Token": M.sign_token(VIEWER)}
owner_headers = {"X-TSAP-Token": M.sign_token(PRIV)}
rows = []


def check(name, ok, detail=""):
    rows.append({"case": name, "pass": bool(ok), "detail": detail})


def get(path, headers=None):
    return client.get(path, headers=headers or {})


anon = {name: get("/photos/" + name) for name in
        ("p-public.png", "p-private.png", "p-pending.png", "p-nope.png")}
for name, response in anon.items():
    check("1a. anonymous refused: " + name, response.status_code == 404, response.status_code)
bodies = {name: response.content for name, response in anon.items()}
check("1b. every anonymous refusal is byte-identical",
      len(set(bodies.values())) == 1, {k: v[:40] for k, v in bodies.items()})
check("1c. the refusal says nothing about the file", b"Photo not found" in bodies["p-public.png"],
      bodies["p-public.png"][:40])

served = get("/photos/p-public.png", viewer_headers)
check("2a. a signed-in member still gets an approved public photo", served.status_code == 200,
      served.status_code)
check("2b. it is still the image", served.headers.get("content-type") == "image/png"
      and served.content[1:4] == b"PNG", served.headers.get("content-type"))
check("2c. the success case is no longer publicly cacheable",
      served.headers.get("cache-control") == "private, no-store",
      served.headers.get("cache-control"))
# Staff read member media through this route with a staff key rather than a member token,
# so the session requirement must not shut them out. Without this check the guard could be
# satisfied by breaking the moderation path, which is the failure mode the four cases rule out.
staff_headers = {"X-Admin-Key": M.TSAP_ADMIN_KEY}
staff_public = get("/photos/p-public.png", staff_headers)
check("2d. staff still reach a member photo", staff_public.status_code == 200, staff_public.status_code)
check("2e. and it is not publicly cacheable for them either",
      staff_public.headers.get("cache-control") == "private, no-store",
      staff_public.headers.get("cache-control"))

check("3a. a private photo is still refused to another member",
      get("/photos/p-private.png", viewer_headers).status_code == 404)
check("3b. a pending member's photo is still refused",
      get("/photos/p-pending.png", viewer_headers).status_code == 404)
owner_private = get("/photos/p-private.png", owner_headers)
check("3c. the owner still sees their own private photo", owner_private.status_code == 200,
      owner_private.status_code)
check("3d. even the owner's copy is not publicly cacheable",
      owner_private.headers.get("cache-control") == "private, no-store",
      owner_private.headers.get("cache-control"))
staff_private = get("/photos/p-private.png", staff_headers)
check("3e. staff still reach a private photo through the moderation path",
      staff_private.status_code == 200, staff_private.status_code)
# The admin key above resolves to the owner role, so on its own it leaves the staff role
# unexercised: a guard written for "owner" would pass every check above and still shut a
# moderator out. This key resolves to "staff" and is the one the moderation path uses.
staff_role_headers = {"X-Admin-Key": os.environ["STAFF_KEY"]}
staff_role_public = get("/photos/p-public.png", staff_role_headers)
check("2f. a staff-role key reaches a member photo", staff_role_public.status_code == 200,
      staff_role_public.status_code)
check("2g. and its copy is private, no-store as well",
      staff_role_public.headers.get("cache-control") == "private, no-store",
      staff_role_public.headers.get("cache-control"))
staff_role_private = get("/photos/p-private.png", staff_role_headers)
check("3f. a staff-role key reaches a private photo", staff_role_private.status_code == 200,
      staff_role_private.status_code)

cms = get("/photos/p-cms.png")
check("4a. standalone CMS media stays public for an anonymous visitor", cms.status_code == 200,
      cms.status_code)
check("4b. and it keeps the public cache it is meant to have",
      cms.headers.get("cache-control") == "public, max-age=300", cms.headers.get("cache-control"))

og_anon = get("/api/og/profile/%s.png" % PUB)
og_site = get("/api/og/site.png")
# 5b used to read: a signed-in member gets the member preview from the card path
# (og_member.status_code == 200 and og_member.content != og_anon.content). That was the
# card path serving a public-mode member's picture to any signed-in member - an IDOR to
# anyone who had not read profile_grants.card_visible_to, which is now the decision the
# card path uses. A card is a PNG that can be saved and forwarded, so public mode (a
# decision about the profile page) is not permission to fetch it: the owner and a viewer
# the member named in a live grant get the card, everyone else gets the same 404 an
# unknown id gets. The member-preview checks moved to the owner's own request, so the
# no-store assertion still tests a served card instead of passing on a refusal.
pub_owner_headers = {"X-TSAP-Token": M.sign_token(PUB)}
og_member = get("/api/og/profile/%s/card.png" % PUB, pub_owner_headers)
og_stranger = get("/api/og/profile/%s/card.png" % PUB, viewer_headers)
og_public_with_session = get("/api/og/profile/%s.png" % PUB, viewer_headers)
check("5a. an anonymous crawler gets the generic site image, not member data",
      og_anon.status_code == 200 and og_anon.content == og_site.content, og_anon.status_code)
check("5b. the owner gets the member preview from the card path", og_member.status_code == 200
      and og_member.content != og_anon.content, og_member.status_code)
check("5b2. another member without a grant is refused the card, even on a public profile",
      og_stranger.status_code == 404, og_stranger.status_code)
check("5b3. and the refusal is the same bytes an unknown id gets",
      og_stranger.content == get("/api/og/profile/TSAP000000/card.png", viewer_headers).content,
      og_stranger.content[:60])
check("5c. the member preview is no longer marked public",
      og_member.headers.get("cache-control") == "private, no-store",
      og_member.headers.get("cache-control"))
# The member preview moved to its own path, so the public path must answer the site
# image to a signed-in member too: one URL that can return member data for one caller
# and the site image for another is a cache slot waiting to be stored by the wrong one.
check("5d. the public preview path answers the site image even to a signed-in member",
      og_public_with_session.status_code == 200
      and og_public_with_session.content == og_site.content,
      og_public_with_session.status_code)

seen = []
original = card_pro.CardBuilder.section


def spy(self, title, entries):
    seen.append((title, [(label, str(value)) for label, value in entries]))
    return original(self, title, entries)


card_pro.CardBuilder.section = spy
try:
    card_input = dict(M.DB_USERS[0])
    card_input["photo_path"] = ""
    card_input["photo_url"] = ""
    card_pro.create_pro_card(card_input, "/tmp/photo-session-card.png")
finally:
    card_pro.CardBuilder.section = original
phone_values = [value for _title, entries in seen for label, value in entries if label == "Phone"]
digits = lambda text: sum(1 for ch in text if ch.isdigit())
check("6a. the card still has a contact row", bool(phone_values), phone_values)
check("6b. the contact row carries no phone digits",
      all(digits(value) < 3 for value in phone_values), phone_values)
check("6c. it says the number is held back",
      all("Held back" in value for value in phone_values), phone_values)

# ── 7. the voice route keeps main's rule: opt-in, not session ─────
# An earlier cut of this file asserted that an anonymous caller was refused an opted-in clip.
# That was wrong, and it is restored here: the member's opt-in is the consent that publishes
# the clip, main served it to logged-out listeners on purpose, and copying the photograph's
# session rule onto it withdrew a member-facing capability inside a grants refactor. What
# holds is the opt-in: a clip the member has NOT opted in to is refused, with the same 404 a
# hidden clip gets, and the refusal is byte-identical to a name that does not exist.
VOICE_PUB, VOICE_PRIV = "SYNV1", "SYNV2"
M.DB_USERS.extend([
    member(VOICE_PUB, phone="9444400005", gender="Groom", voice_url="/voice/v-public.mp3",
           voice_private=False),
    member(VOICE_PRIV, phone="9444400006", gender="Groom", voice_url="/voice/v-private.mp3",
           voice_private=True),
])
M._reindex_users()
for name in ("v-public.mp3", "v-private.mp3"):
    vp = Path(M.VOICE_MEDIA_DIR) / name
    vp.parent.mkdir(parents=True, exist_ok=True)
    vp.write_bytes(b"ID3" + b"synthetic-audio" * 8)

# 7a used to read: "an anonymous caller gets an OPTED-IN clip, as on main" (200 with the
# bytes). That was the one surface where the delivery mechanism was decided by accident: the
# opt-in decides who may hear, the session decides how it is delivered, and a media URL that
# answers an anonymous caller is a URL that can be harvested at scale. Voice now follows the
# photograph (decision, 2026-12-21): anonymous is refused, a signed-in member is served.
voice_anon_pub = get("/voice/v-public.mp3")
check("7a. an anonymous caller is refused an OPTED-IN clip too",
      voice_anon_pub.status_code == 404, voice_anon_pub.status_code)
check("7a2. and the refusal says nothing about the file",
      b"Voice intro not found" in voice_anon_pub.content, voice_anon_pub.content[:60])
voice_anon = {name: get("/voice/" + name) for name in ("v-private.mp3", "v-nope.mp3", "v-public.mp3")}
for name, response in voice_anon.items():
    check("7b. anonymous refused: " + name, response.status_code == 404, response.status_code)
voice_bodies = {name: response.content for name, response in voice_anon.items()}
check("7b2. every anonymous voice refusal is byte-identical",
      len(set(voice_bodies.values())) == 1, {k: v[:40] for k, v in voice_bodies.items()})
check("7b3. and says nothing about the file", b"Voice intro not found" in voice_bodies["v-private.mp3"],
      voice_bodies["v-private.mp3"][:40])
voice_served = get("/voice/v-public.mp3", viewer_headers)
check("7c. a signed-in member still gets an opted-in clip", voice_served.status_code == 200,
      voice_served.status_code)
check("7d. the voice success case is private, no-store",
      voice_served.headers.get("cache-control") == "private, no-store",
      voice_served.headers.get("cache-control"))
check("7e. a private voice is still refused to another member",
      get("/voice/v-private.mp3", viewer_headers).status_code == 404)
check("7f. the owner still hears their own private clip",
      get("/voice/v-private.mp3", {"X-TSAP-Token": M.sign_token(VOICE_PRIV)}).status_code == 200)
# An identity requirement that ignores the moderation path is satisfied by breaking
# moderation: staff listen to a reported recording through this route with a staff key.
staff_voice = get("/voice/v-public.mp3", staff_headers)
check("7g. staff still reach an opted-in clip", staff_voice.status_code == 200,
      staff_voice.status_code)
check("7h. and their copy is private, no-store",
      staff_voice.headers.get("cache-control") == "private, no-store",
      staff_voice.headers.get("cache-control"))
check("7i. staff still reach a private clip through moderation",
      get("/voice/v-private.mp3", staff_headers).status_code == 200)
check("7j. a staff-role key reaches an opted-in clip",
      get("/voice/v-public.mp3", staff_role_headers).status_code == 200)

failed = [r for r in rows if not r["pass"]]
print({"count": len(rows), "pass": len(rows) - len(failed), "fail": failed})
assert not failed, failed
