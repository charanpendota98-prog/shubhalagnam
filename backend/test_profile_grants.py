"""Per-viewer grants (gap P1-9): birth details and photo, granted one viewer at a time.

Synthetic members only. Nothing here reads, writes or needs a real member record:
the three accounts below are built in this file and live in an isolated temp store
(``isolate_test_stores``), which is also where the grant state and the access log
are written. No production database is opened and no store outside the temp
directory is touched.

What is asserted:
  * a per-viewer birth setting withholds the birth facts from a member who was not
    granted them, on the public profile surface, not only on the new route;
  * a grant lets exactly that viewer in, and a revoke closes it again;
  * the extended facts (exact date of birth, birth time, birth place) are never
    served without a live grant, whatever the member's mode is;
  * the photo route refuses a viewer without a grant and serves one with it;
  * the access log names the viewer, the field and the time, and never contains the
    field's value;
  * a blocked member, an unknown id and a self-grant are refused;
  * the card, preview image, top-matches and broadcast caption obey the same decision;
  * an expired grant dies while the cache is warm, a corrupt store restricts instead
    of publishing, one log rotation loses nothing, concurrent appends lose no rows,
    and a grant whose audit row cannot be written is rolled back while a revoke is
    applied and recorded as a gap; a read error does not quarantine a healthy store, a
    failed replacement write never leaves the live path absent, recovery merges instead
    of replacing, and the gap file folds back into the log.
"""
from pathlib import Path
import sys, os, json, secrets, hashlib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_storage import isolate_test_stores

isolate_test_stores("profile-grants")
os.environ.update(TSAP_AUTH_MODE="prod", TSAP_AUTH_SECRET=secrets.token_hex(32), APP_ENV="production",
                  ADMIN_KEY=secrets.token_hex(32), STAFF_KEY=secrets.token_hex(32),
                  TSAP_API_KEY=secrets.token_hex(32))
import main as M
import profile_grants as G
import safety
from fastapi.testclient import TestClient
from PIL import Image

OWNER, GRANTED, STRANGER = "SYN3001", "SYN3002", "SYN3003"
M.DB_USERS[:] = [
    {"tsap_id": OWNER, "phone": "9000030001", "full_name": "Synthetic Owner", "gender": "Bride",
     "status": "approved", "is_approved": True, "is_active": True, "dob": "1996-04-12",
     "birth_time": "04:35 AM", "birth_place": "Warangal", "star": "Rohini", "rasi": "Vrishabha",
     "gothram": "Kashyapa", "photo_private": True, "privacy_mode": "private",
     "email": "owner3001@example.invalid"},
    {"tsap_id": GRANTED, "phone": "9000030002", "full_name": "Synthetic Granted", "gender": "Groom",
     "status": "approved", "is_approved": True, "is_active": True, "email": "granted3002@example.invalid"},
    {"tsap_id": STRANGER, "phone": "9000030003", "full_name": "Synthetic Stranger", "gender": "Groom",
     "status": "approved", "is_approved": True, "is_active": True, "email": "stranger3003@example.invalid"},
]
M._reindex_users()

PHOTO = "grants-unique-test.png"
photo_path = Path(M.PHOTO_MEDIA_DIR) / PHOTO
photo_path.parent.mkdir(parents=True, exist_ok=True)
Image.new("RGB", (29, 29), (12, 84, 196)).save(photo_path)
owner = next(u for u in M.DB_USERS if u["tsap_id"] == OWNER)
owner.update(photo_url="/photos/" + PHOTO, photo_urls=["/photos/" + PHOTO], photo_status="approved")
assert M._persist_core_state()

client = TestClient(M.app, raise_server_exceptions=False)
H = {"owner": {"X-TSAP-Token": M.sign_token(OWNER)},
     "granted": {"X-TSAP-Token": M.sign_token(GRANTED)},
     "stranger": {"X-TSAP-Token": M.sign_token(STRANGER)}}
rows = []


def check(name, method, path, expected, headers=None, payload=None, contains=None, absent=None):
    response = client.request(method, path, headers=headers, json=payload)
    body = {}
    if response.headers.get("content-type", "").startswith("application/json"):
        try:
            body = response.json()
        except ValueError:
            body = {}
    passed = response.status_code == expected
    if contains:
        passed = passed and all(marker in response.text for marker in contains)
    if absent:
        leaked = [marker for marker in absent if marker in response.text]
        passed = passed and not leaked
    rows.append({"case": name, "method": method, "path": path.split("?")[0],
                 "expected": expected, "actual": response.status_code, "pass": bool(passed),
                 "leaked": absent and [m for m in absent if m in response.text] or []})
    return response, body


def search_payload(tsap_id, headers):
    _, body = check("read " + tsap_id, "GET", "/api/search/" + tsap_id, 200, headers)
    return (body or {}).get("profile") or {}


# ── 1. default: the member has not restricted anything ─────────────────────────
profile = search_payload(OWNER, H["stranger"])
rows[-1]["pass"] &= profile.get("star") == "Rohini"
assert profile.get("star") == "Rohini", "default public mode must keep today's behaviour"

