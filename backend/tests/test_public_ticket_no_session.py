"""A person with no session can raise a ticket, and read the answer with the link they were given.

This is the route for the people the product had no way to serve: locked out, logged out and
harassed, or erased and trying to reach a human. Everything here is exercised with NO cookie and
NO profile id, because a spec that only passes while signed in would pass on a page that has no
ticket surface at all.

Fails on the tree before this change: the route does not exist, so every case is a 404.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("public-ticket")
os.environ["APP_ENV"] = "test"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
import support_bot_store as STORE  # noqa: E402
from hardening import ADMIN_KEY  # noqa: E402
from routers import support_bot_router as R  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": ADMIN_KEY}
NOTE = "I cannot log in to my account and I need help getting back in."


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    STORE.reset_for_tests()
    if os.path.exists(STORE._path()):
        os.remove(STORE._path())
    R.reset_limits()
    yield


def _raise(note=NOTE, contact="", **extra):
    body = {"note": note, "topic": "account", "contact": contact}
    body.update(extra)
    return client.post("/api/support-bot/public-ticket", json=body)


def _queue_ids():
    r = client.get("/api/admin/support-bot/overview", headers=ADMIN)
    assert r.status_code == 200, r.text
    return [t["id"] for t in r.json()["tickets"]]


def test_a_person_with_no_session_raises_a_ticket_staff_can_find():
    """No cookie, no token, no profile id: the request is the whole identity."""
    r = _raise()
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ticket_id"].startswith("SB-")
    assert body["token"] and len(body["token"]) >= 32
    assert body["message"]["en"].startswith("Ticket %s raised." % body["ticket_id"])
    assert body["token"] in body["message"]["en"]
    assert body["ticket_id"] in _queue_ids(), "the staff queue must be where it lands"


def test_the_status_page_shows_that_ticket_and_nothing_else():
    r = _raise()
    token, tid = r.json()["token"], r.json()["ticket_id"]
    page = client.get("/api/support-bot/public-ticket/%s" % token)
    assert page.status_code == 200, page.text
    t = page.json()["ticket"]
    assert t["id"] == tid
    assert t["note"] == NOTE
    assert set(t) == {"id", "at", "topic", "status", "note", "replies"}
    assert page.headers.get("cache-control") == "no-store"
    assert "noindex" in page.headers.get("x-robots-tag", "")
    assert page.headers.get("referrer-policy") == "no-referrer"


def test_a_wrong_token_404s_and_says_nothing():
    _raise()
    page = client.get("/api/support-bot/public-ticket/%s" % ("A" * 43))
    assert page.status_code == 404
    assert "ticket" not in page.text.lower()


def test_the_store_keeps_a_hash_and_never_the_token():
    token = _raise().json()["token"]
    raw = open(STORE._path(), encoding="utf-8").read()
    assert token not in raw, "a store read or a restore must not hand over live tokens"
    rec = json.loads(raw)["tickets"][0]
    assert rec["token_hash"] and rec["token_hash"] != token


def test_the_honeypot_stores_nothing():
    before = len(_queue_ids())
    r = _raise(website="http://spam.example")
    assert r.status_code == 200 and r.json()["ticket_id"].startswith("SB-")
    assert len(_queue_ids()) == before, "a filled honeypot must not create a record"
    assert STORE.ticket_by_token(r.json()["token"]) is None


def test_a_flood_is_rate_limited_per_ip():
    codes = [_raise(note=NOTE + " (%d)" % i).status_code for i in range(5)]
    assert codes[:3] == [200, 200, 200]
    assert 429 in codes[3:], "an unauthenticated write endpoint needs a ceiling: %r" % (codes,)


def test_a_staff_reply_shows_up_on_the_status_page():
    """The whole point: the answer reaches a person who cannot sign in, by the link they hold."""
    body = _raise().json()
    r = client.post("/api/admin/support-bot/ticket/%s/reply" % body["ticket_id"], headers=ADMIN,
                    json={"reply": "Your account is unlocked. Please try again."})
    assert r.status_code == 200, r.text
    page = client.get("/api/support-bot/public-ticket/%s" % body["token"]).json()["ticket"]
    assert [x["text"] for x in page["replies"]] == ["Your account is unlocked. Please try again."]


def test_too_short_a_note_is_refused():
    r = _raise(note="help")
    assert r.status_code == 400


def test_contact_is_optional_and_never_shown_on_the_status_page():
    body = _raise(contact="locked-out@example.test").json()
    page = client.get("/api/support-bot/public-ticket/%s" % body["token"]).json()["ticket"]
    assert "contact" not in page
    rec = next(t for t in json.loads(open(STORE._path(), encoding="utf-8").read())["tickets"])
    assert rec["contact"] == "locked-out@example.test", "staff still need an address to answer on"
