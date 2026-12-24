"""Every member-scoped API route must refuse a stranger.

The inventory in `scripts/member_endpoint_inventory.py` lists every route that
takes a member id, in the path or in the body (101 at the time of writing). This
test walks that list, signs in as one synthetic member, and calls each route with
its own id and then with another member's id.

A route is acceptable in one of three ways:
  * the guard refuses the stranger (401/403/404) - the normal case;
  * the route is on PUBLIC_ALLOWLIST with a written reason, because it serves an
    approved public profile on purpose (ID search, a share card, a referral poster);
  * the id in the body is not an identity at all, because the caller's identity
    comes from the session or a fresh password re-auth (BODY_ALLOWLIST).

A new member-scoped route that is none of those fails `test_every_route_is_classified`,
so the next endpoint cannot be added without someone deciding what protects it.

The allowlists and the per-route field whitelist live in
`scripts/member_endpoint_inventory.py`, next to the inventory that generates
`docs/MEMBER-ENDPOINT-GUARDS.md`, so the audit report and this test cannot drift.

This file is a CI gate: the `backend` job in .github/workflows/ci.yml runs every
`tests/test_*.py` in its own process, so a failure here blocks the PR. Every
failure prints what to do about it; you should not have to read this module to
fix one.
"""
from __future__ import annotations

import os
import random
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "scripts"))

# The policy lives with the inventory script so the audit report and this test
# cannot drift apart: one module owns the allowlists, this file enforces them.
import member_endpoint_inventory as inventory  # noqa: E402
from member_endpoint_inventory import (BODY_ALLOWLIST, FORBIDDEN_KEYS,  # noqa: E402
                                       INLINE_GUARDED, PUBLIC_ALLOWLIST, PUBLIC_FIELDS)


def _fail(headline: str, problems: list, advice: str) -> None:
    """Fail with the list of problems plus the fix, so a CI log is enough."""
    if not problems:
        return
    raise AssertionError("\n".join(
        [headline] + ["  - %s" % p for p in problems] + ["", advice]))


def _photo(seed: int) -> bytes:
    import calibrate_photo_dup as corpus

    im, _ = corpus.portrait(seed)
    rnd = random.Random(seed)
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            n = rnd.randint(-45, 45)
            px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
    return corpus._encode(im, 90)


_SAVED: dict = {}


@pytest.fixture(scope="module")
def env():
    # This fixture used to set five environment variables and restore none of them, and it
    # imported hardening AFTER the update, so hardening's cookie-session constants were
    # computed from the changed values and stayed that way for every later module in the
    # process. That is why a test in another file passed alone and failed in a full run:
    # its "anonymous" request carried a session cookie the guards' fixture had switched on.
    # Restoring the environment alone is not enough - the constants are read at import, so
    # they are recomputed from the restored values below, which is the same leak one layer
    # down if it is skipped.
    global _SAVED
    _SAVED = {k: os.environ.get(k) for k in
              ("APP_ENV", "ENV", "TSAP_AUTH_MODE", "OTP_DEV_MODE", "MEMBER_COOKIE_SESSIONS")}
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true",
                      MEMBER_COOKIE_SESSIONS="true")
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores

        isolate_test_stores("member-endpoint-guards")
    import main

    main.check_photo_face = lambda data: {"ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
                                          "checks": {"face_eligibility": "one_face_detected", "face_count": 1}}
    main.check_photo_text = lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}}
    from fastapi.testclient import TestClient

    import hardening

    hardening.RL_DISABLED = True
    client = TestClient(main.app, raise_server_exceptions=False)

    def register(phone, name, gender, seed):
        data = {"password": "isolated-test-only", "religion": "Hindu", "caste": "Reddy", "state": "TS",
                "district": "Hyderabad", "photo_private": "false", "photo_consent_confirmed": "true",
                "consent_confirmed": "true", "dob": "1996-05-20", "phone": phone, "full_name": name,
                "gender": gender,
                "about_myself": "Family oriented, working in Hyderabad, likes music and travelling."}
        r = client.post("/api/register", data=data,
                        files={"photo_file": ("f.jpg", _photo(seed), "image/jpeg")})
        assert r.status_code == 200, r.text
        return str(r.json().get("tsap_id") or "")

    owner = register("9848330001", "Guard Owner Fixture", "Bride", 501)
    other = register("9848330002", "Guard Other Fixture", "Groom", 503)
    for u in main.DB_USERS:
        if str(u.get("phone")) in ("9848330001", "9848330002"):
            u["is_approved"] = True
            u["is_active"] = True
            u["email_verified"] = True
            u["photo_status"] = "approved"
    client.post("/api/auth/login-password", json={"phone": "9848330001", "password": "isolated-test-only"},
                headers={"origin": "http://testserver"})
    # A second client with no cookies at all: the signed-out shape of every allowlisted
    # route is a different payload from the signed-in one, and it is the shape a stranger
    # reads, so it gets its own probe below.
    anon = TestClient(main.app, raise_server_exceptions=False)
    try:
        yield {"main": main, "client": client, "anon": anon, "owner": owner, "other": other,
               "register": register}
    finally:
        # try/finally, not a bare tail: teardown has to run when the generator is closed
        # as well as when pytest exhausts it, or a test that drives this fixture directly
        # cannot observe the restore.
        _restore()
    return


