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
ck("file has a format header then one json line per entry", len(rows) == 4 and _json.loads(rows[0]) == {"format": L.FORMAT} and all(_json.loads(r)["member"] == "P" for r in rows[1:]))
ck("append grows by one line only", os.path.getsize(L.LEDGER_FILE) - size1 == len(rows[3]) + 1)
ck("reload from jsonl", L.load() == 3 and L.balances("P")["pending"] == 115 and len(L.statement("P")) == 3)
ck("index matches entries", sorted(e["seq"] for e in L._ENTRIES) == [1, 2, 3] and set(L._BY_MEMBER) == {"P"})
with open(L.LEDGER_FILE, "a", encoding="utf-8") as fh: fh.write('{"seq": 4, "key": "torn')
ck("torn tail ignored", L.load() == 3)
# failed append leaves the file exactly as it was
size = os.path.getsize(L.LEDGER_FILE) - len('{"seq": 4, "key": "torn')   # the torn fragment is dropped before appending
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
# ---- round 2: integrity of load, formats, failure handling
def _write(text):
    with open(L.LEDGER_FILE, "w", encoding="utf-8") as fh: fh.write(text)
def _line(seq, key, member="Q", kind="welcome_credit", amount=50, at="2026-01-01T00:00:00+00:00"):
    f, t = L.KINDS[kind]
    return _json.dumps({"seq": seq, "key": key, "member": member, "kind": kind, "amount": amount, "from": f, "to": t, "reason": "r", "source": "s", "at": at}, sort_keys=True)
HDR = _json.dumps({"format": L.FORMAT}, sort_keys=True)
def load_raises(text):
    _write(text)
    try: L.load(); return False
    except L.LedgerError: return True
good = HDR + "\n" + _line(1, "k1") + "\n" + _line(2, "k2", member="Q2") + "\n"
_write(good)
ck("clean file loads", L.load() == 2 and L.verify_index())
# H1: a corrupt mid-file line leaves nothing half-loaded
ck("corrupt mid line raises", load_raises(HDR + "\n" + _line(1, "k1") + "\n{bad\n" + _line(3, "k3") + "\n"))
ck("corrupt load leaves ledger empty and unsafe", len(L._ENTRIES) == 0 and L.balances("Q")["locked"] == 0 and L._STATE["broken"] is True)
ck("unsafe ledger refuses posts", raises(lambda: L.post("Q","welcome_credit",50,"w:new","s","r"), "unsafe"))
_write(good); L.load()
ck("clean load clears unsafe", L._STATE["broken"] is False and L.post("Q","referral_pending",55,"r:ok","s","r")["seq"] == 3)
# H2: well-formed junk is not skipped
for name, junk in (("number", "123"), ("empty object", "{}"), ("list", "[1]"), ("wrong kind", _line(2, "k2", kind="welcome_credit").replace("welcome_credit", "mint")),
                   ("bad amount", _line(2, "k2", amount=0)), ("buckets mismatch", _line(2, "k2").replace('"to": "locked"', '"to": "available"'))):
    ck("junk line raises: " + name, load_raises(HDR + "\n" + _line(1, "k1") + "\n" + junk + "\n" + _line(2, "k2") + "\n"))
