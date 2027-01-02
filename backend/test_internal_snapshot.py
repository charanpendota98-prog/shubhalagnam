"""The caste-hub member count must not travel over the public anonymous surface.

The hub renders a count. It used to fetch it from /api/search, which carries a per-IP budget
of 20 requests a minute for a signed-out caller (hardening.SEARCH_READ_LIMITS) so that a
browser cannot enumerate members. The fetch is issued by the Next server, so every visitor's
render spent from one shared bucket, and a crawl of the hub set answered 429 for every page
after the twentieth - those pages rendered "count not available".

This script pins the replacement the way every other backend test script here does: plain
asserts, PASS/FAIL lines, non-zero exit on failure. CI runs it as
`python test_internal_snapshot.py` from the backend directory, so it must speak for itself.

It proves: the snapshot path sits outside every prefix the public edge rewrites; the route
answers exactly {success, total, preview, counts_published}; each preview row carries exactly
the seven public fields and no identifier; the route REPORTS the count policy instead of
applying it, so a genuine zero stays a zero the page can render; the credential is enforced
when configured; and the anonymous browser budget is still (20, 60).

It does not prove: that production never forwards the path (that is the live 404 plus the
prefix check below), the page's own latency, or which of the three sentences the hub renders -
that decision lives in the frontend loader and is guarded there.
"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.update(
    APP_ENV="test",
    TSAP_AUTH_MODE="enforce",
    TSAP_AUTH_SECRET="isolated-internal-snapshot-secret",
    ADMIN_KEY="isolated-internal-snapshot-admin-key",
    WA_ENABLED="false",
    PUBLISH_DRY_RUN="true",
)
os.environ.pop("PUBLIC_MEMBER_COUNTS", None)
os.environ.pop("INTERNAL_SNAPSHOT_TOKEN", None)

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("internal-community-snapshot")

import main as M  # noqa: E402
import hardening as H  # noqa: E402
from testutil_client import TestClient  # noqa: E402

PATH = M.INTERNAL_SNAPSHOT_PATH
ALLOWED_PREVIEW_KEYS = {"age", "marital_status", "district", "state", "has_photo", "selfie_verified", "id_verified"}
PROFILE = {
    "tsap_id": "MVTEST9001",
    "gender": "bride",
    "caste": "Kapu",
    "district": "Hyderabad",
    "state": "Telangana",
    "age": 27,
    "status": "approved",
    "is_approved": True,
    "marital_status": "Never Married",
    "photo_url": "",
    "is_banned": False,
    # The fixture predates public_preview_consent. The snapshot route calls the anonymous
    # branch of /api/search by design (request=None), so it now returns only members who
    # consented to being seen signed-out. This profile consents so the count and preview
    # assertions have a subject. No assertion in this file changes.
    "public_preview_consent": True,
}

checks = []


def check(name, ok, detail=""):
    checks.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))


def forwarded_paths():
    """The paths the front hands to the backend.

    These used to be rewrites in frontend/next.config.mjs, and this test read that block.
    The block is gone - the proxy resolves the backend per process now - so the list is read
    from the module that owns it, frontend/src/lib/backend-origin.mjs. Same claim as before:
    an internal probe path must never be forwarded to the backend by the front.
    """
    source = Path(__file__).resolve().parents[1] / "frontend" / "src" / "lib" / "backend-origin.mjs"
    text = source.read_text(encoding="utf-8")

    def names(const):
        found = re.search(const + r"\s*=\s*\[(.*?)\]", text, re.S)
        return re.findall(r'"([^"]+)"', found.group(1)) if found else []

    return names("BACKEND_PROXIED_EXACT_PATHS"), names("BACKEND_PROXIED_PREFIXES")


def forwards(exact, prefixes, path):
    """Mirrors backendPathFor() in the same module: exact match, or a whole-segment prefix."""
    if path in exact:
        return True
    return any(path == p or path.startswith(p + "/") for p in prefixes)


def add_profile():
    M.DB_USERS.append(dict(PROFILE))


def drop_profile():
    M.DB_USERS[:] = [u for u in M.DB_USERS if u.get("tsap_id") != PROFILE["tsap_id"]]


with TestClient(M.app, raise_server_exceptions=False) as c:
    exact, prefixes = forwarded_paths()
    check("the proxied path list is declared", bool(exact) and bool(prefixes), f"{exact} {prefixes}")
    for target in (PATH, "/internal/probe"):
        check(f"the front does not forward {target}", not forwards(exact, prefixes, target))
        check(f"the front does not forward {target}/…", not forwards(exact, prefixes, target + "/anything"))
    # Positive controls: a list that matched nothing would pass every check above.
    check("the front does forward /api/health", forwards(exact, prefixes, "/api/health"))
    check("the front does forward /cards/1.png", forwards(exact, prefixes, "/cards/1.png"))

    drop_profile()
    empty = c.get(PATH, params={"caste": "Kapu", "gender": "Bride"})
    empty_body = empty.json() if empty.status_code == 200 else {}
    check("a zero community answers 200", empty.status_code == 200, str(empty.status_code))
    check("a zero community reports total 0", empty_body.get("total") == 0, str(empty_body))
    check("a zero community reports the policy is closed", empty_body.get("counts_published") is False, str(empty_body))
    check("the zero envelope is exactly the four keys",
          set(empty_body) == {"success", "total", "preview", "counts_published"}, str(sorted(empty_body)))

    add_profile()
    try:
        closed = c.get(PATH, params={"caste": "Kapu", "gender": "Bride"})
        closed_body = closed.json()
        check("a populated community answers while the policy is closed", closed.status_code == 200, str(closed.status_code))
        check("the route still reports the true count", closed_body.get("total", 0) >= 1, str(closed_body.get("total")))
        check("the route says the policy is closed", closed_body.get("counts_published") is False)
        check("a populated community returns a preview row", len(closed_body.get("preview") or []) >= 1)
        for row in closed_body.get("preview") or []:
            check("each preview row carries exactly the seven public fields",
                  set(row) == ALLOWED_PREVIEW_KEYS, str(sorted(row)))
        text = json.dumps(closed_body)
        for forbidden in ("tsap_id", "phone", "email", "password", "photo_url", "full_name"):
            check(f"the snapshot carries no {forbidden}", forbidden not in text)

        os.environ["PUBLIC_MEMBER_COUNTS"] = "on"
        opened = c.get(PATH, params={"caste": "Kapu", "gender": "Bride"})
        check("with the policy open the route says so", opened.json().get("counts_published") is True)
        check("the public surface reads the same switch", M._public_member_counts_allowed() is True)
        facets = c.get("/api/facets", params={"gender": "Bride"})
        check("the public facets surface stops asking for sign-in on the same switch",
              facets.status_code == 200 and "signin_required" not in facets.json(), str(facets.status_code))
        os.environ.pop("PUBLIC_MEMBER_COUNTS", None)
        check("the public surface follows the switch back", M._public_member_counts_allowed() is False)
    finally:
        drop_profile()

    os.environ["INTERNAL_SNAPSHOT_TOKEN"] = "s3cret-internal"
    check("no credential is refused when one is configured", c.get(PATH, params={"caste": "Kapu"}).status_code == 403)
    check("a wrong credential is refused",
          c.get(PATH, params={"caste": "Kapu"}, headers={"x-internal-snapshot": "wrong"}).status_code == 403)
    check("the right credential is accepted",
          c.get(PATH, params={"caste": "Kapu"}, headers={"x-internal-snapshot": "s3cret-internal"}).status_code == 200)
    os.environ.pop("INTERNAL_SNAPSHOT_TOKEN", None)
    check("no credential is needed when none is configured", c.get(PATH, params={"caste": "Kapu"}).status_code == 200)

check("the anonymous search budget is still 20 a minute", H.SEARCH_READ_LIMITS["anonymous"] == (20, 60),
      str(H.SEARCH_READ_LIMITS["anonymous"]))
check("the member search budget is still 120 a minute", H.SEARCH_READ_LIMITS["member"] == (120, 60),
      str(H.SEARCH_READ_LIMITS["member"]))

failed = [name for name, ok in checks if not ok]
assert not failed, f"{len(failed)} of {len(checks)} checks failed: {failed[:6]}"
print(f"{len(checks)}/{len(checks)} passed; snapshot route contract, count policy reporting and the unchanged public budget")