def _restore():
    for key, value in _SAVED.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value
    import hardening as _h
    _h.MEMBER_COOKIE_SESSIONS_OPT_OUT = _h._flag("MEMBER_COOKIE_SESSIONS") in ("0", "false", "no", "off")
    _h.MEMBER_COOKIE_SESSIONS = _h.PRODUCTION or not _h.MEMBER_COOKIE_SESSIONS_OPT_OUT


def _inventory():
    import member_endpoint_inventory as inv

    return inv.enumerate_routes()


def _call(env, row, ident: str, client=None, as_caller: str = ""):
    """Call one route with `ident` in the member slot, optionally as another member.

    `as_caller` is who the request is signed in as, and it defaults to nobody: an
    anonymous caller. The owner probe passes the owner, so it is genuinely the owner's
    own request. The fixture's client is also signed in with a cookie, but CI pins
    MEMBER_COOKIE_SESSIONS=0, where a cookie is not an identity - a cookie-only probe is
    an anonymous request wearing the owner's id, and the owner probe silently became a
    stranger probe. That is how a route that refused its own owner
    (/api/profile/{id}/birth-details) sat behind a passing guard test: every owner probe
    was anonymous, and an anonymous 401 on a guarded route was the expected answer.

    The stranger probe stays anonymous on purpose. Signing it in would make it a
    different test (a signed-in member reading another member's record), which is a
    wider question than this gate asks and is not what its allowlists were written
    against; it is reported separately rather than folded in here.
    """
    client = client or env["client"]
    headers = {"X-CSRF-Token": env["client"].cookies.get("mv_member_csrf", "")}
    if as_caller:
        headers["X-TSAP-Token"] = env["main"].sign_token(as_caller)
    method = "GET" if "GET" in row["methods"] else row["methods"][0]
    if row["scope"] == "path":
        path = row["path"]
        for param in row["member_params"]:
            path = path.replace("{%s}" % param, ident)
        # Any non-member parameter gets a harmless placeholder.
        while "{" in path:
            start = path.index("{")
            end = path.index("}", start)
            path = path[:start] + "X1" + path[end + 1:]
        kwargs = {"headers": headers}
        if method != "GET":
            kwargs["json"] = {}
        return client.request(method, path, **kwargs)
    body = {key: ident for key in ("tsap_id", "member_id", "profile_id", "user_id", "owner")}
    return client.request(method, row["path"], json=body, headers=headers)


def test_included_routers_are_enumerated():
    """The inventory must see the routes a lazily included router carries.

    FastAPI wraps an included router in an ``_IncludedRouter`` whose own path is empty.
    Walking app.routes alone therefore skipped every route the modular routers add, and
    two member-scoped routes - GET /api/verification/{id}/badges and
    GET /api/profile/{id}/birth-details - shipped with no guard and no written decision
    without this test ever seeing them. The walk follows original_router now; this pins
    the two routes that proved the hole, and any new modular router is covered by the
    same walk.
    """
    paths = {row["path"] for row in _inventory()}
    missing = [p for p in ("/api/verification/{tsap_id}/badges",
                           "/api/profile/{tsap_id}/birth-details") if p not in paths]
    _fail(
        "These routes are served but missing from the inventory, so no test can gate them:",
        missing,
        "The inventory walks app.routes and follows each _IncludedRouter's original_router.\n"
        "If a route is still missing, its router is included some other way: find it and make\n"
        "scripts/member_endpoint_inventory.py walk that too. A route the inventory cannot see\n"
        "is a route no guard test protects.")


