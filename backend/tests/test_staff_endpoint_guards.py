"""Every staff-surface API route must carry a guard, and the exceptions must say why.

The staff surface is `/api/admin` and `/api/control`: 189 route entries on the tree this
was written against. Each of them refuses a stranger today, but each refuses for a
different reason, inside a function nobody re-reads. A first pass that looked for a guard
by parsing the source reported twelve admin routes with none; read properly, most were
stacked decorators on handlers that call `require_admin` one line down. What was actually
left was one route whose guard is a delegation away.

This test walks the app's routes, keeps every path under those two prefixes, takes each
endpoint's own source with `inspect.getsource`, and fails when the body contains none of
the guard tokens below. A route with no token has to be in ALLOWLIST with a written
reason, so an exception carries its reason instead of sitting in a list.

THE WALK IS RECURSIVE FOR A REASON THAT COST A MEASUREMENT: this FastAPI build does not
flatten `include_router`. `app.routes` holds the five included routers as `_IncludedRouter`
objects, so a walk over `app.routes` alone sees 154 staff routes and silently misses all 35
in the enterprise router - including `/api/status` and the admin search rebuild. The first
count taken that way was wrong by 35 routes. `_walk` descends through `original_router`,
and `test_the_walk_finds_the_staff_surface` pins a floor high enough that a return to the
flat walk fails instead of passing quietly.

THE HONEST LIMIT, and it is the reason this is not a behavioural sweep: this proves a
guard call is PRESENT IN THE SOURCE. It does not prove it is the right guard, that it runs
before the lookup, or that it cannot be bypassed. Those are behavioural questions and they
get one case per guard family - see `test_the_delegating_alias_refuses_a_stranger` - not
one per route. A test per alias is how the twelve-route scare happened in the first place.

TWO TOKENS SCORE ZERO ON THIS SURFACE AND THAT IS NOT A HOLE. `require_vendor` and
`_wa_owner` guard the vendor and WhatsApp routes, which are not mounted under /api/admin or
/api/control. They stay in the token list because they are guards, and a reader who sees a
zero should read this paragraph rather than go looking for the missing routes.

This file is a CI gate: the pytest loop in .github/workflows/ci.yml runs every
`tests/test_*.py` in its own process, so a failure here blocks the PR.
"""
from __future__ import annotations

import inspect
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tests"))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("staff-endpoint-guards")
os.environ["APP_ENV"] = "test"
os.environ["TSAP_AUTH_MODE"] = "enforced"
os.environ["STATUS_REFRESH_SECONDS"] = "0"

import main  # noqa: E402

PREFIXES = ("/api/admin", "/api/control")

# A guard call, as it appears in a handler's own source. Order is irrelevant: the test
# reports which one it found, so the inventory is readable from a failure.
GUARD_TOKENS = (
    "CONTROL_AUTH.require",
    "_control_write_guard",
    "_control_owner_session_guard",
    "require_admin",
    "_admin_guard",
    "_wa_owner",
    "require_vendor",
    # The support-bot control routes run their guard through a local helper that adds
    # Cache-Control: no-store to a denial: `_guarded(control_guard, request, mutating)`,
    # with `control_guard = ctx["control_owner_session_guard"]` bound at the top of the
    # factory. The helper is in the token list because it runs a real guard, and
    # test_the_support_bot_guard_is_the_owner_session_guard pins what it is pointed at, so
    # a future edit cannot turn this token into a no-op.
    "_guarded(",
    # The money-act guard: admits the owner (or an operator key) and a control session
    # holding a finance role (CSRF required unless api_key_session), and refuses everyone
    # else with 403 plan_grant_is_a_money_act. Recognising it is this audit learning a real
    # guard, not a route being exempted. Like every token above, a match only proves the
    # handler's own source names a guard; it does not prove the route is guarded.
    "_plan_grant_role",
)

# Routes with no guard call in their own source, each with the reason. The reason is the
# point: an entry without one is a route nobody decided about.
ALLOWLIST = {
    "/api/control/login": (
        "The staff sign-in route. It cannot require a session, because it is the route "
        "that creates one; it verifies the credential and issues the control session."
    ),
    "/api/admin/manual-plan-activate": (
        "A delegating alias: api_admin_manual_plan_activate_body() validates the payload "
        "and calls api_admin_activate_plan(), which calls require_admin(staff_ok=False) "
        "eight lines in. The guard is one call away, not absent - and "
        "test_the_delegating_alias_refuses_a_stranger drives it without a credential to "
        "prove the chain actually runs."
    ),
}


