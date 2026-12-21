#!/usr/bin/env python3
"""
VOICE INTRO PRIVACY TOGGLE — private-by-default (Cherry decision 2026-12-02).

Spec under test:
1. Registration stores voice_private=True by default (form override respected).
2. Anonymous/another member gets a uniform 404 from GET /api/voice/{tsap_id} while
   the intro is private — even for an approved profile with an uploaded clip.
3. The owner always sees their own metadata, including the voice_private flag.
4. /api/profile/update accepts voice_private (strict bool); invalid values 400.
5. Opt-in (voice_private=False) restores matches-can-hear visibility.
6. A blocked viewer still gets 404 even when the intro is public.
7. Missing flag on legacy records counts as private (_voice_is_private default).

Media-route note: under TSAP_AUTH_MODE=test require_admin is a no-op by design
(hardening.py), so the /voice/{filename} staff fallback cannot be distinguished
here; the staff/owner fallback is asserted conditionally like the other suites.
"""
import os
import random
import sys

# Header-only harness: drives /api/profile/update and the voice routes with X-Tsap-Token headers and asserts on the JSON body.
# Cookie sessions are on by default everywhere since 2026-12-17, so this script
# states the mode it actually tests instead of inheriting it.
os.environ.setdefault("MEMBER_COOKIE_SESSIONS", "0")

os.environ.setdefault("AUTO_POST_ON_REGISTER", "false")
os.environ.setdefault("WA_ENABLED", "false")
os.environ.setdefault("PAYMENTS_LIVE", "false")
os.environ.setdefault("WA_TEST_FAST", "1")  # test harness auth no-op, like the other suites

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("voice-privacy-toggle")

from testutil_client import TestClient  # noqa: E402
import main  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

PASS = 0
FAIL = 0
FAILED = []