def test_every_route_is_classified(env):
    """A new member-scoped route must be gated, allowlisted, or this test fails."""
    unclassified = []
    for row in _inventory():
        if row["path"] in PUBLIC_ALLOWLIST or row["path"] in BODY_ALLOWLIST or row["path"] in INLINE_GUARDED:
            continue
        if row["guards"]:
            continue
        unclassified.append("%s %s" % (",".join(row["methods"]), row["path"]))
    _fail(
        "These member-scoped routes have no guard and no written decision:",
        unclassified,
        "Fix it one of two ways, then re-run `python -m pytest tests/test_member_endpoint_guards.py -q`:\n"
        "  1. Add the guard the route needs (require_owner(request, tsap_id) for a member's own\n"
        "     record, require_admin for staff), or\n"
        "  2. If the route is meant to serve an approved public profile, add it to PUBLIC_ALLOWLIST\n"
        "     in backend/scripts/member_endpoint_inventory.py with a one-line reason, and to\n"
        "     PUBLIC_FIELDS with the exact keys it may return (print the response, read every key,\n"
        "     decide each one). Then regenerate docs/MEMBER-ENDPOINT-GUARDS.md:\n"
        "       python scripts/member_endpoint_inventory.py --probe --markdown ../docs/MEMBER-ENDPOINT-GUARDS.md\n"
        "A route that is neither is a leak waiting to be found by someone else.")


def test_allowlists_hold_no_stale_entries():
    paths = {row["path"] for row in _inventory()}
    stale = [p for p in list(PUBLIC_ALLOWLIST) + list(BODY_ALLOWLIST) + list(INLINE_GUARDED) if p not in paths]
    # A field whitelist for a route that is not allowlisted is drift: either the
    # route was gated (drop the whitelist) or it is public and nobody said so.
    stale += ["%s (PUBLIC_FIELDS entry, not in PUBLIC_ALLOWLIST)" % p
              for p in PUBLIC_FIELDS if p not in PUBLIC_ALLOWLIST]
    _fail(
        "Allowlist entries for routes that no longer exist:",
        stale,
        "Delete the stale entry from backend/scripts/member_endpoint_inventory.py. If the route was\n"
        "renamed, move the entry to the new path and keep its written reason. Then regenerate\n"
        "docs/MEMBER-ENDPOINT-GUARDS.md.")


def test_no_stranger_reads_member_data(env):
    leaks = []
    for row in _inventory():
        if row["path"] in PUBLIC_ALLOWLIST or row["path"] in BODY_ALLOWLIST:
            continue
        staff_only = any(g in ("require_admin", "control_session") for g in row["guards"])
        own = _call(env, row, env["owner"], as_caller=env["owner"])
        stranger = _call(env, row, env["other"])
        if staff_only:
            if stranger.status_code not in (401, 403, 404):
                leaks.append("%s %s staff route answered a member with %s" % (
                    ",".join(row["methods"]), row["path"], stranger.status_code))
            continue
        if own.status_code == 401:
            # The route refuses even the owner's own id. That is not a leak, but the
            # live probe cannot prove the guard on its own, so require the static one
            # and that the stranger is refused too.
            if "require_owner" in row["guards"] and stranger.status_code in (401, 403, 404):
                continue
            leaks.append("%s owner request refused and no static owner guard: %s"
                         % (row["path"], own.text[:80]))
            continue
        if stranger.status_code not in (401, 403, 404):
            leaks.append("%s %s answered a stranger with %s" % (
                ",".join(row["methods"]), row["path"], stranger.status_code))
    _fail(
        "A stranger reached a member-scoped route. This is an IDOR until proven otherwise:",
        leaks,
        "Fix the route, not the test. The handler must call require_owner(request, tsap_id) before it\n"
        "reads anything, so another member's id gets 401/403/404. If the route legitimately serves an\n"
        "approved public profile, it belongs in PUBLIC_ALLOWLIST with a reason and an exact\n"
        "PUBLIC_FIELDS entry - never by loosening this test. Re-run:\n"
        "  python -m pytest tests/test_member_endpoint_guards.py -q")


