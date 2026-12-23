"""A restricted birth field must not be quoted by the prose beside it.

The defect: POST /api/matches/compare-profiles gated the structured fields and left the
note beside them reading "Profiles list different birth star (optional) values: A and B",
in both languages. The note was built by topmatch.score_match_v2 from the raw record, so
the same sentence reached /api/matches/{viewer_id}/insights/{profile_id} and
/api/search/{tsap_id} through the same builder. Fixing three routes would be three
chances to miss the fourth caller, so the builder asks the question itself.

What this file proves, on fixtures with one sentinel value per field per member:
  1. no restricted sentinel appears in the WHOLE body of any member-id route - not the
     fields anyone expects, every byte, both locales (the sweep at the end);
  2. a withheld field reads as a row that says it is not listed, in both languages;
  3. that row is byte-identical to the row a member who never set the field produces, so
     the note cannot be used to tell "restricted" from "not set";
  4. the owner and a named viewer with a live grant still see the real value;
  5. /api/gothram/check answers where the field is public and refuses where the member
     withheld it, with the refusal it already returns for a profile that is not public.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

BACKEND = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BACKEND)
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "prod")
os.environ.setdefault("TSAP_AUTH_SECRET", "b" * 64)
os.environ.setdefault("ADMIN_KEY", "a" * 32)
os.environ.setdefault("STAFF_KEY", "s" * 32)
os.environ.setdefault("TSAP_API_KEY", "k" * 32)
os.environ.setdefault("MEMBER_COOKIE_SESSIONS", "0")
os.environ.setdefault("OTP_DEV_MODE", "true")
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("birth-grant-prose")

import main as M  # noqa: E402
import profile_grants as G  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

OWNER, VIEWER = "BPROSE0001", "BPROSE0002"
OWNER_VALUES = {"star": "ZQOWNERSTAR9", "rasi": "ZQOWNERRASI9", "gothram": "ZQOWNERGOTHRAM9"}
VIEWER_VALUES = {"star": "ZQVIEWERSTAR7", "rasi": "ZQVIEWERRASI7", "gothram": "ZQVIEWERGOTHRAM7"}

rows = []


def check(name, ok, detail=""):
    rows.append({"case": name, "pass": bool(ok), "detail": detail})


def member(tid, gender, values, **extra):
    row = {"tsap_id": tid, "phone": "000000" + tid[-4:], "full_name": "Prose %s" % tid,
           "gender": gender, "status": "approved", "is_approved": True, "is_active": True,
           "age": 33, "district": "Hanamkonda", "state": "TS", "caste": "Kapu",
           "dob": "1992-05-05", "birth_time": "05:45", "birth_place": "Warangal",
           "photo_status": "approved", "photo_private": False, "privacy_mode": "public",
           "email": "%s@example.invalid" % tid.lower()}
    row.update(values)
    row.update(extra)
    return row


M.DB_USERS[:] = [member(OWNER, "Bride", OWNER_VALUES), member(VIEWER, "Groom", VIEWER_VALUES)]
M._persist_core_state()
M._reindex_users()
client = TestClient(M.app, raise_server_exceptions=False)
VIEWER_H = {"X-Tsap-Token": M.sign_token(VIEWER)}
OWNER_H = {"X-Tsap-Token": M.sign_token(OWNER)}


def leaks(content: bytes):
    text = content.decode("utf-8", "replace")
    return sorted(name for name, value in OWNER_VALUES.items() if value in text)


THREE = [
    ("POST", "/api/matches/compare-profiles", {"profile_ids": [OWNER, VIEWER]}),
    ("GET", "/api/matches/%s/insights/%s" % (VIEWER, OWNER), None),
    ("GET", "/api/search/%s" % OWNER, None),
]


def call(method, url, headers, body=None):
    if method == "POST":
        return client.post(url, headers=headers, json=body or {})
    return client.get(url, headers=headers)


# ── 1. restricted, no grant: no sentinel anywhere in the three bodies ────────────
G.set_setting(OWNER, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
G.flush_views()
for method, url, body in THREE:
    r = call(method, url, VIEWER_H, body)
    found = leaks(r.content)
    check("1. %s %s: no restricted sentinel in the whole body" % (method, url),
          r.status_code in (200, 404) and not found,
          {"status": r.status_code, "leaked": found,
           "excerpt": r.content.decode("utf-8", "replace")[:200]})

# ── 2. the withheld row says so, in both languages ───────────────────────────────
r = client.post("/api/matches/compare-profiles", headers=VIEWER_H,
                json={"profile_ids": [OWNER, VIEWER]})
star_rows = [row for row in (r.json().get("comparisons", {}).get(OWNER) or {}).get("field_checks", [])
             if row.get("key") == "star"]
check("2a. the withheld star is a row, not a silent gap", len(star_rows) == 1, star_rows)
check("2b. it is marked not_listed", bool(star_rows) and star_rows[0].get("status") == "not_listed",
      star_rows[0] if star_rows else None)
check("2c. English wording says the field is not listed",
      bool(star_rows) and "not listed" in str(star_rows[0].get("note", "")), star_rows)
check("2d. Telugu wording is Telugu, not a transliteration",
      bool(star_rows) and any("\u0c00" <= ch <= "\u0c7f" for ch in str(star_rows[0].get("note_te", ""))),
      star_rows[0].get("note_te") if star_rows else None)
withheld_row = star_rows[0] if star_rows else {}

# ── 3. restricted and never-set must be the same row ─────────────────────────────
G.set_setting(OWNER, G.FIELD_BIRTH, G.MODE_PUBLIC)
G.flush_views()
M.DB_USERS[0]["star"] = ""
M._reindex_users()
r = client.post("/api/matches/compare-profiles", headers=VIEWER_H,
                json={"profile_ids": [OWNER, VIEWER]})
unset_rows = [row for row in (r.json().get("comparisons", {}).get(OWNER) or {}).get("field_checks", [])
              if row.get("key") == "star"]
check("3. a withheld star and a star that was never set are the same row, byte for byte",
      bool(unset_rows) and unset_rows[0] == withheld_row,
      {"withheld": withheld_row, "never_set": unset_rows[0] if unset_rows else None})
M.DB_USERS[0]["star"] = OWNER_VALUES["star"]
M._reindex_users()

# ── 4. the positive direction: the owner, and a named viewer with a grant ────────
r = client.post("/api/matches/compare-profiles", headers=VIEWER_H,
                json={"profile_ids": [OWNER, VIEWER]})
check("4a. a public member's star is compared normally",
      OWNER_VALUES["star"] in r.text, r.text[:200])
G.set_setting(OWNER, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
G.grant(OWNER, VIEWER, G.FIELD_BIRTH)
G.flush_views()
r = client.post("/api/matches/compare-profiles", headers=VIEWER_H,
                json={"profile_ids": [OWNER, VIEWER]})
check("4b. a named viewer with a live grant sees the value again", OWNER_VALUES["star"] in r.text,
      r.text[:200])
r = client.post("/api/matches/compare-profiles", headers=OWNER_H,
                json={"profile_ids": [OWNER, VIEWER]})
check("4c. the owner sees their own value in their own comparison", OWNER_VALUES["star"] in r.text,
      r.text[:200])
G.revoke(OWNER, VIEWER, G.FIELD_BIRTH)
G.flush_views()

# ── 5. gothram: public where the field is public, refused where it was withheld ──
SAME = "ZQGOTHRAMSHARED"
M.DB_USERS[0]["gothram"] = SAME
M.DB_USERS[1]["gothram"] = SAME
M._reindex_users()
G.set_setting(OWNER, G.FIELD_BIRTH, G.MODE_PUBLIC)
G.flush_views()
r = client.get("/api/gothram/check?a=%s&b=%s" % (OWNER, VIEWER))
check("5a. a public-mode pair is answered with no session at all",
      r.status_code == 200 and r.json().get("same") is True, (r.status_code, r.text[:160]))
G.set_setting(OWNER, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
G.flush_views()
restricted = client.get("/api/gothram/check?a=%s&b=%s" % (OWNER, VIEWER))
not_public = client.get("/api/gothram/check?a=%s&b=%s" % (OWNER, "BPROSE9999"))
check("5b. a withheld gothram is refused", restricted.status_code == 404,
      (restricted.status_code, restricted.text[:160]))
check("5c. and the refusal is the one the route already gives, byte for byte",
      restricted.content == not_public.content,
      {"restricted": restricted.content[:120], "unknown": not_public.content[:120]})
r = client.get("/api/gothram/check?a=%s&b=%s" % (OWNER, VIEWER), headers=VIEWER_H)
check("5d. signed in, still refused without a grant", r.status_code == 404, r.status_code)
G.grant(OWNER, VIEWER, G.FIELD_BIRTH)
G.flush_views()
r = client.get("/api/gothram/check?a=%s&b=%s" % (OWNER, VIEWER), headers=VIEWER_H)
check("5e. with a live grant the comparison is answered", r.status_code == 200
      and r.json().get("same") is True, (r.status_code, r.text[:160]))
G.revoke(OWNER, VIEWER, G.FIELD_BIRTH)
G.flush_views()

# ── 6. the general form: every member-id route, every body, every sentinel ───────
sys.path.insert(0, os.path.join(BACKEND, "scripts"))
import member_endpoint_inventory as inv  # noqa: E402

G.set_setting(OWNER, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
G.flush_views()
probed = 0
carried = []
for row in inv.enumerate_routes():
    if row["path"] in inv.BODY_ALLOWLIST:
        continue
    for method in row["methods"]:
        if method not in ("GET", "POST"):
            continue
        path = row["path"]
        for param in row["member_params"]:
            path = path.replace("{%s}" % param, OWNER)
        while "{" in path:
            start = path.index("{")
            end = path.index("}", start)
            path = path[:start] + VIEWER + path[end + 1:]
        probed += 1
        try:
            r = call(method, path, VIEWER_H,
                     {key: OWNER for key in ("tsap_id", "member_id", "profile_id", "user_id", "owner")})
        except Exception as exc:
            carried.append("%s %s raised %s" % (method, row["path"], str(exc)[:60]))
            continue
        found = leaks(r.content)
        if found:
            carried.append("%s %s (%s) carried %s" % (method, row["path"], r.status_code, found))
check("6. no member-id route carries a restricted birth sentinel anywhere in its body",
      not carried and probed > 100, {"probed": probed, "carried": carried})

failed = [r for r in rows if not r["pass"]]
print(json.dumps({"cases": len(rows), "pass": len(rows) - len(failed), "probed_routes": probed,
                  "fail": failed}, indent=1, ensure_ascii=False))
assert len(rows) >= 12, "the case floor moved: %d" % len(rows)
assert not failed, failed