ck("duplicate key raises", load_raises(HDR + "\n" + _line(1, "k1") + "\n" + _line(2, "k1") + "\n"))
ck("seq gap raises", load_raises(HDR + "\n" + _line(1, "k1") + "\n" + _line(3, "k3") + "\n"))
ck("blank mid-file line raises", load_raises(HDR + "\n" + _line(1, "k1") + "\n\n" + _line(2, "k2") + "\n"))
ck("missing header raises", load_raises(_line(1, "k1") + "\n"))
# torn-tail window is exactly the unterminated last line
ck("bad last line WITH newline raises", load_raises(HDR + "\n" + _line(1, "k1") + "\n{torn\n"))
ck("bad second-to-last line raises", load_raises(HDR + "\n{torn\n" + _line(2, "k2") + "\n"))
_write(HDR + "\n" + _line(1, "k1") + "\n{torn")
ck("unterminated bad last line is ignored", L.load() == 1)
# a post after a torn tail repairs it first, so nothing later is lost
L.post("Q","referral_pending",55,"r:after","s","r")
ck("post after torn tail keeps every later line", L.load() == 2 and L.balances("Q")["pending"] == 55 and open(L.LEDGER_FILE, encoding="utf-8").read().endswith("\n"))
# H4: never append into a file that is not a recognised ledger
L.reset_for_tests()
_write(_json.dumps({"version": 1, "mode": "shadow", "entries": [_json.loads(_line(1, "old"))]}, indent=1) + "\n")
before = open(L.LEDGER_FILE, encoding="utf-8").read()
ck("unloaded legacy file refused with the not-loaded code", raises(lambda: L.post("Q","welcome_credit",50,"w:Q","s","r"), "ledger_file_not_loaded"))
_write("this is not a ledger\n")
ck("unrecognised foreign file refused as such", raises(lambda: L.post("Q","welcome_credit",50,"w:Q","s","r"), "unrecognized_ledger_format") and open(L.LEDGER_FILE, encoding="utf-8").read() == "this is not a ledger\n")
_write(_json.dumps({"version": 1, "mode": "shadow", "entries": [_json.loads(_line(1, "old"))]}, indent=1) + "\n")
ck("foreign file left untouched and memory rolled back", open(L.LEDGER_FILE, encoding="utf-8").read() == before and L.balances("Q")["locked"] == 0 and L.verify_index())
# migration is atomic: a failed os.replace leaves the old file intact
L.load()
_real_replace = os.replace
def _no_replace(*a, **k): raise OSError("replace failed")
os.replace = _no_replace
try:
    try: L.post("Q","referral_pending",55,"r:mig","s","r"); mig_failed = False
    except OSError: mig_failed = True
finally:
    os.replace = _real_replace
ck("failed migration keeps old file and no temp left", mig_failed and open(L.LEDGER_FILE, encoding="utf-8").read() == before and not os.path.exists(L.LEDGER_FILE + ".tmp") and L._STATE["legacy_file"] is True)
ck("migration rolled memory back", len(L._ENTRIES) == 1 and L.verify_index())
L.post("Q","referral_pending",55,"r:mig","s","r")
ck("migration then succeeds with header", open(L.LEDGER_FILE, encoding="utf-8").read().split("\n")[0] == HDR and L.load() == 2)
# M1: a failed truncate fails closed instead of leaving a partial line behind
_write(good); L.load()
_real_open2 = builtins.open
class _FailW:
    def __init__(self, *a, **k): self.f = _real_open2(*a, **k)
    def write(self, t): self.f.write(t[:7]); self.f.flush(); raise OSError("disk full")
    def __enter__(self): return self
    def __exit__(self, *a): self.f.close(); return False
    def flush(self): self.f.flush()
    def fileno(self): return self.f.fileno()
def _open_fail_both(path, mode="r", *a, **k):
    if str(path) == L.LEDGER_FILE and "a" in mode: return _FailW(path, mode, *a, **k)
    if str(path) == L.LEDGER_FILE and "r+" in mode: raise OSError("cannot truncate")
    return _real_open2(path, mode, *a, **k)
builtins.open = _open_fail_both
try:
    try: L.post("Q","referral_pending",55,"r:fc","s","r"); fc = ""
    except L.LedgerError as e: fc = str(e)
    except OSError: fc = "oserror"
finally:
    builtins.open = _real_open2
ck("truncate failure fails closed", "unrecoverable" in fc and L._STATE["broken"] is True)
ck("fail closed refuses later posts", raises(lambda: L.post("Q","referral_pending",56,"r:fc2","s","r"), "unsafe"))
ck("reload of the partial file ignores only the torn tail", L.load() == 2 and L._STATE["broken"] is False)
# index consistency: verify_index detects drift, and load refuses an inconsistent index
ck("verify_index true on a healthy ledger", L.verify_index())
L._BY_MEMBER["Q"].pop()
ck("verify_index detects a missing member line", not L.verify_index())
L._BY_MEMBER["Q"].append(L._KEYS["k1"]); L._BY_MEMBER["Q"].append(L._KEYS["k1"])
ck("verify_index detects a duplicated member line", not L.verify_index())
L.reset_for_tests(); L.load()
ck("healthy again after reload", L.verify_index())
# ---- round 3
# valid unterminated last line: kept, newline added, nothing lost, seq continues
_write(HDR + "\n" + _line(1, "k1") + "\n" + _line(2, "k2", member="Q2") + "\n" + _line(3, "k3"))
ck("valid unterminated last line loads", L.load() == 3)
r4 = L.post("Q","referral_pending",55,"r:k4","s","r")
ck("post after valid unterminated line gets the next seq", r4["seq"] == 4)
ck("no rupees lost: all four lines survive a reload", L.load() == 4 and [e["key"] for e in L._ENTRIES] == ["k1", "k2", "k3", "r:k4"] and L.balances("Q")["locked"] == 100 and L.balances("Q")["pending"] == 55)
ck("file is newline-terminated and seqs are 1..4", open(L.LEDGER_FILE, encoding="utf-8").read().endswith("\n") and [_json.loads(x).get("seq") for x in open(L.LEDGER_FILE, encoding="utf-8").read().split("\n")[1:-1]] == [1, 2, 3, 4])
# a failed append after a valid unterminated line leaves that line's bytes alone
_write(HDR + "\n" + _line(1, "k1") + "\n" + _line(2, "k2"))
raw_before = open(L.LEDGER_FILE, "rb").read(); L.load()
builtins.open = _patched
try:
    try: L.post("Q","referral_pending",55,"r:f","s","r"); f2 = False
    except OSError: f2 = True