# ── 2. the member switches birth details to per-viewer ─────────────────────────
check("owner sets per-viewer birth mode", "POST", "/api/profile/%s/grants/settings" % OWNER, 200,
      H["owner"], {"field": "birth_details", "mode": "per_viewer"})
check("a viewer cannot change the setting", "POST", "/api/profile/%s/grants/settings" % OWNER, 403,
      H["stranger"], {"field": "birth_details", "mode": "public"})

profile = search_payload(OWNER, H["stranger"])
rows[-1]["pass"] &= "star" not in profile and "rasi" not in profile and "gothram" not in profile
assert "star" not in profile, "an ungranted viewer must not receive birth fields"
rows[-1]["pass"] &= profile.get("full_name") == "Synthetic Owner"  # the rest of the card still works

check("owner still sees own birth fields", "GET", "/api/search/" + OWNER, 200, H["owner"],
      contains=["Rohini"])

# ── 3. the extended facts never come without a grant ──────────────────────────
check("stranger birth details denied", "GET", "/api/profile/%s/birth-details" % OWNER, 403, H["stranger"])
check("granted viewer birth details denied before the grant", "GET",
      "/api/profile/%s/birth-details" % OWNER, 403, H["granted"])
check("anonymous birth details denied", "GET", "/api/profile/%s/birth-details" % OWNER, 401)

# ── 4. grant one viewer ───────────────────────────────────────────────────────
check("owner grants one viewer", "POST", "/api/profile/%s/grants" % OWNER, 200, H["owner"],
      {"viewer_id": GRANTED, "field": "birth_details"})
profile = search_payload(OWNER, H["granted"])
rows[-1]["pass"] &= profile.get("star") == "Rohini"
assert profile.get("star") == "Rohini", "a granted viewer must receive the birth fields"
_, body = check("granted viewer birth details allowed", "GET", "/api/profile/%s/birth-details" % OWNER,
                200, H["granted"])
details = (body or {}).get("birth_details") or {}
rows[-1]["pass"] &= details.get("dob") == "1996-04-12" and details.get("birth_time") == "04:35 AM"
assert details.get("dob") == "1996-04-12", details
check("third member still denied", "GET", "/api/profile/%s/birth-details" % OWNER, 403, H["stranger"])

# ── 5. the log names the viewer and the field, never the value ────────────────
_, body = check("owner reads the log", "GET", "/api/profile/%s/grants" % OWNER, 200, H["owner"])
log = (body or {}).get("log") or []
grants = (body or {}).get("grants") or []
rows[-1]["pass"] &= any(r.get("event") == "view_allowed" and r.get("viewer_id") == GRANTED
                        and r.get("field") == "birth_details" for r in log)
rows[-1]["pass"] &= any(r.get("event") == "view_denied" and r.get("viewer_id") == STRANGER for r in log)
rows[-1]["pass"] &= any(g.get("viewer_id") == GRANTED and g.get("active") for g in grants)
assert any(r.get("event") == "view_allowed" and r.get("viewer_id") == GRANTED for r in log), log[:5]
assert any(r.get("event") == "view_denied" and r.get("viewer_id") == STRANGER for r in log), log[:5]
# CHANGED 2026-12-21: a view row may carry a "reason" (grant / no_grant / blocked) so the
# member's log can tell a refusal she caused from one a block caused. Every other key is
# still exactly the seven, which is what keeps "no field value in a row" provable.
assert all(set(r) - {"reason"} == {"id", "at", "event", "owner_id", "viewer_id", "field", "surface"} for r in log), log[0]
log_text = Path(G.log_path()).read_text()
rows[-1]["pass"] &= "1996-04-12" not in log_text and "04:35 AM" not in log_text and "Warangal" not in log_text
assert "1996-04-12" not in log_text and "Warangal" not in log_text, "the log must never copy a field value"
check("another member cannot read this log", "GET", "/api/profile/%s/grants" % OWNER, 403, H["stranger"])

# ── 6. revoke closes it again ────────────────────────────────────────────────
check("owner revokes", "POST", "/api/profile/%s/grants/revoke" % OWNER, 200, H["owner"],
      {"viewer_id": GRANTED, "field": "birth_details"})
profile = search_payload(OWNER, H["granted"])
rows[-1]["pass"] &= "star" not in profile
assert "star" not in profile, "revoked access must close on the next read"
check("revoked viewer birth details denied", "GET", "/api/profile/%s/birth-details" % OWNER, 403, H["granted"])

# ── 7. photo, per viewer ─────────────────────────────────────────────────────
check("private photo denied before grant", "GET", "/photos/" + PHOTO, 404, H["granted"])
check("owner sets per-viewer photo mode", "POST", "/api/profile/%s/grants/settings" % OWNER, 200,
      H["owner"], {"field": "photo", "mode": "per_viewer"})
check("per-viewer photo denied", "GET", "/photos/" + PHOTO, 404, H["granted"])
check("per-viewer photo denied to anonymous", "GET", "/photos/" + PHOTO, 404)
check("owner still sees own photo", "GET", "/photos/" + PHOTO, 200, H["owner"])
check("owner grants photo", "POST", "/api/profile/%s/grants" % OWNER, 200, H["owner"],
      {"viewer_id": GRANTED, "field": "photo", "days": 7})
