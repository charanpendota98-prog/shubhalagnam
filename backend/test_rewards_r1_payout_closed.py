"""Rewards R1: payout requests stay closed until a payout route is approved.

Default (no env): member and partner payout requests and admin pay-in-full are
refused with a bilingual message, nothing moves in the wallet, the dashboard
says payouts are not open, and the minimum request is Rs150. Opt-in via
MANA_VIVAHA_PAYOUTS_ENABLED=1 is still checked against the Rs150 minimum.
Run with ``python test_rewards_r1_payout_closed.py``.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "rewards-r1-secret")
os.environ.pop("MANA_VIVAHA_PAYOUTS_ENABLED", None)
os.environ.pop("MANA_VIVAHA_MIN_PAYOUT", None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("rewards-r1")

import hardening as H  # noqa: E402
import main  # noqa: E402
import referral as REF  # noqa: E402
from testutil_client import TestClient  # noqa: E402

client = TestClient(main.app)
FAILED: list[str] = []


def check(name, ok, detail=""):
    print(("  ✅ " if ok else "  ❌ ") + name + ("" if ok else f" | {detail}"))
    if not ok:
        FAILED.append(name)


def headers_for(tid):
    t = H.sign_token(tid)
    return {"Authorization": f"Bearer {t}", "X-TSAP-Token": t}


user = {"tsap_id": "TSAP-R1-A", "full_name": "Ravi Kumar", "name": "Ravi Kumar", "phone": "9000000101",
        "gender": "Bride", "status": "approved", "is_approved": True, "credits": 0,
        "created_at": datetime.utcnow().isoformat(), "district": "Warangal", "state": "TS"}
main.DB_USERS.append(user)
REF.ensure_referrer_profile(user, main.DB_USERS)
st = REF.stats_of(user)
st["wallet"] = 500.0
user["wallet"] = 500.0
before = dict(st)
n_payouts = len(REF.PAYOUTS)

print("\n=== closed by default ===")
check("flag is off by default", REF.payouts_enabled() is False)
check("minimum request is Rs150", REF.MIN_PAYOUT == 150, REF.MIN_PAYOUT)
r = REF.payout_request(user, 200, "upi", "ravi@okhdfcbank")
check("member request refused", r.get("ok") is False and r.get("reason") == "payouts_closed", r)
check("refusal is bilingual", bool(r.get("message_en")) and any("\u0c00" <= c <= "\u0c7f" for c in r.get("message_telugu", "")), r)
check("wallet and pending untouched", REF.stats_of(user)["wallet"] == 500.0 and REF.stats_of(user).get("pending_payout", 0) == before.get("pending_payout", 0))
check("no payout record created", len(REF.PAYOUTS) == n_payouts)
r = REF.pay_wallet_full(REF._code_of(user), main.DB_USERS, utr="UTR1234ABCD")
check("admin pay-in-full refused", r.get("reason") == "payouts_closed", r)
check("wallet still 500 after admin attempt", REF.stats_of(user)["wallet"] == 500.0)

h = headers_for(user["tsap_id"])
resp = client.post("/api/referral/payout?tsap_id=%s&amount=200&method=upi&upi_id=ravi@okhdfcbank" % user["tsap_id"], headers=h)
check("HTTP member payout is 400 payouts_closed", resp.status_code == 400 and resp.json().get("reason") == "payouts_closed", (resp.status_code, resp.text[:200]))
check("HTTP wallet still 500", REF.stats_of(user)["wallet"] == 500.0)

dash = REF.referral_dashboard(user, main.DB_USERS)
check("dashboard says payouts not open", dash.get("payouts_open") is False and dash.get("wallet_can_withdraw") is False, (dash.get("payouts_open"), dash.get("wallet_can_withdraw")))
check("dashboard min_payout 150", dash["commission_rules"]["min_payout"] == 150)
check("dashboard closed message in both languages", "not open" in dash.get("message_en", "") and dash.get("message_telugu"))
stmt = client.get("/api/referral/%s/wallet" % user["tsap_id"], headers=h).json()
check("wallet statement cannot request payout", stmt.get("can_request_payout") is False and stmt.get("payouts_open") is False, stmt.get("can_request_payout"))
check("terms expose min 150", client.get("/api/referral/terms").json().get("min_payout") == 150)

print("\n=== explicit opt-in still enforces Rs150 ===")
os.environ["MANA_VIVAHA_PAYOUTS_ENABLED"] = "1"
try:
    check("flag on", REF.payouts_enabled() is True)
    r = REF.payout_request(user, 149, "upi", "ravi@okhdfcbank")
    check("149 refused below min", r.get("reason") == "below_min" and r.get("min") == 150, r)
    d2 = REF.referral_dashboard(user, main.DB_USERS)
    check("dashboard can withdraw when open and wallet >= 150", d2.get("wallet_can_withdraw") is True and d2.get("payouts_open") is True)
    r = REF.payout_request(user, 150, "upi", "ravi@okhdfcbank")
    check("150 accepted when open", r.get("ok") is True, r)
finally:
    os.environ.pop("MANA_VIVAHA_PAYOUTS_ENABLED", None)
check("closed again after flag removed", REF.payout_request(user, 150, "upi", "ravi@okhdfcbank").get("reason") in ("payouts_closed",))

print("\nFAILED:", FAILED if FAILED else "none")
sys.exit(1 if FAILED else 0)