finally:
    builtins.open = open_
ck("failed append after valid unterminated line restores exact bytes", f2 and open(L.LEDGER_FILE, "rb").read() == raw_before and L.verify_index())
# huge torn fragment (>64KB) is cut cleanly and posting keeps working
_write(HDR + "\n" + _line(1, "k1") + "\n" + '{"seq": 2, "key": "' + "x" * 100000)
ck("huge torn tail loads healthy", L.load() == 1)
ck("post after huge torn tail works and reloads", L.post("Q","referral_pending",55,"r:big","s","r")["seq"] == 2 and L.load() == 2 and os.path.getsize(L.LEDGER_FILE) < 2000)
# whitespace-only file behaves like an empty one
_write("  \n\n")
ck("blank file loads empty", L.load() == 0)
ck("post to blank file writes a header", L.post("Q","welcome_credit",50,"w:blank","s","r")["seq"] == 1 and open(L.LEDGER_FILE, encoding="utf-8").read().split("\n")[0] == HDR and L.load() == 1)
# a vetted-by-nobody file is refused with a precise code and left alone
_write(good); L.reset_for_tests(); _write(good)
ck("existing ledger not loaded: refused with its own code", raises(lambda: L.post("Q","welcome_credit",50,"w:nl","s","r"), "ledger_file_not_loaded") and open(L.LEDGER_FILE, encoding="utf-8").read() == good)
# load-time index guard: drift introduced while loading must raise, not load
_orig_index = L._index
def _drift_member(e):
    L._ENTRIES.append(e); L._KEYS[e["key"]] = e      # forgets the per-member index
def _drift_copy(e):
    L._ENTRIES.append(e); L._KEYS[e["key"]] = dict(e); L._BY_MEMBER.setdefault(e["member"], []).append(e)   # equal but not the same object
def _drift_bucket(e):
    L._ENTRIES.append(e); L._KEYS[e["key"]] = e; L._BY_MEMBER.setdefault("someone-else", []).append(e)      # wrong member bucket
for nm, fn in (("member index missing", _drift_member), ("key index holds a copy", _drift_copy), ("wrong member bucket", _drift_bucket)):
    _write(good); L._index = fn
    try: ok = raises(lambda: L.load(), "index_inconsistent")
    finally: L._index = _orig_index
    ck("load refuses index drift: " + nm, ok and len(L._ENTRIES) == 0 and L._STATE["broken"] is True)
_write(good); L.load()
_write(HDR + "\n" + _line(1, "k1") + "\n" + _line(2, "k2") + "\n"); L.load()
L._BY_MEMBER["Q"].reverse()          # same two entries, wrong order
ck("verify_index detects out-of-order member lines", not L.verify_index())
L.load()
L._KEYS["k1"] = dict(L._KEYS["k1"])
ck("verify_index detects key index identity drift", not L.verify_index())
L.load()
L._BY_MEMBER["Q"].append(L._KEYS["k2"])
ck("verify_index detects a foreign-member line in a bucket", not L.verify_index())
L.load()
ck("verify_index healthy after reload", L.verify_index())
# ---- round 4: every earlier scenario above still runs; these are the new ones.
def safe(fn):
    try: return fn()
    except Exception as e: return "EXC:" + type(e).__name__ + ":" + str(e)[:60]