def _walk(routes, out=None):
    """Every leaf route, descending through include_router's wrapper objects.

    This build keeps an included router as an `_IncludedRouter` whose children live on
    `original_router`. Walking `app.routes` alone silently drops them.
    """
    out = [] if out is None else out
    for route in routes:
        if type(route).__name__ == "_IncludedRouter":
            inner = getattr(route, "original_router", None)
            _walk(getattr(inner, "routes", []) or [], out)
        else:
            out.append(route)
    return out


def _staff_routes():
    """(path, methods, endpoint, source) for every route on the staff surface."""
    out = []
    for route in _walk(main.app.routes):
        path = getattr(route, "path", "") or ""
        if not path.startswith(PREFIXES):
            continue
        endpoint = getattr(route, "endpoint", None)
        try:
            source = inspect.getsource(endpoint) if endpoint is not None else ""
        except (OSError, TypeError):
            source = ""
        out.append((path, sorted(getattr(route, "methods", []) or []), endpoint, source))
    return out


def test_the_walk_finds_the_staff_surface():
    """A walk that silently found nothing would pass every assertion below."""
    routes = _staff_routes()
    assert len(routes) >= 180, (
        "the route walk found %d routes under %s, which is too few to be the staff "
        "surface: either app.routes changed shape or the prefix filter is wrong"
        % (len(routes), " and ".join(PREFIXES))
    )


def test_every_staff_route_carries_a_guard_or_a_reason():
    unguarded = []
    for path, methods, endpoint, source in _staff_routes():
        if any(token in source for token in GUARD_TOKENS):
            continue
        if path in ALLOWLIST:
            continue
        name = getattr(endpoint, "__name__", "?")
        unguarded.append("%s %s -> %s()" % (",".join(methods) or "?", path, name))
    assert not unguarded, (
        "these staff routes carry no guard call in their own source and have no "
        "allowlist entry:\n  " + "\n  ".join(sorted(unguarded))
        + "\n\nAdd the guard the route is supposed to have. If it is guarded by a call "
          "one delegation away, add an ALLOWLIST entry that says which function holds "
          "the guard, and add a behavioural case beside this file that drives it without "
          "a credential - a comment is not a guard."
    )


def test_no_allowlist_entry_is_stale():
    """An entry for a route that is now guarded, or gone, hides the next real gap."""
    by_path = {path: source for path, _methods, _endpoint, source in _staff_routes()}
    problems = []
    for path, reason in ALLOWLIST.items():
        if not reason or len(reason) < 40:
            problems.append("%s has no written reason" % path)
        if path not in by_path:
            problems.append("%s is allowlisted but is no longer a route" % path)
        elif any(token in by_path[path] for token in GUARD_TOKENS):
            problems.append(
                "%s now carries a guard call, so its allowlist entry is stale and must "
                "come out" % path)
    assert not problems, "\n".join(problems)


def test_the_support_bot_guard_is_the_owner_session_guard():
    """`_guarded(` counts as a guard only while it is pointed at a real one."""
    source = Path(HERE / "routers" / "support_bot_router.py").read_text(encoding="utf-8")
    assert 'control_guard = ctx["control_owner_session_guard"]' in source, (
        "the support-bot router no longer binds control_guard to the owner session guard, "
        "so `_guarded(` is no longer evidence of a guard and must come out of GUARD_TOKENS"
    )
    assert "def _guarded(guard, request, mutating: bool)" in source, (
        "_guarded changed shape; check that it still calls the guard it is handed"
    )
    assert "guard(request, mutating=mutating)" in source, (
        "_guarded no longer calls the guard it is handed"
    )


def test_the_delegating_alias_refuses_a_stranger():
    """The one route whose guard is a call away: prove the chain runs, not just exists."""
    from fastapi.testclient import TestClient

    client = TestClient(main.app)
    reply = client.post("/api/admin/manual-plan-activate",
                        json={"tsap_id": "TSAP-NOBODY", "plan": "S_99"})
    assert reply.status_code in (401, 403), (
        "the delegating alias answered %d to a request with no credential; it must "
        "refuse, which is what proves api_admin_activate_plan's require_admin is reached"
        % reply.status_code
    )