check("granted viewer sees the photo", "GET", "/photos/" + PHOTO, 200, H["granted"])
check("stranger still denied the photo", "GET", "/photos/" + PHOTO, 404, H["stranger"])
_, body = check("owner log has the photo reads", "GET", "/api/profile/%s/grants/log" % OWNER, 200, H["owner"])
photo_rows = [r for r in ((body or {}).get("log") or []) if r.get("field") == "photo"]
rows[-1]["pass"] &= any(r.get("event") == "view_allowed" and r.get("viewer_id") == GRANTED for r in photo_rows)
rows[-1]["pass"] &= any(r.get("event") == "view_denied" and r.get("viewer_id") == STRANGER for r in photo_rows)
assert photo_rows and any(r.get("event") == "view_allowed" for r in photo_rows), photo_rows[:5]

# ── 8. refusals ──────────────────────────────────────────────────────────────
check("unknown viewer refused", "POST", "/api/profile/%s/grants" % OWNER, 404, H["owner"],
      {"viewer_id": "SYN9999", "field": "photo"})
check("self grant refused", "POST", "/api/profile/%s/grants" % OWNER, 400, H["owner"],
      {"viewer_id": OWNER, "field": "photo"})
check("unknown field refused", "POST", "/api/profile/%s/grants" % OWNER, 400, H["owner"],
      {"viewer_id": GRANTED, "field": "salary"})
check("absurd expiry refused", "POST", "/api/profile/%s/grants" % OWNER, 400, H["owner"],
      {"viewer_id": GRANTED, "field": "photo", "days": 4000})

assert safety.block_user(OWNER, STRANGER, "synthetic block regression", M.DB_BLOCKS)[0]
check("blocked member cannot be granted", "POST", "/api/profile/%s/grants" % OWNER, 400, H["owner"],
      {"viewer_id": STRANGER, "field": "birth_details"})
# CHANGED DELIBERATELY (2026-12-19): this used to expect 404. A blocked viewer now gets
# exactly the answer an ungranted stranger gets, because 404-for-blocked against
# 403-for-stranger was itself the disclosure. The block still holds on every route that
# can act; backend/test_block_indistinguishable.py asserts the two answers are identical
# bytes, not merely the same status.
check("blocked member birth details denied like a stranger",
      "GET", "/api/profile/%s/birth-details" % OWNER, 403, H["stranger"])
M.DB_BLOCKS.clear()

# ── 8b. the card, the preview image, top-matches and the broadcast caption ───
# These four never went through safe_user, so each is checked on its own.
card_path = Path(M.CARD_MEDIA_DIR) / (OWNER + ".png")
card_path.parent.mkdir(parents=True, exist_ok=True)
Image.new("RGB", (33, 47), (90, 20, 40)).save(card_path)
check("card denied to an ungranted member", "GET", "/cards/%s.png" % OWNER, 404, H["stranger"])
check("card denied to anonymous", "GET", "/cards/%s.png" % OWNER, 404)
check("owner sees own card", "GET", "/cards/%s.png" % OWNER, 200, H["owner"])
G.grant(OWNER, GRANTED, "birth_details")
check("granted viewer sees the card", "GET", "/cards/%s.png" % OWNER, 200, H["granted"])

# A member who shares birth details but keeps the photo to chosen viewers still has a
# card: the monogram variant, so restricting privacy does not make them disappear.
variant_path = Path(M.CARD_MEDIA_DIR) / (OWNER + "-nophoto.png")
Image.new("RGB", (33, 47), (198, 198, 198)).save(variant_path)
G.revoke(OWNER, GRANTED, "photo")
card_response = client.get("/cards/%s.png" % OWNER, headers=H["granted"])
rows.append({"case": "photo withheld, birth shared: the monogram card is served", "method": "GET",
             "path": "/cards/%s.png" % OWNER, "expected": "200 with the variant",
             "actual": "%s/%s" % (card_response.status_code,
                                  card_response.content == variant_path.read_bytes()),
             "pass": card_response.status_code == 200 and card_response.content == variant_path.read_bytes(),
             "leaked": []})
assert card_response.status_code == 200, card_response.status_code
assert card_response.content == variant_path.read_bytes(), "the variant must be the file served"
check("the variant does not unlock the card for a viewer without birth access", "GET",
      "/cards/%s.png" % OWNER, 404, H["stranger"])
G.grant(OWNER, GRANTED, "photo", days=7)

_, body = check("top-matches as a granted viewer", "GET", "/api/top-matches/%s?limit=10" % GRANTED, 200,
                H["granted"])
row = next((r for r in ((body or {}).get("results") or []) if r.get("tsap_id") == OWNER), None)
rows[-1]["pass"] &= bool(row) and row.get("star") == "Rohini"
assert row is not None, "the owner must be an opposite-gender candidate for this viewer"
G.revoke(OWNER, GRANTED, "birth_details")
_, body = check("top-matches as an ungranted viewer", "GET", "/api/top-matches/%s?limit=10" % GRANTED, 200,
                H["granted"])