def rd(): return open(L.LEDGER_FILE, "rb").read()
def wb(b):
    with open(L.LEDGER_FILE, "wb") as fh: fh.write(b)
def reload_ok(): return safe(L.load)
# H1: header complete but unterminated (crash on the very first write)
wb(HDR.encode())
ck("header without newline loads empty", reload_ok() == 0)
ck("post after unterminated header gives a clean file", safe(lambda: L.post("Q","welcome_credit",50,"w:h1","s","r")["seq"]) == 1 and rd().split(b"\n")[0] == HDR.encode() and reload_ok() == 1)
# M4: torn header fragment is cut and rewritten
wb(b'{"format": "rewards-led')
ck("torn header fragment loads empty", reload_ok() == 0)
ck("post after torn header writes a clean file", safe(lambda: L.post("Q","welcome_credit",50,"w:h2","s","r")["seq"]) == 1 and rd().startswith(HDR.encode() + b"\n") and reload_ok() == 1)
# H3: CRLF file with a torn tail is cut at the right byte
crlf = (HDR + "\r\n" + _line(1, "k1") + "\r\n" + _line(2, "k2") + "\r\n").encode() + b'{"seq": 3, "ke'
wb(crlf)
ck("CRLF torn tail loads", reload_ok() == 2)
ck("post after CRLF torn tail keeps both earlier lines and reloads", safe(lambda: L.post("Q","referral_pending",55,"r:crlf","s","r")["seq"]) == 3 and reload_ok() == 3 and rd().startswith(crlf[:crlf.rindex(b'{"seq": 3')]))
# byte offsets are exact for multibyte text
wb((HDR + "\n").encode() + _line(1, "k1").replace('"reason": "r"', '"reason": "\u20b9 rupee"').encode() .replace(b"\\u20b9", "\u20b9".encode()) + "\n".encode() + b'{"seq": 2, "key": "\xe0\xb0')
ck("multibyte entry then torn bytes loads", reload_ok() == 1)
ck("post after multibyte + torn bytes reloads clean", safe(lambda: L.post("Q","referral_pending",55,"r:mb","s","r")["seq"]) == 2 and reload_ok() == 2)
# H2: external changes after load are never overwritten or cut
for name, seed, ext in (("empty state", b"", (HDR + "\n" + _line(1, "x1") + "\n" + _line(2, "x2") + "\n").encode()),
                        ("cut state", (HDR + "\n" + _line(1, "k1") + "\n").encode() + b'{"seq": 2, "ke', (HDR + "\n" + _line(1, "k1") + "\n" + _line(2, "x2") + "\n").encode()),
                        ("ok state", (HDR + "\n" + _line(1, "k1") + "\n").encode(), (HDR + "\n" + _line(1, "k1") + "\n" + _line(2, "x2") + "\n").encode()),
                        ("open state", (HDR + "\n" + _line(1, "k1") + "\n").encode() + _line(2, "k2").encode(), (HDR + "\n" + _line(1, "k1") + "\n").encode() + _line(2, "k2").encode() + b"\n" + _line(3, "x3").encode() + b"\n")):
    if seed: wb(seed)
    elif os.path.exists(L.LEDGER_FILE): os.remove(L.LEDGER_FILE)
    L.load(); wb(ext)
    res = safe(lambda: L.post("Q","referral_pending",55,"r:ext","s","r"))
    ck("external write after load is refused: " + name, isinstance(res, str) and "changed_reload_required" in res and rd() == ext)
    ck("refusal rolled memory back: " + name, L.verify_index() and all(e["key"] != "r:ext" for e in L._ENTRIES))
    ck("reload then post works: " + name, safe(L.load) >= 1 and safe(lambda: L.post("Q","referral_pending",55,"r:ext","s","r")["seq"]) >= 2)
# load-time range checks
for name, bad in (("bad timestamp", _line(2, "k2", at="banana")), ("huge amount", _line(2, "k2", amount=10**9)), ("naive timestamp", _line(2, "k2", at="2026-01-01T00:00:00"))):
    ck("load refuses " + name, safe(lambda: load_raises(HDR + "\n" + _line(1, "k1") + "\n" + bad + "\n")) is True)
