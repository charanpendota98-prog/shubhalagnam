"""Birth/horoscope visibility must not be an ID oracle on public astro reads.

All profiles and grants are synthetic, and every persistence path is isolated to a
throwaway test directory. These tests exercise the exact public HTTP routes, not live.
"""
from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("astro-visibility-oracle")
os.environ.update(
    TSAP_AUTH_MODE="prod",
    TSAP_AUTH_SECRET=secrets.token_hex(32),
    APP_ENV="production",
    ADMIN_KEY=secrets.token_hex(32),
    STAFF_KEY=secrets.token_hex(32),
    TSAP_API_KEY=secrets.token_hex(32),
)

import main as M  # noqa: E402
import profile_grants as G  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)


def _member(tsap_id: str, gender: str, *, status: str = "approved", active: bool = True):
    approved = status == "approved"
    return {
        "tsap_id": tsap_id,
        "phone": "9000000000",
        "full_name": "Synthetic " + tsap_id,
        "gender": gender,
        "status": status,
        "is_approved": approved,
        "is_active": active,
        "age": 29,
        "dob": "1995-01-01",
        "birth_time": "12:00",
        "birth_place": "Synthetic Town",
        "star": "SyntheticStar",
        "rasi": "SyntheticRasi",
        "gothram": "SyntheticGothram",
        "photo_private": True,
        "privacy_mode": "private",
    }


def _world(seed: int):
    ids = {name: f"MV{seed + offset:06d}" for offset, name in enumerate(
        ("public_bride", "public_groom", "restricted", "hidden", "unapproved", "blocked", "viewer", "granted_viewer"),
        start=101,
    )}
    members = [
        _member(ids["public_bride"], "Bride"),
        _member(ids["public_groom"], "Groom"),
        _member(ids["restricted"], "Bride"),
        _member(ids["hidden"], "Bride", status="hidden", active=False),
        _member(ids["unapproved"], "Bride", status="pending"),
        _member(ids["blocked"], "Bride"),
        _member(ids["viewer"], "Groom"),
        _member(ids["granted_viewer"], "Groom"),
    ]
    # Different public values make the gothram route exercise its comparison branch.
    members[1]["gothram"] = "SyntheticGothramOther"
    M.DB_USERS[:] = members
    M._reindex_users()
    M.DB_BLOCKS[:] = [{"owner": ids["blocked"], "blocked": ids["viewer"]}]
    G.set_setting(ids["restricted"], G.FIELD_BIRTH, G.MODE_PER_VIEWER)
    G.grant(ids["restricted"], ids["granted_viewer"], G.FIELD_BIRTH, days=1)
    assert M._persist_core_state()
    return ids


def _headers(tsap_id: str):
    return {"X-TSAP-Token": M.sign_token(tsap_id)}


def _get(surface: str, target: str, partner: str, headers=None):
    if surface == "guna":
        return client.get("/api/astro/guna", params={"bride_id": target, "groom_id": partner}, headers=headers)
    if surface == "dosha":
        return client.get(f"/api/astro/dosha/{target}", headers=headers)
    if surface == "chart":
        return client.get(f"/api/astro/chart/{target}", headers=headers)
    if surface == "porutham":
        return client.get("/api/porutham", params={"bride": target, "groom": partner}, headers=headers)
    if surface == "gothram":
        return client.get("/api/gothram/check", params={"a": target, "b": partner}, headers=headers)
    raise AssertionError(surface)


def _assert_same_refusal(responses):
    # The bytes assertion is the regression contract. Status equality alone permits
    # a message/body difference that still reveals which ID exists.
    assert all(response.content == responses[0].content for response in responses[1:])
    assert all(response.status_code == 404 for response in responses)


def test_guna_refusals_are_byte_identical_for_missing_hidden_unapproved_blocked_and_restricted():
    ids = _world(100)
    missing = f"MV{999000:06d}"
    viewer_headers = _headers(ids["viewer"])
    responses = [
        _get("guna", missing, ids["public_groom"]),
        _get("guna", ids["hidden"], ids["public_groom"]),
        _get("guna", ids["unapproved"], ids["public_groom"]),
        _get("guna", ids["restricted"], ids["public_groom"]),
        _get("guna", missing, ids["public_groom"], viewer_headers),
        _get("guna", ids["blocked"], ids["public_groom"], viewer_headers),
    ]
    _assert_same_refusal(responses)


def test_dosha_refusals_are_byte_identical_for_missing_hidden_unapproved_blocked_and_restricted():
    ids = _world(200)
    missing = f"MV{999001:06d}"
    viewer_headers = _headers(ids["viewer"])
    responses = [
        _get("dosha", missing, ""),
        _get("dosha", ids["hidden"], ""),
        _get("dosha", ids["unapproved"], ""),
        _get("dosha", ids["restricted"], ""),
        _get("dosha", missing, "", viewer_headers),
        _get("dosha", ids["blocked"], "", viewer_headers),
    ]
    _assert_same_refusal(responses)


