"""A member card lives on its own path, so one cache slot cannot hold two answers.

/api/og/profile/{id}.png used to answer two different images on the same URL: the site
card for a crawler, and a card carrying the member's name, community, education and star
for a signed-in viewer. Nothing but a Cache-Control directive kept a shared cache from
storing the member card under that URL and serving it to the next anonymous request. A
path is a fact and a directive is a promise, so the member card moved to
/api/og/profile/{id}/card.png and the public path answers the site card to everyone.

What this pins:
  * the public path returns byte-identical site-card bytes to an anonymous caller, an
    ungranted member, a granted member and the owner, so it cannot vary by session;
  * the card path returns the member card only to the owner or a viewer the member named
    in a live grant, and the same 404 to everyone else - anonymous caller, another member
    without a grant, a public-mode member's viewer, and an id that does not exist;
  * every member card the card path does serve is private, no-store;
  * the public path keeps its public cache directive.

Synthetic members only, isolated stores, member token header (CI pins
MEMBER_COOKIE_SESSIONS=0).
"""
from __future__ import annotations

import hashlib
import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "prod")
os.environ.setdefault("TSAP_AUTH_SECRET", "i" * 64)
os.environ.setdefault("ADMIN_KEY", "j" * 32)
os.environ.setdefault("STAFF_KEY", "k" * 32)
os.environ.setdefault("TSAP_API_KEY", "l" * 32)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("og-card-path")

import main as M  # noqa: E402
import profile_grants as G  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

PUBLIC_OWNER = "SYN9001"      # default settings
RESTRICTED_OWNER = "SYN9002"  # birth details per viewer
VIEWER = "SYN9003"            # signed in, no grant
GRANTED = "SYN9004"           # holds a birth grant on RESTRICTED_OWNER
UNKNOWN = "TSAP000000"

passed = 0
failed = 0


def check(label: str, condition: bool, detail: object = "") -> None:
    global passed, failed
    if condition:
        passed += 1
        print(f"PASS {label}")
    else:
        failed += 1
        print(f"FAIL {label}: {str(detail)[:240]}")


def member(tid, name, gender, phone, **extra):
    row = {"tsap_id": tid, "phone": phone, "full_name": name, "gender": gender,
           "status": "approved", "is_approved": True, "is_active": True, "age": 29,
           "district": "Hanamkonda", "caste": "Kapu", "education": "B.Tech",
           "job": "Analyst", "star": "Rohini", "rasi": "Vrishabha", "gothram": "Kashyapa",
           "email": f"{tid.lower()}@example.invalid"}
    row.update(extra)
    return row


M.DB_USERS[:] = [
    member(PUBLIC_OWNER, "Synthetic Public Owner", "Bride", "9000090001"),
    member(RESTRICTED_OWNER, "Synthetic Restricted Owner", "Bride", "9000090002"),
    member(VIEWER, "Synthetic Viewer", "Groom", "9000090003"),
    member(GRANTED, "Synthetic Granted Viewer", "Groom", "9000090004"),
]
assert M._persist_core_state()
G.set_setting(RESTRICTED_OWNER, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
G.grant(RESTRICTED_OWNER, GRANTED, G.FIELD_BIRTH)

client = TestClient(M.app, raise_server_exceptions=False)
HEADERS = {tid: {"X-TSAP-Token": M.sign_token(tid)}
           for tid in (PUBLIC_OWNER, RESTRICTED_OWNER, VIEWER, GRANTED)}


def fetch(path, as_user=None):
    r = client.get(path, headers=HEADERS[as_user] if as_user else {})
    return r, hashlib.sha256(r.content).hexdigest()


site, site_sha = fetch("/api/og/site.png")
check("the site card is the reference image", site.status_code == 200, site.status_code)

print("--- the public path answers the site card to everyone")
for who in (None, VIEWER, GRANTED, PUBLIC_OWNER):
    for owner in (PUBLIC_OWNER, RESTRICTED_OWNER, UNKNOWN):
        r, sha = fetch(f"/api/og/profile/{owner}.png", as_user=who)
        label = who or "anonymous"
        check(f"{label} on the public path for {owner} gets the site card",
              r.status_code == 200 and sha == site_sha, f"status={r.status_code} sha={sha[:12]}")
    r, sha = fetch(f"/api/og/profile/{PUBLIC_OWNER}", as_user=who)
    check(f"{who or 'anonymous'} on the alias path gets the site card",
          r.status_code == 200 and sha == site_sha, f"status={r.status_code}")

r, _ = fetch(f"/api/og/profile/{PUBLIC_OWNER}.png")
check("the public path keeps its public cache directive",
      r.headers.get("cache-control") == "public, max-age=0, must-revalidate",
      r.headers.get("cache-control"))

print("--- the card path serves the member card to the owner and a named viewer only")
for who, owner in ((GRANTED, RESTRICTED_OWNER), (RESTRICTED_OWNER, RESTRICTED_OWNER),
                   (PUBLIC_OWNER, PUBLIC_OWNER)):
    r, sha = fetch(f"/api/og/profile/{owner}/card.png", as_user=who)
    check(f"{who} on the card path for {owner} gets the member card",
          r.status_code == 200 and sha != site_sha, f"status={r.status_code}")
    check(f"{who} on the card path for {owner} is private, no-store",
          r.headers.get("cache-control") == "private, no-store", r.headers.get("cache-control"))

print("--- and refuses everyone else, including a viewer of a public-mode member")
for who, owner, why in (
    (VIEWER, RESTRICTED_OWNER, "another member, no grant"),
    (None, RESTRICTED_OWNER, "anonymous"),
    (VIEWER, PUBLIC_OWNER, "public mode is not a card grant"),
    (GRANTED, PUBLIC_OWNER, "a grant on someone else"),
    (None, PUBLIC_OWNER, "anonymous, public-mode owner"),
    (None, UNKNOWN, "anonymous, unknown id"),
    (VIEWER, UNKNOWN, "member, unknown id"),
):
    r, sha = fetch(f"/api/og/profile/{owner}/card.png", as_user=who)
    check(f"{who or 'anonymous'} on the card path for {owner} is refused ({why})",
          r.status_code == 404, f"status={r.status_code}")

check("the refusal is byte-identical for a real member and an unknown id",
      fetch(f"/api/og/profile/{RESTRICTED_OWNER}/card.png", as_user=VIEWER)[0].content
      == fetch(f"/api/og/profile/{UNKNOWN}/card.png", as_user=VIEWER)[0].content,
      "the two refusal bodies differ")
check("and identical for a public-mode member and an unknown id",
      fetch(f"/api/og/profile/{PUBLIC_OWNER}/card.png", as_user=VIEWER)[0].content
      == fetch(f"/api/og/profile/{UNKNOWN}/card.png", as_user=VIEWER)[0].content,
      "the two refusal bodies differ")

print("--- a malformed id is a caller error on both paths")
for path in ("/api/og/profile/bad id.png", "/api/og/profile/bad id/card.png"):
    r = client.get(path.replace(" ", "%20"))
    check(f"{path} answers 400", r.status_code == 400, r.status_code)

print("--- the public path does not depend on the session")
anon, anon_sha = fetch(f"/api/og/profile/{PUBLIC_OWNER}.png")
granted, granted_sha = fetch(f"/api/og/profile/{PUBLIC_OWNER}.png", as_user=GRANTED)
check("anonymous and granted requests to the public path are byte-identical",
      anon_sha == granted_sha == site_sha, f"{anon_sha[:12]} {granted_sha[:12]}")

print(f"RESULT: {passed} passed / {failed} failed")
if failed:
    raise SystemExit(1)