# member-field check pinned on its own: an entry of another member in a bucket, no duplicate
_write(good); L.load()
L._BY_MEMBER["Q"].append(L._KEYS["k2"]); L._BY_MEMBER["Q2"].remove(L._KEYS["k2"])
ck("verify_index detects a foreign-member line in a bucket", not L.verify_index())
L.load()
# the file state machine never wrote a header into the middle of a file
wb(good.encode()); L.load(); L.post("Q","referral_pending",55,"r:m1","s","r")
txt = rd().decode().split("\n")
ck("exactly one header, first line, statement rows verified", txt[0] == HDR and txt.count(HDR) == 1 and all(_json.loads(x)["seq"] == i for i, x in enumerate(txt[1:-1], 1)))
# reset_for_tests never deletes the default repo ledger path
_keep = L.LEDGER_FILE; L.LEDGER_FILE = L._DEFAULT_FILE
_existed = os.path.exists(L._DEFAULT_FILE)
try:
    if not _existed:
        with open(L._DEFAULT_FILE, "w", encoding="utf-8") as fh: fh.write("sentinel")
    L.reset_for_tests()
    ck("reset_for_tests leaves the default ledger path alone", os.path.exists(L._DEFAULT_FILE))
finally:
    L.LEDGER_FILE = _keep
    if not _existed and os.path.exists(L._DEFAULT_FILE): os.remove(L._DEFAULT_FILE)
# migration also refuses when the legacy file changed after load
L.reset_for_tests()
_legacy = _json.dumps({"version": 1, "mode": "shadow", "entries": [_json.loads(_line(1, "old"))]}, indent=1) + "\n"
_write(_legacy); L.load()
_write(_legacy.replace('"version": 1', '"version": 12'))
_after = rd()
res = safe(lambda: L.post("Q","referral_pending",55,"r:lm","s","r"))
ck("migration refuses a legacy file changed after load", isinstance(res, str) and "changed_reload_required" in res and rd() == _after and L._STATE["legacy_file"] is True and L.verify_index())
# the unloaded-file refusal reads a bounded prefix, not the whole file
L.reset_for_tests()
_big = "x" * (L._PEEK_BYTES * 3)
_write(_big)
_reads = []
_real_open = open
def _spy(path, *a, **k):
    fh = _real_open(path, *a, **k)
    if path == L.LEDGER_FILE and "rb" in (a[0] if a else k.get("mode", "")):
        _orig = fh.read
        fh.read = lambda n=-1: (_reads.append(n), _orig(n))[1]
    return fh
import builtins as _b
_b.open = _spy
try:
    res = safe(lambda: L.post("Q","welcome_credit",50,"w:big","s","r"))
finally:
    _b.open = _real_open
ck("large unvetted file refused after a bounded read", isinstance(res, str) and "unrecognized_ledger_format" in res and _reads and all(n != -1 and n <= L._PEEK_BYTES + 1 for n in _reads) and rd() == _big.encode())
# a legacy whole-JSON ledger over the peek size is "not loaded", not "unrecognized"
import json as _j
L.reset_for_tests()
_bigleg = _j.dumps({"version": 1, "entries": [{"id": "e%d" % i, "pad": "p" * 120} for i in range(20000)]})
assert len(_bigleg) > L._PEEK_BYTES
_write(_bigleg)
res = safe(lambda: L.post("Q","welcome_credit",50,"w:bigleg","s","r"))
ck("big legacy whole-JSON file reports not_loaded", isinstance(res, str) and "ledger_file_not_loaded" in res and rd() == _bigleg.encode())
# a ledger written as raw UTF-8 (multibyte member stored as bytes, not \\u escapes)
L.reset_for_tests()
_m = "M\u00e9\u0c24\u0c46"
L.load(); L.post(_m, "referral_pending", 55, "mb1", "r", "s"); L.post(_m, "referral_pending", 60, "mb2", "r", "s")
_raw = b"".join(_json.dumps(_json.loads(x), ensure_ascii=False, sort_keys=True).encode("utf-8") + b"\n" for x in rd().split(b"\n")[:-1])
wb(_raw)
ck("raw UTF-8 ledger loads with the member intact", L.load() == 2 and [e["member"] for e in L._ENTRIES] == [_m, _m])
_cut = _raw.rindex("\u0c24".encode("utf-8")) + 1       # inside the last line, mid-character
wb(_raw[:_cut])
ck("cut inside a multibyte character drops only that line", L.load() == 1 and L._ENTRIES[0]["key"] == "mb1" and _raw[_cut] & 0xC0 == 0x80)
print("FAILED:", fails) if fails else print("ALL PASS")
sys.exit(1 if fails else 0)
