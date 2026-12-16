"""Browsing is open to any signed-in member; sending still needs approval.

Product decision 2026-12-16: a quick registration legitimately produces a profile
with 1 to 3 of the 8 core review fields, so most members are unapproved for a
while. Browsing is not a privilege worth withholding from them - looking is what
gives an incomplete member a reason to finish - but sending interests stays
approval-gated, because an unapproved member who can send is an invisible person
messaging real members.

Each test below names the way the change could be wrong: the gate reopened too
far (strangers, banned accounts), the candidate filter weakened, or the sending
gate loosened along with browsing.
"""
from __future__ import annotations

import os
import random
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "scripts"))

CORE_ABSENT = ("about_myself", "expectations", "height", "marital_status",
               "education", "job", "family_type")


def _photo(seed: int) -> bytes:
    import calibrate_photo_dup as corpus

    im, _ = corpus.portrait(seed)
    rnd = random.Random(seed)
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            n = rnd.randint(-45, 45)
            px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
    return corpus._encode(im, 90)


@pytest.fixture(scope="module")
def env():
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true",
                      MEMBER_COOKIE_SESSIONS="true")
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores

        isolate_test_stores("access-gates")
    import main

    main.check_photo_face = lambda data: {"ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
                                          "checks": {"face_eligibility": "one_face_detected", "face_count": 1}}
    main.check_photo_text = lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}}
    from fastapi.testclient import TestClient

    import hardening

    hardening.RL_DISABLED = True
    client = TestClient(main.app, raise_server_exceptions=False)
    passwords = {}

    def register(phone, name, gender, seed):
        password = "isolated-test-only"
        data = {"password": password, "religion": "Hindu", "caste": "Reddy", "state": "TS",
                "district": "Hyderabad", "photo_private": "false", "photo_consent_confirmed": "true",
                "consent_confirmed": "true", "dob": "1996-05-20", "phone": phone, "full_name": name,
                "gender": gender,
                "about_myself": "Family oriented, working in Hyderabad, likes music and travelling."}
        r = client.post("/api/register", data=data,
                        files={"photo_file": ("f.jpg", _photo(seed), "image/jpeg")})
        assert r.status_code == 200, r.text
        tsap = str(r.json().get("tsap_id") or "")
        passwords[phone] = password
        return tsap

    def user_of(tsap):
        return next(u for u in main.DB_USERS if str(u.get("tsap_id")) == tsap)

    def sign_in(phone):
        # One session per test: a leftover cookie from another member would make
        # these tests pass or fail for the wrong reason.
        client.cookies.clear()
        r = client.post("/api/auth/login-password", json={"phone": phone, "password": passwords[phone]},
                        headers={"origin": "http://testserver"})
        assert r.status_code == 200, r.text
        return {"X-CSRF-Token": client.cookies.get("mv_member_csrf", "")}

    # Approved viewer (a stranger to everyone else), approved candidate, and the
    # unapproved quick-registration member this change exists for.
    approved_viewer = register("9848440001", "Browse Approved Viewer", "Bride", 601)
    approved_candidate = register("9848440002", "Browse Approved Candidate", "Groom", 603)
    unapproved_viewer = register("9848440003", "Browse Unapproved Viewer", "Bride", 605)
    unapproved_candidate = register("9848440004", "Browse Unapproved Candidate", "Groom", 607)

    for u in main.DB_USERS:
        if str(u.get("phone")) in ("9848440001", "9848440002"):
            u["is_approved"] = True
            u["status"] = "approved"
            u["is_active"] = True
            u["email_verified"] = True
            u["photo_status"] = "approved"
    # The unapproved member is exactly what a completed quick registration leaves:
    # district only, every other core field absent.
    for key in CORE_ABSENT:
        user_of(unapproved_viewer).pop(key, None)
    user_of(unapproved_viewer)["is_approved"] = False
    user_of(unapproved_viewer)["status"] = "pending"
    user_of(unapproved_candidate)["is_approved"] = False
    user_of(unapproved_candidate)["status"] = "pending"

    return {"main": main, "client": client, "sign_in": sign_in, "user_of": user_of,
            "approved_viewer": approved_viewer, "approved_candidate": approved_candidate,
            "unapproved_viewer": unapproved_viewer, "unapproved_candidate": unapproved_candidate}


def test_unapproved_member_can_browse(env):
    """The 1-of-8 member gets a match list, not the approved-profile 404."""
    headers = env["sign_in"]("9848440003")
    r = env["client"].get("/api/matches/%s" % env["unapproved_viewer"], headers=headers)
    assert r.status_code == 200, r.text
    ids = {str(row.get("tsap_id")) for row in (r.json().get("matches") or r.json() or [])}
    assert env["approved_candidate"] in ids, "an approved candidate of the right gender must be listed"


def test_browse_still_lists_only_approved_profiles(env):
    """Opening the viewer gate must not open the candidate gate."""
    headers = env["sign_in"]("9848440003")
    r = env["client"].get("/api/matches/%s" % env["unapproved_viewer"], headers=headers)
    assert r.status_code == 200, r.text
    body = r.text
    assert env["unapproved_candidate"] not in body, "an unapproved profile must never appear in a listing"


def test_stranger_cannot_browse_someone_elses_list(env):
    """Browsing open to members is not browsing open to anyone: owner check stays."""
    headers = env["sign_in"]("9848440001")
    r = env["client"].get("/api/matches/%s" % env["unapproved_viewer"], headers=headers)
    # require_owner answers 401 rather than 403 so a stranger cannot learn that the
    # id exists; what matters here is that the list is refused, not served.
    assert r.status_code in (401, 403, 404), r.text
    assert env["approved_candidate"] not in r.text


def test_banned_member_cannot_browse(env):
    main = env["main"]
    banned = env["user_of"](env["unapproved_viewer"])
    banned["is_banned"] = True
    try:
        headers = env["sign_in"]("9848440003")
        r = env["client"].get("/api/matches/%s" % env["unapproved_viewer"], headers=headers)
        assert r.status_code == 404, r.text
    finally:
        banned.pop("is_banned", None)


def test_unapproved_member_still_cannot_send_an_interest(env):
    """The abuse vector: an unapproved member must not reach a real member."""
    headers = env["sign_in"]("9848440003")
    r = env["client"].post("/api/interest/send",
                           json={"from_id": env["unapproved_viewer"], "to_id": env["approved_candidate"]},
                           headers=headers)
    assert r.status_code == 403, r.text


def test_radar_serves_an_unapproved_applicant_but_not_an_unapproved_candidate(env):
    headers = env["sign_in"]("9848440003")
    ok = env["client"].get("/api/matches/compatibility-radar/%s/%s"
                           % (env["unapproved_viewer"], env["approved_candidate"]), headers=headers)
    assert ok.status_code == 200, ok.text
    blocked = env["client"].get("/api/matches/compatibility-radar/%s/%s"
                                % (env["unapproved_viewer"], env["unapproved_candidate"]), headers=headers)
    assert blocked.status_code == 404, blocked.text