row = next((r for r in ((body or {}).get("results") or []) if r.get("tsap_id") == OWNER), None)
rows[-1]["pass"] &= bool(row) and not row.get("star")
assert row is not None and not row.get("star"), row
G.grant(OWNER, GRANTED, "birth_details")

import smart12
caption_granted = smart12.build_masked_whatsapp(owner, OWNER)
rows.append({"case": "broadcast caption omits birth facts", "method": "unit", "path": "smart12",
             "expected": "absent", "actual": "absent" if ("Rohini" not in caption_granted and "Kashyapa" not in caption_granted) else "leaked",
             "pass": "Rohini" not in caption_granted and "Kashyapa" not in caption_granted, "leaked": []})
assert "Rohini" not in caption_granted and "Kashyapa" not in caption_granted, caption_granted
G.set_setting(OWNER, "birth_details", "public")
caption_public = smart12.build_masked_whatsapp(owner, OWNER)
rows.append({"case": "broadcast caption keeps public birth facts", "method": "unit", "path": "smart12",
             "expected": "present", "actual": "present" if "Rohini" in caption_public else "missing",
             "pass": "Rohini" in caption_public, "leaked": []})
assert "Rohini" in caption_public, caption_public
G.set_setting(OWNER, "birth_details", "per_viewer")

generic = M.preview.og_generic_png("మన వివాహ — Telugu Matrimony", "Telugu community options • TS + AP", name="site")
profile_png = M.preview.og_profile_png(owner)
if generic and profile_png and Path(generic).exists() and Path(profile_png).exists():
    generic_bytes = Path(generic).read_bytes()
    granted_bytes = Path(profile_png).read_bytes()
    _, body = check("og preview: ungranted viewer gets the site image", "GET",
                    "/api/og/profile/%s.png" % OWNER, 200, H["stranger"])
    rows[-1]["pass"] &= client.get("/api/og/profile/%s.png" % OWNER, headers=H["stranger"]).content == generic_bytes
    _, body = check("og preview: granted viewer gets the profile image on the card path", "GET",
                    "/api/og/profile/%s/card.png" % OWNER, 200, H["granted"])
    rows[-1]["pass"] &= client.get("/api/og/profile/%s/card.png" % OWNER, headers=H["granted"]).content == granted_bytes
    # The member card moved to its own path so that one URL cannot answer with member
    # data for one caller and the site image for another. The public path has to keep
    # answering the site image to everyone, granted viewer included.
    _, body = check("og preview: the public path answers the site image to a granted viewer", "GET",
                    "/api/og/profile/%s.png" % OWNER, 200, H["granted"])
    rows[-1]["pass"] &= client.get("/api/og/profile/%s.png" % OWNER, headers=H["granted"]).content == generic_bytes
else:
    rows.append({"case": "og preview skipped (no font/Pillow)", "method": "GET", "path": "og", "expected": 0,
                 "actual": 0, "pass": True, "leaked": [], "skipped": True})

# ── 8c. expiry is re-checked on every call, not only when the index is built ──
from datetime import timedelta as _timedelta
_real_now = G._now
G.grant(OWNER, STRANGER, "birth_details", days=1)
assert G.active_grant(OWNER, STRANGER, "birth_details") is not None
stamp_before = G._stamp()
G._now = lambda: _real_now() + _timedelta(days=3)   # the clock moves, the file does not
try:
    assert G._stamp() == stamp_before, "the store must not reload for this to test the live path"
    status_now = client.get("/api/profile/%s/birth-details" % OWNER, headers=H["stranger"]).status_code
    rows.append({"case": "expired grant denied while the cache is still warm", "method": "GET",
                 "path": "/api/profile/%s/birth-details" % OWNER, "expected": 403,
                 "actual": status_now, "pass": status_now == 403, "leaked": []})
    assert status_now == 403, status_now
    assert G.active_grant(OWNER, STRANGER, "birth_details") is None, "an expired grant must die on the next call"
finally:
    G._now = _real_now

# ── 8d. a corrupt store is quarantined, restricts, and can be restored per member ─
state_file = Path(G.state_path())
state_file.write_text("{ this is not json")
assert G.store_status() == "quarantined", G.store_status()
quarantined = list(state_file.parent.glob(state_file.name + ".corrupt-*"))
rows.append({"case": "corrupt store is moved aside, not re-parsed", "method": "unit", "path": "store",
             "expected": 1, "actual": len(quarantined), "pass": len(quarantined) == 1, "leaked": []})
assert len(quarantined) == 1, quarantined
profile = search_payload(OWNER, H["granted"])
rows[-1]["pass"] &= "star" not in profile
assert "star" not in profile, "a quarantined store must restrict, not publish"
check("quarantined store: birth details denied", "GET", "/api/profile/%s/birth-details" % OWNER, 403,
      H["granted"])
check("quarantined store: a member can restore their own choice", "POST",
      "/api/profile/%s/grants/settings" % OWNER, 200, H["owner"],
      {"field": "birth_details", "mode": "public"})
