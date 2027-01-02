"""Focused regression tests for request correlation and cheap abuse guards."""
from __future__ import annotations

import json
import os
import re
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "on")
os.environ.setdefault("OTP_DEV_MODE", "false")
# Two checks below assert the CSRF guard and that no bearer token is serialized for
# JavaScript, and both only exist when member cookie sessions are on, so this script
# states that mode as a requirement rather than inheriting it. setdefault would lose
# to a job-level MEMBER_COOKIE_SESSIONS=0, which is exactly the case this is for.
os.environ["MEMBER_COOKIE_SESSIONS"] = "1"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("request-safety")

from fastapi.testclient import TestClient  # noqa: E402
import main as M  # noqa: E402
import hardening as H  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)
client.cookies.set(H.MEMBER_SESSION_COOKIE, H.sign_token("NO-SUCH-MEMBER"))
client.cookies.set(H.MEMBER_CSRF_COOKIE, "csrf-test-token")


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


response = client.get("/api/plans")
request_id = response.headers.get("x-request-id", "")
check("public responses carry a bounded request correlation id",
      response.status_code == 200 and re.fullmatch(r"[A-Za-z0-9._-]{8,80}", request_id) is not None,
      request_id)

supplied = client.get("/api/plans", headers={"X-Request-ID": "client-trace_2026-01"})
check("valid caller correlation ids are preserved", supplied.headers.get("x-request-id") == "client-trace_2026-01",
      supplied.headers.get("x-request-id"))

malformed = client.get("/api/plans", headers={"X-Request-ID": "bad value with spaces"})
check("malformed correlation ids are replaced rather than reflected", malformed.headers.get("x-request-id") != "bad value with spaces"
      and re.fullmatch(r"[A-Za-z0-9._-]{8,80}", malformed.headers.get("x-request-id", "")) is not None,
      malformed.headers.get("x-request-id"))

oversized = client.post("/api/register", headers={"Content-Length": str(9 * 1024 * 1024)})
check("registration rejects oversized bodies before multipart work", oversized.status_code == 413,
      oversized.text[:180])

csrf_missing = client.post("/api/interest/respond", json={})
check("cookie-authenticated member mutations require CSRF", csrf_missing.status_code == 403,
      csrf_missing.text[:180])
csrf_valid = client.post("/api/interest/respond", headers={"X-CSRF-Token": "csrf-test-token"}, json={})
# 403 carries two meanings now, so the code alone cannot say which one happened: a CSRF
# failure is {"error": "csrf_required"} and an ownership refusal is
# {"reason": "not_record_owner"}. This asserts the reason, which is what a client has to
# branch on; asserting status != 403 would fail for the second meaning and asserting
# status == 403 would pass for a CSRF failure.
def _refusal(body):
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, dict):
        return detail.get("reason") or detail.get("error")
    return body.get("error") if isinstance(body, dict) else None

csrf_valid_body = csrf_valid.json() if "json" in (csrf_valid.headers.get("content-type") or "") else {}
check("a valid CSRF token reaches route authorization",
      csrf_valid.status_code != 403 or _refusal(csrf_valid_body) == "not_record_owner",
      {"status": csrf_valid.status_code, "refusal": _refusal(csrf_valid_body)})
csrf_missing_body = csrf_missing.json() if "json" in (csrf_missing.headers.get("content-type") or "") else {}
check("a CSRF failure is distinguishable from an ownership refusal by its reason",
      csrf_missing.status_code == 403 and _refusal(csrf_missing_body) == "csrf_required",
      {"status": csrf_missing.status_code, "refusal": _refusal(csrf_missing_body)})
check("cookie-session mode does not serialize bearer tokens for JavaScript",
      H.MEMBER_COOKIE_SESSIONS and M._browser_auth_token("secret-token") == "")

check("expensive public reads have explicit route limits",
      H.RL_RULES.get("GET /api/search") == (120, 60)
      and H.RL_RULES.get("GET /api/facets") == (120, 60), H.RL_RULES)

admin_health_denied = client.get("/api/admin/health")
check("operational health is not public", admin_health_denied.status_code == 403,
      admin_health_denied.status_code)
admin_health = client.get("/api/admin/health", headers={"X-Admin-Key": H.ADMIN_KEY})
check("admin health retains detailed diagnostics behind auth",
      admin_health.status_code == 200
      and "counts" in admin_health.json()
      and "pay_mode" in admin_health.json(),
      admin_health.text[:180])

_original_app_env = os.environ.get("APP_ENV")
os.environ["APP_ENV"] = "production"
try:
    production_health = client.get("/api/health")
    production_body = production_health.json()
    check("production health is a minimal public liveness response",
          production_health.status_code == 200
          and "counts" not in production_body
          and "pay_mode" not in production_body
          and "wa_queue" not in production_body,
          production_body)
    # THE PUBLIC CONTRACT, restated 2027-01-01. This endpoint exists so something outside the
    # box can tell whether the system of record is reachable - an authenticated monitor is a
    # thing we do not have. So the COARSE STATE WORD is public on purpose: dependencies.store
    # is one of the enumerated words below, and status is "ok" exactly when it is "ok". What
    # stays private is the detail string and the resolved path, because those carry an
    # OSError's absolute path.
    #
    # On a gate runner the store file is absent, so "missing" is the CORRECT reading there and
    # not a failure. This check pins the contract, not the runner's data: an earlier version
    # of it asserted status == "ok" and went red on every runner for exactly that reason.
    store_word = (production_body.get("dependencies") or {}).get("store")
    serialised = json.dumps(production_body, sort_keys=True)
    check("production health reports the store as one enumerated state word",
          store_word in {"ok", "missing", "unreadable", "corrupt", "timeout", "error"},
          production_body)
    # Over the WHOLE serialised body, not just the dependencies object: a path that leaked
    # through any other field is the same disclosure.
    check("production health leaks no filesystem path anywhere in the answer",
          "/" not in serialised
          and ".json" not in serialised
          and "quality-state" not in serialised,
          production_body)
    check("production health carries no exception text and no detail on the public payload",
          "detail" not in production_body
          and "detail" not in (production_body.get("dependencies") or {})
          and "Traceback" not in serialised
          and "Errno" not in serialised,
          production_body)
    check("production health's status word agrees with the store word",
          production_body.get("status") in {"ok", "degraded"}
          and production_body.get("status") == ("ok" if store_word == "ok" else "degraded"),
          production_body)
    # The public health answer must be able to say which release it is healthy about. A
    # health endpoint that cannot name its own release is the field two agents cited as
    # provenance on 2026-12-20 when it carried no such fact.
    check("production health names the release it is answering for",
          isinstance(production_body.get("release"), str),
          production_body)
    os.environ["RELEASE_ID"] = "deadbeef"
    try:
        check("an explicit RELEASE_ID wins over the directory name",
              client.get("/api/health").json().get("release") == "deadbeef",
              client.get("/api/health").json())
    finally:
        os.environ.pop("RELEASE_ID", None)
finally:
    if _original_app_env is None:
        os.environ.pop("APP_ENV", None)
    else:
        os.environ["APP_ENV"] = _original_app_env

print(f"RESULT: {passed} passed / {failed} failed")
if failed:
    raise SystemExit(1)
