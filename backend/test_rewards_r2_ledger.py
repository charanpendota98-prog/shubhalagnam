"""Rewards R2 ledger core tests. Run: python test_rewards_r2_ledger.py"""
import os, sys, random, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["MANA_VIVAHA_REWARDS_LEDGER_FILE"] = os.path.join(tempfile.mkdtemp(), "l.json")
import rewards_ledger as L

fails = []
def ck(name, cond):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name)
def raises(fn, code):
    try: fn()
    except L.LedgerError as e: return code in str(e)
    return False

L.reset_for_tests()
ck("level 0", L.level_for(0)["name"] == "Bronze")
ck("cutoffs", [L.level_for(n)["name"] for n in (4,5,14,15,34,35,74,75)] ==
   ["Bronze","Silver","Silver","Gold","Gold","Platinum","Platinum","Elite"])
ck("first reward flat 50", all(L.pick_reward(0, random.Random(i)) == 50 for i in range(50)))
for n, lo, hi in ((1,50,54),(5,52,58),(15,55,62),(35,58,66),(75,60,70),(500,60,70)):
    vals = {L.pick_reward(n, random.Random(i)) for i in range(400)}
    ck(f"band {n}", min(vals) >= lo and max(vals) <= hi and L.HARD_CAP >= max(vals))
ck("band reaches both ends 75", {60, 70} <= {L.pick_reward(75, random.Random(i)) for i in range(400)})

w = L.post("A", "welcome_credit", 50, "w:A", "signup", "register")
ck("welcome locked", L.balances("A") == {"locked":50,"pending":0,"available":0,"cancelled":0})
ck("idempotent same key", L.post("A", "welcome_credit", 50, "w:A", "signup", "register")["seq"] == w["seq"]
   and len(L.statement("A")) == 1)
ck("key reuse different values", raises(lambda: L.post("A","welcome_credit",50,"w:A","x","y") if False else L.post("B","welcome_credit",50,"w:A","x","y"), "key_reused"))
ck("welcome amount fixed", raises(lambda: L.post("C","welcome_credit",51,"w:C","r","s"), "welcome_amount_fixed"))
ck("cap enforced", raises(lambda: L.post("A","referral_pending",71,"r:1","r","s"), "above_hard_cap"))
ck("zero rejected", raises(lambda: L.post("A","referral_pending",0,"r:0","r","s"), "positive"))
ck("float rejected", raises(lambda: L.post("A","referral_pending",50.5,"r:f","r","s"), "positive"))
ck("bool rejected", raises(lambda: L.post("A","referral_pending",True,"r:b","r","s"), "positive"))
ck("reason required", raises(lambda: L.post("A","referral_pending",50,"r:n","","s"), "required"))
ck("unknown kind", raises(lambda: L.post("A","mint",50,"r:m","r","s"), "unknown_kind"))
ck("cannot unlock more than locked", raises(lambda: L.post("A","welcome_unlock",60,"u:big","r","s"), "insufficient_in_locked"))
L.post("A","welcome_unlock",50,"u:A","verified","job")
ck("unlock moves to available", L.balances("A")["available"] == 50 and L.balances("A")["locked"] == 0)
ck("cannot unlock twice", raises(lambda: L.post("A","welcome_unlock",50,"u:A2","r","s"), "insufficient_in_locked"))
L.post("A","referral_pending",55,"r:A1","referral of X","referral")
ck("pending", L.balances("A")["pending"] == 55)
ck("withdraw display needs 150", not L.can_withdraw("A"))
L.post("A","referral_release",55,"rel:A1","hold over","job")
L.post("A","referral_pending",50,"r:A2","referral of Y","referral")
L.post("A","referral_release",50,"rel:A2","hold over","job")
ck("150 reached", L.balances("A")["available"] == 155 and L.can_withdraw("A"))
L.post("A","referral_pending",60,"r:A3","referral of Z","referral")
L.post("A","referral_cancel",60,"c:A3","Z flagged","fraud")
b = L.balances("A")
ck("cancel takes back", b["pending"] == 0 and b["cancelled"] == 60 and b["available"] == 155)
ck("cannot cancel released", raises(lambda: L.post("A","referral_cancel",55,"c:A1","r","s"), "insufficient_in_pending"))
ck("no edit api", not any(hasattr(L, n) for n in ("delete","edit","update","remove","set_balance")))
ck("month issued", L.month_issued(L._now()[:7]) == 50 + 55 + 50 + 60)
ck("statement ordered", [e["seq"] for e in L.statement("A")] == sorted(e["seq"] for e in L.statement("A")))
n = L.load()
ck("persist reload", n == len(L._ENTRIES) and L.balances("A")["available"] == 155)
ck("shadow: no wiring", "rewards_ledger" not in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py"), encoding="utf-8").read())
print("FAILED:", fails) if fails else print("ALL PASS")
sys.exit(1 if fails else 0)