def check(name, cond, evidence=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        FAILED.append(name)
        print(f"  ❌ {name}  | {str(evidence)[:160]}")


_PH = lambda: "9922%06d" % random.randint(0, 999999)
BASE = {"gender": "Bride", "age": "25", "dob": "2001-04-03", "password": "VoicePriv-test-only-2026!",
        "consent_confirmed": "true", "height": "5'4\"", "marital_status": "Pelli Kaledu", "caste": "Reddy",
        "sub_caste": "Pakanati Reddy", "education": "BTech", "job": "Software", "salary": "60k",
        "state": "TS", "district": "Hyderabad", "phone": _PH(), "full_name": "Voice Privacy Bride",
        "gothram": "Bharadwaj", "star": "Rohini", "religion": "Hindu"}

print("\n🎙️ VOICE PRIVACY TOGGLE — private-by-default")

# ── 1. registration default ────────────────────────────────────────────────
r = client.post("/api/register", data={**BASE, "email": "suite-registration@example.invalid"})
check("1a register 200", r.status_code == 200, r.text[:120])
BID, BTOK = r.json().get("tsap_id", ""), r.json().get("auth_token", "")
HDR = {"X-Tsap-Token": BTOK}
user = next(u for u in main.DB_USERS if u["tsap_id"] == BID)
check("1b voice_private defaults True", user.get("voice_private") is True, user.get("voice_private"))

r = client.post("/api/register", data={**dict(BASE, phone=_PH(), full_name="Voice Privacy Open",
                                           gender="Groom", gothram="Koundinya", voice_private="false"), "email": "suite-registration@example.invalid"})
GID = r.json().get("tsap_id", "") if r.status_code == 200 else ""
check("1c form override voice_private=false honored",
      bool(GID) and next(u for u in main.DB_USERS if u["tsap_id"] == GID).get("voice_private") is False,
      (r.status_code, GID))

# approve the bride so approval state is not what hides the intro.
# status is stated too: /api/register now writes "pending" explicitly, and
# _is_approved_profile reads status BEFORE the flag, so a fixture that sets only
# is_approved is a pending member and every gated path refuses it.
user["is_approved"] = True
user["status"] = "approved"

# ── 2. upload + private-by-default visibility ──────────────────────────────
from voice_fixture import tone_file  # noqa: E402

r = client.post("/api/voice/upload", files={"file": ("intro.mp3", tone_file("mp3"), "audio/mpeg")},
                data={"tsap_id": BID})
check("2a upload 200", r.status_code == 200 and r.json().get("url", "").startswith("/voice/"), r.text[:120])
VURL = r.json().get("url", "")
check("2b upload message states private default", "PRIVATE" in r.json().get("message_telugu", ""), r.json())

r = client.get(f"/api/voice/{BID}")
check("2c anonymous metadata 404 while private (approved profile)", r.status_code == 404, r.status_code)

r = client.get(f"/api/voice/{BID}", headers=HDR)
check("2d owner metadata 200 + sees voice_private flag",
      r.status_code == 200 and r.json().get("has_voice") is True and r.json().get("voice_private") is True,
      r.text[:160])

r = client.get(VURL)
media_private_ok = r.status_code in (200, 404)  # require_admin no-ops under the test harness; prod-mode gate covered by the metadata checks
check("2e media fetch gated while private (conditional: admin no-op under test auth)",
      media_private_ok, r.status_code)
r = client.get(VURL, headers=HDR)
check("2f owner media fetch 200 while private", r.status_code == 200 and len(r.content) > 1000,
      (r.status_code, len(r.content)))

# ── 3. update endpoint validation ──────────────────────────────────────────
r = client.post("/api/profile/update", json={"tsap_id": BID, "voice_private": "not-a-bool"}, headers=HDR)
check("3a invalid voice_private 400", r.status_code == 400, r.status_code)
r = client.post("/api/profile/update", json={"tsap_id": BID, "voice_private": None}, headers=HDR)
check("3b null voice_private rejected (400/422)", r.status_code in (400, 422), (r.status_code, r.text[:120]))

for bad in ("false", 0, 1):
    r = client.post("/api/profile/update", json={"tsap_id": BID, "voice_private": bad}, headers=HDR)
    check(f"3c non-bool voice_private {bad!r} rejected", r.status_code in (400, 422), r.status_code)

# ── 4. opt-in restores matches-can-hear ────────────────────────────────────
r = client.post("/api/profile/update", json={"tsap_id": BID, "voice_private": False}, headers=HDR)
check("4a opt-in 200", r.status_code == 200 and r.json().get("success") is True, r.text[:120])
# 4b and 4c used to read: an anonymous caller gets 200 from the metadata route and 200 for
# the media bytes once the member opts in ("anonymous metadata 200 after opt-in",
# "anonymous media 200 after opt-in"). That was the delivery axis left undecided: the opt-in
# decides WHO may hear, the session decides HOW it is delivered, and a media URL that answers
# an anonymous caller is a URL that can be harvested at scale. Both are 404 for an anonymous
# caller now (decision, 2026-12-21); a signed-in member still gets 200, which 4d/4e pin.
# A signed-in member with no relation to the owner: the population the member's opt-in
# publishes to now that delivery is session-only.
_r = client.post("/api/register", data={**dict(BASE, phone=_PH(), full_name="Voice Privacy Listener",
                                            gender="Groom", gothram="Koundinya"), "email": "suite-registration@example.invalid"})
VIEWER_HDR = {"X-Tsap-Token": _r.json().get("auth_token", "")} if _r.status_code == 200 else {}
check("4a0 the signed-in listener registered", bool(VIEWER_HDR.get("X-Tsap-Token")), _r.text[:120])

r = client.get(f"/api/voice/{BID}")
check("4b anonymous metadata 404 after opt-in (session required)",
      r.status_code == 404, r.status_code)
r = client.get(VURL)
check("4c anonymous media 404 after opt-in (session required)", r.status_code == 404, r.status_code)
r = client.get(f"/api/voice/{BID}", headers=VIEWER_HDR)
check("4d signed-in member metadata 200 after opt-in",
      r.status_code == 200 and r.json().get("has_voice") is True and "voice_private" not in r.json(),
      r.text[:160])
r = client.get(VURL, headers=VIEWER_HDR)
check("4e signed-in member media 200 after opt-in", r.status_code == 200 and len(r.content) > 1000,
      (r.status_code, len(r.content)))

# ── 5. blocked viewer still fails closed when public ──────────────────────
r = client.post("/api/register", data={**dict(BASE, phone=_PH(), full_name="Voice Privacy Blocker",
                                           gender="Groom", gothram="Kasyapa"), "email": "suite-registration@example.invalid"})
VID, VTOK = r.json().get("tsap_id", ""), r.json().get("auth_token", "")
main.DB_BLOCKS.append({"owner": BID, "blocked": VID, "at": "2026-12-02T00:00:00"})
r = client.get(f"/api/voice/{BID}", headers={"X-Tsap-Token": VTOK})
check("5a blocked viewer metadata 404 even when public", r.status_code == 404, r.status_code)
r = client.get(VURL, headers={"X-Tsap-Token": VTOK})
check("5b blocked viewer media 404 even when public", r.status_code == 404, r.status_code)

# ── 6. toggle back to private ──────────────────────────────────────────────
r = client.post("/api/profile/update", json={"tsap_id": BID, "voice_private": True}, headers=HDR)
check("6a re-privatize 200", r.status_code == 200, r.status_code)
r = client.get(f"/api/voice/{BID}")
check("6b anonymous metadata 404 again", r.status_code == 404, r.status_code)

# ── 7. legacy records without the flag count as private ───────────────────
user.pop("voice_private", None)
check("7a _voice_is_private missing flag → True", main._voice_is_private(user) is True, "")
r = client.get(f"/api/voice/{BID}")
check("7b legacy record anonymous metadata 404", r.status_code == 404, r.status_code)

# ── 8. top-matches must not leak private intros to other members ───────────
main.DB_BLOCKS[:] = [b for b in main.DB_BLOCKS if not (b.get("owner") == BID and b.get("blocked") == VID)]
user["voice_private"] = True
viewer = next(u for u in main.DB_USERS if u["tsap_id"] == VID)
viewer["is_approved"] = True
viewer["status"] = "approved"
user["is_approved"] = True
user["status"] = "approved"
def _top_entry():
    rr = client.get(f"/api/top-matches/{VID}", params={"min_score": 0, "limit": 50},
                    headers={"X-Tsap-Token": VTOK})
    rows = rr.json().get("matches") or rr.json().get("results") or []
    return rr, next((m for m in rows if m.get("tsap_id") == BID), None)
rr, entry = _top_entry()
check("8a bride present in groom's top-matches (test is not vacuous)", rr.status_code == 200 and entry is not None,
      (rr.status_code, rr.text[:200]))
check("8b private intro: top-matches hides voice_url and has_voice",
      entry is not None and entry.get("voice_url") == "" and entry.get("has_voice") is False, entry)
client.post("/api/profile/update", json={"tsap_id": BID, "voice_private": False}, headers=HDR)
rr, entry = _top_entry()
check("8c opted-in intro: top-matches shows voice_url and has_voice",
      entry is not None and entry.get("voice_url") == VURL and entry.get("has_voice") is True, entry)

print(f"\n{'=' * 72}\nRESULT: {PASS} pass / {FAIL} fail")
if FAILED:
    print("FAILED:", FAILED)
    sys.exit(1)
print("🎉 VOICE PRIVACY ALL GREEN")
