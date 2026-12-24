"""Staff decisions on a look-alike pair: ban the newer, dismiss the pair, or wait.

The dismissal is a statement about a PAIR, never about a person: it must not touch
either profile, it must survive a restart, and it must not be undone by a fresh
flag on either side.
"""
from __future__ import annotations

import copy
import os
import random
import sys
import tempfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))


@pytest.fixture(scope="module")
def env():
    dismissals = os.path.join(tempfile.mkdtemp(prefix="pair-dismissals-"), "dismissals.json")
    os.environ["TSAP_PAIR_DISMISSALS_FILE"] = dismissals
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true",
                      MEMBER_COOKIE_SESSIONS="true")
    os.environ.pop("TRUST_SIGNALS", None)
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores

        isolate_test_stores("duplicate-pair-resolution")
    import main
    import duplicate_pairs

    main.check_photo_face = lambda data: {"ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
                                          "checks": {"face_eligibility": "one_face_detected", "face_count": 1}}
    main.check_photo_text = lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}}
    from fastapi.testclient import TestClient

    import hardening

    hardening.RL_DISABLED = True
    duplicate_pairs.reset_cache()
    client = TestClient(main.app, raise_server_exceptions=False)
    return {"main": main, "client": client, "hardening": hardening,
            "pairs": duplicate_pairs, "path": dismissals}


def _photo(seed: int) -> bytes:
    sys.path.insert(0, str(HERE / "scripts"))
    import calibrate_photo_dup as corpus

    im, _ = corpus.portrait(seed)
    rnd = random.Random(seed)
    px = im.load()
    for y in range(im.size[1]):
        for x in range(im.size[0]):
            r, g, b = px[x, y]
            n = rnd.randint(-45, 45)
            px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
    return corpus._encode(im, 90)


def _register(env, phone: str, name: str, seed: int, dob: str = "1988-02-02"):
    data = {"password": "isolated-test-only", "religion": "Hindu", "caste": "Reddy", "state": "TS",
            "district": "Hyderabad", "photo_private": "false", "photo_consent_confirmed": "true",
            "family_type": "Nuclear",
            "height": "5'5\"",
            "marital_status": "Pelli Kaledu",
            "job": "Software Engineer",
            "salary": "5-10 Lakh",
            "consent_confirmed": "true", "dob": dob, "phone": phone, "full_name": name,
            "gender": "Bride",
            "about_myself": "Family oriented, working in Hyderabad, likes music and travelling."}
    r = env["client"].post("/api/register", data=data,
                           files={"photo_file": ("f.jpg", _photo(seed), "image/jpeg")})
    assert r.status_code == 200, r.text
    return next(u for u in env["main"].DB_USERS if str(u.get("phone")) == phone)


def _queue(env):
    r = env["client"].get("/api/moderation/queue", headers={"X-Admin-Key": env["hardening"].ADMIN_KEY})
    assert r.status_code == 200, r.text
    return r.json()


def _resolve(env, a, b, action, note=""):
    return env["client"].post("/api/moderation/duplicate/resolve",
                              json={"a": a, "b": b, "action": action, "note": note},
                              headers={"X-Admin-Key": env["hardening"].ADMIN_KEY})


def test_the_pair_shows_up_then_a_dismissal_takes_it_away(env):
    first = _register(env, "9848440001", "Pair Fixture One", 801)
    second = _register(env, "9848440002", "Pair Fixture One", 803)
    a, b = first["tsap_id"], second["tsap_id"]

    listed = [s for s in _queue(env)["signal_items"]
              if s.get("kind") == "possible_duplicate_person" and {s.get("tsap_id"), s.get("other")} == {a, b}]
    assert listed, "the flagged pair must reach the staff queue"

    before_a, before_b = copy.deepcopy(first), copy.deepcopy(second)
    r = _resolve(env, a, b, "different_people", note="cousins, same name")
    assert r.status_code == 200 and r.json()["success"], r.text
    assert r.json()["pair"] == env["pairs"].pair_key(a, b)

    listed_after = [s for s in _queue(env)["signal_items"]
                    if s.get("kind") == "possible_duplicate_person" and {s.get("tsap_id"), s.get("other")} == {a, b}]
    assert not listed_after, "a dismissed pair must not come back"

    # a dismissal is about the pair, not the people: neither profile changed
    assert first == before_a and second == before_b


