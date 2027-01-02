"""Every error a member can reach carries both languages, in a shape the client can read.

Mechanism, so a later reader knows what was compared: this test drives the real routes on the
real app and reads the JSON body each one answers with, then asserts the shape of that body.
It does not compare against a copy of the strings, so rewording a sentence cannot make it pass
or fail; what it holds is the contract that the client's extractor depends on.

Why the shape and not the words: frontend/src/lib/api.ts reads an unlabelled `detail` as
legacy text and refuses it in both locales - Telugu because an unlabelled field carrying Latin
letters is not Telugu, English because any text containing Telugu script is not English. So an
unlabelled detail is not "untranslated", it is unreadable: the member gets generic fallback
copy and never sees the sentence the server wrote. The fix is that each of these sites answers
with an object carrying detail_en, detail_te and en.

Red, on f1a84cf7 (tree 99cc4217), before the branch: all four bodies are a bare string under
detail, so every case here fails. The failure is the reason the change exists.
"""
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

import main as M  # noqa: E402
import hardening  # noqa: E402

TELUGU = range(0x0C00, 0x0C80)


def _has_telugu(text):
    return any(ord(ch) in TELUGU for ch in text)


def _assert_bilingual(body, where):
    detail = body.get("detail")
    assert isinstance(detail, dict), (
        f"{where} answers with a bare detail ({detail!r}); the client refuses an unlabelled "
        "detail in both locales, so the member never sees this sentence"
    )
    for key in ("detail_en", "detail_te", "en"):
        assert key in detail, f"{where} detail is missing {key}"
        assert isinstance(detail[key], str) and detail[key].strip(), f"{where} detail[{key}] is empty"
    assert _has_telugu(detail["detail_te"]), f"{where} detail_te carries no Telugu script"
    assert not _has_telugu(detail["detail_en"]), f"{where} detail_en carries Telugu script"
    assert not _has_telugu(detail["en"]), f"{where} en carries Telugu script"
    assert detail["detail_te"] != detail["detail_en"], f"{where} carries the same sentence in both languages"
    assert detail["en"] == detail["detail_en"], f"{where} en and detail_en disagree"


@pytest.fixture()
def client():
    return TestClient(M.app)


def test_top_matches_without_a_profile_id(client):
    response = client.get("/api/top-matches")
    assert response.status_code == 400
    _assert_bilingual(response.json(), "GET /api/top-matches")


def test_interest_status_for_a_request_that_does_not_exist(client):
    response = client.get("/api/interest/status/no-such-request-id")
    assert response.status_code == 404
    _assert_bilingual(response.json(), "GET /api/interest/status/<missing>")


def test_the_owner_guard_refuses_a_signed_out_request():
    class _Request:
        headers = {}
        cookies = {}
        method = "GET"
        url = type("U", (), {"path": "/api/interest/status/x"})()
        state = type("S", (), {})()

    with pytest.raises(HTTPException) as raised:
        hardening.require_owner(_Request(), "another-members-id")
    assert raised.value.status_code == 401
    _assert_bilingual({"detail": raised.value.detail}, "require_owner")


def test_otp_send_when_phone_delivery_is_unavailable(client, monkeypatch):
    monkeypatch.setattr(M, "_is_production_environment", lambda: True)
    response = client.post("/api/otp/send", json={"phone": "9999999999"})
    assert response.status_code == 503
    _assert_bilingual(response.json(), "POST /api/otp/send")
