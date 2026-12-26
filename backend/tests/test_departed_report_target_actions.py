"""Warn and hide are refused on a departed report target; ban and dismiss are not.

The reports tab renders every open report, and a report about a member who left still has
to be closed. The row therefore keeps its four actions for a live target and two for a
departed one, because two of the four cannot mean anything once the member has gone:

* warn - a warning is delivered to the member. Nobody is there to receive it, and a stored
  warning would tell the owner a notice went out.
* hide - the profile is already not served, so hiding it records an event that did not
  happen.

Ban stays: it is on the identity, which can return with the same documents and photos.
Dismiss stays: it closes the report.

The endpoint refuses them itself, and the console stops offering them in the same change,
because a hidden button is not a guard. Isolated stores, synthetic records only.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("closed-report-actions")
os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce",
                  ADMIN_KEY="dev-admin-key-report-actions",
                  TSAP_AUTH_SECRET="isolated-report-actions-secret-" + "x" * 32)
from fastapi.testclient import TestClient  # noqa: E402

import control_auth as CA  # noqa: E402
import hardening  # noqa: E402

OWNER_PASSWORD = "SyntheticOwnerReportActions2026!"
os.environ["CONTROL_ACCOUNTS_JSON"] = json.dumps({
    "owner": {"username": "owner", "password_hash": CA.password_hash(OWNER_PASSWORD)},
})

import main as M  # noqa: E402

CLIENT = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}

DEPARTED = "MV-CLOSED-REPORT-DEPARTED"
LIVE = "MV-CLOSED-REPORT-LIVE"


def _member(tsap_id: str, **fields) -> dict:
    record = {"tsap_id": tsap_id, "full_name": "Synthetic " + tsap_id,
              "phone": "90000004" + tsap_id[-2:], "gender": "Bride", "age": 27,
              "district": "Nalgonda", "state": "TS", "caste": "Reddy", "religion": "Hindu",
              "job": "Teacher", "education": "BEd", "credits": 3, "plan": "FREE",
              "created_at": "2026-12-20T10:00:00", "is_approved": False, "status": "pending"}
    record.update(fields)
    return record


@pytest.fixture
def store():
    users = [
        _member(DEPARTED, status="deleted", account_closed=True, account_status="erasure_pending",
                erasure_state="pending"),
        _member(LIVE, status="approved", is_approved=True),
    ]
    reports = [
        {"id": "REP-CLOSED-1", "category": "fake_profile", "category_telugu": "నకిలీ ప్రొఫైల్",
         "severity": "high", "detail": "synthetic report against a departed member",
         "at": "2026-12-22T10:00:00", "reporter_id": LIVE, "target_id": DEPARTED, "status": "open"},
        {"id": "REP-LIVE-1", "category": "fake_profile", "category_telugu": "నకిలీ ప్రొఫైల్",
         "severity": "low", "detail": "synthetic report against a live member",
         "at": "2026-12-22T10:00:00", "reporter_id": DEPARTED, "target_id": LIVE, "status": "open"},
    ]
    users_before, reports_before = list(M.DB_USERS), list(M.DB_REPORTS)
    M.DB_USERS[:] = users
    M.DB_REPORTS[:] = reports
    M._reindex_users()
    yield {"users": {u["tsap_id"]: u for u in users}, "reports": {r["id"]: r for r in reports}}
    M.DB_USERS[:] = users_before
    M.DB_REPORTS[:] = reports_before
    M._reindex_users()


_SESSION = {"csrf": ""}


def _login() -> str:
    if _SESSION["csrf"]:
        return _SESSION["csrf"]
    # The login throttle is process-wide: a directory run shares it with the module before
    # this one, and several logins in one module can trip it. The gate runs one file per
    # process; this keeps a directory run honest too.
    try:
        hardening._RL_BUCKETS.clear()
    except Exception:
        pass
    os.environ["CONTROL_ACCOUNTS_JSON"] = json.dumps({
        "owner": {"username": "owner", "password_hash": CA.password_hash(OWNER_PASSWORD)},
    })
    r = CLIENT.post("/api/control/login", json={"username": "owner", "password": OWNER_PASSWORD})
    assert r.status_code == 200, r.text
    _SESSION["csrf"] = str((r.json() or {}).get("csrf"))
    return _SESSION["csrf"]


def _resolve(control: bool, report_id: str, action: str, csrf: str = ""):
    if control:
        return CLIENT.post(f"/api/control/reports/{report_id}/resolve",
                           json={"action": action, "note": "synthetic decision"},
                           headers={"X-Control-CSRF": csrf})
    return CLIENT.post(f"/api/moderation/resolve/{report_id}",
                       json={"action": action, "note": "synthetic decision"}, headers=ADMIN)


@pytest.mark.parametrize("control", [True, False], ids=["control-route", "admin-route"])
@pytest.mark.parametrize("action", ["warn", "hide"])
def test_warn_and_hide_are_refused_on_a_departed_target(store, control, action):
    csrf = _login() if control else ""
    r = _resolve(control, "REP-CLOSED-1", action, csrf)
    print(action, "on departed ->", r.status_code, r.text[:170])
    assert r.status_code == 409, "the server recorded %s against a departed member" % action
    body = r.json()["detail"]
    assert body["reason"] == "REPORT_TARGET_CLOSED"
    assert body["member_state"] == "departed"
    # Nothing written: the report is still open and the target is untouched.
    assert store["reports"]["REP-CLOSED-1"]["status"] == "open"
    assert store["users"][DEPARTED].get("warnings") in (None, 0)
    assert store["users"][DEPARTED].get("hidden_reason") in (None, "")


@pytest.mark.parametrize("control", [True, False], ids=["control-route", "admin-route"])
def test_ban_and_dismiss_are_allowed_on_a_departed_target(store, control):
    csrf = _login() if control else ""
    r = _resolve(control, "REP-CLOSED-1", "dismiss", csrf)
    print("dismiss on departed ->", r.status_code, r.text[:170])
    assert r.status_code == 200, r.text
    assert r.json()["target_member_state"] == "departed"
    assert store["reports"]["REP-CLOSED-1"]["status"] == "resolved"


def test_ban_on_a_departed_target_still_works_and_says_so(store):
    """A ban is on the identity: the person can register again with the same documents."""
    csrf = _login()
    r = _resolve(True, "REP-CLOSED-1", "ban", csrf)
    print("ban on departed ->", r.status_code, r.text[:170])
    assert r.status_code == 200, r.text
    assert r.json()["target_member_state"] == "departed"
    assert store["users"][DEPARTED].get("is_banned") is True


@pytest.mark.parametrize("action", ["warn", "hide"])
def test_warn_and_hide_still_work_on_a_live_target(store, action):
    """The refusal is about the target's state, not about the actions."""
    csrf = _login()
    r = _resolve(True, "REP-LIVE-1", action, csrf)
    print(action, "on live ->", r.status_code, r.text[:170])
    assert r.status_code == 200, r.text
    assert store["reports"]["REP-LIVE-1"]["status"] == "resolved"
