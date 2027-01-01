"""Putting a paid plan on a member is a money act, and one rule answers it.

Three routes granted the same thing with three different answers. `/api/admin/grant-plan` and
`/api/admin/upgrade-user` called `require_admin(staff_ok=True)`, so a worker, moderator or
support session could put a paid plan on a member - including `ADMIN_COMPLIMENTARY`, which
grants it for nothing. `/api/admin/profiles/{id}/activate-plan` and
`/api/admin/manual-plan-activate` called `require_admin(staff_ok=False)`, so the same act was
owner-only there. The console's `/api/control/profile/{id}/upgrade` already answered with
`_CONTROL_FINANCE_ROLES`: owner and finance.

So the permission depended on which URL an operator picked. The decision is owner plus finance
everywhere, which is the console's answer rather than a new one, and finance is included
deliberately: narrowing these to owner-only would have been a different decision.

What is pinned here:

* a support, worker or moderator session is refused on all four routes, with the same status
  and the same reason, so the refusal cannot become an oracle about which route was found;
* a finance session is accepted on all four, because owner-plus-finance is the rule;
* the owner is accepted on all four, by session and by operator key;
* a complimentary grant still records who granted it in `credit_history`, and a paid grant
  still refuses a payment reference that is already on file - the audit has to survive the
  permission change.

Isolated stores, synthetic records only.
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

isolate_test_stores("plan-grant-permissions")
os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce",
                  ADMIN_KEY="dev-admin-key-plan-grant",
                  TSAP_AUTH_SECRET="isolated-plan-grant-secret-" + "x" * 32)
from fastapi.testclient import TestClient  # noqa: E402

import control_auth as CA  # noqa: E402
import hardening  # noqa: E402
import main as M  # noqa: E402

CLIENT = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}
PASSWORD = "SyntheticPlanGrant2026!"
ROLES = ["owner", "finance", "worker", "moderator", "support"]

os.environ["CONTROL_ACCOUNTS_JSON"] = json.dumps(
    {role: {"username": role, "password_hash": CA.password_hash(PASSWORD)} for role in ROLES})

# The four routes that grant a plan, and how each one takes the member id.
GRANT_ROUTES = [
    "/api/admin/grant-plan",
    "/api/admin/upgrade-user",
    "/api/admin/profiles/{id}/activate-plan",
    "/api/admin/manual-plan-activate",
]


@pytest.fixture
def store(monkeypatch):
    before = list(M.DB_USERS)
    payments_before = list(M.DB_PAYMENTS)
    M.DB_USERS[:] = []
    M.DB_PAYMENTS[:] = []
    yield
    M.DB_USERS[:] = before
    M.DB_PAYMENTS[:] = payments_before
    M._reindex_users()


_counter = {"n": 0}


def _member(**fields) -> str:
    _counter["n"] += 1
    n = _counter["n"]
    tsap_id = "MV9%05d" % n
    record = {"tsap_id": tsap_id, "full_name": "Synthetic Plan %d" % n,
              "phone": "93000%05d" % n, "gender": "Bride", "district": "Nalgonda",
              "caste": "Reddy", "status": "approved", "is_approved": True,
              "credits": 0, "plan": "FREE", "created_at": "2026-12-20T10:00:00"}
    record.update(fields)
    M.DB_USERS.append(record)
    M._reindex_users()
    return tsap_id


def _record(tsap_id: str) -> dict:
    return next(u for u in M.DB_USERS if u.get("tsap_id") == tsap_id)


def _paid_body(tsap_id: str, utr: str) -> dict:
    return {"tsap_id": tsap_id, "plan": "S_99", "method": "UPI_QR", "utr": utr,
            "amount": int(M.INTEREST_PLANS["S_99"]["price"])}


def _grant(route: str, tsap_id: str, utr: str, headers: dict):
    path = route.format(id=tsap_id)
    return CLIENT.post(path, json=_paid_body(tsap_id, utr), headers=headers)


def _login(role: str) -> dict:
    r = CLIENT.post("/api/control/login", json={"username": role, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"X-Control-CSRF": r.json()["csrf"]}


def _logout() -> None:
    CLIENT.post("/api/control/logout")


@pytest.fixture(autouse=True)
def _clean_session():
    yield
    CLIENT.post("/api/control/logout")


# ------------------------------------------------------- 1. the refusal
@pytest.mark.parametrize("role", ["worker", "moderator", "support"])
def test_a_non_finance_session_cannot_grant_a_plan_on_any_route(store, role):
    headers = _login(role)
    answers = []
    for route in GRANT_ROUTES:
        tsap_id = _member()
        r = _grant(route, tsap_id, "UTR 9000001", headers)
        answers.append((route, r.status_code, r.json().get("detail")))
        after = _record(tsap_id)
        print("%-9s %-44s status=%s plan=%s credits=%s" % (
            role, route, r.status_code, after.get("plan"), after.get("credits")))
        assert r.status_code == 403, "%s granted a paid plan on %s" % (role, route)
        assert after.get("plan") == "FREE", "the refusal must not change the plan"
        assert int(after.get("credits") or 0) == 0, "the refusal must not add credits"
    # Same status and same reason everywhere: a refusal that differs by route tells the
    # caller which route it found, which is the oracle this whole change removes.
    statuses = {status for _route, status, _detail in answers}
    reasons = {json.dumps(detail, sort_keys=True, ensure_ascii=False) for _r, _s, detail in answers}
    assert statuses == {403}
    assert len(reasons) == 1, "the refusal differs between routes: %s" % reasons


# ------------------------------------------------------- 2. finance is the point
def test_a_finance_session_can_grant_a_plan_on_all_four_routes(store):
    headers = _login("finance")
    for n, route in enumerate(GRANT_ROUTES):
        tsap_id = _member()
        r = _grant(route, tsap_id, "UTR 91000%02d" % n, headers)
        print("finance %-46s %s" % (route, r.status_code))
        assert r.status_code == 200, "finance was refused on %s: %s" % (route, r.text)
        after = _record(tsap_id)
        assert after.get("plan") == "S_99"
        assert int(after.get("credits") or 0) > 0


# ------------------------------------------------------- 3. the owner, both ways in
def test_the_owner_session_can_grant_a_plan_on_all_four_routes(store):
    headers = _login("owner")
    for n, route in enumerate(GRANT_ROUTES):
        tsap_id = _member()
        r = _grant(route, tsap_id, "UTR 92000%02d" % n, headers)
        print("owner session %-42s %s" % (route, r.status_code))
        assert r.status_code == 200, r.text


def test_the_operator_key_can_still_grant_a_plan(store):
    tsap_id = _member()
    r = _grant("/api/admin/grant-plan", tsap_id, "UTR 9300001", ADMIN)
    assert r.status_code == 200, r.text
    assert _record(tsap_id).get("plan") == "S_99"


# ------------------------------------------------------- 4. the audit survives
def test_a_complimentary_grant_records_who_granted_it(store):
    headers = _login("finance")
    tsap_id = _member()
    body = {"tsap_id": tsap_id, "plan": "S_99", "method": "ADMIN_COMPLIMENTARY",
            "notes": "Synthetic complimentary grant for a support case"}
    r = CLIENT.post("/api/admin/grant-plan", json=body, headers=headers)
    assert r.status_code == 200, r.text
    after = _record(tsap_id)
    assert after.get("plan") == "S_99"
    entry = (after.get("credit_history") or [])[-1]
    print("credit_history entry:", {k: entry.get(k) for k in ("by", "reason", "note")})
    assert entry.get("by") == "finance", "the trail must say which role granted it"
    assert str(entry.get("reason") or "").startswith("admin_complimentary_plan_")


def test_a_payment_reference_already_on_file_is_still_refused(store):
    headers = _login("finance")
    first = _member()
    r = _grant("/api/admin/grant-plan", first, "UTR 9400001", headers)
    assert r.status_code == 200, r.text
    second = _member()
    r = _grant("/api/admin/grant-plan", second, "UTR 9400001", headers)
    print("duplicate proof:", r.status_code, str(r.json().get("detail"))[:80])
    assert r.status_code == 409, "the duplicate payment reference was accepted"
    assert _record(second).get("plan") == "FREE"
