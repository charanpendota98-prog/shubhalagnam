"""Control-portal login throttling: properties a stranger must not be able to break.

Written to fail against the old limiter (a per-username bucket that counted successes
and blocked the username for everyone) and to pass against a limiter keyed on the source.

    python3 backend/test_control_login_throttle.py      # exit 0 = every property holds
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

OWNER = "owner-under-test"
OWNER_PASSWORD = "correct-horse-battery-staple-1"

import control_auth  # noqa: E402

os.environ["CONTROL_ACCOUNTS_JSON"] = (
    '{"owner": {"username": "%s", "password_hash": "%s"}}'
    % (OWNER, control_auth.password_hash(OWNER_PASSWORD))
)
os.environ.pop("CONTROL_ALLOW_PLAINTEXT_BOOTSTRAP", None)
os.environ["APP_ENV"] = "production"


def _request(ip):
    from starlette.requests import Request
    scope = {
        "type": "http", "method": "POST", "path": "/api/control/login",
        "headers": [(b"x-forwarded-for", ip.encode())],
        "client": (ip, 12345), "server": ("testserver", 80), "scheme": "https",
        "query_string": b"", "root_path": "",
    }
    return Request(scope)


def _reset():
    for name in ("_LOGIN_ATTEMPTS", "_FAILS_BY_SOURCE", "_FAILS_BY_PAIR", "_SESSIONS"):
        store = getattr(control_auth, name, None)
        if isinstance(store, dict):
            store.clear()


def _attempt(username, password, ip):
    try:
        return "ok", control_auth.login(username, password, _request(ip))
    except Exception as exc:
        status = getattr(exc, "status_code", None)
        if status is None:
            raise
        return "refused", status


def test_attacker_cannot_lock_the_owner_out():
    _reset()
    for _ in range(20):
        _attempt(OWNER, "wrong-password", "203.0.113.5")
    kind, value = _attempt(OWNER, OWNER_PASSWORD, "198.51.100.9")
    assert kind == "ok", f"owner locked out by a stranger's attempts (got {kind} {value})"


def test_rotating_usernames_is_throttled():
    _reset()
    throttled_at = None
    for i in range(30):
        kind, value = _attempt(f"nobody-{i}", "wrong-password", "203.0.113.6")
        if kind == "refused" and value == 429:
            throttled_at = i
            break
    assert throttled_at is not None, "30 attempts from one source, a new username each, were never throttled"


def test_successful_logins_do_not_spend_the_budget():
    _reset()
    for i in range(12):
        kind, value = _attempt(OWNER, OWNER_PASSWORD, "198.51.100.10")
        assert kind == "ok", f"successful login #{i + 1} was refused with {value}"


def test_throttling_one_source_does_not_throttle_another():
    _reset()
    for _ in range(30):
        _attempt("nobody", "wrong-password", "203.0.113.7")
    kind, value = _attempt(OWNER, OWNER_PASSWORD, "198.51.100.11")
    assert kind == "ok", f"an unrelated source was refused after another misbehaved ({kind} {value})"


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"PASS  {t.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL  {t.__name__}: {exc}")
        except Exception as exc:
            failed += 1
            print(f"ERROR {t.__name__}: {type(exc).__name__}: {exc}")
    print(f"{len(tests) - failed}/{len(tests)} properties hold")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
