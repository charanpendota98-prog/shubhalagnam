"""Support bot API: off by default, rate limits, honeypot, no transcript in email, admin gating, kill switch."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("support-bot-api")
os.environ["APP_ENV"] = "test"
import control_auth  # noqa: E402
OWNER_USERNAME, OWNER_PASSWORD = "owner", "Owner@SupportBot2026!"
os.environ["CONTROL_OWNER_USERNAME"] = OWNER_USERNAME
os.environ["CONTROL_OWNER_PASSWORD_HASH"] = control_auth.password_hash(OWNER_PASSWORD)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
import email_channel  # noqa: E402
import support_bot_store as STORE  # noqa: E402
from routers import support_bot_router as R  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)
SID = "s" * 24
from hardening import ADMIN_KEY  # noqa: E402
ADMIN = {"X-Admin-Key": ADMIN_KEY}


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    STORE.reset_for_tests()
    if os.path.exists(STORE._path()):
        os.remove(STORE._path())
    import glob
    for f in glob.glob(STORE._path() + ".corrupt-*"):
        os.remove(f)
    R.reset_limits()
    import hardening
    monkeypatch.setattr(hardening, "RL_DISABLED", True)      # the app-wide 120/min limiter is not under test here
    monkeypatch.delenv(R.ENABLED_ENV, raising=False)
    yield


def on(monkeypatch):
    monkeypatch.setenv(R.ENABLED_ENV, "1")


def chat(msg="how do I register", sid=SID):
    return client.post("/api/support-bot/chat", json={"session_id": sid, "message": msg})


def test_off_by_default():
    assert client.get("/api/support-bot/config").json()["enabled"] is False
    assert chat().status_code == 404


def test_chat_returns_cards_without_scores(monkeypatch):
    on(monkeypatch)
    r = chat()
    assert r.status_code == 200
    j = r.json()
    assert j["type"] in ("card", "did_you_mean") and "scores" not in j


def test_session_and_length_validation(monkeypatch):
    on(monkeypatch)
    assert client.post("/api/support-bot/chat", json={"session_id": "x", "message": "hi"}).status_code == 400
    assert chat("a" * 2001).status_code == 400


def test_stored_text_is_redacted(monkeypatch):
    on(monkeypatch)
    chat("my number is 9876543210 how to register")
    assert all("9876543210" not in c["q"] for c in STORE.session_turns(SID))


def test_chat_rate_limit(monkeypatch):
    on(monkeypatch)
    codes = [chat().status_code for _ in range(R.CHAT_PER_MIN + 2)]
    assert 429 in codes


def test_escalate_needs_turn_and_limits(monkeypatch):
    on(monkeypatch)
    sent = []
    monkeypatch.setenv(R.STAFF_EMAIL_ENV, "staff@example.test")
    monkeypatch.setattr(email_channel, "send_email", lambda to, s, t: sent.append((to, s, t)) or {"ok": True, "detail": "mock_sent"})
    body = {"session_id": SID, "topic": "payment", "note": "call 9876543210"}
    assert client.post("/api/support-bot/escalate", json=body).status_code == 400
    chat("my payment failed and money was cut")
    r = client.post("/api/support-bot/escalate", json=body)
    assert r.status_code == 200 and r.json()["reachable"] is False and r.json()["signed_in"] is False
    to, subj, text = sent[0]
    assert to == "staff@example.test" and r.json()["ticket_id"] in subj
    assert "payment failed" not in text and "9876543210" not in text and "/control" in text
    # the record says the provider took the message, which is not the same claim as "a person was told"
    tk = STORE.get_ticket(r.json()["ticket_id"])
    assert tk["email_accepted"] is True and tk["email_to"] == "staff@example.test"
    assert "notified" not in tk and tk["staff_visible"] is True
    assert client.post("/api/support-bot/escalate", json=body).status_code == 200
    assert client.post("/api/support-bot/escalate", json=body).status_code == 429


def test_honeypot_creates_nothing(monkeypatch):
    on(monkeypatch)
    chat()
    r = client.post("/api/support-bot/escalate", json={"session_id": SID, "website": "spam.example"})
    real = None
    j = r.json()
    assert j["success"] is True and j["ticket_id"].startswith("SB-") and j["ticket_id"] != "SB-000000-0000"
    assert STORE.overview()["tickets"] == []
    monkeypatch.setattr(email_channel, "send_email", lambda *a: {"ok": True})
    R.reset_limits()
    real = client.post("/api/support-bot/escalate", json={"session_id": SID}).json()
    assert set(real) == set(j) and set(real["message"]) == set(j["message"])


def test_email_failure_still_creates_ticket(monkeypatch):
    on(monkeypatch)
    monkeypatch.setenv(R.STAFF_EMAIL_ENV, "staff@example.test")
    monkeypatch.setattr(email_channel, "send_email", lambda *a: {"ok": False, "detail": "resend_http:422"})
    chat()
    r = client.post("/api/support-bot/escalate", json={"session_id": SID})
    assert r.status_code == 200 and r.json()["reachable"] is False
    assert "mailto" not in r.json() and "@" not in r.json()["message"]["en"]
    tk = STORE.get_ticket(r.json()["ticket_id"])
    assert tk["email_accepted"] is False and tk["email_to"] == "" and tk["email_detail"] == "resend_http:422"


def test_feedback_and_delete(monkeypatch):
    on(monkeypatch)
    mid = chat().json()["message_id"]
    assert client.post("/api/support-bot/feedback", json={"session_id": SID, "message_id": mid, "value": "down", "wrong_answer": True}).json()["success"]
    assert client.post("/api/support-bot/feedback", json={"session_id": "o" * 24, "message_id": mid, "value": "down"}).json()["success"] is False
    assert client.post("/api/support-bot/delete", json={"session_id": SID}).json()["removed"] == 1


def test_purge_after_7_days(monkeypatch):
    on(monkeypatch)
    chat()
    st = STORE._load()
    st["chats"][0]["at"] = "2020-01-01T00:00:00Z"
    chat("what is the refund policy")
    assert len(STORE.session_turns(SID)) == 1


def test_admin_gated_and_kill_switch(monkeypatch):
    on(monkeypatch)
    assert client.get("/api/admin/support-bot/overview").status_code in (401, 403)
    assert client.post("/api/admin/support-bot/kill", json={"killed": True}).status_code in (401, 403)
    r = client.post("/api/admin/support-bot/kill", json={"killed": True}, headers=ADMIN)
    assert r.status_code == 200 and r.json()["killed"] is True
    assert chat().status_code == 404
    ov = client.get("/api/admin/support-bot/overview", headers=ADMIN).json()
    assert ov["killed"] is True and len(ov["tickets"]) <= 50


def test_control_routes_need_owner_session():
    assert client.get("/api/control/support-bot/overview").status_code == 401
    assert client.post("/api/control/support-bot/kill", json={"killed": True}).status_code == 401
    # an admin API key alone is not an owner session cookie
    assert client.post("/api/control/support-bot/kill", json={"killed": True}, headers=ADMIN).status_code in (401, 403)


def test_unknown_questions_reach_the_unanswered_queue(monkeypatch):
    on(monkeypatch)
    chat("zxqv blorp")
    assert any(u["q"] == "zxqv blorp" for u in STORE.overview()["top_unanswered"])


def _esc(sid=SID, **kw):
    return client.post("/api/support-bot/escalate", json={"session_id": sid, **kw})


def test_no_contact_email_stored(monkeypatch):
    on(monkeypatch)
    monkeypatch.setattr(email_channel, "send_email", lambda *a: {"ok": True})
    chat()
    r = _esc(contact_email="a@b.com")
    assert r.status_code == 200
    t = STORE.get_ticket(r.json()["ticket_id"])
    # only the form's own contact field is ever read: an arbitrary body key cannot inject one
    assert t["contact"] == "" and "a@b.com" not in str(t)
    # no reply address is handed back at all: the site has no support mailbox it can prove receives
    assert "mailto" not in r.json() and "a@b.com" not in str(r.json()["message"])


def test_global_mail_cap_not_bypassed_by_new_sessions(monkeypatch):
    on(monkeypatch)
    monkeypatch.setenv(R.STAFF_EMAIL_ENV, "staff@example.test")
    sent = []
    monkeypatch.setattr(email_channel, "send_email", lambda *a: sent.append(a) or {"ok": True})
    for i in range(STORE.MAIL_PER_HOUR + 4):
        sid = "flood%014d" % i
        chat(sid=sid)
        R.reset_limits()
        assert _esc(sid).status_code == 200
    assert len(sent) == STORE.MAIL_PER_HOUR


def test_delete_clears_the_chat_and_keeps_the_request(monkeypatch):
    on(monkeypatch)
    monkeypatch.setattr(email_channel, "send_email", lambda *a: {"ok": True})
    chat("my payment failed and money was cut")
    tid = _esc(note="please help").json()["ticket_id"]
    assert STORE.get_ticket(tid)["turns"]
    d = client.post("/api/support-bot/delete", json={"session_id": SID}).json()
    assert d["requests_kept"] == 1
    t = STORE.get_ticket(tid)
    assert t["turns"] == [] and t["note"] == "please help"


def test_delete_keeps_the_question_a_widget_ticket_was_raised_on(monkeypatch):
    """The widget sends no note, so the request is the last thing the member asked.

    Deleting the chat used to empty that too, leaving an open ticket with no question in the queue
    and a member who had silently cancelled her own request.
    """
    on(monkeypatch)
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: {"ok": True})
    chat("my payment failed and money was cut")
    tid = _esc().json()["ticket_id"]
    assert STORE.get_ticket(tid)["note"] == ""
    d = client.post("/api/support-bot/delete", json={"session_id": SID}).json()
    assert d["requests_kept"] == 1
    t = STORE.get_ticket(tid)
    assert t["turns"] == []
    assert t["note"] == "my payment failed and money was cut"
    # the row is still a ticket staff can act on, not an empty one
    assert t["status"] == "open" and t["id"] == tid


def test_ticket_cap(monkeypatch):
    on(monkeypatch)
    monkeypatch.setattr(STORE, "MAX_TICKETS", 3)
    monkeypatch.setattr(email_channel, "send_email", lambda *a: {"ok": True})
    for i in range(6):
        sid = "cap%021d" % i
        chat(sid=sid)
        R.reset_limits()
        _esc(sid)
    assert len(STORE.overview()["tickets"]) == 3


def test_corrupt_state_fails_closed_and_keeps_backup(monkeypatch):
    on(monkeypatch)
    p = STORE._path()
    STORE.reset_for_tests()
    open(p, "w").write("{not json")
    assert STORE.is_killed() is True
    assert client.get("/api/support-bot/config").json()["enabled"] is False
    import glob
    assert glob.glob(p + ".corrupt-*")
    for f in glob.glob(p + ".corrupt-*"):
        os.remove(f)


def test_chat_limit_counts_ip_even_when_session_over(monkeypatch):
    on(monkeypatch)
    for i in range(R.CHAT_PER_MIN + 3):
        chat(sid="ipchurn%016d" % i)
    assert chat(sid="ipchurn%016d" % 99).status_code == 429


def test_staff_key_and_unauthenticated_control_rejected(monkeypatch):
    on(monkeypatch)
    assert client.get("/api/admin/support-bot/overview").status_code in (401, 403)
    assert client.post("/api/control/support-bot/kill", json={"killed": True}).status_code in (401, 403)
    assert STORE.is_killed() is False


def test_corrupt_state_stays_closed_after_restart(monkeypatch):
    on(monkeypatch)
    p = STORE._path()
    STORE.reset_for_tests()
    open(p, "w").write("{not json")
    assert STORE.is_killed() is True
    STORE.reset_for_tests()          # simulated process restart
    assert STORE.is_killed() is True
    assert client.get("/api/support-bot/config").json()["enabled"] is False
    import glob
    for f in glob.glob(p + ".corrupt-*"):
        os.remove(f)


def test_ip_bucket_survives_session_churn(monkeypatch):
    on(monkeypatch)
    monkeypatch.setattr(R, "MAX_TRACKED", 50)
    monkeypatch.setattr(email_channel, "send_email", lambda *a: {"ok": True})
    chat()
    assert _esc().status_code == 200
    assert _esc().status_code == 200
    assert _esc().status_code == 429
    for i in range(80):
        R._hit("chats:churn%d" % i, 5, 60)
    assert _esc().status_code == 429


def test_ticket_ids_are_unique_and_wide(monkeypatch):
    on(monkeypatch)
    monkeypatch.setattr(STORE, "MAX_TICKETS", 5000)
    ids = set()
    for i in range(300):
        ok, t, _ = STORE.create_ticket("u%023d" % i, "other", "please check my payment")
        ids.add(t["id"])
    assert len(ids) == 300 and all(len(i.split("-")[-1]) == 8 for i in ids)


def test_delete_retry_after_failed_save_is_not_a_false_success(monkeypatch):
    on(monkeypatch)
    assert chat().status_code == 200
    real_save = STORE._save
    monkeypatch.setattr(STORE, "_save", lambda st: False)
    r = client.post("/api/support-bot/delete", json={"session_id": SID})
    assert r.status_code == 503
    # The chat must still be there: memory was restored, so a retry cannot report success for nothing.
    assert len(STORE.session_turns(SID)) == 1
    r = client.post("/api/support-bot/delete", json={"session_id": SID})
    assert r.status_code == 503
    monkeypatch.setattr(STORE, "_save", real_save)
    r = client.post("/api/support-bot/delete", json={"session_id": SID})
    assert r.status_code == 200 and r.json()["removed"] == 1
    assert STORE.session_turns(SID) == []


def test_admin_reads_are_no_store(monkeypatch):
    r = client.get("/api/admin/support-bot/overview", headers=ADMIN)
    assert r.status_code == 200
    assert r.headers.get("cache-control") == "no-store"


BAD_STATES = [
    ("list", "[]"), ("null", "null"), ("chats-int", '{"chats": 5}'), ("tickets-dict", '{"tickets": {}}'),
    ("daily-null", '{"daily": null}'), ("mail-int", '{"mail": [1]}'), ("chat-rows-int", '{"chats": [1, 2, 3]}'),
    ("ticket-rows-str", '{"tickets": ["x"]}'), ("killed-str", '{"killed": "no"}'), ("daily-row-int", '{"daily": {"d": 1}}'),
    ("salt-int", '{"salt": 12345}'), ("salt-null", '{"salt": null}'), ("version-bool", '{"version": true}'),
    ("counter-str", '{"daily": {"2026-12-07": {"turns": "x"}}}'),
    ("q-list", '{"chats": [{"id": "a", "sid": "b", "at": "c", "q": ["x"], "cards": []}]}'),
    ("reason-int", '{"chats": [{"id": "a", "sid": "b", "at": "c", "q": "x", "cards": [], "reason": 5}]}'),
    ("handoff-str", '{"chats": [{"id": "a", "sid": "b", "at": "c", "q": "x", "cards": [], "handoff": "yes"}]}'),
    ("wrong-str", '{"chats": [{"id": "a", "sid": "b", "at": "c", "q": "x", "cards": [], "wrong": "no"}]}'),
    ("ticket-turns-int", '{"tickets": [{"id": "a", "sid": "b", "at": "c", "topic": "t", "status": "open", "notified": false, "turns": 3}]}'),
    ("ticket-turn-rows-str", '{"tickets": [{"id": "a", "sid": "b", "at": "c", "topic": "t", "status": "open", "notified": false, "turns": ["x"]}]}'),
    ("ticket-missing-keys", '{"tickets": [{"id": "a"}]}'),
]


@pytest.mark.parametrize("name,payload", BAD_STATES)
def test_wrong_shape_file_is_corrupt_and_the_panel_still_renders(monkeypatch, name, payload):
    on(monkeypatch)
    STORE.reset_for_tests()
    with open(STORE._path(), "w", encoding="utf-8") as fh:
        fh.write(payload)
    STORE.reset_for_tests()
    assert STORE.is_killed() is True                       # fails closed
    assert chat().status_code == 404                       # killed means off, not a 500
    assert client.get("/api/admin/support-bot/overview", headers=ADMIN).status_code == 200


def test_valid_legacy_file_without_salt_loads_and_keeps_working(monkeypatch):
    on(monkeypatch)
    STORE.reset_for_tests()
    with open(STORE._path(), "w", encoding="utf-8") as fh:
        fh.write('{"killed": false, "chats": [{"id": "m_1", "sid": "x", "q": "hi", "at": "2026-12-01T00:00:00Z", "cards": ["c1"]}], "tickets": []}')
    STORE.reset_for_tests()
    assert STORE.is_killed() is False
    assert chat().status_code == 200
    ov = client.get("/api/admin/support-bot/overview", headers=ADMIN)
    assert ov.status_code == 200


def test_delete_of_unknown_session_is_a_cheap_noop(monkeypatch):
    on(monkeypatch)
    chat()
    import copy as _copy
    def boom(*a, **k):
        raise AssertionError("no copy on the no-op path")
    monkeypatch.setattr(_copy, "deepcopy", boom)
    monkeypatch.setattr(STORE, "_save", lambda st: (_ for _ in ()).throw(AssertionError("no write on the no-op path")))
    assert STORE.delete_session("nobody-nobody-nobody-01") == (0, True, 0)


def test_delete_failed_save_restores_scrubbed_ticket(monkeypatch):
    on(monkeypatch)
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: {"ok": True})
    chat()
    client.post("/api/support-bot/escalate", json={"session_id": SID, "topic": "other", "note": "hello there"})
    tk = STORE._load()["tickets"][0]
    assert tk["turns"]
    monkeypatch.setattr(STORE, "_save", lambda st: False)
    assert STORE.delete_session(SID) == (0, False, 0)
    assert tk["turns"] and len(STORE.session_turns(SID)) == 1


def test_rejected_chat_requests_do_not_drain_the_global_cap(monkeypatch):
    on(monkeypatch)
    monkeypatch.setattr(R, "CHAT_GLOBAL_PER_MIN", 20)
    for _ in range(40):
        chat()                       # one sid: 12 served, 28 rejected by the per-session bucket
    assert len(R._RL["chatglobal"]) == 12


def test_control_posts_and_post_auth_404_are_no_store_too(monkeypatch):
    on(monkeypatch)
    c = TestClient(main.app, raise_server_exceptions=False)
    login = c.post("/api/control/login", json={"username": OWNER_USERNAME, "password": OWNER_PASSWORD})
    csrf = {"X-Control-CSRF": login.json()["csrf"]}
    denied = c.post("/api/control/support-bot/kill", json={"killed": True})
    assert denied.status_code in (401, 403) and "no-store" in denied.headers.get("cache-control", "")
    ok = c.post("/api/control/support-bot/kill", json={"killed": False}, headers=csrf)
    assert ok.status_code == 200 and "no-store" in ok.headers.get("cache-control", "")
    nf = c.get("/api/control/support-bot/ticket/SB-NONE")
    assert nf.status_code == 404 and "no-store" in nf.headers.get("cache-control", "")


def test_control_reads_are_no_store_even_when_denied(monkeypatch):
    on(monkeypatch)
    for path in ("/api/control/support-bot/overview", "/api/control/support-bot/ticket/SB-1"):
        r = client.get(path)
        assert r.status_code in (401, 403)
        assert "no-store" in r.headers.get("cache-control", "")


def test_failed_mail_send_gives_the_slot_back(monkeypatch):
    on(monkeypatch)
    monkeypatch.setenv(R.STAFF_EMAIL_ENV, "staff@example.test")
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: {"ok": False, "detail": "resend_http:422"})
    assert chat().status_code == 200
    before = len(STORE._load()["mail"])
    r = client.post("/api/support-bot/escalate", json={"session_id": SID, "topic": "other"})
    assert r.status_code == 200 and r.json()["reachable"] is False
    assert len(STORE._load()["mail"]) == before

def test_successful_send_is_not_refunded(monkeypatch):
    on(monkeypatch)
    monkeypatch.setenv(R.STAFF_EMAIL_ENV, "staff@example.test")
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: {"ok": True, "detail": "mock_sent"})
    assert chat().status_code == 200
    r = client.post("/api/support-bot/escalate", json={"session_id": SID, "topic": "other"})
    assert STORE.get_ticket(r.json()["ticket_id"])["email_accepted"] is True
    assert len(STORE._load()["mail"]) == 1

def test_refund_only_the_slot_it_was_given(monkeypatch):
    s1, s2, s3 = STORE.mail_reserve(), STORE.mail_reserve(), STORE.mail_reserve()
    assert s1 and s2 and s3 and len({s1, s2, s3}) == 3
    assert STORE.refund_mail("not-a-slot") is False and STORE._load()["mail"] == [s1, s2, s3]
    assert STORE.refund_mail(None) is False and STORE._load()["mail"] == [s1, s2, s3]
    assert STORE.refund_mail(s2) is True and STORE._load()["mail"] == [s1, s3]     # the middle slot, not the newest
    assert STORE.refund_mail(s2) is False                                           # no double refund
    assert STORE._load()["mail"] == [s1, s3]


def test_no_refund_when_reservation_failed(monkeypatch):
    on(monkeypatch)
    sent = []
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: sent.append(1) or {"ok": True})
    keep = STORE.mail_reserve()
    monkeypatch.setattr(STORE, "_save", lambda st: False)
    assert STORE.mail_reserve() is None
    monkeypatch.undo()
    assert keep in STORE._load()["mail"] and len(STORE._load()["mail"]) == 1

def test_refund_failed_save_keeps_memory_in_step_with_disk(monkeypatch):
    slot = STORE.mail_reserve()
    monkeypatch.setattr(STORE, "_save", lambda st: False)
    n = len(STORE._load()["mail"])
    assert STORE.refund_mail(slot) is False
    assert slot in STORE._load()["mail"] and len(STORE._load()["mail"]) == n

def test_off_topic_is_tagged_in_one_ranked_list_and_real_gaps_still_surface(monkeypatch):
    on(monkeypatch)
    for i in range(3):
        chat("qzx blorp wibble", sid=("o%02d" % i) * 8)
    chat("profile qqq zzz wibble")
    ov = STORE.overview()
    qs = {u["q"]: u for u in ov["top_unanswered"]}
    assert qs["qzx blorp wibble"].get("off_topic") is True and qs["qzx blorp wibble"]["count"] == 3
    assert "off_topic" not in qs.get("profile qqq zzz wibble", {})
    assert ov["off_topic_count"] == 3

def test_global_chat_cap_holds_even_with_many_distinct_ips(monkeypatch):
    on(monkeypatch)
    monkeypatch.setattr(R, "CHAT_GLOBAL_PER_MIN", 5)
    codes = [chat(sid=("g%02d" % i) * 8).status_code for i in range(8)]
    assert codes.count(429) >= 3 and codes[0] == 200

def test_owner_session_with_csrf_can_kill_and_without_csrf_cannot(monkeypatch):
    on(monkeypatch)
    c = TestClient(main.app, raise_server_exceptions=False)
    login = c.post("/api/control/login", json={"username": OWNER_USERNAME, "password": OWNER_PASSWORD})
    assert login.status_code == 200 and login.json().get("role") == "owner"
    csrf = {"X-Control-CSRF": login.json()["csrf"]}
    assert c.post("/api/control/support-bot/kill", json={"killed": True}).status_code in (401, 403)
    assert STORE.is_killed() is False
    r = c.post("/api/control/support-bot/kill", json={"killed": True}, headers=csrf)
    assert r.status_code == 200 and r.json()["killed"] is True and STORE.is_killed() is True
    assert c.get("/api/control/support-bot/overview").headers.get("cache-control") == "no-store"


def test_populated_state_written_by_the_store_round_trips(monkeypatch):
    on(monkeypatch)
    monkeypatch.setattr(email_channel, "send_email", lambda *a, **k: {"ok": True})
    chat()
    chat("zzzz qqqq wwww")
    mid = chat().json()["message_id"]
    client.post("/api/support-bot/feedback", json={"session_id": SID, "message_id": mid, "value": "down", "wrong_answer": True})
    client.post("/api/support-bot/escalate", json={"session_id": SID, "topic": "other"})
    salt = STORE._load()["salt"]
    STORE.reset_for_tests()                     # simulate a restart: the next _load reads the file
    assert STORE.is_killed() is False
    assert STORE._load()["salt"] == salt
    assert not [f for f in os.listdir(os.path.dirname(STORE._path())) if ".corrupt-" in f]
    assert chat().status_code == 200
    assert client.get("/api/admin/support-bot/overview", headers=ADMIN).status_code == 200


def test_saltless_legacy_file_gets_its_salt_on_the_next_save_and_hashes_stay_stable(monkeypatch):
    on(monkeypatch)
    # Dated relative to now: a legacy row has to sit inside CHAT_RETENTION_DAYS to survive the
    # purge that runs on the next save. Pinned to a calendar date, this test decayed into a
    # failure once that date aged out of the window.
    from datetime import datetime as _dt, timedelta as _td, timezone as _tz
    _legacy_at = (_dt.now(_tz.utc) - _td(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    row = {"id": "m_1", "sid": "x", "q": "hi", "at": _legacy_at, "cards": ["c1"]}
    import json as _json
    with open(STORE._path(), "w", encoding="utf-8") as fh:
        fh.write(_json.dumps({"killed": False, "chats": [row], "tickets": []}))
    STORE.reset_for_tests()
    before = _json.load(open(STORE._path()))
    assert "salt" not in before                       # a load never writes the file
    h1 = STORE.session_hash("session-aaaaaaaaaaaa")
    assert chat().status_code == 200                  # first save persists the salt together with all rows
    disk = _json.load(open(STORE._path()))
    assert disk["salt"] and len(disk["chats"]) == 2 and disk["chats"][0]["id"] == "m_1"
    STORE.reset_for_tests()                           # restart
    assert STORE.session_hash("session-aaaaaaaaaaaa") == h1
    assert not [f for f in os.listdir(os.path.dirname(STORE._path())) if ".corrupt-" in f]
