"""The growth dashboard's server surface, checked from the server.

The /growth page is a staff console. "It is not linked in the navigation" is not
a control: a member who knows the URL, or any signed-out caller, must be refused
by the server for every API the page reads. This suite calls each of those
endpoints three ways — anonymous, member credential, admin credential — and
asserts that only the admin one gets data.

It also pins the one endpoint that is deliberately shared: /api/wa/status answers
the member requests page with an aggregate queue count, so it must return that
count and nothing else to a non-admin caller.

Disposable stores only; no provider network.
"""
from __future__ import annotations

import os
import socket
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from test_storage import isolate_test_stores

isolate_test_stores("growth-staff-surface")
os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true",
                  ADMIN_KEY="growth-surface-test-admin-key-not-a-secret")
import main as M  # noqa: E402
import hardening as H  # noqa: E402

ADMIN_KEY = os.environ["ADMIN_KEY"]
MEMBER_HEADERS = {"x-tsap-token": H.sign_token("FICTIONAL-GROWTH-MEMBER")}
ADMIN_HEADERS = {"x-admin-key": ADMIN_KEY}

# (method, path) for every call the /growth page makes against the backend.
STAFF_CALLS = [
    ("GET", "/api/leads/stats"),
    ("GET", "/api/leads?limit=30"),
    ("GET", "/api/inventory"),
    ("POST", "/api/leads/followup/FICTIONAL-LEAD"),
    ("POST", "/api/wa/pause"),
    ("POST", "/api/wa/resume"),
    ("POST", "/api/wa/reset_day"),
]

# Field names that only a staff console has any use for. If one appears in a
# refused or shared response, the route is handing out the console's data.
STAFF_FIELDS = ("total_profiles", "approved_profiles", "pending_profiles", "castes_covered",
                "districts_covered", "recorded_checks", "sent_total", "antiban", "instances",
                "followup_queued_at", "contact_consent")


@pytest.fixture(autouse=True)
def block_provider_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("External network forbidden in the growth staff-surface test")
    monkeypatch.setattr(socket.socket, "connect", forbidden)


@pytest.fixture(scope="module")
def client():
    return TestClient(M.app, raise_server_exceptions=False)


@pytest.mark.parametrize("method,path", STAFF_CALLS)
def test_anonymous_caller_is_refused(client, method, path):
    response = client.request(method, path)
    assert response.status_code == 403, (method, path, response.status_code, response.text[:200])
    body = response.text
    for field in STAFF_FIELDS:
        assert field not in body, f"{method} {path} leaked {field} to an anonymous caller"


@pytest.mark.parametrize("method,path", STAFF_CALLS)
def test_member_credential_is_refused(client, method, path):
    response = client.request(method, path, headers=MEMBER_HEADERS)
    assert response.status_code == 403, (method, path, response.status_code, response.text[:200])
    body = response.text
    for field in STAFF_FIELDS:
        assert field not in body, f"{method} {path} leaked {field} to a member session"


@pytest.mark.parametrize("method,path", STAFF_CALLS)
def test_admin_credential_still_reaches_the_console(client, method, path):
    response = client.request(method, path, headers=ADMIN_HEADERS)
    # 403 would mean the gate now blocks the dashboard's own operator. A missing
    # fixture (404 lead, 503 unconfigured WhatsApp) is a real answer, not a refusal.
    assert response.status_code != 403, (method, path, response.status_code, response.text[:200])
    assert response.status_code < 500 or response.status_code in (503,), (method, path, response.status_code)


def test_wa_status_gives_a_non_admin_the_queue_count_only(client):
    for headers in ({}, MEMBER_HEADERS):
        response = client.get("/api/wa/status", headers=headers)
        assert response.status_code == 200
        payload = response.json()
        assert payload.get("restricted") is True
        assert set(payload) == {"ok", "restricted", "queued"}, payload
        assert isinstance(payload["queued"], int)
    admin = client.get("/api/wa/status", headers=ADMIN_HEADERS)
    assert admin.status_code == 200
    assert admin.json().get("restricted") is not True
    assert "antiban" in admin.json()


def test_inventory_is_staff_data_not_a_public_stat(client):
    """The inventory card names pending reviews and recorded checks: ops only."""
    anonymous = client.get("/api/inventory")
    assert anonymous.status_code == 403
    member = client.get("/api/inventory", headers=MEMBER_HEADERS)
    assert member.status_code == 403
    admin = client.get("/api/inventory", headers=ADMIN_HEADERS)
    assert admin.status_code == 200
    assert "total_profiles" in admin.json()
