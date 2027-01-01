"""Gothram is public where the field is public and withheld where the member withheld it.

/api/gothram/check answered same/different for any two approved profiles with no session,
whatever either member had chosen. Gothram is public under a member's default mode, so that
is right by default - but under per-viewer it is withheld, and /api/search withholds star,
rasi and gothram for the same member under the same mode. A same/different bit derived from
a withheld field is a disclosure of that field, one bit at a time, and it was reachable
with no session at all.

What this file pins, in both directions, because a refusal that also breaks the public case
is not a fix:
  * a default-mode pair is answered with no session at all;
  * a per-viewer pair is refused, and the refusal is the one the route already returns for
    an id that is not public, byte for byte;
  * signed in without a grant is refused, with a live grant is answered.

Fixtures only, isolated store, no real member id.
"""
from __future__ import annotations

import json
import os
import sys

BACKEND = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BACKEND)
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "prod")
os.environ.setdefault("TSAP_AUTH_SECRET", "h" * 64)
os.environ.setdefault("ADMIN_KEY", "a" * 32)
os.environ.setdefault("STAFF_KEY", "s" * 32)
os.environ.setdefault("TSAP_API_KEY", "k" * 32)
os.environ.setdefault("MEMBER_COOKIE_SESSIONS", "0")
os.environ.setdefault("OTP_DEV_MODE", "true")
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("gothram-visibility")

import main as M  # noqa: E402
import profile_grants as G  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

OWNER, VIEWER, ABSENT = "GOTH0000001", "GOTH0000002", "GOTH9999999"
SHARED = "ZQSHAREDGOTHRAM"

rows = []


def check(name, ok, detail=""):
    rows.append({"case": name, "pass": bool(ok), "detail": detail})


def member(tid, gender, gothram, **extra):
    row = {"tsap_id": tid, "phone": "000000" + tid[-4:], "full_name": "Gothram %s" % tid,
           "gender": gender, "status": "approved", "is_approved": True, "is_active": True,
           "age": 33, "gothram": gothram, "star": "Rohini", "rasi": "Vrishabha",
           "dob": "1992-05-05", "district": "Hanamkonda", "state": "TS", "caste": "Kapu",
           "email": "%s@example.invalid" % tid.lower()}
    row.update(extra)
    return row


M.DB_USERS[:] = [member(OWNER, "Bride", SHARED), member(VIEWER, "Groom", SHARED)]
M._persist_core_state()
M._reindex_users()
client = TestClient(M.app, raise_server_exceptions=False)
VIEWER_H = {"X-Tsap-Token": M.sign_token(VIEWER)}
URL = "/api/gothram/check?a=%s&b=%s" % (OWNER, VIEWER)
ABSENT_URL = "/api/gothram/check?a=%s&b=%s" % (OWNER, ABSENT)

# ── 1. the public case still works, with no session ─────────────────────────────
G.set_setting(OWNER, G.FIELD_BIRTH, G.MODE_PUBLIC)
G.flush_views()
r = client.get(URL)
check("1a. a default-mode pair is answered with no session",
      r.status_code == 200 and r.json().get("same") is True, (r.status_code, r.text[:160]))
check("1b. and it never prints the gothram itself", SHARED not in r.text, r.text[:160])

# ── 2. a withheld field is refused, indistinguishably ───────────────────────────
G.set_setting(OWNER, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
G.flush_views()
restricted = client.get(URL)
not_public = client.get(ABSENT_URL)
check("2a. a withheld gothram is refused", restricted.status_code == 404,
      (restricted.status_code, restricted.text[:160]))
check("2b. the refusal is the route's own, byte for byte",
      restricted.content == not_public.content,
      {"restricted": restricted.content.decode("utf-8", "replace")[:120],
       "unknown": not_public.content.decode("utf-8", "replace")[:120]})
check("2c. and it never says which reason applied",
      b"block" not in restricted.content.lower() and SHARED.encode() not in restricted.content,
      restricted.content.decode("utf-8", "replace")[:160])

# ── 3. signed in: refused without a grant, answered with one ────────────────────
r = client.get(URL, headers=VIEWER_H)
check("3a. signed in without a grant is still refused", r.status_code == 404,
      (r.status_code, r.text[:160]))
G.grant(OWNER, VIEWER, G.FIELD_BIRTH)
G.flush_views()
r = client.get(URL, headers=VIEWER_H)
check("3b. a named viewer with a live grant is answered",
      r.status_code == 200 and r.json().get("same") is True, (r.status_code, r.text[:160]))
G.revoke(OWNER, VIEWER, G.FIELD_BIRTH)
G.flush_views()

# ── 4. the member who restricted it is answered on their own record ─────────────
r = client.get(URL, headers={"X-Tsap-Token": M.sign_token(OWNER)})
check("4. the member who restricted it still gets their own comparison",
      r.status_code == 200 and r.json().get("same") is True, (r.status_code, r.text[:160]))

failed = [r for r in rows if not r["pass"]]
print(json.dumps({"cases": len(rows), "pass": len(rows) - len(failed), "fail": failed},
                 indent=1, ensure_ascii=False))
assert not failed, failed
