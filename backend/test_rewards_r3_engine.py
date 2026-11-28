"""Rewards R3 engine tests. Run: python test_rewards_r3_engine.py"""
import os, sys, random, tempfile
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["MANA_VIVAHA_REWARDS_LEDGER_FILE"] = os.path.join(tempfile.mkdtemp(), "l.json")
import rewards_ledger as L
import rewards_engine as E

fails = []
def ck(name, cond):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

T0 = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
def facts(**kw):
    f = {"profile_complete": True, "photo_approved": True,
         "signup_at": (T0 - timedelta(hours=49)).isoformat(), "fraud_flag": False, "removed": False}
    f.update(kw); return f

L.reset_for_tests()
ck("verified ok", E.verification(facts(), T0)["verified"])
for k, v, r in (("profile_complete", False, "profile_incomplete"), ("photo_approved", False, "photo_not_approved"),
                ("fraud_flag", True, "fraud_flag"), ("removed", True, "removed"),
                ("signup_at", (T0 - timedelta(hours=47)).isoformat(), "within_48h"),
                ("signup_at", "garbage", "signup_time_unknown")):
    ck("blocks " + r, E.verification(facts(**{k: v}), T0)["reasons"] == [r])
ck("missing facts not verified", not E.verification({}, T0)["verified"])
ck("exactly 48h ok", E.verification(facts(signup_at=(T0 - timedelta(hours=48)).isoformat()), T0)["verified"])
ck("string true not accepted", not E.verification(facts(photo_approved="yes"), T0)["verified"])

L.post("A", "welcome_credit", 50, "w:A", "signup", "register")
r = E.unlock_welcome("A", facts(photo_approved=False), T0)
ck("stays locked", r["action"] == "stay_locked" and L.balances("A")["locked"] == 50)
ck("unlocks", E.unlock_welcome("A", facts(), T0)["action"] == "unlocked" and L.balances("A")["available"] == 50)
ck("unlock idempotent", E.unlock_welcome("A", facts(), T0)["action"] == "already_unlocked" and L.balances("A")["available"] == 50)

# referrer R
rng = random.Random(1)
a = E.award_referral("R", "X1", facts(), T0, rng)
ck("first referral flat 50 pending", a["action"] == "pending" and a["entry"]["amount"] == 50 and L.balances("R")["pending"] == 50)
ck("not paid twice", E.award_referral("R", "X1", facts(), T0, rng)["action"] == "already_awarded" and L.balances("R")["pending"] == 50)
ck("self refused", E.award_referral("R", "R", facts(), T0)["action"] == "refused")
ck("unverified earns nothing", E.award_referral("R", "X2", facts(fraud_flag=True), T0)["action"] == "not_qualified" and L.balances("R")["pending"] == 50)
a2 = E.award_referral("R", "X3", facts(), T0, rng)
ck("second in bronze band", 50 <= a2["entry"]["amount"] <= 54)
s = E.settle_referral("R", "X1", facts(), T0 + timedelta(days=6, hours=23))
ck("still holding", s["action"] == "still_holding" and L.balances("R")["available"] == 0)
s = E.settle_referral("R", "X1", facts(), T0 + timedelta(days=7))
ck("released at 7d", s["action"] == "released" and L.balances("R")["available"] == 50)
ck("settle idempotent", E.settle_referral("R", "X1", facts(), T0 + timedelta(days=9))["action"] == "already_settled")
s = E.settle_referral("R", "X3", facts(removed=True), T0 + timedelta(days=1))
ck("cancel in hold", s["action"] == "cancelled" and L.balances("R")["cancelled"] == a2["entry"]["amount"])
ck("cancel frees count", E.qualified_count("R") == 1)
ck("flag cancels even after 7d", E.settle_referral("R", "X1", facts(), T0)["action"] == "already_settled")
ck("no reward", E.settle_referral("R", "ZZ", facts(), T0)["action"] == "no_such_reward")

# daily limit
L.reset_for_tests()
for i in range(E.DAILY_REFERRAL_LIMIT):
    assert E.award_referral("D", f"u{i}", facts(), T0, rng)["action"] == "pending"
ck("daily limit defers", E.award_referral("D", "uX", facts(), T0, rng)["reasons"] == ["daily_limit"])
ck("next day ok", E.award_referral("D", "uX", facts(), T0 + timedelta(days=1), rng)["action"] == "pending")

# monthly budget
L.reset_for_tests()
old = L.MONTHLY_BUDGET
L.MONTHLY_BUDGET = 90
ck("budget first", E.award_referral("M", "a", facts(), T0, rng)["action"] == "pending")
r = E.award_referral("M2", "c", facts(), T0, rng)
ck("budget defers when full", r["action"] == "deferred" and r["reasons"] == ["monthly_budget"] and L.month_issued("2026-12") <= 90)
ck("budget resets next month", E.award_referral("M2", "c", facts(), T0 + timedelta(days=31), rng)["action"] == "pending")
L.MONTHLY_BUDGET = old

# reaching 150: welcome 50 + two referrals
L.reset_for_tests()
L.post("W", "welcome_credit", 50, "w:W", "signup", "register")
E.unlock_welcome("W", facts(), T0)
for i in (1, 2):
    E.award_referral("W", f"f{i}", facts(), T0, rng)
    E.settle_referral("W", f"f{i}", facts(), T0 + timedelta(days=8))
ck("150 after unlock + 2 referrals", L.balances("W")["available"] >= 150 and L.can_withdraw("W"))
L.reset_for_tests()
L.post("W", "welcome_credit", 50, "w:W", "signup", "register")
for i in (1, 2):
    E.award_referral("W", f"f{i}", facts(), T0, rng); E.settle_referral("W", f"f{i}", facts(), T0 + timedelta(days=8))
ck("locked welcome does not count", L.balances("W")["available"] < 150 and not L.can_withdraw("W"))
ck("shadow: no wiring", "rewards_engine" not in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py"), encoding="utf-8").read())
print("FAILED:", fails) if fails else print("ALL PASS")
sys.exit(1 if fails else 0)
