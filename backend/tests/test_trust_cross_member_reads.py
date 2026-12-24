"""Cross-member reads on the requests page must be refused.

A member's session cookie is the only thing that should unlock their own inbox,
credits, viewers, saved list, contact history and completeness. This walks the
endpoints the /requests page calls, first as the owner (200) and then with
another member's profile ID (must not be 200).

The completeness endpoint was the one that leaked (200 for another member's ID,
found 2026-12-15); it is fixed here and pinned by this test.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

PATHS = [
    "/api/interest/inbox/{id}",
    "/api/interest/sent/{id}",
    "/api/credits/{id}",
    "/api/saved/{id}",
    "/api/views/{id}",
    "/api/consent/log/{id}",
    "/api/profile/{id}/quality",
    "/api/profile/{id}",
    "/api/blocks/{id}",
]


@pytest.fixture(scope="module")
def setup():
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true",
                      MEMBER_COOKIE_SESSIONS="true")
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores

        isolate_test_stores("cross-member-reads")
    import main

    main.check_photo_face = lambda data: {
        "ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
        "checks": {"face_eligibility": "one_face_detected", "face_count": 1}}
    main.check_photo_text = lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}}

    from fastapi.testclient import TestClient

    import hardening

    hardening.RL_DISABLED = True
    client = TestClient(main.app, raise_server_exceptions=False)
    return main, client


def _register(client, phone: str, name: str, gender: str, seed: int) -> str:
    import io
    import random

    sys.path.insert(0, str(HERE / "scripts"))
    import calibrate_photo_dup as corpus
    from PIL import Image

    im, _ = corpus.portrait(seed)
    rnd = random.Random(seed)
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            n = rnd.randint(-45, 45)
            px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
    data = {"password": "isolated-test-only", "religion": "Hindu", "caste": "Reddy", "state": "TS",
            "district": "Hyderabad", "photo_private": "false", "photo_consent_confirmed": "true",
            "height": "5'5\"",
            "marital_status": "Pelli Kaledu",
            "consent_confirmed": "true", "dob": "1996-05-20", "phone": phone, "full_name": name,
            "height": "5'5\"",
            "marital_status": "Pelli Kaledu",
            "gender": gender, "about_myself": "Family oriented, working in Hyderabad, likes music and travelling with family."}
    r = client.post("/api/register", data=data,
                    files={"photo_file": ("fixture.jpg", corpus._encode(im, 90), "image/jpeg")})
    assert r.status_code == 200, r.text
    body = r.json() or {}
    tsap = str(body.get("tsap_id") or (body.get("profile") or {}).get("tsap_id") or "")
    if tsap:
        return tsap
    return next(u["tsap_id"] for u in main.DB_USERS if str(u.get("phone")).endswith(phone[-10:]))


def test_another_members_requests_data_is_refused(setup):
    main, client = setup
    owner = _register(client, "9848110001", "Cross Owner Fixture", "Bride", 301)
    other = _register(client, "9848110002", "Cross Other Fixture", "Groom", 307)
    login = client.post("/api/auth/login-password",
                        json={"phone": "9848110001", "password": "isolated-test-only"},
                        headers={"origin": "http://testserver"})
    assert login.status_code == 200, login.text

    own_ok, other_refused = [], []
    for template in PATHS:
        own = client.get(template.format(id=owner))
        if own.status_code == 200:
            own_ok.append(template)
        stranger = client.get(template.format(id=other))
        if stranger.status_code in (401, 403, 404):
            other_refused.append(template)
        else:
            print("LEAK", template, stranger.status_code, stranger.text[:120])

    assert own_ok, "no endpoint returned the owner's own data; the fixture is wrong"
    assert other_refused == PATHS, "these endpoints answered for another member: %s" % (
        sorted(set(PATHS) - set(other_refused)),)