def test_the_dismissal_survives_a_restart(env):
    env["pairs"].reset_cache()          # forget the in-process copy, read the file
    first = next(u for u in env["main"].DB_USERS if str(u.get("phone")) == "9848440001")
    second = next(u for u in env["main"].DB_USERS if str(u.get("phone")) == "9848440002")
    assert env["pairs"].is_dismissed(first["tsap_id"], second["tsap_id"])
    listed = [s for s in _queue(env)["signal_items"]
              if s.get("kind") == "possible_duplicate_person"
              and {s.get("tsap_id"), s.get("other")} == {first["tsap_id"], second["tsap_id"]}]
    assert not listed


def test_a_new_pair_is_not_covered_by_an_old_dismissal(env):
    third = _register(env, "9848440003", "Pair Fixture One", 807)
    first = next(u for u in env["main"].DB_USERS if str(u.get("phone")) == "9848440001")
    assert not env["pairs"].is_dismissed(first["tsap_id"], third["tsap_id"])
    listed = [s for s in _queue(env)["signal_items"]
              if s.get("kind") == "possible_duplicate_person" and s.get("tsap_id") == third["tsap_id"]]
    assert listed, "a fresh look-alike is a new pair and must still be shown"


def test_same_person_bans_the_newer_and_keeps_the_older(env):
    older = _register(env, "9848440011", "Pair Fixture Two", 811, dob="1991-09-09")
    newer = _register(env, "9848440012", "Pair Fixture Two", 813, dob="1991-09-09")
    assert newer["created_at"] >= older["created_at"]
    r = _resolve(env, older["tsap_id"], newer["tsap_id"], "same_person")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["kept"] == older["tsap_id"] and body["banned"] == newer["tsap_id"], body
    assert newer.get("is_banned") is True and newer.get("is_approved") is False
    assert not older.get("is_banned")
    assert str(older["tsap_id"]) in str(newer.get("banned_reason"))


def test_not_sure_changes_nothing(env):
    a = _register(env, "9848440021", "Pair Fixture Three", 817, dob="1992-04-04")
    b = _register(env, "9848440022", "Pair Fixture Three", 819, dob="1992-04-04")
    before = (copy.deepcopy(a), copy.deepcopy(b))
    r = _resolve(env, a["tsap_id"], b["tsap_id"], "not_sure")
    assert r.status_code == 200 and r.json()["action"] == "not_sure"
    assert (a, b) == before
    assert not env["pairs"].is_dismissed(a["tsap_id"], b["tsap_id"])
    assert any(s.get("kind") == "possible_duplicate_person" and s.get("tsap_id") == b["tsap_id"]
               for s in _queue(env)["signal_items"]), "an undecided pair stays in the queue"


def test_bad_input_is_refused(env):
    a = next(u for u in env["main"].DB_USERS if str(u.get("phone")) == "9848440011")["tsap_id"]
    assert _resolve(env, a, a, "same_person").status_code == 400
    assert _resolve(env, a, "MV-NOPE", "same_person").status_code == 404
    assert _resolve(env, a, "MV-NOPE2", "merge").status_code == 400
    assert env["client"].post("/api/moderation/duplicate/resolve",
                              json={"a": a, "b": "MV-NOPE2", "action": "not_sure"}).status_code in (401, 403)


def test_same_person_also_takes_the_pair_out_of_the_queue(env):
    """A decision that leaves the row in place is a row staff press again next week."""
    older = _register(env, "9848440031", "Pair Fixture Four", 821, dob="1994-06-06")
    newer = _register(env, "9848440032", "Pair Fixture Four", 823, dob="1994-06-06")
    r = _resolve(env, older["tsap_id"], newer["tsap_id"], "same_person")
    assert r.status_code == 200, r.text
    assert env["pairs"].is_resolved(older["tsap_id"], newer["tsap_id"])
    listed = [s for s in _queue(env)["signal_items"]
              if s.get("kind") == "possible_duplicate_person"
              and {s.get("tsap_id"), s.get("other")} == {older["tsap_id"], newer["tsap_id"]}]
    assert not listed, "a resolved pair must not stay in the queue"
