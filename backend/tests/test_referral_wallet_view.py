"""Step 11b-1: read-only member wallet view (flag OFF by default).

Pins: the route is a 404 while MANA_VIVAHA_REFERRAL_WALLET_UI_ENABLED is
unset (and writes nothing), owner-only when on, integer paise only, a
whitelisted row shape that never exposes the referred member, payment ids,
ledger keys, provider, meta or any device hash, and signed (negative)
available is reported, not clamped.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import referral_admin as RAdmin  # noqa: E402
import referral_ledger as RL  # noqa: E402
import referral_state as RS  # noqa: E402

UTC = timezone.utc
T0 = datetime(2026, 12, 1, 9, 0, 0, tzinfo=UTC)
D = timedelta(days=1)
SECRET_MARKERS = ("DEVHASH-SECRET", "pay_secret_1", "razorpay", "commission:", "TSAP-REFD")


@pytest.fixture
def conn(tmp_path):
    c = RL.connect(str(tmp_path / "ledger.sqlite3"))
    yield c
    c.close()


def mint(conn, payment_id="pay_secret_1", referred="TSAP-REFD1", settled=T0, meta=None):
    r = RL.post_commission(conn=conn, provider="razorpay", payment_id=payment_id,
                           referrer="TSAP-ME", referred=referred, amount_paise=5000,
                           settled_at=settled, now=settled,
                           meta=json.dumps(meta or {"device_hash": "DEVHASH-SECRET"}))
    assert r["created"], r


def test_view_shape_and_countdown(conn):
    mint(conn)
    v = RS.member_wallet_view(conn, "TSAP-ME", now=T0 + 10 * D)
    assert v["wallet"]["pending_paise"] == 5000
    assert v["wallet"]["available_paise"] == 0
    assert v["wallet"]["wallet_state"] == "OK"
    assert v["progress"]["paid_referrals"] == 1
    assert v["progress"]["next_achievement"]["n"] == 5 and v["progress"]["next_achievement"]["remaining"] == 4
    row = v["statement"][0]
    assert row["state"] == "PENDING"
    assert row["available_in_seconds"] == 20 * 86400
    assert row["fully_released_in_seconds"] == 50 * 86400
    assert set(row) <= set(RS._VIEW_ROW_FIELDS) | {"available_in_seconds", "fully_released_in_seconds"}
    # integer paise only, never floats or formatted rupee strings
    for k in ("pending_paise", "available_paise", "holdback_paise", "lifetime_credited_paise"):
        assert type(v["wallet"][k]) is int


def test_view_never_leaks_internal_fields(conn):
    mint(conn)
    RL.post_reversal(conn, refund_id="rf_1", payment_id="pay_secret_1", amount_paise=1000, now=T0 + D)
    blob = json.dumps(RS.member_wallet_view(conn, "TSAP-ME", now=T0 + 2 * D))
    for marker in SECRET_MARKERS:
        assert marker not in blob, marker
    for forbidden in ("counterparty", "payment_id", "provider", "meta", "device", "key", "member"):
        assert '"%s"' % forbidden not in blob, forbidden


def test_negative_available_is_reported_signed(conn):
    mint(conn)
    conn.execute(
        "INSERT INTO entries (key,type,member,counterparty,amount_paise,created_at,meta)"
        " VALUES ('admin_adjust:t1','admin_adjust','TSAP-ME','note',-9000,?, '{}')",
        ((T0 + 70 * D).strftime("%Y-%m-%dT%H:%M:%SZ"),))
    conn.commit()
    v = RS.member_wallet_view(conn, "TSAP-ME", now=T0 + 70 * D)
    assert v["wallet"]["available_paise"] == -4000
    assert v["wallet"]["wallet_state"] == "BLOCKED_RECOVERY"
    assert v["wallet"]["pending_paise"] == 0


@pytest.mark.parametrize("bad", [-1, 201, True, "5", 1.5])
def test_limit_is_validated(conn, bad):
    with pytest.raises(ValueError):
        RS.member_wallet_view(conn, "TSAP-ME", limit=bad)


def test_view_is_read_only(conn):
    mint(conn)
    before = conn.execute("SELECT COUNT(*), COALESCE(SUM(amount_paise),0) FROM entries").fetchone()
    RS.member_wallet_view(conn, "TSAP-ME", now=T0 + 5 * D)
    RS.member_wallet_view(conn, "TSAP-OTHER", now=T0 + 5 * D)
    after = conn.execute("SELECT COUNT(*), COALESCE(SUM(amount_paise),0) FROM entries").fetchone()
    assert tuple(before) == tuple(after)


def test_other_members_rows_are_not_visible(conn):
    mint(conn)
    v = RS.member_wallet_view(conn, "TSAP-OTHER", now=T0 + 5 * D)
    assert v["statement"] == [] and v["wallet"]["pending_paise"] == 0


# ---- route -----------------------------------------------------------------
@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MANA_VIVAHA_REFERRAL_LEDGER_FILE", str(tmp_path / "route.sqlite3"))
    import main
    from fastapi import HTTPException
    from fastapi.testclient import TestClient
    path = str(tmp_path / "route.sqlite3")
    monkeypatch.setattr(main, "_referral_conn", lambda: RL.connect(path))
    monkeypatch.setitem(main.__dict__, "DB_USERS", [{"tsap_id": "TSAP-ME", "full_name": "Me"}])

    def owner(request, tsap_id):
        if request.headers.get("x-fixture-owner") != str(tsap_id):
            raise HTTPException(401, "Denied")
    monkeypatch.setattr(main, "require_owner", owner)
    c = RL.connect(path)
    mint(c, settled=datetime.now(UTC))
    c.close()
    return TestClient(main.app, raise_server_exceptions=False), path


def test_route_404_when_flag_off_and_touches_nothing(client, monkeypatch):
    c, path = client
    monkeypatch.delenv(RS.WALLET_UI_ENV, raising=False)
    import main
    called = []
    monkeypatch.setattr(main, "_referral_conn", lambda: called.append(1))
    for flag in (None, "", "0", "true", "yes", "01", " 1 ", "1 ", " 1", "1\n", "\t1"):
        if flag is None:
            monkeypatch.delenv(RS.WALLET_UI_ENV, raising=False)
        else:
            monkeypatch.setenv(RS.WALLET_UI_ENV, flag)
        r = c.get("/api/referral/TSAP-ME/rewards-wallet", headers={"x-fixture-owner": "TSAP-ME"})
        assert r.status_code == 404, (flag, r.status_code)
    assert not called


def test_route_on_is_owner_only_and_clean(client, monkeypatch):
    c, _ = client
    monkeypatch.setenv(RS.WALLET_UI_ENV, "1")
    assert c.get("/api/referral/TSAP-ME/rewards-wallet").status_code == 401
    assert c.get("/api/referral/TSAP-ME/rewards-wallet",
                 headers={"x-fixture-owner": "TSAP-OTHER"}).status_code == 401
    r = c.get("/api/referral/TSAP-ME/rewards-wallet", headers={"x-fixture-owner": "TSAP-ME"})
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True and body["rewards_open"] is False
    assert body["wallet"]["pending_paise"] == 5000
    blob = r.text
    for marker in SECRET_MARKERS:
        assert marker not in blob, marker
    # clamp_int clamps out-of-range limits into 1..200; junk is rejected.
    for odd in ("0", "201", "99999"):
        rr = c.get("/api/referral/TSAP-ME/rewards-wallet?limit=" + odd,
                   headers={"x-fixture-owner": "TSAP-ME"})
        assert rr.status_code == 200 and len(rr.json()["statement"]) <= 200, odd
    assert c.get("/api/referral/TSAP-ME/rewards-wallet?limit=abc",
                 headers={"x-fixture-owner": "TSAP-ME"}).status_code in (400, 422)


def test_flag_is_exactly_one_no_trimming(monkeypatch):
    for v in (" 1 ", "1 ", " 1", "1\n", "01", "true", "", "0"):
        monkeypatch.setenv(RS.WALLET_UI_ENV, v)
        assert RS.wallet_ui_enabled() is False, repr(v)
    monkeypatch.setenv(RS.WALLET_UI_ENV, "1")
    assert RS.wallet_ui_enabled() is True
    monkeypatch.delenv(RS.WALLET_UI_ENV)
    assert RS.wallet_ui_enabled() is False


def test_no_user_existence_oracle(client, monkeypatch):
    c, _ = client
    monkeypatch.setenv(RS.WALLET_UI_ENV, "1")
    ghost = c.get("/api/referral/TSAP-GHOST/rewards-wallet")
    real = c.get("/api/referral/TSAP-ME/rewards-wallet")
    assert ghost.status_code == real.status_code == 401


def test_corrupt_non_integer_amount_fails_closed(conn):
    mint(conn)
    conn.execute("DROP TRIGGER entries_no_update")  # simulate out-of-band corruption
    conn.execute("UPDATE entries SET amount_paise = 50.5")
    conn.commit()
    with pytest.raises(Exception):
        RS.member_wallet_view(conn, "TSAP-ME", now=T0 + D)


# ---------------------------------------------------------------- 11b-3

def _force_month_usage(conn, paise, at=T0, tag="a"):
    iso = at.strftime("%Y-%m-%dT%H:%M:%SZ")
    later = (at + 60 * D).strftime("%Y-%m-%dT%H:%M:%SZ")
    conn.execute(
        "INSERT INTO entries (key,type,member,counterparty,amount_paise,settled_at,available_at,holdback_at,created_at,meta)"
        " VALUES ('referral_commission:forced:' || ?,'referral_commission','TSAP-ME','x',?,?,?,?,?, '{}')",
        (tag, paise, iso, iso, later, iso))
    conn.commit()


def test_share_prompts_allowed_default_true(conn):
    assert RS.share_prompts_allowed(conn, now=T0) is True
    v = RS.member_wallet_view(conn, "TSAP-ME", now=T0)
    assert v["share_prompts_allowed"] is True


def test_share_prompts_hidden_by_kill_switch(conn):
    RAdmin.set_rewards_kill(conn, killed=True, admin="admin1", now=T0)
    assert RS.share_prompts_allowed(conn, now=T0) is False
    assert RS.member_wallet_view(conn, "TSAP-ME", now=T0)["share_prompts_allowed"] is False
    RAdmin.set_rewards_kill(conn, killed=False, admin="admin1", now=T0)
    assert RS.share_prompts_allowed(conn, now=T0) is True


def test_share_prompts_auto_hide_at_budget_threshold(conn):
    import referral_rules as RR
    budget = RR.MONTHLY_BUDGET_PAISE
    _force_month_usage(conn, budget * 79 // 100)          # 79% -> still shown
    assert RS.share_prompts_allowed(conn, now=T0) is True
    _force_month_usage(conn, budget * 2 // 100, tag="b")   # 81% -> hidden
    assert RS.share_prompts_allowed(conn, now=T0) is False
    v = RS.member_wallet_view(conn, "TSAP-ME", now=T0)
    assert v["share_prompts_allowed"] is False
    # the wallet numbers themselves are unaffected (read model never lies)
    assert type(v["wallet"]["lifetime_credited_paise"]) is int


def test_share_prompts_fail_closed_on_storage_error(conn):
    conn.execute("DROP TABLE admin_settings")
    conn.commit()
    assert RS.share_prompts_allowed(conn, now=T0) is False