assert G.setting(OWNER, "birth_details") == "public", "the member's explicit choice wins"
assert G.setting(STRANGER, "birth_details") == "per_viewer", "every other member stays restricted"
G.set_setting(OWNER, "birth_details", "per_viewer")
G.set_setting(OWNER, "photo", "per_viewer")
G.grant(OWNER, GRANTED, "birth_details")
G.grant(OWNER, GRANTED, "photo", days=7)

# ── 8e. one rotation loses nothing, and concurrent appends do not lose rows ───
saved_max = G.LOG_MAX_BYTES
G.LOG_MAX_BYTES = max(1, os.path.getsize(G.log_path()) - 1)
G._log_event("view_allowed", OWNER, GRANTED, "birth_details", "rotation-test")
G.LOG_MAX_BYTES = saved_max
assert os.path.exists(G.log_path() + ".1"), "the rotation did not happen"
rows_after_rotation = G.log_for_owner(OWNER, limit=500)
rows.append({"case": "rotation keeps the earlier rows readable", "method": "unit", "path": "log",
             "expected": "grant row present", "actual": "present" if any(r.get("event") == "grant" for r in rows_after_rotation) else "lost",
             "pass": any(r.get("event") == "grant" for r in rows_after_rotation), "leaked": []})
assert any(r.get("event") == "grant" for r in rows_after_rotation), "one rotation lost a row"

G.LOG_MAX_BYTES = 10 ** 9
import threading
def _append_many():
    for _ in range(20):
        G._log_event("view_allowed", OWNER, "SYN4009", "photo", "concurrency-test")
threads = [threading.Thread(target=_append_many) for _ in range(8)]
[t.start() for t in threads]
[t.join() for t in threads]
G.LOG_MAX_BYTES = saved_max
concurrent = [r for r in G.log_for_owner(OWNER, limit=500) if r.get("surface") == "concurrency-test"]
rows.append({"case": "concurrent appends lose no rows", "method": "unit", "path": "log",
             "expected": 160, "actual": len(concurrent), "pass": len(concurrent) == 160, "leaked": []})
assert len(concurrent) == 160, len(concurrent)

# ── 8f. a grant whose audit row fails is rolled back, and says so ────────────
_real_append = G.atomic_append_line
def _broken_append(*args, **kwargs):
    raise OSError("disk full (synthetic)")
G.atomic_append_line = _broken_append
try:
    try:
        G.grant(OWNER, STRANGER, "birth_details")
        raised = False
    except G.AuditWriteFailed:
        raised = True
    rows.append({"case": "grant with no audit row is refused", "method": "unit", "path": "grant",
                 "expected": "AuditWriteFailed", "actual": "AuditWriteFailed" if raised else "succeeded",
                 "pass": raised, "leaked": []})
    assert raised, "a grant must not succeed when its audit row cannot be written"
    assert G.active_grant(OWNER, STRANGER, "birth_details") is None, "the failed grant must be rolled back"
    failures_before = G.audit_health()["audit_failures"]
    profile = search_payload(OWNER, H["granted"])
    rows[-1]["pass"] &= profile.get("star") == "Rohini"
    assert profile.get("star") == "Rohini", "a read must still serve when only the audit row fails"
    assert G.audit_health()["audit_failures"] > failures_before, "a failed audit row must be counted"
finally:
    G.atomic_append_line = _real_append

# ── 8g. a revoke is never refused, and a failed grant undoes only its own row ─
_real_append2 = G.atomic_append_line
def _broken_append2(*args, **kwargs):
    raise OSError("log path is a directory (synthetic)")

G.grant(OWNER, GRANTED, "birth_details")
assert G.active_grant(OWNER, GRANTED, "birth_details") is not None
G.atomic_append_line = _broken_append2
try:
    _, body = check("revoke with a broken audit writer still removes access", "POST",
                    "/api/profile/%s/grants/revoke" % OWNER, 200, H["owner"],
                    {"viewer_id": GRANTED, "field": "birth_details"})
    rows[-1]["pass"] &= (body or {}).get("revoked") is True and (body or {}).get("audited") is False
    rows[-1]["pass"] &= bool((body or {}).get("warning_en"))
    assert (body or {}).get("revoked") is True, body
    assert G.active_grant(OWNER, GRANTED, "birth_details") is None, "the revoke must be applied"
    assert G.audit_health()["audit_gaps"] >= 1, "the missing row must be recorded as a gap"

    # A grant that cannot be recorded is still refused, and it undoes only its own row.
    G.atomic_append_line = _real_append2
    G.grant(OWNER, GRANTED, "birth_details")
    G.atomic_append_line = _broken_append2
    try:
        G.grant(OWNER, STRANGER, "birth_details")
        raised_grant = False
    except G.AuditWriteFailed:
        raised_grant = True
    rows.append({"case": "failed grant undoes only its own row", "method": "unit", "path": "grant",
                 "expected": "refused, other grant intact",
                 "actual": "refused" if raised_grant else "succeeded",
                 "pass": raised_grant and G.active_grant(OWNER, GRANTED, "birth_details") is not None,
                 "leaked": []})
    assert raised_grant, "a grant with no audit row must be refused"
    assert G.active_grant(OWNER, GRANTED, "birth_details") is not None, "another member's grant was undone"
