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
  * a blocked member, an unknown id and a self-grant are refused.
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
check("a viewer cannot change the setting", "POST", "/api/profile/%s/grants/settings" % OWNER, 401,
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
assert all(set(r) == {"id", "at", "event", "owner_id", "viewer_id", "field", "surface"} for r in log), log[0]
log_text = Path(G.log_path()).read_text()
rows[-1]["pass"] &= "1996-04-12" not in log_text and "04:35 AM" not in log_text and "Warangal" not in log_text
assert "1996-04-12" not in log_text and "Warangal" not in log_text, "the log must never copy a field value"
check("another member cannot read this log", "GET", "/api/profile/%s/grants" % OWNER, 401, H["stranger"])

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
check("blocked member birth details denied", "GET", "/api/profile/%s/birth-details" % OWNER, 404, H["stranger"])
M.DB_BLOCKS.clear()

# ── 9. a hidden profile serves nothing, grant or not ─────────────────────────
G.grant(OWNER, GRANTED, "birth_details")
owner.update(status="deleted", is_active=False, is_approved=False)
assert M._persist_core_state()
check("hidden profile birth details denied", "GET", "/api/profile/%s/birth-details" % OWNER, 404, H["granted"])
check("hidden profile photo denied", "GET", "/photos/" + PHOTO, 404, H["granted"])

summary = {"count": len(rows), "pass": sum(1 for r in rows if r["pass"]),
           "fail": [(r["case"], r["actual"], r["leaked"]) for r in rows if not r["pass"]]}
print(json.dumps(summary, indent=2))
assert not summary["fail"], summary["fail"]
