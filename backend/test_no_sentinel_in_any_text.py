"""No restricted member value may appear in ANY text a viewer receives.

A member can keep her birth details to people she chooses (``profile_grants``
``per_viewer``). The structured profile object was gated correctly on every surface;
the PROSE beside it was built by ``topmatch.score_match_v2`` from the stored record, so
the same value was quoted back to every signed-in member in a sentence such as
"Profiles list different birth star (optional) values: <viewer star> and <owner star>".

These routes were LEAKING on main before this test's fix, each proved by a distinct
sentinel value per member (2026-12-22):

  * GET  /api/search/{tsap_id}                      differences[], differences_te[]
  * GET  /api/search                                each result's differences[]
  * GET  /api/matches/{tsap_id}                     observations[], differences[]
  * GET  /api/top-matches/{tsap_id}                 observations[], differences[]
  * GET  /api/matches/compatibility-radar/{a}/{b}   differences[]
  * GET  /api/matches/{id}/insights/{id}            different[] and breakdown[].note
  * POST /api/matches/compare-profiles              field_checks[].note

Those entries were pinned as KNOWN LEAK while the compare route was fixed first. They
are ordinary absent-assertions now, with this header as the record that they were once
present: a regression fails by naming the route and the field, and names a route that
has been fixed once before.

Two states are checked for every route:
  1. the member is restricted and this viewer has no grant: the value must not appear
     anywhere in the response, and the field must read as WITHHELD (not as a field the
     member never filled in), in English or real Telugu;
  2. the member grants this viewer: the value must come back, so the fix cannot be
     "hide everything" - and a member who was never restricted is unchanged in both.

Synthetic members only, in an isolated temp store. Nothing here reads or writes a real
member record.

Run: pytest test_no_sentinel_in_any_text.py -q
"""
from pathlib import Path
import os
import secrets
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_storage import isolate_test_stores

isolate_test_stores("no-sentinel-in-any-text")
os.environ.update(TSAP_AUTH_MODE="prod", TSAP_AUTH_SECRET=secrets.token_hex(32), APP_ENV="production",
                  ADMIN_KEY=secrets.token_hex(32), STAFF_KEY=secrets.token_hex(32),
                  TSAP_API_KEY=secrets.token_hex(32))

import pytest
from fastapi.testclient import TestClient

import main as M
import profile_grants as G

OWNER, VIEWER, THIRD = "SYNS9001", "SYNS9002", "SYNS9003"

# One distinct value per member per gated key. A value is a sentinel when it belongs to
# exactly one member, so finding it in a response says whose it was and which field.
OWNER_VALUES = {
    "star": "ZQOWNERSTAR01",
    "rasi": "ZQOWNERRASI01",
    "gothram": "ZQOWNERGOTHRAM01",
    "dosham": "ZQOWNERDOSHAM01",
    "dob": "1994-03-17",
    "birth_time": "ZQOWNERBIRTHTIME01",
    "birth_place": "ZQOWNERBIRTHPLACE01",
}
VIEWER_VALUES = {
    "star": "ZQVIEWERSTAR02",
    "rasi": "ZQVIEWERRASI02",
    "gothram": "ZQVIEWERGOTHRAM02",
    "dosham": "ZQVIEWERDOSHAM02",
    "dob": "1990-11-02",
}
THIRD_VALUES = {
    "star": "ZQTHIRDSTAR03",
    "rasi": "ZQTHIRDRASI03",
    "gothram": "ZQTHIRDGOTHRAM03",
    "dosham": "ZQTHIRDDOSHAM03",
    "dob": "1992-06-08",
}

# The site's own wording for this choice ("Only people I choose"), reused in the prose.
WITHHELD_MARKERS = ("shares it only with people they choose",
                    "ఎంచుకున్న వారికి మాత్రమే పంచుకుంటారు")


