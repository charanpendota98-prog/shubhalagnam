"""GET /api/astro/guna must not answer whether a member id exists.

The defect: the route took two member ids, 404'd when either was absent, and
answered 200 (or 400, when both existed but the genders were not opposite) when
both existed - with no session, no approved-profile visibility gate and no
limiter. A member id is MV plus six digits over a 900,000-value space, so a
caller holding one known id could walk the other half and learn from the reply
alone which ids exist, which are approved and who has a horoscope on file. A
rate limiter makes that walk slower and leaves the disclosure where it is.

What is asserted here is BYTES, not status codes. A test that only checks "a
restricted member is not 200" passes on a patch that returns a different 404
body for a restricted member than for an absent one, and the oracle survives.
So every refusal arm is compared by sha256 against the absent arm, from the same
caller, in the same partner position:

  * an id with no record at all            (the baseline)
  * an id that exists but is not approved
  * an id whose member blocked the caller
  * an approved, visible member of the same gender
  * the caller asking about two other members
  * the caller asking about themselves twice

Plus the two things the route is allowed to do: answer a signed-in member who
asks about themselves and one other member, and withhold the other member's
horoscope state when that member restricted birth details to named viewers.

Synthetic members only, isolated stores, member token header (CI pins
MEMBER_COOKIE_SESSIONS=0). No request here touches a real member id, on any
environment.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "prod")
os.environ.setdefault("TSAP_AUTH_SECRET", "g" * 64)
os.environ.setdefault("ADMIN_KEY", "a" * 32)
os.environ.setdefault("STAFF_KEY", "s" * 32)
os.environ.setdefault("TSAP_API_KEY", "k" * 32)
os.environ.setdefault("MEMBER_COOKIE_SESSIONS", "0")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("astro-guna-oracle")

import main as M  # noqa: E402
import astro as AST  # noqa: E402
import profile_grants as G  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

VIEWER = "SYNGA2001"       # the caller: an approved Bride
GROOM = "SYNGA2002"        # approved Groom with a horoscope document on file
STRANGER = "SYNGA2003"     # approved Groom who is not part of the pair
RESTRICTED = "SYNGA2004"   # approved Groom, birth details restricted per viewer
BLOCKED = "SYNGA2005"      # approved Groom who blocked the viewer
HIDDEN = "SYNGA2006"       # exists, never approved
SAME_GENDER = "SYNGA2007"  # approved Bride, visible to the viewer
ABSENT = "SYNGA9999"       # no record at all

rows = []


def check(name: str, ok: bool, detail: object = "") -> None:
    rows.append({"case": name, "pass": bool(ok), "detail": detail})


def show(raw: bytes, limit: int = 160) -> str:
    """A response body as text, for a readable failure line."""
    return raw.decode("utf-8", "replace")[:limit]


def member(tid, gender, phone, **extra):
    row = {"tsap_id": tid, "phone": phone, "phone_last4": phone[-4:],
           "full_name": "Synthetic %s" % tid, "gender": gender,
           "status": "approved", "is_approved": True, "is_active": True, "age": 28,
           "dob": "1997-06-12", "birth_time": "05:10", "birth_place": "Warangal",
           "star": "Rohini", "rasi": "Vrishabha", "gothram": "Kashyapa",
           "district": "Hanamkonda", "caste": "Kapu",
           "email": "%s@example.invalid" % tid.lower()}
    row.update(extra)
    return row


M.DB_USERS[:] = [
    member(VIEWER, "Bride", "0000000001"),
    member(GROOM, "Groom", "0000000002"),
    member(STRANGER, "Groom", "0000000003"),
    member(RESTRICTED, "Groom", "0000000004"),
    member(BLOCKED, "Groom", "0000000005"),
    member(HIDDEN, "Groom", "0000000006", status="pending", is_approved=False),
    member(SAME_GENDER, "Bride", "0000000007"),
]
assert M._persist_core_state()
M._reindex_users()

# Two members with a document on file, so a leak of the state is a visible
# difference and not a coincidence of two members who both have nothing.
assert AST.submit_jathakam(GROOM, "synthetic-groom.pdf", "pdf").get("success")
assert AST.submit_jathakam(RESTRICTED, "synthetic-restricted.pdf", "pdf").get("success")
assert AST.jathakam_status(GROOM)["state"] == "pending_review"
assert AST.jathakam_status(RESTRICTED)["state"] == "pending_review"

M.DB_BLOCKS[:] = [{"tsap_id": BLOCKED, "block_id": VIEWER, "owner": BLOCKED, "blocked": VIEWER,
                   "at": "2026-12-23T00:00:00+00:00"}]
G.set_setting(RESTRICTED, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
G.flush_views()

client = TestClient(M.app, raise_server_exceptions=False)
H = {tid: {"X-Tsap-Token": M.sign_token(tid)} for tid in
     (VIEWER, GROOM, STRANGER, RESTRICTED, BLOCKED, SAME_GENDER)}


def guna(caller: str, bride: str, groom: str):
    """One call, as `caller` ("" for anonymous), returning (status, bytes, sha256)."""
    r = client.get("/api/astro/guna?bride_id=%s&groom_id=%s" % (bride, groom),
                   headers=H.get(caller, {}))
    return r.status_code, r.content, hashlib.sha256(r.content).hexdigest()


# ── 1. auth comes before either id is read ───────────────────────────────────
anon_absent = guna("", VIEWER, ABSENT)
anon_visible = guna("", VIEWER, GROOM)
check("1a. an anonymous caller is refused", anon_visible[0] == 401, anon_visible[0])
check("1b. anonymous on an absent pair and anonymous on a visible pair are the same bytes",
      anon_absent[2] == anon_visible[2], {"absent": show(anon_absent[1]), "visible": show(anon_visible[1])})
check("1c. and the refusal says to sign in, which is about the caller",
      b"login" in anon_visible[1].lower() or "login" in anon_visible[1].decode("utf-8", "ignore").lower(),
      show(anon_visible[1]))

# ── 2. the oracle arms, one caller, one partner position ─────────────────────
baseline = guna(VIEWER, VIEWER, ABSENT)
check("2a. the baseline refusal is a 404", baseline[0] == 404, baseline[0])
check("2b. it does not name the id it refused", ABSENT.encode() not in baseline[1], show(baseline[1]))

arms = {
    "absent": guna(VIEWER, VIEWER, ABSENT),
    "not approved": guna(VIEWER, VIEWER, HIDDEN),
    "blocked by the member": guna(VIEWER, VIEWER, BLOCKED),
    "same gender": guna(VIEWER, VIEWER, SAME_GENDER),
    "caller twice": guna(VIEWER, VIEWER, VIEWER),
}
for label, arm in arms.items():
    check("2c. %s: same status as absent" % label, arm[0] == baseline[0], (arm[0], baseline[0]))
    check("2d. %s: same bytes as absent" % label, arm[2] == baseline[2],
          {"absent": show(baseline[1]), label: show(arm[1])})
    check("2e. %s: names no member and no reason" % label,
          HIDDEN.encode() not in arm[1] and BLOCKED.encode() not in arm[1]
          and SAME_GENDER.encode() not in arm[1] and b"block" not in arm[1].lower()
          and b"pending" not in arm[1].lower() and b"gender" not in arm[1].lower(),
          show(arm[1]))

# ── 3. a caller who is neither member learns nothing about either ────────────
stranger_absent = guna(STRANGER, VIEWER, ABSENT)
stranger_visible = guna(STRANGER, VIEWER, GROOM)
check("3a. a signed-in member asking about two other members is refused",
      stranger_visible[0] == baseline[0], stranger_visible[0])
check("3b. and that refusal is the absent refusal, byte for byte",
      stranger_visible[2] == stranger_absent[2] == baseline[2],
      {"stranger_absent": show(stranger_absent[1]), "stranger_visible": show(stranger_visible[1])})

# ── 4. the allowed read still answers ────────────────────────────────────────
ok = client.get("/api/astro/guna?bride_id=%s&groom_id=%s" % (VIEWER, GROOM), headers=H[VIEWER])
check("4a. the member asking about themselves and one other member is served",
      ok.status_code == 200, (ok.status_code, ok.text[:160]))
body = ok.json() if ok.status_code == 200 else {}
check("4b. it echoes the pair in bride/groom order",
      body.get("bride_id") == VIEWER and body.get("groom_id") == GROOM,
      (body.get("bride_id"), body.get("groom_id")))
check("4c. no 36-guna result is invented", body.get("available") is False
      and body.get("calculation_available") is False, body.get("available"))
swapped = client.get("/api/astro/guna?bride_id=%s&groom_id=%s" % (GROOM, VIEWER), headers=H[VIEWER])
check("4d. the argument order does not change the answer",
      swapped.status_code == 200 and swapped.json().get("bride_id") == VIEWER
      and swapped.json().get("evidence") == body.get("evidence"),
      (swapped.status_code, swapped.text[:160]))

# ── 5. a restricted member's horoscope state is a birth detail ───────────────
restricted = client.get("/api/astro/guna?bride_id=%s&groom_id=%s" % (VIEWER, RESTRICTED),
                        headers=H[VIEWER])
rbody = restricted.json() if restricted.status_code == 200 else {}
check("5a. the pair itself is still answered", restricted.status_code == 200,
      (restricted.status_code, restricted.text[:160]))
check("5b. the restricted member's real state does not appear",
      rbody.get("evidence", {}).get("groom") == "unavailable",
      rbody.get("evidence"))
check("5c. it is the generic absence, the same value a member with no document reports",
      rbody.get("evidence", {}).get("groom") == "unavailable"
      and AST.jathakam_status(RESTRICTED)["state"] == "pending_review",
      {"served": rbody.get("evidence"), "stored": AST.jathakam_status(RESTRICTED)["state"]})
check("5d. the other side of the same answer is unaffected",
      rbody.get("evidence", {}).get("bride") == "unavailable", rbody.get("evidence"))

G.grant(RESTRICTED, VIEWER, G.FIELD_BIRTH)
granted = client.get("/api/astro/guna?bride_id=%s&groom_id=%s" % (VIEWER, RESTRICTED),
                     headers=H[VIEWER]).json()
check("5e. with a live grant the state is served, so the gate is a grant gate and not a blank",
      granted.get("evidence", {}).get("groom") == "pending_review", granted.get("evidence"))
G.revoke(RESTRICTED, VIEWER, G.FIELD_BIRTH)
G.flush_views()

# ── 6. the sibling astro routes answer the same way for the same reason ──────
# These two routes are public for an approved profile on purpose, so the three
# refusal arms are: no record, a record that is not approved, and an approved
# member whose record this signed-in viewer may not see because of a block. The
# last one used to answer "Active approved profile not found" while a missing id
# answered "Profile dorakaledu" - two bodies, one status, so a caller learned
# which of the two it had.
for path in ("/api/astro/chart/%s", "/api/astro/dosha/%s"):
    absent = client.get(path % ABSENT)
    hidden = client.get(path % HIDDEN)
    blocked = client.get(path % BLOCKED, headers=H[VIEWER])
    digests = {hashlib.sha256(r.content).hexdigest() for r in (absent, hidden, blocked)}
    check("6a. %s: absent, not approved and blocked are one answer" % path,
          absent.status_code == hidden.status_code == blocked.status_code == 404
          and len(digests) == 1,
          {"absent": show(absent.content), "hidden": show(hidden.content),
           "blocked": show(blocked.content)})
    check("6b. %s: the refusal never says blocked" % path, b"block" not in blocked.content.lower(),
          show(blocked.content))
    # Signed out, an approved profile is one of the arms above and must answer exactly
    # like an id that does not exist. A signed-in member still gets the placeholder, so
    # the narrowing took nothing from a caller who has a session.
    signed_out_approved = client.get(path % SAME_GENDER)
    check("6c. %s: signed out, an approved profile is the absent refusal too" % path,
          signed_out_approved.status_code == 404
          and hashlib.sha256(signed_out_approved.content).hexdigest()
          == hashlib.sha256(absent.content).hexdigest(),
          {"approved": show(signed_out_approved.content), "absent": show(absent.content)})
    signed_in = client.get(path % SAME_GENDER, headers=H[VIEWER])
    check("6d. %s: a signed-in member still reads an approved profile's evidence" % path,
          signed_in.status_code == 200, (signed_in.status_code, show(signed_in.content)))

failed = [r for r in rows if not r["pass"]]
print(json.dumps({"count": len(rows), "pass": len(rows) - len(failed), "fail": failed}, indent=1))
assert not failed, failed

# THE COUNT IS A FLOOR, NOT AN EQUALITY, AND IT IS HERE BECAUSE THIS FILE IS THE
# SECURITY ORACLE FOR THE ASTRO ENDPOINTS. Without it a future edit could delete half
# these cases and every CI check would stay green - the runner only fails a script that
# exits non-zero, prints nothing, or reports zero tests, and a file reporting
# {"pass": 7, "fail": []} satisfies all three. The floor stops the coverage getting
# weaker; it does not stop it getting stronger, which is why it is `<` and not `!=`.
# Adding cases needs no change here. Removing them does, deliberately.
MIN_CASES = 37
assert len(rows) >= MIN_CASES, (
    "the astro oracle ran %d cases, below the floor of %d: cases have been removed, and this file "
    "is the only thing checking that an anonymous caller cannot use guna, chart or dosha to learn "
    "who exists" % (len(rows), MIN_CASES))
