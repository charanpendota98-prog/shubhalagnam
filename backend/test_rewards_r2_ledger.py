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
ck("key reuse different values", raises(lambda: L.post("B","welcome_credit",50,"w:A","x","y"), "key_reused"))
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
ck("month issued counts only this month's creations", L.month_issued(L._now()[:7]) == sum(e["amount"] for e in L.statement("A") if e["from"] == "external") and L.month_issued("1999-01") == 0)
ck("statement ordered", [e["seq"] for e in L.statement("A")] == sorted(e["seq"] for e in L.statement("A")))
n = L.load()
ck("persist reload", n == len(L._ENTRIES) and L.balances("A")["available"] == 155)
ck("shadow: no wiring", "rewards_ledger" not in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py"), encoding="utf-8").read())
# fix-forward: reason/source drift on a reused key is refused, not silently ignored
L.reset_for_tests()
L.post("Q","welcome_credit",50,"w:Q","signup","register")
ck("key reuse different reason refused", raises(lambda: L.post("Q","welcome_credit",50,"w:Q","other","register"), "key_reused"))
ck("key reuse different source refused", raises(lambda: L.post("Q","welcome_credit",50,"w:Q","signup","other"), "key_reused"))
ck("exact repeat still returns first", L.post("Q","welcome_credit",50,"w:Q","signup","register")["seq"] == 1)
# fix-forward: every band endpoint is reachable and nothing escapes it
for n, lo, hi in ((1,50,54),(5,52,58),(15,55,62),(35,58,66),(75,60,70)):
    vals = {L.pick_reward(n, random.Random(i)) for i in range(2000)}
    ck(f"band {n} hits both endpoints", vals == set(range(lo, hi + 1)))
# fix-forward: a failed save rolls the line back and frees the key
_orig = L._save
def _boom(*a): raise OSError("disk full")
L._save = _boom
try:
    try: L.post("R","welcome_credit",50,"w:R","signup","register"); raised = False
    except OSError: raised = True
finally:
    L._save = _orig
ck("save failure raises", raised)
ck("save failure leaves no line", L.balances("R")["locked"] == 0 and not [e for e in L.statement("R")])
ck("key reusable after failed save", L.post("R","welcome_credit",50,"w:R","signup","register")["seq"] >= 1 and L.balances("R")["locked"] == 50)
# fix-forward: month_issued ignores other months
_old = L.post("S","welcome_credit",50,"w:S","signup","register",at="2020-01-15T00:00:00+00:00")
ck("month_issued is per month", L.month_issued("2020-01") == 50 and L.month_issued("2020-02") == 0)
# fix-forward B: each leg of the key-reuse compare is pinned on its own
L.reset_for_tests()
L.post("M1","welcome_credit",50,"w:leg","signup","register")
ck("leg member", raises(lambda: L.post("M2","welcome_credit",50,"w:leg","signup","register"), "key_reused"))
ck("leg kind", raises(lambda: L.post("M1","welcome_cancel",50,"w:leg","signup","register"), "key_reused"))
L.post("M1","referral_pending",55,"r:leg","referral of X","referral")
ck("leg amount pending", raises(lambda: L.post("M1","referral_pending",60,"r:leg","referral of X","referral"), "key_reused"))
# "at" is not part of the compare: a replay with a new clock returns the first line
first = L.post("M1","referral_pending",52,"r:at","referral of Y","referral",at="2026-12-01T00:00:00+00:00")
def _replay_later():
    try:
        return L.post("M1","referral_pending",52,"r:at","referral of Y","referral",at="2026-12-09T00:00:00+00:00")["seq"] == first["seq"]
    except L.LedgerError:
        return False
ck("at excluded from compare", _replay_later())
# legacy line with no reason or source does not raise a bare KeyError
L._index({"seq": 99, "key": "legacy:1", "member": "M1", "kind": "welcome_credit", "amount": 50, "from": "external", "to": "locked", "at": "2026-01-01T00:00:00+00:00"})
ck("legacy line missing reason/source replays", L.post("M1","welcome_credit",50,"legacy:1","signup","register")["seq"] == 99)
ck("legacy line other member still refused", raises(lambda: L.post("M2","welcome_credit",50,"legacy:1","signup","register"), "key_reused"))
# month totals are exact per month (month-blind code would fail)
L.reset_for_tests()
L.post("N","welcome_credit",50,"w:n","s","r",at="2026-01-31T23:00:00+00:00")
L.post("N","referral_pending",55,"r:n1","s","r",at="2026-02-01T00:00:00+00:00")
L.post("N","referral_pending",60,"r:n2","s","r",at="2026-02-10T00:00:00+00:00")
ck("month exact jan", L.month_issued("2026-01") == 50)
ck("month exact feb", L.month_issued("2026-02") == 115)
ck("month exact mar", L.month_issued("2026-03") == 0)
# fix-forward C: append-only file, index, torn tail, migration
import json as _json
L.reset_for_tests()
os.remove(L.LEDGER_FILE) if os.path.exists(L.LEDGER_FILE) else None
L.post("P","welcome_credit",50,"w:P","s","r")
L.post("P","referral_pending",55,"r:P1","s","r")
size1 = os.path.getsize(L.LEDGER_FILE)
L.post("P","referral_pending",60,"r:P2","s","r")
rows = open(L.LEDGER_FILE, encoding="utf-8").read().strip().split("\n")
ck("file is one json line per entry", len(rows) == 3 and all(_json.loads(r)["member"] == "P" for r in rows))
ck("append grows by one line only", os.path.getsize(L.LEDGER_FILE) - size1 == len(rows[2]) + 1)
ck("reload from jsonl", L.load() == 3 and L.balances("P")["pending"] == 115 and len(L.statement("P")) == 3)
ck("index matches entries", sorted(e["seq"] for e in L._ENTRIES) == [1, 2, 3] and set(L._BY_MEMBER) == {"P"})
with open(L.LEDGER_FILE, "a", encoding="utf-8") as fh: fh.write('{"seq": 4, "key": "torn')
ck("torn tail ignored", L.load() == 3)
# failed append leaves the file exactly as it was
size = os.path.getsize(L.LEDGER_FILE)
_real_open = open
class _Fail:
    def __init__(self, *a, **k): self.f = _real_open(*a, **k)
    def write(self, t): self.f.write(t[:5]); raise OSError("disk full")
    def __enter__(self): return self
    def __exit__(self, *a): self.f.close(); return False
    def flush(self): self.f.flush()
    def fileno(self): return self.f.fileno()
import builtins
L.load()
open_ = builtins.open
def _patched(path, mode="r", *a, **k):
    if str(path) == L.LEDGER_FILE and "a" in mode: return _Fail(path, mode, *a, **k)
    return open_(path, mode, *a, **k)
builtins.open = _patched
try:
    try: L.post("P","referral_pending",52,"r:P3","s","r"); failed = False
    except OSError: failed = True
finally:
    builtins.open = open_
ck("failed append raises and cuts back", failed and os.path.getsize(L.LEDGER_FILE) == size and L.balances("P")["pending"] == 115)
# old single-json file loads and migrates on the next post
L.reset_for_tests()
with open(L.LEDGER_FILE, "w", encoding="utf-8") as fh:
    _json.dump({"version": 1, "mode": "shadow", "entries": [{"seq": 1, "key": "w:O", "member": "O", "kind": "welcome_credit", "amount": 50, "from": "external", "to": "locked", "reason": "r", "source": "s", "at": "2026-01-01T00:00:00+00:00"}]}, fh)
ck("legacy json file loads", L.load() == 1 and L.balances("O")["locked"] == 50)
L.post("O","welcome_unlock",50,"u:O","v","j")
ck("legacy file migrated to lines", all(_json.loads(r) for r in open(L.LEDGER_FILE, encoding="utf-8").read().strip().split("\n")) and L.load() == 2 and L.balances("O")["available"] == 50)
print("FAILED:", fails) if fails else print("ALL PASS")
sys.exit(1 if fails else 0)