def test_chart_refusals_are_byte_identical_for_missing_hidden_unapproved_blocked_and_restricted():
    ids = _world(300)
    missing = f"MV{999002:06d}"
    viewer_headers = _headers(ids["viewer"])
    responses = [
        _get("chart", missing, ""),
        _get("chart", ids["hidden"], ""),
        _get("chart", ids["unapproved"], ""),
        _get("chart", ids["restricted"], ""),
        _get("chart", missing, "", viewer_headers),
        _get("chart", ids["blocked"], "", viewer_headers),
    ]
    _assert_same_refusal(responses)


def test_porutham_refusals_are_byte_identical_for_missing_hidden_unapproved_blocked_and_restricted():
    ids = _world(400)
    missing = f"MV{999003:06d}"
    viewer_headers = _headers(ids["viewer"])
    responses = [
        _get("porutham", missing, ids["public_groom"]),
        _get("porutham", ids["hidden"], ids["public_groom"]),
        _get("porutham", ids["unapproved"], ids["public_groom"]),
        _get("porutham", ids["restricted"], ids["public_groom"]),
        _get("porutham", missing, ids["public_groom"], viewer_headers),
        _get("porutham", ids["blocked"], ids["public_groom"], viewer_headers),
    ]
    _assert_same_refusal(responses)


def test_gothram_refusals_are_byte_identical_for_missing_hidden_unapproved_blocked_and_restricted():
    ids = _world(500)
    missing = f"MV{999004:06d}"
    viewer_headers = _headers(ids["viewer"])
    responses = [
        _get("gothram", missing, ids["public_groom"]),
        _get("gothram", ids["hidden"], ids["public_groom"]),
        _get("gothram", ids["unapproved"], ids["public_groom"]),
        _get("gothram", ids["restricted"], ids["public_groom"]),
        _get("gothram", missing, ids["public_groom"], viewer_headers),
        _get("gothram", ids["blocked"], ids["public_groom"], viewer_headers),
    ]
    _assert_same_refusal(responses)


def _assert_real_answer(surface: str, response, target: str, partner: str):
    assert response.status_code == 200, response.content
    payload = response.json()
    if surface == "guna":
        assert payload.get("available") is False
        assert payload.get("calculation_available") is False
        assert payload.get("status") == "jathakam_review_required"
        assert payload.get("bride_id") == target and payload.get("groom_id") == partner
        assert set(payload.get("evidence", {})) == {"bride", "groom"}
    elif surface == "dosha":
        assert payload.get("success") is True
        assert payload.get("tsap_id") == target
        assert payload.get("status") == "jathakam_review_required"
        assert "evidence_state" in payload and payload.get("flags") == []
    elif surface == "chart":
        assert payload.get("success") is False
        assert payload.get("tsap_id") == target
        assert payload.get("status") == "jathakam_review_required"
        assert "evidence_state" in payload and payload.get("houses") == []
    elif surface == "porutham":
        assert payload.get("available") is False
        assert payload.get("calculation_available") is False
        assert payload.get("status") == "jathakam_required"
        assert set(payload.get("evidence", {})) == {"bride", "groom"}
    elif surface == "gothram":
        assert payload.get("success") is True
        assert payload.get("a") == target and payload.get("b") == partner
        assert isinstance(payload.get("same"), bool)
        assert payload.get("blocked") is False
    else:
        raise AssertionError(surface)


def _assert_surface_positive(surface: str, seed: int):
    ids = _world(seed)
    G.set_setting(ids["restricted"], G.FIELD_BIRTH, G.MODE_PER_VIEWER)
    cases = [
        (_get(surface, ids["public_bride"], ids["public_groom"]), ids["public_bride"], ids["public_groom"]),
        (_get(surface, ids["restricted"], ids["public_groom"], _headers(ids["restricted"])),
         ids["restricted"], ids["public_groom"]),
        (_get(surface, ids["restricted"], ids["public_groom"], _headers(ids["granted_viewer"])),
         ids["restricted"], ids["public_groom"]),
    ]
    for response, target, partner in cases:
        _assert_real_answer(surface, response, target, partner)


def test_guna_still_serves_public_owner_and_named_viewer():
    _assert_surface_positive("guna", 600)


def test_dosha_still_serves_public_owner_and_named_viewer():
    _assert_surface_positive("dosha", 700)


def test_chart_still_serves_public_owner_and_named_viewer():
    _assert_surface_positive("chart", 800)


def test_porutham_still_serves_public_owner_and_named_viewer():
    _assert_surface_positive("porutham", 900)


def test_gothram_still_serves_public_owner_and_named_viewer():
    _assert_surface_positive("gothram", 1000)