finally:
    G.atomic_append_line = _real_append2

# ── 8h. an OSError while saving is a 503, not a 500 ─────────────────────────
_real_dump = G.atomic_json_dump
def _broken_dump(*args, **kwargs):
    raise OSError("read-only state directory (synthetic)")
G.atomic_json_dump = _broken_dump
try:
    check("read-only store returns 503, not 500", "POST", "/api/profile/%s/grants/settings" % OWNER,
          503, H["owner"], {"field": "photo", "mode": "public"})
finally:
    G.atomic_json_dump = _real_dump

# ── 8i. the quarantined store is visible to an operator ─────────────────────
health = M._operational_health_payload()
rows.append({"case": "operator health shows the quarantined store", "method": "unit", "path": "health",
             "expected": "quarantined", "actual": health.get("profile_grants", {}).get("store_status"),
             "pass": health.get("profile_grants", {}).get("store_status") == "quarantined", "leaked": []})
assert health.get("profile_grants", {}).get("store_status") == "quarantined", health.get("profile_grants")
assert health.get("profile_grants", {}).get("audit_gaps", 0) >= 1

# ── 8j. the quarantine edge cases from the third review ──────────────────────
def _cold_cache():
    G._CACHE.clear()
    G._CACHE.update({"stamp": None, "state": None, "index": None, "status": "absent"})

state_file = Path(G.state_path())
copies_before = set(state_file.parent.glob(state_file.name + ".corrupt-*"))

# (1) a read error is not corruption: no quarantine, and the healthy bytes survive.
os.chmod(state_file, 0o000)
_cold_cache()
status_read_error = G.store_status()
rows.append({"case": "a read error does not quarantine a healthy store", "method": "unit", "path": "store",
             "expected": "unavailable", "actual": status_read_error,
             "pass": status_read_error == "unavailable", "leaked": []})
assert status_read_error == "unavailable", status_read_error
profile = search_payload(OWNER, H["granted"])
rows[-1]["pass"] &= "star" not in profile
assert "star" not in profile, "a read error must still fail closed"
os.chmod(state_file, 0o644)
_cold_cache()
assert set(state_file.parent.glob(state_file.name + ".corrupt-*")) == copies_before, \
    "a read error must not move the healthy store aside"
rows.append({"case": "the healthy store keeps its settings after a read error", "method": "unit",
             "path": "store", "expected": "per_viewer", "actual": G.setting(OWNER, "birth_details"),
             "pass": G.setting(OWNER, "birth_details") == "per_viewer", "leaked": []})
assert G.setting(OWNER, "birth_details") == "per_viewer"

# (2) a failed replacement write must never leave the live path absent.
_real_dump3 = G.atomic_json_dump
def _broken_dump3(*args, **kwargs):
    raise OSError("no space left (synthetic)")
state_file.write_text("{ corrupt, and the replacement write will fail")
G.atomic_json_dump = _broken_dump3
_cold_cache()
status_write_fail = G.store_status()
G.atomic_json_dump = _real_dump3
rows.append({"case": "a failed replacement write leaves the live path in place", "method": "unit",
             "path": "store", "expected": "unavailable and file present",
             "actual": "%s/%s" % (status_write_fail, state_file.exists()),
             "pass": status_write_fail == "unavailable" and state_file.exists(), "leaked": []})
assert status_write_fail == "unavailable", status_write_fail
assert state_file.exists(), "the live path must never be absent"
profile = search_payload(OWNER, H["granted"])
rows[-1]["pass"] &= "star" not in profile
assert "star" not in profile, "a failed quarantine must still fail closed"

# (5) once the write works, the copy is readable by the operator.
_cold_cache()
assert G.store_status() == "quarantined"
copies = sorted(state_file.parent.glob(state_file.name + ".corrupt-*"))
mode = oct(os.stat(copies[-1]).st_mode & 0o777)
rows.append({"case": "the quarantined copy is readable by its owner only", "method": "unit", "path": "store",
             "expected": "0o600", "actual": mode, "pass": mode == "0o600", "leaked": []})
assert mode == "0o600", mode

# (3) recovery merges: a choice made during the quarantine is not thrown away.
G.set_setting(OWNER, "birth_details", "per_viewer")
repaired = state_file.parent / "repaired-copy.json"
repaired.write_text(json.dumps({
    "version": 1,
    "settings": {OWNER: {"birth_details": "public"}},      # the pre-corruption value
    "grants": [{"id": "restored1", "owner_id": OWNER, "viewer_id": STRANGER, "field": "birth_details",
                "created_at": G._iso(), "expires_at": "", "revoked_at": ""}],
}))
summary = G.merge_recovered_store(str(repaired))
rows.append({"case": "recovery keeps the choice a member made during the quarantine", "method": "unit",
             "path": "merge", "expected": "per_viewer", "actual": G.setting(OWNER, "birth_details"),
             "pass": G.setting(OWNER, "birth_details") == "per_viewer", "leaked": []})
