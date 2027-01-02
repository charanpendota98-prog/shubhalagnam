"""Dosham and the birth time/place fields agree with themselves across every surface.

Three surfaces describe the same member: the profile JSON, the biodata card PNG and the
profile page. Before this test they disagreed in two places, and both disagreements were
visible to a viewer:

  * the card rendered a "Dosham" row while the JSON never carried the field, so the card
    disclosed something the profile withheld;
  * the profile page rendered a "Manglik status" row that was blank for every other
    member, because the field never arrives;
  * the owner's completeness meter counted birth_time and birth_place toward a score,
    and no viewer-facing surface shows either field.

The decision recorded here is the narrow one: nothing a viewer cannot get from the JSON
is rendered anywhere, and the completeness meter stops rewarding fields no viewer sees.
The member keeps their data - the owner-only route still returns it - and the question of
whether a viewer should ever see dosham stays a product decision.

Synthetic members only, isolated temp store, no real member record.
"""
from pathlib import Path
import sys, os, secrets

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_storage import isolate_test_stores

isolate_test_stores("astro-fields-agree")
os.environ.update(TSAP_AUTH_MODE="prod", TSAP_AUTH_SECRET=secrets.token_hex(32), APP_ENV="production",
                  ADMIN_KEY=secrets.token_hex(32), STAFF_KEY=secrets.token_hex(32),
                  TSAP_API_KEY=secrets.token_hex(32))
import main as M
import member_intel
import card_pro
from fastapi.testclient import TestClient

OWNER, VIEWER = "SYNAST1", "SYNAST2"
FULL = {"tsap_id": OWNER, "phone": "9333300001", "full_name": "Synthetic Astro", "gender": "Bride",
        "status": "approved", "public_preview_consent": True, "is_approved": True, "is_active": True, "age": 28,
        "dob": "1996-04-12", "birth_time": "04:35 AM", "birth_place": "Warangal",
        "star": "Rohini", "rasi": "Vrishabha", "gothram": "Kashyapa", "dosham": "No",
        "photo_status": "approved", "photo_private": False, "privacy_mode": "public",
        "caste": "Reddy", "education": "B.Tech", "job": "Engineer", "district": "Hyderabad",
        "about_myself": "Synthetic record for a test.", "family_type": "Nuclear"}
M.DB_USERS[:] = [dict(FULL), {"tsap_id": VIEWER, "phone": "9333300002", "full_name": "Synthetic Viewer",
                              "gender": "Groom", "status": "approved", "public_preview_consent": True, "is_approved": True, "is_active": True}]
assert M._persist_core_state()
client = TestClient(M.app, raise_server_exceptions=False)
rows = []


def check(name, ok, detail=""):
    rows.append({"case": name, "pass": bool(ok), "detail": detail})


# ── 1. the card no longer renders a field the profile JSON withholds ──────────
sections = []
original = card_pro.CardBuilder.section


def spy(self, title, entries):
    sections.append((title, [label for label, _value in entries]))
    return original(self, title, entries)


card_pro.CardBuilder.section = spy
try:
    card_input = dict(FULL)
    card_input["photo_path"] = ""
    card_input["photo_url"] = ""
    card_pro.create_pro_card(card_input, "/tmp/astro-card.png")
finally:
    card_pro.CardBuilder.section = original

labels = [label for _title, entries in sections for label in entries]
check("1a. the card renders no Dosham row", not any("Dosham" in label for label in labels), labels)
check("1b. the card still renders the astro rows it should",
      all(any(want in label for label in labels) for want in ("Gothram", "Star / Nakshatram", "Rasi")),
      labels)
check("1c. the card was actually produced", Path("/tmp/astro-card.png").exists()
      and Path("/tmp/astro-card.png").stat().st_size > 1000,
      Path("/tmp/astro-card.png").stat().st_size if Path("/tmp/astro-card.png").exists() else 0)

# ── 2. the JSON still withholds dosham, birth_time and birth_place ────────────
r = client.get("/api/search/%s" % OWNER, headers={"X-TSAP-Token": M.sign_token(VIEWER)})
payload = (r.json().get("profile") or {}) if r.status_code == 200 else {}
check("2a. a signed-in viewer gets the profile", r.status_code == 200, r.status_code)
check("2b. the payload carries star, rasi and gothram",
      payload.get("star") == "Rohini" and payload.get("rasi") == "Vrishabha"
      and payload.get("gothram") == "Kashyapa", {k: payload.get(k) for k in ("star", "rasi", "gothram")})
check("2c. the payload carries no dosham", "dosham" not in payload, sorted(payload))
check("2d. the payload carries no birth_time or birth_place",
      "birth_time" not in payload and "birth_place" not in payload, sorted(payload))

# ── 3. the completeness meter stops counting fields no viewer sees ────────────
provided, total, missing = member_intel._profile_detail_counts(FULL)
check("3a. birth_time and birth_place are not counted as fields",
      "birth_time" not in missing and "birth_place" not in missing, missing)
astro = next((s for s in member_intel.PROFILE_SECTIONS if s["key"] == "horoscope"), None)
check("3b. the horoscope section lists only the four fields a member can act on",
      astro is not None and astro["fields"] == ["star", "rasi", "gothram", "dosham"],
      astro and astro["fields"])
insights = member_intel.verification_progress(dict(FULL))
horoscope = next((s for s in (insights.get("sections") or []) if s.get("key") == "horoscope"), {})
check("3c. a member who filled all four horoscope fields is not shown as incomplete",
      horoscope.get("total") == 4 and horoscope.get("provided") == 4, horoscope)
check("3d. the completeness meter's own total no longer includes them",
      "birth_time" not in (member_intel.profile_insights({}, dict(FULL), [])
                           .get("profile_details") or {}).get("missing_fields", []),
      (member_intel.profile_insights({}, dict(FULL), []).get("profile_details") or {}).get("missing_fields"))

# ── 4. the member keeps their own data: the owner-only route still returns it ──
r = client.get("/api/profile/%s" % OWNER, headers={"X-TSAP-Token": M.sign_token(OWNER)})
own = (r.json().get("profile") or {}) if r.status_code == 200 else {}
check("4a. the owner still sees their own birth time and place",
      own.get("birth_time") == "04:35 AM" and own.get("birth_place") == "Warangal",
      {k: own.get(k) for k in ("birth_time", "birth_place")})
check("4b. the owner still sees their own dosham", own.get("dosham") == "No", own.get("dosham"))

failed = [r for r in rows if not r["pass"]]
print({"count": len(rows), "pass": len(rows) - len(failed), "fail": failed})
assert not failed, failed