def test_anonymous_caller_cannot_tell_a_real_id_from_a_fake_one(env):
    """An anonymous caller must not learn whether a member id exists.

    The probes above ask "is a stranger refused", and a stranger being refused is a
    pass. They cannot see the leak this test exists for: a route that looks the member
    up before it checks the session answers 401 for an id that exists and 404 for one
    that does not, so the status alone tells a stranger whether the id is real. Thirty
    routes did exactly that - every member id in the space, approved, pending, banned
    or deleted, was distinguishable from an id with no record.

    The arm is a member who must never be discoverable: a record that exists and was
    never approved. Its answer has to be the absent id's answer, byte for byte. An
    approved member is deliberately not the arm - an approved profile is public on this
    site, and /api/search/{id} answering it 200 is the product, not a leak.
    """
    unapproved = "SYNTHETIC-UNAPPROVED-FIXTURE-1"
    absent = "SYNTHETIC-NO-SUCH-MEMBER-1"
    main = env["main"]
    row = {"tsap_id": unapproved, "phone": "0000000009", "full_name": "Guard Unapproved Fixture",
           "gender": "Groom", "status": "pending", "is_approved": False, "is_active": False,
           "age": 30, "dob": "1996-01-01", "district": "Hyderabad", "state": "TS",
           "email": "guard-unapproved@example.invalid"}
    main.DB_USERS[:] = [u for u in main.DB_USERS if u.get("tsap_id") != unapproved]
    main.DB_USERS.append(row)
    main._reindex_users()

    differences = []
    for entry in _inventory():
        if entry["path"] in BODY_ALLOWLIST:
            # The body id is not an identity here; an anonymous call is refused on the
            # body, not on whether the member exists.
            continue
        real = _call(env, entry, unapproved, client=env["anon"])
        fake = _call(env, entry, absent, client=env["anon"])
        if (real.status_code, real.content) != (fake.status_code, fake.content):
            differences.append("%s %s: an unapproved member id answered %s %s, an absent id "
                               "answered %s %s" % (",".join(entry["methods"]), entry["path"],
                                                   real.status_code, real.text[:70],
                                                   fake.status_code, fake.text[:70]))
    _fail(
        "An anonymous caller can tell a real member id from a fake one on these routes:",
        differences,
        "The route looks the member up before it checks the session. Call\n"
        "    _require_session_before_lookup(request)\n"
        "as the first statement of the handler (backend/main.py), or require_session(request)\n"
        "in a modular router, so an anonymous caller gets the sign-in 401 before any id is read.\n"
        "Do not fix it by changing this test: the status and the body must be the same for an id\n"
        "that exists and one that does not. Re-run:\n"
        "  python -m pytest tests/test_member_endpoint_guards.py -q")


def _flatten(payload, prefix=""):
    keys = set()
    if isinstance(payload, dict):
        for key, value in payload.items():
            keys.add(prefix + key)
            keys |= _flatten(value, prefix + key + ".")
    elif isinstance(payload, list):
        for item in payload[:3]:
            keys |= _flatten(item, prefix)
    return keys


def _field_problems(path, label, response, public_fields):
    """Every key a public route returned, checked against its whitelist."""
    problems = []
    allowed = public_fields.get(path, "missing")
    if allowed == "missing":
        return ["%s has no PUBLIC_FIELDS entry" % path]
    if allowed is None:                       # image route
        if not response.headers.get("content-type", "").startswith("image/png"):
            return ["%s should serve a PNG to a %s caller, served %s"
                    % (path, label, response.headers.get("content-type"))]
        if len(response.content) < 1000:
            return ["%s served a %d-byte image to a %s caller" % (path, len(response.content), label)]
        return []
    payload = response.json()
    extra = _flatten(payload) - set(allowed)
    if extra:
        problems.append("%s returned keys nobody approved for a public page to a %s caller: %s"
                        % (path, label, sorted(extra)))
    for key in _flatten(payload):
        leaf = key.split(".")[-1]
        if leaf in FORBIDDEN_KEYS:
            problems.append("%s returned a private field to a %s caller: %s" % (path, label, key))
    text = response.text
    if "9848330002" in text or "9848330001" in text:
        problems.append("%s echoed a full phone number to a %s caller" % (path, label))
    if "password_hash" in text or "auth_token" in text:
        problems.append("%s exposed a credential field to a %s caller" % (path, label))
    return problems