def _member(tsap_id, gender, values, **extra):
    row = {
        "tsap_id": tsap_id,
        "phone": "90000" + tsap_id[-4:],
        "email": tsap_id.lower() + "@example.invalid",
        "full_name": "Synthetic " + tsap_id,
        "gender": gender,
        "profile_for": "Bride" if gender == "Bride" else "Groom",
        "status": "approved",
        "is_approved": True,
        "is_active": True,
        "is_banned": False,
        "age": 31,
        "caste": "TestCaste",
        "sub_caste": "TestSubCaste",
        "district": "Warangal",
        "state": "Telangana",
        "education": "B.Tech",
        "job": "Engineer",
        "company": "TestCo",
        "salary": "8-10 Lakhs / year",
        "height": "5'6\"",
        "marital_status": "Never married",
        "religion": "Hindu",
        "mother_tongue": "Telugu",
        "family_type": "Nuclear",
        "created_at": "2026-12-01T10:00:00+05:30",
    }
    row.update(values)
    row.update(extra)
    return row


M.DB_USERS[:] = [
    _member(OWNER, "Bride", OWNER_VALUES),
    _member(VIEWER, "Groom", VIEWER_VALUES),
    _member(THIRD, "Groom", THIRD_VALUES),
]

client = TestClient(M.app, raise_server_exceptions=False)
TOKEN = {"viewer": {"X-TSAP-Token": M.sign_token(VIEWER)},
         "third": {"X-TSAP-Token": M.sign_token(THIRD)},
         "owner": {"X-TSAP-Token": M.sign_token(OWNER)}}

# name, method, path, headers, json body, whether the route quotes the owner in prose
ROUTES = [
    ("search one profile", "GET", "/api/search/" + OWNER, TOKEN["viewer"], None, True),
    ("search one profile, another member", "GET", "/api/search/" + OWNER, TOKEN["third"], None, True),
    ("search list", "GET", "/api/search?limit=30", TOKEN["viewer"], None, True),
    ("matches list", "GET", "/api/matches/" + VIEWER, TOKEN["viewer"], None, True),
    ("top matches", "GET", "/api/top-matches/" + VIEWER, TOKEN["viewer"], None, True),
    ("compatibility radar", "GET", "/api/matches/compatibility-radar/%s/%s" % (VIEWER, OWNER),
     TOKEN["viewer"], None, True),
    ("profile insights", "GET", "/api/matches/%s/insights/%s" % (VIEWER, OWNER),
     TOKEN["viewer"], None, True),
    ("compare profiles", "POST", "/api/matches/compare-profiles", TOKEN["viewer"],
     {"profile_ids": [OWNER, THIRD]}, True),
    ("legacy pair score", "GET", "/api/match/score?a=%s&b=%s" % (VIEWER, OWNER), TOKEN["viewer"], None, True),
    ("insights for an unrestricted member", "GET", "/api/matches/%s/insights/%s" % (VIEWER, THIRD),
     TOKEN["viewer"], None, True),
    ("similar profiles", "GET", "/api/profiles/%s/similar" % OWNER, TOKEN["viewer"], None, False),
    ("assistant briefing", "GET", "/api/assistant/briefing/" + VIEWER, TOKEN["viewer"], None, False),
    ("home teasers", "GET", "/api/home/teasers", None, None, False),
]


def _strings(value, out=None):
    """Every string in a decoded JSON body, at any depth, including dict keys."""
    out = [] if out is None else out
    if isinstance(value, str):
        out.append(value)
    elif isinstance(value, dict):
        for key, item in value.items():
            out.append(str(key))
            _strings(item, out)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _strings(item, out)
    return out


def _call(method, path, headers, payload):
    response = client.request(method, path, headers=headers, json=payload)
    body = {}
    try:
        body = response.json()
    except ValueError:
        body = {}
    return response, body


def _leaks(body, values):
    """Which of the owner's sentinel values appear in any string of this body."""
    text = "\n".join(_strings(body))
    return [field for field, sentinel in values.items() if sentinel and sentinel in text]


results = []


def _record(name, passed, detail=""):
    results.append({"check": name, "pass": bool(passed), "detail": detail})