assert G.setting(OWNER, "birth_details") == "per_viewer", "the live choice must win over the repaired copy"
assert G.active_grant(OWNER, STRANGER, "birth_details") is not None, "the repaired grant must be restored"
assert G.store_status() == "ok", G.store_status()
profile = search_payload(OWNER, H["granted"])
rows[-1]["pass"] &= "star" not in profile
assert "star" not in profile, "an ungranted viewer is still withheld after recovery"
profile = search_payload(OWNER, H["stranger"])
rows[-1]["pass"] &= profile.get("star") == "Rohini"
assert profile.get("star") == "Rohini", "the restored grant must work"

# (4) the gap file folds back into the log instead of living as a second trail.
# The reviewer's probe: the log path itself is unusable, so every append fails while the
# store and the gap path stay healthy.
log_file = Path(G.log_path())
saved_log = log_file.with_suffix(log_file.suffix + ".saved")
os.replace(log_file, saved_log)
log_file.mkdir()
try:
    revoke_result = G.revoke(OWNER, STRANGER, "birth_details")
    rows.append({"case": "a revoke survives an unusable log path", "method": "unit", "path": "log",
                 "expected": "revoked with a gap",
                 "actual": "%s/%s" % (revoke_result.get("revoked"), revoke_result.get("audited")),
                 "pass": revoke_result.get("revoked") is True and revoke_result.get("audited") is False,
                 "leaked": []})
    assert revoke_result["revoked"] is True and revoke_result["audited"] is False, revoke_result
    assert os.path.exists(G._gap_log_path()), "the revoke row must land in the gap file"
finally:
    log_file.rmdir()
    os.replace(saved_log, log_file)
G._log_event("view_allowed", OWNER, GRANTED, "birth_details", "fold-test")
rows.append({"case": "the gap file folds into the main log", "method": "unit", "path": "log",
             "expected": "folded", "actual": "present" if os.path.exists(G._gap_log_path()) else "folded",
             "pass": not os.path.exists(G._gap_log_path()), "leaked": []})
assert not os.path.exists(G._gap_log_path()), "the gap file must fold into the log"
rows.append({"case": "the folded revoke row is readable", "method": "unit", "path": "log",
             "expected": "revoke row present",
             "actual": "present" if any(r.get("event") == "revoke" and r.get("viewer_id") == STRANGER
                                        for r in G.log_for_owner(OWNER, 500)) else "missing",
             "pass": any(r.get("event") == "revoke" and r.get("viewer_id") == STRANGER
                         for r in G.log_for_owner(OWNER, 500)), "leaked": []})
assert any(r.get("event") == "revoke" and r.get("viewer_id") == STRANGER
           for r in G.log_for_owner(OWNER, 500)), "the folded row must be readable"
try:
    repaired.unlink()
except OSError:
    pass
G.grant(OWNER, GRANTED, "birth_details")
G.grant(OWNER, GRANTED, "photo", days=7)
G.set_setting(OWNER, "photo", "per_viewer")

# ── 8b. a blocked pair is not told it is blocked ─────────────────────────────
# Decision (main, 2026-12-19): the app does not disclose a block to the blocked member,
# in status or in wording, on any route. The contact-reveal answer for a blocked pair is
# the answer for a token that is not valid, so the two cannot be told apart. The
# companions stop the rule being satisfied by dropping block handling or by collapsing
# every reason into the fallback.
import contact_reveal as CR
_blocked = CR.message("blocked")
rows.append({"case": "8b. message('blocked') is the not-valid answer, not a block",
             "method": "unit", "path": "contact_reveal.message", "expected": "identical",
             "actual": _blocked.get("reason"),
             "pass": _blocked == CR.message("bad_token"), "leaked": []})
assert _blocked == CR.message("bad_token"), "a blocked pair must not be distinguishable"
assert "blocked" not in json.dumps(_blocked).lower(), "no field of the answer may say blocked"
assert CR.message("not_mutual") != _blocked, "a block is not reported as a non-mutual pair"
assert CR.message("revoked") != _blocked, "a block is not reported as a revocation"

# ── 8c. a view row is deferred, then written ─────────────────────────────────
# A restricted owner's profile can be read many times a minute; the row is the same,
# it is just not paid for on the render path.
G.set_setting(OWNER, "birth_details", "per_viewer")
G.grant(OWNER, GRANTED, "birth_details")
G.flush_views()
assert G.birth_public_visible(OWNER, GRANTED, "case-deferred") is True
rows.append({"case": "8c. a view row is queued instead of written on the render path",
             "method": "unit", "path": "birth_public_visible", "expected": 1,
             "actual": len(G._VIEW_BUFFER), "pass": len(G._VIEW_BUFFER) == 1, "leaked": []})
assert len(G._VIEW_BUFFER) == 1, "the render path must not write the row itself"
logged = G.log_for_owner(OWNER, 500)
rows.append({"case": "8d. the member's own log read flushes and shows the queued row",
             "method": "unit", "path": "log_for_owner", "expected": "view_allowed",
             "actual": [r.get("event") for r in logged if r.get("surface") == "case-deferred"],
             "pass": any(r.get("surface") == "case-deferred" and r.get("viewer_id") == GRANTED
                         and r.get("event") == "view_allowed" for r in logged), "leaked": []})