def test_public_routes_serve_only_allowlisted_fields(env):
    """Each public route is a whitelist of exact keys, not a shrug.

    A new field on any of these routes fails this test until someone reads it and
    decides it belongs on a public page. Forbidden anywhere: viewer identity,
    interest and decline state, block state, credits and payment figures, another
    member's contact details.
    """
    problems = []
    for path in PUBLIC_ALLOWLIST:
        row = next((r for r in _inventory() if r["path"] == path), None)
        if row is None:
            continue
        for label, answer in (("signed-in", _call(env, row, env["owner"], as_caller=env["other"])),
                              ("signed-out", _call(env, row, env["owner"], client=env["anon"]))):
            if answer.status_code == 200:
                problems.extend(_field_problems(path, label, answer, PUBLIC_FIELDS))
    _fail(
        "A public route returned something nobody approved. Each entry is a whitelist, not a shrug:",
        problems,
        "Open the route and decide every field:\n"
        "  * a new harmless field -> add the exact key (nested keys use dots) to PUBLIC_FIELDS for that\n"
        "    route in backend/scripts/member_endpoint_inventory.py, then regenerate the doc;\n"
        "  * viewer identity, interest/decline state, block state, credits or payment of another\n"
        "    member, or a field naming a member who did not consent -> remove it from the payload in\n"
        "    backend/main.py instead. Never add it to the whitelist; never add it to FORBIDDEN_KEYS to\n"
        "    silence this test.\n"
        "Then: python scripts/member_endpoint_inventory.py --probe --markdown ../docs/MEMBER-ENDPOINT-GUARDS.md")


def test_the_retired_earnings_card_alias_is_gone(env):
    """A legacy alias that nothing linked to: deleted rather than allowlisted."""
    response = env["client"].get("/api/referral/%s/earnings-card.png" % env["other"])
    assert response.status_code == 404


def _guarded_routes_from_source():
    """The (method, path) pairs whose handler calls the prologue, read from main.py.

    Read from the source rather than from a list, so a route that gains the prologue is
    covered the day it is written and a route that loses it is visible here.
    """
    source = (HERE / "main.py").read_text(encoding="utf-8").splitlines()
    routes, current, seen_call = [], [], False
    for line in source:
        stripped = line.strip()
        m = re.match(r'@app\.(get|post|put|delete|patch)\("([^"]+)"\)', stripped)
        if m:
            if seen_call:
                routes.extend(current)
            current, seen_call = [(m.group(1).upper(), m.group(2))], False
            continue
        if stripped.startswith(("def ", "async def ")):
            if seen_call:
                routes.extend(current)
            seen_call = False
            continue
        if "_require_session_before_lookup(" in stripped and "def " not in stripped:
            seen_call = True
    if seen_call:
        routes.extend(current)
    return routes


CLOSED_DOORS = {"/api/user/restore-visibility", "/api/profile/{tsap_id}/restore"}