# ── state 1: restricted, this viewer has no grant ────────────────────────────────
G.set_setting(OWNER, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
assert G.setting(OWNER, G.FIELD_BIRTH) == G.MODE_PER_VIEWER

for name, method, path, headers, payload, quotes_prose in ROUTES:
    response, body = _call(method, path, headers, payload)
    _record("%s: answers" % name, response.status_code == 200,
            "status %s" % response.status_code)
    leaked = _leaks(body, OWNER_VALUES)
    for field in leaked:
        _record("%s: %s leaked in text" % (name, field), False,
                "sentinel %r found in the response" % OWNER_VALUES[field])
    _record("%s: no restricted value in any text" % name, not leaked,
            "leaked: %s" % ", ".join(leaked))
    if quotes_prose and name != "insights for an unrestricted member":
        text = "\n".join(_strings(body))
        _record("%s: withheld reads as withheld" % name,
                any(marker in text for marker in WITHHELD_MARKERS),
                "no withheld wording found")

# A member who never restricted anything is unchanged, and is not labelled withheld.
response, body = _call("GET", "/api/matches/%s/insights/%s" % (VIEWER, THIRD), TOKEN["viewer"], None)
_record("unrestricted member: value still shown", not _leaks(body, {THIRD: None}),
        "a member who never restricted must be unaffected")
_record("unrestricted member: their own value is quoted", THIRD_VALUES["star"] in "\n".join(_strings(body)),
        "a member who never restricted is still compared on the value they entered")
text = "\n".join(_strings(body))
_record("unrestricted member: not labelled withheld",
        not any(marker in text for marker in WITHHELD_MARKERS),
        "withheld wording appeared for an unrestricted member")

# ── state 2: the member grants this viewer ──────────────────────────────────────
G.grant(OWNER, VIEWER, G.FIELD_BIRTH)
assert G.active_grant(OWNER, VIEWER, G.FIELD_BIRTH)

GRANTED_ROUTES = [
    ("search one profile", "GET", "/api/search/" + OWNER, TOKEN["viewer"], None),
    ("matches list", "GET", "/api/matches/" + VIEWER, TOKEN["viewer"], None),
    ("top matches", "GET", "/api/top-matches/" + VIEWER, TOKEN["viewer"], None),
    ("compatibility radar", "GET", "/api/matches/compatibility-radar/%s/%s" % (VIEWER, OWNER),
     TOKEN["viewer"], None),
    ("profile insights", "GET", "/api/matches/%s/insights/%s" % (VIEWER, OWNER), TOKEN["viewer"], None),
    ("compare profiles", "POST", "/api/matches/compare-profiles", TOKEN["viewer"],
     {"profile_ids": [OWNER, THIRD]}),
    ("legacy pair score", "GET", "/api/match/score?a=%s&b=%s" % (VIEWER, OWNER), TOKEN["viewer"], None),
]

for name, method, path, headers, payload in GRANTED_ROUTES:
    response, body = _call(method, path, headers, payload)
    text = "\n".join(_strings(body))
    _record("grant: %s restores the value" % name,
            response.status_code == 200 and OWNER_VALUES["star"] in text,
            "status %s, star present: %s" % (response.status_code, OWNER_VALUES["star"] in text))

# The grant is one viewer's: a different signed-in member still gets nothing.
response, body = _call("GET", "/api/search/" + OWNER, TOKEN["third"], None)
_record("grant: another member still sees nothing", not _leaks(body, OWNER_VALUES),
        "leaked: %s" % ", ".join(_leaks(body, OWNER_VALUES)))


def test_no_restricted_value_in_any_text():
    failures = [row for row in results if not row["pass"]]
    assert not failures, "\n".join("%s (%s)" % (row["check"], row["detail"]) for row in failures)


if __name__ == "__main__":
    for row in results:
        print(("PASS " if row["pass"] else "FAIL ") + row["check"] + ("" if row["pass"] else "  " + row["detail"]))
    failed = [row for row in results if not row["pass"]]
    print("\n%d checks, %d failed" % (len(results), len(failed)))
    raise SystemExit(1 if failed else 0)