rows.append({"case": "8e. the buffer is empty after the read", "method": "unit",
             "path": "flush_views", "expected": 0, "actual": len(G._VIEW_BUFFER),
             "pass": len(G._VIEW_BUFFER) == 0, "leaked": []})
assert len(G._VIEW_BUFFER) == 0, "reading the log must drain the buffer"
# A denied view is deferred the same way, so the queue is not only the happy path.
assert G.birth_public_visible(OWNER, STRANGER, "case-deferred-denied") is False
rows.append({"case": "8f. a denied view is queued too", "method": "unit",
             "path": "birth_public_visible", "expected": 1, "actual": len(G._VIEW_BUFFER),
             "pass": len(G._VIEW_BUFFER) == 1, "leaked": []})
G.flush_views()

# ── 9. a hidden profile serves nothing, grant or not ─────────────────────────
G.grant(OWNER, GRANTED, "birth_details")
owner.update(status="deleted", is_active=False, is_approved=False)
assert M._persist_core_state()
check("hidden profile birth details denied", "GET", "/api/profile/%s/birth-details" % OWNER, 404, H["granted"])
check("hidden profile photo denied", "GET", "/photos/" + PHOTO, 404, H["granted"])
check("hidden profile card denied", "GET", "/cards/%s.png" % OWNER, 404, H["granted"])
# The owner keeps access to their own card after hiding: that is the site's existing
# rule (backend/test_public_profile_visibility.py asserts it) and it is not an exposure.
check("hidden profile card still served to its owner", "GET", "/cards/%s.png" % OWNER, 200, H["owner"])

# ── 10. the photo gate does not depend on an owner resolving ─────────────────
# Two halves, because a fix that proves only one of them can break the other: the gate
# must be consulted when no member owns the file, and a CMS page that publishes
# standalone media must keep rendering, since there is no member setting to consult.
owner.update(status="approved", is_active=True, is_approved=True)
assert M._persist_core_state()

# The helper itself fails closed: an empty or blank owner list is a data problem, not a
# permission, and the count that makes it visible is published through audit_health().
before = G._NO_OWNER_DENIALS["count"]
assert G.photo_view_allowed([], STRANGER) is False, "an empty owner list must deny"
assert G.photo_view_allowed(["", "   "], STRANGER) is False, "a blank owner list must deny"
assert G._NO_OWNER_DENIALS["count"] == before + 2, G._NO_OWNER_DENIALS
assert G.audit_health().get("no_owner_denials") == before + 2, G.audit_health()
rows.append({"case": "10a. an empty owner list denies, and is counted", "method": "unit",
             "path": "photo_view_allowed", "expected": False, "actual": False, "pass": True,
             "leaked": []})

ORPHAN = "grants-orphan-no-owner.png"
(Path(M.PHOTO_MEDIA_DIR) / ORPHAN).write_bytes(photo_path.read_bytes())
_, missing_body = check("10b. a file that does not exist", "GET", "/photos/grants-absent-file.png",
                        404, H["stranger"])

gate_calls = []
real_gate = G.photo_view_allowed


def _spy(owner_ids, viewer_id, surface="photo"):
    gate_calls.append({"owners": [str(o) for o in owner_ids if str(o).strip()],
                       "viewer": viewer_id, "surface": surface})
    return real_gate(owner_ids, viewer_id, surface=surface)


G.photo_view_allowed = _spy
try:
    _, orphan_body = check("10c. a photo no member owns is refused", "GET", "/photos/" + ORPHAN,
                           404, H["stranger"])
finally:
    G.photo_view_allowed = real_gate
rows[-1]["pass"] &= orphan_body == missing_body
assert any(not call["owners"] for call in gate_calls), \
    "the per-viewer gate must be consulted even when no owner resolves: %r" % (gate_calls,)
assert orphan_body == missing_body, (orphan_body, missing_body)

CMS_ONLY = "grants-cms-standalone.png"
(Path(M.PHOTO_MEDIA_DIR) / CMS_ONLY).write_bytes(photo_path.read_bytes())
real_pages, real_stories = M.CMS.list_pages, M.CMS.list_stories
M.CMS.list_pages = lambda *_: [{"photos": ["/photos/" + CMS_ONLY]}]
M.CMS.list_stories = lambda *_: []
try:
    check("10d. a CMS standalone image stays public", "GET", "/photos/" + CMS_ONLY, 200,
          H["stranger"])
    check("10e. a member photo the CMS also references stays gated", "GET", "/photos/" + PHOTO,
          404, H["stranger"])
finally:
    M.CMS.list_pages, M.CMS.list_stories = real_pages, real_stories

summary = {"count": len(rows), "pass": sum(1 for r in rows if r["pass"]),
           "fail": [(r["case"], r["actual"], r["leaked"]) for r in rows if not r["pass"]]}
print(json.dumps(summary, indent=2))
assert not summary["fail"], summary["fail"]
