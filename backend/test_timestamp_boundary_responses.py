"""Guard: no response from the running app carries a naive timestamp.

The unit tests in test_timestamp_boundary.py prove the rewriter's rules. This
file proves the wiring: it builds the real application and reads real responses,
so a route that bypasses the middleware - a raw Response, a streamed body, a
handler that builds its own JSONResponse - fails here even though the rewriter
itself is fine.

Named limit: this covers the endpoints it calls. It cannot cover an endpoint it
never reaches, and it cannot see a timestamp a consumer reformats. The consumer
side is covered by rendering the five member-facing screens, not by this file.
"""
import re

NAIVE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?$")


def naive_timestamps(value, path=""):
    found = []
    if isinstance(value, str):
        if NAIVE.match(value):
            found.append((path, value))
    elif isinstance(value, dict):
        for key, item in value.items():
            found.extend(naive_timestamps(item, "%s.%s" % (path, key)))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found.extend(naive_timestamps(item, "%s[%d]" % (path, index)))
    return found


def _check(path):
    from starlette.testclient import TestClient
    import main

    response = TestClient(main.app).get(path)
    assert response.status_code == 200, "%s -> %s" % (path, response.status_code)
    found = naive_timestamps(response.json())
    assert not found, "%s returned naive timestamps: %s" % (path, found[:5])


def test_health_response_carries_no_naive_timestamp():
    _check("/api/health")


def test_auth_capabilities_response_carries_no_naive_timestamp():
    _check("/api/auth/capabilities")


def test_support_bot_config_carries_no_naive_timestamp():
    _check("/api/support-bot/config")


def test_the_walker_detects_a_naive_value():
    # A guard that cannot fail is not a guard: the same walk must find one.
    assert naive_timestamps({"at": "2026-12-21T07:20:27"}) == [(".at", "2026-12-21T07:20:27")]
    assert naive_timestamps({"at": "2026-12-21T07:20:27+00:00"}) == []


def _run_all():
    """Run every test_ function in this file and say how many ran.

    The gate runs each backend/test_*.py with `python`, not pytest, so a file
    that defines its tests and calls none of them prints nothing and proves
    nothing. The count is printed with the result because "0 failed" says
    nothing without the number it is out of, and a guard that examined nothing
    must not be able to look like a guard that found nothing.
    """
    import traceback

    tests = [(name, obj) for name, obj in sorted(globals().items())
             if name.startswith("test_") and callable(obj)]
    if not tests:
        print("REFUSED: this file defines no test functions, so it examined nothing")
        return 1
    failures = []
    for name, fn in tests:
        try:
            fn()
        except Exception:
            failures.append(name)
            print("FAIL %s" % name)
            traceback.print_exc()
        else:
            print("PASS %s" % name)
    print("RESULT: %d passed / %d failed (%d test functions examined)"
          % (len(tests) - len(failures), len(failures), len(tests)))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(_run_all())
