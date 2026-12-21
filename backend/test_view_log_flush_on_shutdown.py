"""A restart must not drop the read rows the log has not written yet.

Grant and setting rows are written straight through. A *read* row is queued in memory
and written when the queue fills, when the owner opens their log, or when the process
shuts down (profile_grants, rule 7). Until this check existed nothing flushed the queue
on the way down, so every pm2 restart dropped up to 24 rows, and a deploy restarts the
backend every time.

This check reproduces the failure it prevents rather than asserting that a function was
called. It drives the real lifespan through TestClient, which runs the same startup and
shutdown halves uvicorn runs, then reads the log file the way a member's page does. On
the code before the fix, the queued row is still buffered when the context exits and the
file never receives it.

It also covers the other half of a restart: a row a mutation recorded while the primary
log was failing sits in the gap file, and startup is the only moment it lands without
somebody opening a log page.

The read is driven with the member token header, not the session cookie. CI's backend
matrix pins MEMBER_COOKIE_SESSIONS=0, and under that setting the app ignores
mv_member_session, so a cookie-authenticated read is anonymous: /api/search still
answers 200 with the public teaser, no viewer is attached, and no read row is ever
queued. That made this check pass locally and fail in the gate (#614). The header is the
mode the rest of this suite uses, and it authenticates in both modes.
"""
from __future__ import annotations

import json
import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "prod")
os.environ.setdefault("TSAP_AUTH_SECRET", "a" * 64)
os.environ.setdefault("ADMIN_KEY", "b" * 32)
os.environ.setdefault("STAFF_KEY", "c" * 32)
os.environ.setdefault("TSAP_API_KEY", "d" * 32)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("view-log-flush")

import backup39  # noqa: E402
import main  # noqa: E402
import profile_grants as G  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

OWNER, VIEWER = "SYN7001", "SYN7002"
GAP_ROW_ID = "gaprow7001"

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


main.DB_USERS[:] = [
    {"tsap_id": OWNER, "phone": "9000070001", "full_name": "Synthetic Flush Owner",
     "gender": "Bride", "status": "approved", "is_approved": True, "is_active": True,
     "age": 29, "star": "Rohini", "rasi": "Vrishabha", "gothram": "Kashyapa",
     "email": "owner7001@example.invalid"},
    {"tsap_id": VIEWER, "phone": "9000070002", "full_name": "Synthetic Flush Viewer",
     "gender": "Groom", "status": "approved", "is_approved": True, "is_active": True,
     "age": 31, "email": "viewer7002@example.invalid"},
]
assert main._persist_core_state()

# Background work that is not part of this question.
main.start_worker = lambda: False
main.start_wa_worker = lambda: False
main.RETENTION.start_daily = lambda *args, **kwargs: None
backup39.auto_snapshot = lambda tag="auto": ""


def log_lines() -> list:
    path = G.log_path()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return [line for line in handle if line.strip()]
    except OSError:
        return []


# A row a previous process recorded while the primary log was failing.
gap_path = G._gap_log_path()
os.makedirs(os.path.dirname(gap_path), exist_ok=True)
with open(gap_path, "w", encoding="utf-8") as handle:
    handle.write(json.dumps({"id": GAP_ROW_ID, "at": "2026-12-20T00:00:00+00:00",
                             "event": "grant", "owner_id": OWNER, "viewer_id": VIEWER,
                             "field": "birth_details", "surface": "grant", "gap": True},
                            sort_keys=True) + "\n")

with TestClient(main.app) as client:
    check("startup folds the audit row the previous run left behind",
          any(GAP_ROW_ID in line for line in log_lines()),
          f"gap file still present: {os.path.exists(gap_path)}")

    viewer_headers = {"X-TSAP-Token": main.sign_token(VIEWER)}
    response = client.get(f"/api/search/{OWNER}", headers=viewer_headers)
    check("the profile read is served", response.status_code == 200, response.status_code)
    check("the read is signed in, not anonymous", response.json().get("can_view_profile") is True,
          str(response.json().get("can_view_profile")))

    queued = len(G._VIEW_BUFFER)
    written = [line for line in log_lines() if '"view_allowed"' in line]
    check("the read row is queued and not yet on disk", queued >= 1 and not written,
          f"queued={queued} written={len(written)}")

    check("nothing but the gap row has been written while the process runs",
          all('"view_allowed"' not in line for line in log_lines()), log_lines()[-1:])

after = log_lines()
view_rows = [line for line in after if '"view_allowed"' in line]
check("shutdown writes the queued read rows", len(view_rows) >= 1,
      f"rows on disk: {len(after)}")
check("the queue is empty after shutdown", len(G._VIEW_BUFFER) == 0, len(G._VIEW_BUFFER))

row = json.loads(view_rows[0]) if view_rows else {}
# The field is astro, not birth_details: the read this script makes is GET /api/search,
# which serves the star, the rasi and the gothram under the default public mode, and no
# date of birth, time or place leaves the server. It used to be recorded as
# "birth_details", which told the member their birth details had been opened when they
# had not. The gap row written above keeps field "birth_details" because a grant really
# is a birth-details grant; only the view row moved.
check("the written row names the viewer, the field and the surface",
      row.get("viewer_id") == VIEWER and row.get("field") == "astro"
      and row.get("surface") == "profile",
      row)
check("the written row carries no field value",
      not any(value in json.dumps(row) for value in ("Rohini", "Vrishabha", "Kashyapa")),
      row)

print(f"RESULT: {passed} passed / {failed} failed")
if failed:
    raise SystemExit(1)
