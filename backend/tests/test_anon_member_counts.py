"""A signed-out caller gets no member rows and no count of members.

Synthetic members only, inserted in memory. These tests hold the two routes that
served real data to anonymous callers without a sign-in gate: the home teaser
strip and the search facet counts. Both could be sampled repeatedly, which is an
enumeration route even though each single response looks harmless.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))


@pytest.fixture(scope="module")
def M():
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true")
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores

        isolate_test_stores("anon-member-counts")
    import main

    return main


@pytest.fixture(scope="module")
def client(M):
    from fastapi.testclient import TestClient

    import hardening

    hardening.RL_DISABLED = True
    return TestClient(M.app, raise_server_exceptions=False)


def _seed(M, n=3):
    """Approved, active synthetic members with distinct caste and district."""
    for i in range(n):
        tid = "TSAP-ANON%02d" % i
        if any(str(u.get("tsap_id")) == tid for u in M.DB_USERS):
            continue
        M.DB_USERS.append({
            "tsap_id": tid, "full_name": "Synthetic Anon %d" % i, "gender": "Bride" if i % 2 == 0 else "Groom",
            "age": 26 + i, "dob": "1998-01-15", "caste": "Reddy" if i == 0 else "Kapu",
            "district": "Hyderabad" if i < 2 else "Warangal", "state": "TS",
            "status": "approved", "public_preview_consent": True, "is_approved": True, "is_active": True,
            "photo_status": "approved", "photo_url": "", "photo_urls": [],
            "marital_status": "Never Married", "education": "B.Tech", "job": "Engineer",
            "created_at": "2026-12-01T00:00:00",
        })


def test_anonymous_teaser_strip_returns_no_rows_and_no_total(M, client, monkeypatch):
    monkeypatch.delenv("PUBLIC_MEMBER_COUNTS", raising=False)
    _seed(M)
    r = client.get("/api/home/teasers")
    assert r.status_code == 200
    body = r.json()
    assert body["teasers"] == []
    assert body["count"] == 0
    assert body["total_approved"] == 0, "an exact member count is itself the leak"
    assert body["signin_required"] is True


def test_anonymous_facets_return_no_counts(M, client, monkeypatch):
    monkeypatch.delenv("PUBLIC_MEMBER_COUNTS", raising=False)
    _seed(M)
    r = client.get("/api/facets")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 0
    assert body["signin_required"] is True
    for key, value in body["facets"].items():
        assert value == [], "%s counts must not reach a signed-out caller" % key


def test_the_owner_switch_restores_the_public_strip(M, client, monkeypatch):
    """One setting, so the owner's decision is a variable and not a code change."""
    monkeypatch.setenv("PUBLIC_MEMBER_COUNTS", "on")
    _seed(M)
    r = client.get("/api/home/teasers")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] >= 1
    assert body["total_approved"] >= 1
    assert body["teasers"] and "full_name" not in body["teasers"][0]


def test_the_public_strip_still_carries_no_name_or_contact(M, client, monkeypatch):
    monkeypatch.setenv("PUBLIC_MEMBER_COUNTS", "on")
    _seed(M)
    row = client.get("/api/home/teasers").json()["teasers"][0]
    for forbidden in ("full_name", "phone", "email", "salary", "father_name", "company"):
        assert forbidden not in row, "%s must never reach an anonymous row" % forbidden


def test_a_signed_in_member_still_gets_the_strip_and_the_counts(M, client, monkeypatch):
    """The half that was already safe is not the half that needed proving.

    Anonymous denial and signed-in access must both be asserted, because a helper
    that fails closed would keep every anonymous test green while handing members
    an empty site.
    """
    from hardening import sign_token

    monkeypatch.delenv("PUBLIC_MEMBER_COUNTS", raising=False)
    _seed(M)
    headers = {"X-Tsap-Token": sign_token({"tsap_id": "TSAP-ANON00"})}

    teasers = client.get("/api/home/teasers", headers=headers)
    assert teasers.status_code == 200
    body = teasers.json()
    assert body["count"] >= 1, "a signed-in member must still see the strip"
    assert body["total_approved"] >= 1
    assert "signin_required" not in body

    facets = client.get("/api/facets", headers=headers)
    assert facets.status_code == 200
    fbody = facets.json()
    assert fbody["total"] >= 1, "a signed-in member must still see facet counts"
    assert "signin_required" not in fbody
    assert any(values for values in fbody["facets"].values()), "facets must carry real counts"