def test_a_closed_credential_is_refused_everywhere_but_the_restore(env):
    """A closed-account credential is a key to one door, and this test counts the doors.

    The prologue refuses an anonymous caller before a member id is looked up. A closed
    credential is deliberately invisible to token_from_request - it is a key to one door,
    not a session - so without an exception the prologue also refuses the route that gives
    the account back, and a member who closed their account can never restore it. Exactly
    one handler passes closed_door=True.

    Every OTHER guarded route must still refuse the credential. Without that arm the
    narrow exception is a promise rather than a check: the day someone copies
    closed_door=True onto a second route, this test is what goes red.
    """
    main = env["main"]
    client = env["client"]

    # A member of this test's own, closed here, so the owner and other fixtures are
    # untouched for the probes above.
    phone = "9848330003"
    closed_id = env["register"](phone, "Guard Closed Fixture", "Bride", 505)
    for u in main.DB_USERS:
        if str(u.get("phone")) == phone:
            u["is_approved"] = True
            u["is_active"] = True
            u["email_verified"] = True
    client.post("/api/auth/login-password", json={"phone": phone, "password": "isolated-test-only"},
                headers={"origin": "http://testserver"})
    csrf = {"X-CSRF-Token": client.cookies.get("mv_member_csrf", "")}
    closed = client.post("/api/user/delete-account",
                         json={"intent": "delete", "tsap_id": closed_id, "reason": "synthetic test"},
                         headers=csrf)
    if closed.status_code >= 400:
        _fail("the fixture could not close the account, so nothing below measured anything:",
              ["%s %s" % (closed.status_code, closed.text[:120])],
              "Fix the fixture: nothing in this test is meaningful until the account is closed.")

    from fastapi.testclient import TestClient

    closed_client = TestClient(main.app, raise_server_exceptions=False)
    login = closed_client.post(
        "/api/auth/login-password", json={"phone": phone, "password": "isolated-test-only"},
        headers={"origin": "http://testserver"})
    # The credential arrives as a cookie when MEMBER_COOKIE_SESSIONS is on, which this
    # fixture sets, and in the body when it is off. Take whichever this build issued.
    token = str((login.json() or {}).get("auth_token")
                or closed_client.cookies.get("mv_member_session") or "")
    if not token:
        _fail("closing the account did not issue a closed credential:", [str(login.json())[:160]],
              "A closed account signs in and receives a credential scoped to the closed screen; "
              "without it the restore path cannot be reached at all.")
    bearer = {"Authorization": "Bearer " + token}

    failures, checked = [], 0
    for method, path in _guarded_routes_from_source():
        if path in CLOSED_DOORS:
            continue
        url = path.replace("{tsap_id}", closed_id)
        request = {"get": env["anon"].get, "post": env["anon"].post,
                   "put": env["anon"].put, "delete": env["anon"].delete}.get(method.lower())
        if request is None:
            continue
        if method == "GET":
            # A route that takes its id as a query parameter must still be asked with one,
            # or FastAPI refuses the missing parameter before the handler runs and the
            # probe measures request validation instead of the guard.
            if "{tsap_id}" not in path:
                url += "?tsap_id=" + closed_id
            response = request(url, headers=bearer)
        else:
            response = request(url, json={"tsap_id": closed_id}, headers=bearer)
        # Compare against what an anonymous caller gets on the same route, not just the
        # status. A copied closed_door=True would let the credential past the prologue and
        # into the handler's own check, which answers a different body - so a status-only
        # assertion would pass while the door was open.
        anonymous = (request(url, headers={}) if method == "GET"
                     else request(url, json={"tsap_id": closed_id}, headers={}))
        checked += 1
        if (response.status_code, response.content) != (anonymous.status_code, anonymous.content):
            failures.append("%s %s: a closed credential answered %s %s, an anonymous caller "
                            "answered %s %s - the credential got past the prologue on a route "
                            "that is not a closed door"
                            % (method, path, response.status_code, response.text[:60],
                               anonymous.status_code, anonymous.text[:60]))
    if checked < 20:
        _fail("the guarded set came back too small to be measuring the routes:", [str(checked)],
              "The scan of main.py found fewer guarded handlers than the prologue has call sites; "
              "fix the scan before trusting a green here.")
    _fail("A closed-account credential was accepted on a route that is not the restore:", failures,
          "Remove closed_door=True from that route. A closed credential is a key to one door: the "
          "restore, and nothing else. If the route genuinely must accept it, the decision belongs in "
          "CLOSED_DOORS in this test and in a comment on the handler, not in a copy of the flag.")

    # The behavioural arm above cannot see a copied flag on a route whose own check
    # answers the same 401 for the same reason, and several do. So the second arm is the
    # source: closed_door=True appears exactly once, in the handler that gives an account
    # back. Copy-paste is exactly what this catches.
    source = (HERE / "main.py").read_text(encoding="utf-8")
    flag_sites = [line.strip() for line in source.splitlines()
                  if "_require_session_before_lookup(" in line and "closed_door=True" in line]
    if len(flag_sites) != 1:
        _fail("closed_door=True is passed to the prologue on more than one route:",
              ["%d call sites" % len(flag_sites)] + flag_sites,
              "A closed-account credential is a key to one door: restore_profile_visibility. "
              "Remove the flag from every other route. If a route genuinely must accept the "
              "credential, that is a decision for Main, not a copy.")
    handler = source[:source.index(flag_sites[0])].rsplit("def ", 1)[-1].split("(")[0]
    if handler != "restore_profile_visibility":
        _fail("closed_door=True is not in restore_profile_visibility:", [handler],
              "Move it back: that handler is the only door the credential exists to open.")

    restore = env["anon"].post("/api/user/restore-visibility", json={"tsap_id": closed_id}, headers=bearer)
    if restore.status_code != 200:
        _fail("the closed credential cannot reach the one door it exists to open:",
              ["%s %s" % (restore.status_code, restore.text[:160])],
              "restore_profile_visibility is the route a member uses to get a closed account back; "
              "it must pass closed_door=True to the prologue.")
