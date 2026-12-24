"""A possible duplicate person is flagged for staff, never refused at the door.

The registration path used to reject a second signup on normalized name + exact
DOB + one more matching field (father name, district+caste, or caste alone). On a
Telugu matrimony site that collides with real people: names repeat, castes are
shared by millions, and a birth date is not a secret. The cost of the false
positive is a genuine member who cannot register at all.

What must stay hard: the same phone, and an already-verified email bound to
another account. Everything softer is evidence for a human.
"""
from __future__ import annotations

import json
import os
import random
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))


@pytest.fixture(scope="module")
def env():
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true",
                      MEMBER_COOKIE_SESSIONS="true")
    os.environ.pop("TRUST_SIGNALS", None)
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores

        isolate_test_stores("duplicate-person-flag")
    import main

    main.check_photo_face = lambda data: {"ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
                                          "checks": {"face_eligibility": "one_face_detected", "face_count": 1}}
    main.check_photo_text = lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}}
    from fastapi.testclient import TestClient

    import hardening

    hardening.RL_DISABLED = True
    client = TestClient(main.app, raise_server_exceptions=False)
    return {"main": main, "client": client, "hardening": hardening}


def _photo(seed: int) -> bytes:
    sys.path.insert(0, str(HERE / "scripts"))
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


def _form(phone: str, name: str, seed: int, **over) -> dict:
    data = {"password": "isolated-test-only", "religion": "Hindu", "caste": "Reddy", "state": "TS",
            "district": "Hyderabad", "photo_private": "false", "photo_consent_confirmed": "true",
            "family_type": "Nuclear",
            "height": "5'5\"",
            "marital_status": "Pelli Kaledu",
            "job": "Software Engineer",
            "salary": "5-10 Lakh",
            "consent_confirmed": "true", "dob": "1990-03-11", "phone": phone, "full_name": name,
            "gender": "Bride",
            "about_myself": "Family oriented, working in Hyderabad, likes music and travelling."}
    data.update(over)
    return data


def _register(env, phone: str, name: str, seed: int, **over):
    client = env["client"]
    r = client.post("/api/register", data=_form(phone, name, seed, **over),
                    files={"photo_file": ("fixture.jpg", _photo(seed), "image/jpeg")})
    return r


def _user(env, phone: str):
    return next(u for u in env["main"].DB_USERS if str(u.get("phone")) == phone)


def test_the_same_person_on_a_new_phone_registers_and_both_profiles_are_marked(env):
    """Name + DOB + caste identical, father name absent on both, different phone."""
    first = _register(env, "9848220001", "Duplicate Person Fixture", 601)
    assert first.status_code == 200, first.text
    second = _register(env, "9848220002", "Duplicate Person Fixture", 607)
    assert second.status_code == 200, (
        "a possible duplicate must not be refused at registration: %s" % second.text)

    a = _user(env, "9848220001")
    b = _user(env, "9848220002")
    hint = (b.get("person_staff_hints") or {}).get("possible_duplicate") or {}
    assert hint.get("tsap_id") == a["tsap_id"], hint
    assert set(hint.get("matched") or []) >= {"name", "dob", "caste"}
    back = (a.get("person_staff_hints") or {}).get("possible_duplicates") or []
    assert any(str(x.get("tsap_id")) == str(b["tsap_id"]) for x in back), back

    # The hint is staff-only: it must not ride along in the registration response.
    assert "person_staff_hints" not in second.text
    assert "possible_duplicate" not in second.text


def test_the_same_phone_is_still_a_hard_refusal(env):
    r = _register(env, "9848220001", "Someone Else Entirely", 613)
    assert r.status_code == 409, r.text
    assert "already account exists" in r.text or "ఇప్పటికే నమోదై" in r.text


def test_a_verified_email_bound_elsewhere_is_still_a_hard_refusal(env):
    first = _register(env, "9848220003", "Email Owner Fixture", 617,
                      email="duplicate-fixture@example.com")
    assert first.status_code == 200, first.text
    _user(env, "9848220003")["email_verified"] = True
    second = _register(env, "9848220004", "Email Second Fixture", 619,
                       email="duplicate-fixture@example.com")
    assert second.status_code == 409, second.text


def test_the_staff_queue_that_people_open_carries_the_signals(env):
    """/api/moderation/queue is the screen AdminOps opens; signals ride on it."""
    main = env["main"]
    main.DB_USERS.append({"tsap_id": "SIGNAL-FIXTURE-1", "full_name": "Signal Fixture",
                          "phone": "9848220009", "phone_last4": "0009",
                          "trust": {"score": 70, "band": "review",
                                    "reasons": [{"code": "NAME_DOB_CLUSTER", "detail": "two profiles"}],
                                    "categories": []}})
    headers = {"X-Admin-Key": env["hardening"].ADMIN_KEY}
    r = env["client"].get("/api/moderation/queue", headers=headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert "items" in body, "report rows must keep their shape"
    assert isinstance(body.get("signal_items"), list)
    assert any(str(s.get("tsap_id")) == "SIGNAL-FIXTURE-1" for s in body["signal_items"]), body.get("signal_items")
    assert all(s.get("source") == "signal" for s in body["signal_items"])
    assert all("source" not in row for row in body["items"]), "report rows are not relabelled"


def test_no_member_facing_payload_carries_the_staff_hint(env):
    client = env["client"]
    login = client.post("/api/auth/login-password",
                        json={"phone": "9848220001", "password": "isolated-test-only"},
                        headers={"origin": "http://testserver"})
    assert login.status_code == 200, login.text
    mine = _user(env, "9848220001")["tsap_id"]
    other = _user(env, "9848220002")["tsap_id"]
    for path in ("/api/profile/%s" % mine, "/api/search/%s" % other, "/api/profile/%s/quality" % mine):
        r = client.get(path)
        assert "person_staff_hints" not in r.text, path
        assert "possible_duplicate" not in r.text, path


def test_a_telugu_script_name_is_screened_against_another_telugu_script_name(env):
    """The old normalization kept only [a-z0-9], so a Telugu name became "".

    On a Telugu site that meant nobody who registered in Telugu was screened at
    all. The rule now keeps letters, marks and digits in any script, so two
    identical Telugu-script names do compare - while cross-script matching
    (Telugu script against Latin) stays out of scope on purpose.
    """
    first = _register(env, "9848220011", "రాజు కుమార్", 631)
    assert first.status_code == 200, first.text
    second = _register(env, "9848220012", "రాజు కుమార్", 633)
    assert second.status_code == 200, second.text

    a = _user(env, "9848220011")
    b = _user(env, "9848220012")
    hint = (b.get("person_staff_hints") or {}).get("possible_duplicate") or {}
    assert hint.get("tsap_id") == a["tsap_id"], (
        "a Telugu-script name must be compared, not normalized to nothing")

    third = _register(env, "9848220013", "రాజ కుమార్", 635)
    assert third.status_code == 200, third.text
    c = _user(env, "9848220013")
    assert not (c.get("person_staff_hints") or {}).get("possible_duplicate"), (
        "one vowel sign apart is a different name; marks must not be stripped")

    fourth = _register(env, "9848220014", "Raju Kumar", 637)
    assert fourth.status_code == 200, fourth.text
    d = _user(env, "9848220014")
    assert not (d.get("person_staff_hints") or {}).get("possible_duplicate"), (
        "cross-script matching is out of scope; this asserts it is not half-done")
