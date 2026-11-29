"""Rewards R4 wiring tests (shadow mode). Run: python test_rewards_r4_wiring.py"""
from __future__ import annotations
import os, sys, threading
from datetime import datetime, timedelta, timezone

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "rewards-r4-secret")
os.environ.pop("MANA_VIVAHA_REWARDS_SHADOW", None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores  # noqa: E402
isolate_test_stores("rewards-r4")

import hardening as H  # noqa: E402
import main  # noqa: E402
import rewards_engine as E  # noqa: E402
import rewards_ledger as L  # noqa: E402
import rewards_wiring as W  # noqa: E402
from testutil_client import TestClient  # noqa: E402

FAILED = []
def ck(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok else f" | {detail}"))
    if not ok: FAILED.append(name)

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
def mk(tid, ref="", created=None, **kw):
    u = {"tsap_id": tid, "full_name": "Syn " + tid, "phone": "9" + str(abs(hash(tid)) % 10**9).zfill(9),
         "status": "approved", "photo_status": "approved", "referral_code": "C" + tid.replace("-", ""),
         "referred_by": ref, "created_at": (created or NOW - timedelta(days=9)).replace(tzinfo=None).isoformat()}
    u.update(kw); return u
full = lambda u: 100

# ---- off by default: nothing is recorded
L.reset_for_tests()
ck("off by default", W.enabled() is False)
ck("on_register no-op when off", W.on_register(mk("A")) == {"enabled": False} and L.statement("A") == [])
ck("sweep no-op when off", W.sweep([mk("A")], NOW, full)["enabled"] is False and L.statement("A") == [])

os.environ["MANA_VIVAHA_REWARDS_SHADOW"] = "1"
W._LOADED["done"] = True
L.reset_for_tests()
ck("on", W.enabled())
r = W.on_register(mk("A"))
ck("welcome locked 50", r["ok"] and L.balances("A")["locked"] == 50)
ck("register twice one credit", W.on_register(mk("A"))["ok"] and len(L.statement("A")) == 1)
ck("on_register never raises", W.on_register({})["ok"] is False and W.on_register(None)["ok"] is False)

# ---- facts mapping fails closed
f = W.facts_for_user(mk("B"), 100)
ck("facts verified shape", E.verification(f, NOW)["verified"], E.verification(f, NOW))
ck("pending photo not approved", not W.facts_for_user(mk("B", photo_status="pending"), 100)["photo_approved"])
ck("unknown completeness fails", not W.facts_for_user(mk("B"), None)["profile_complete"])
ck("low completeness fails", not W.facts_for_user(mk("B"), 69)["profile_complete"] and W.facts_for_user(mk("B"), 70)["profile_complete"])
ck("banned/deleted/rejected removed", all(W.facts_for_user(mk("B", status=s), 100)["removed"] for s in ("banned", "deleted", "rejected")))
ck("review flag is fraud", W.facts_for_user(mk("B", referral_stats={"flags": ["multi_account_review:3"]}), 100)["fraud_flag"])
ck("same_phone_join alone is not fraud", not W.facts_for_user(mk("B", referral_stats={"flags": ["same_phone_join:1"]}), 100)["fraud_flag"])
ck("missing created_at fails", not E.verification(W.facts_for_user(mk("B", created_at=""), 100) if False else {**W.facts_for_user({**mk("B"), "created_at": ""}, 100)}, NOW)["verified"])

# ---- sweep: welcome unlock, referral award, hold, release
L.reset_for_tests()
R = mk("R1")
F1 = mk("F1", ref="R1", created=NOW - timedelta(days=3))
F2 = mk("F2", ref="CR1", created=NOW - timedelta(days=3))     # by referral code
newbie = mk("N1", created=NOW - timedelta(hours=5))
users = [R, F1, F2, newbie]
for u in users: W.on_register(u)
s = W.sweep(users, NOW, full)
ck("old members unlocked, newbie stays locked", s["unlocked"] == 3 and L.balances("N1")["locked"] == 50, s)
ck("two referrals pending", s["awarded"] == 2 and L.balances("R1")["pending"] >= 100, (s, L.balances("R1")))
ck("hold not over: nothing released", s["released"] == 0 and L.balances("R1")["available"] == 50)
s2 = W.sweep(users, NOW, full)
ck("second sweep adds nothing", s2["awarded"] == 0 and s2["unlocked"] == 0 and len(L.statement("R1")) == 4, s2)
later = NOW + timedelta(days=7, minutes=1)
s3 = W.sweep(users, later, full)
ck("released after 7 days", s3["released"] == 2 and L.balances("R1")["pending"] == 0 and L.balances("R1")["available"] >= 150, (s3, L.balances("R1")))
ck("withdraw display true but payouts closed", L.can_withdraw("R1") and W.member_view("R1")["can_request_payout"] is False)

# referred user removed during hold -> cancelled
L.reset_for_tests()
R = mk("R2"); G = mk("G1", ref="R2", created=NOW - timedelta(days=3))
for u in (R, G): W.on_register(u)
W.sweep([R, G], NOW, full)
G["status"] = "deleted"
s = W.sweep([R, G], NOW + timedelta(days=2), full)
ck("cancelled when referred removed", s["cancelled"] == 1 and L.balances("R2")["pending"] == 0 and L.balances("R2")["cancelled"] >= 50, (s, L.balances("R2")))

# referrer flagged or removed -> no award
L.reset_for_tests()
R = mk("R3", referral_stats={"flags": ["fraud_review:x"]}); G = mk("G2", ref="R3", created=NOW - timedelta(days=3))
for u in (R, G): W.on_register(u)
s = W.sweep([R, G], NOW, full)
ck("flagged referrer earns nothing", s["awarded"] == 0 and L.balances("R3")["pending"] == 0, s)
L.reset_for_tests()
R = mk("R4", status="banned"); G = mk("G3", ref="R4", created=NOW - timedelta(days=3))
for u in (R, G): W.on_register(u)
ck("banned referrer earns nothing", W.sweep([R, G], NOW, full)["awarded"] == 0)
# self referral via code
L.reset_for_tests()
R = mk("R5", ref="CR5"); W.on_register(R)
ck("self referral earns nothing", W.sweep([R], NOW, full)["awarded"] == 0 and L.balances("R5")["pending"] == 0)

# a sweep error in one member does not stop the others
L.reset_for_tests()
bad = {"tsap_id": "BAD", "created_at": object(), "referred_by": 5}
ok_u = mk("OK1"); W.on_register(ok_u)
s = W.sweep([bad, ok_u], NOW, full)
ck("bad record does not stop sweep", s["unlocked"] == 1, s)

# ---- atomicity: concurrent awards cannot pass the limit
import time
_real_post = L.post
def _slow_post(*a, **k):
    time.sleep(0.002)   # widen the race window so a missing lock is caught
    return _real_post(*a, **k)
_real_stmt = L.statement
def _slow_stmt(m):
    r = _real_stmt(m); time.sleep(0.002); return r
L.post = _slow_post; L.statement = _slow_stmt
L.reset_for_tests()
E.DAILY_REFERRAL_LIMIT = 5
res = []
def go(i):
    res.append(E.award_referral("TH", f"k{i}", W.facts_for_user(mk(f"k{i}", created=NOW - timedelta(days=3)), 100), NOW)["action"])
ts = [threading.Thread(target=go, args=(i,)) for i in range(30)]
[t.start() for t in ts]; [t.join() for t in ts]
ck("concurrent awards respect daily limit", res.count("pending") == 5 and len(L.statement("TH")) == 5, (res.count("pending"), len(L.statement("TH"))))
E.DAILY_REFERRAL_LIMIT = 10
L.reset_for_tests()
good = W.facts_for_user(mk("z", created=NOW - timedelta(days=3)), 100)
E.award_referral("TS", "z", good, NOW)
res = []
def st(): res.append(E.settle_referral("TS", "z", good, NOW + timedelta(days=8))["action"])
ts = [threading.Thread(target=st) for _ in range(20)]
[t.start() for t in ts]; [t.join() for t in ts]
ck("concurrent settle releases once", res.count("released") == 1 and L.balances("TS")["available"] == L.statement("TS")[0]["amount"], res)


# ---- welcome credits share the monthly budget with awards, under one lock
L.reset_for_tests()
_old_budget = L.MONTHLY_BUDGET; L.MONTHLY_BUDGET = L.WELCOME_AMOUNT * 2
for i in range(4): W.on_register(mk(f"WB{i}"))
ck("welcomes stop at the monthly budget", L.month_issued(NOW.strftime("%Y-%m")) <= L.MONTHLY_BUDGET and sum(1 for i in range(4) if L.statement(f"WB{i}")) == 2, L.month_issued(NOW.strftime("%Y-%m")))
import logging
class _Cap(logging.Handler):
    def __init__(self): super().__init__(); self.msgs = []
    def emit(self, r): self.msgs.append(r.getMessage())
_cap = _Cap(); _lg = logging.getLogger("uvicorn.error"); _lg.addHandler(_cap)
_dr = W.on_register(mk("WB9"))
_lg.removeHandler(_cap)
ck("deferred welcome reports monthly_budget", _dr.get("reason") == "monthly_budget")
ck("deferred welcome is logged without the member id", _cap.msgs == ["rewards welcome not granted: monthly_budget"], _cap.msgs)
# Arena interleave: an award's budget check and post must not be split by welcomes.
_real_mi = L.month_issued
def _slow_mi(m):
    r = _real_mi(m); time.sleep(0.01); return r
L.month_issued = _slow_mi
over = 0
for trial in range(5):
    L.reset_for_tests()
    L.MONTHLY_BUDGET = 100
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    out = []
    def aw():
        out.append(E.award_referral("RB", "kk", W.facts_for_user(mk("kk", created=datetime.now(timezone.utc) - timedelta(days=3)), 100), datetime.now(timezone.utc)))
    def wl(i): out.append(W.on_register(mk(f"WR{i}")))
    ts = [threading.Thread(target=aw)] + [threading.Thread(target=wl, args=(i,)) for i in range(4)]
    [t.start() for t in ts]; [t.join() for t in ts]
    if _real_mi(month) > 100: over += 1
ck("award and welcome race never overshoots the budget", over == 0, over)
L.month_issued = _real_mi; L.MONTHLY_BUDGET = _old_budget
L.post = _real_post; L.statement = _real_stmt
# ---- read API
client = TestClient(main.app)
u = mk("TSAP-R4-API"); main.DB_USERS.append(u)
L.reset_for_tests(); W.on_register(u)
tok = H.sign_token("TSAP-R4-API"); h = {"Authorization": f"Bearer {tok}", "X-TSAP-Token": tok}
r = client.get("/api/rewards/TSAP-R4-API", headers=h)
j = r.json() if r.status_code == 200 else {}
ck("owner reads balances", r.status_code == 200 and j["balances"]["locked"] == 50 and j["payouts_open"] is False and j["can_request_payout"] is False, (r.status_code, r.text[:200]))
ck("statement hides reasons and referred ids", all("reason" not in e for e in j.get("statement", [])))
ck("bilingual note", bool(j.get("note_en")) and any("\u0c00" <= c <= "\u0c7f" for c in j.get("note_te", "")))
tok2 = H.sign_token("TSAP-OTHER"); h2 = {"Authorization": f"Bearer {tok2}", "X-TSAP-Token": tok2}
ck("other member refused", client.get("/api/rewards/TSAP-R4-API", headers=h2).status_code in (401, 403))
ck("anonymous refused", client.get("/api/rewards/TSAP-R4-API").status_code in (401, 403))
ck("unknown member 404", client.get("/api/rewards/NOPE", headers=h).status_code in (403, 404))

# ---- stage 2 display flag: default off, needs shadow on
os.environ.pop("MANA_VIVAHA_REWARDS_DISPLAY", None)
ck("display off by default", W.display_enabled() is False and W.member_view("TSAP-R4-API")["display"] is False)
os.environ["MANA_VIVAHA_REWARDS_DISPLAY"] = "1"
ck("display on with shadow on", W.display_enabled() is True and W.member_view("TSAP-R4-API")["display"] is True)
os.environ["MANA_VIVAHA_REWARDS_SHADOW"] = "0"
ck("display needs shadow", W.display_enabled() is False and W.member_view("TSAP-R4-API")["display"] is False)
os.environ["MANA_VIVAHA_REWARDS_SHADOW"] = "1"; os.environ.pop("MANA_VIVAHA_REWARDS_DISPLAY", None)

# ---- flag off: balances are not readable
os.environ["MANA_VIVAHA_REWARDS_SHADOW"] = "0"
_off = W.member_view("TSAP-R4-API")
ck("flag off hides balances", _off == {"shadow": True, "enabled": False, "display": False} and "balances" not in _off and "statement" not in _off)
os.environ["MANA_VIVAHA_REWARDS_SHADOW"] = "1"
ck("flag on shows balances again", "balances" in W.member_view("TSAP-R4-API"))

# ---- corrupt ledger: the read path answers, it does not 500 or leak balances
import json as _j, tempfile as _tf
_snap = list(L._ENTRIES); _saved_loaded = dict(W._LOADED); _real_file = L.LEDGER_FILE
L.LEDGER_FILE = os.path.join(_tf.mkdtemp(), "corrupt.json")
with open(L.LEDGER_FILE, "w", encoding="utf-8") as _fh:
    _fh.write(_j.dumps({"format": L.FORMAT}) + "\n{not json}\n" + '{"seq": 2}\n')
W._LOADED["done"] = False
try:
    _bad = W.member_view("TSAP-R4-API")
except Exception as _e:
    _bad = {"raised": type(_e).__name__}
ck("corrupt ledger: member_view degrades, no exception", _bad == {"shadow": True, "enabled": True, "display": False, "error": "ledger_unavailable"})
ck("corrupt ledger: not marked loaded, retries later", W._LOADED["done"] is False)
L.LEDGER_FILE = _real_file
L.reset_for_tests()
for _e in _snap: L._index(_e)
W._LOADED.update(_saved_loaded)

# ---- statement cap is explicit
for _i in range(W.STATEMENT_LIMIT + 5):
    L.post("TSAP-CAP", "welcome_credit" if _i == 0 else "referral_pending", 50 if _i == 0 else 51, "cap:%d" % _i, "r", "s", persist=False)
_v = W.member_view("TSAP-CAP")
ck("statement capped, total and flag reported", len(_v["statement"]) == W.STATEMENT_LIMIT and _v["statement_total"] == W.STATEMENT_LIMIT + 5 and _v["statement_truncated"] is True and _v["statement"][-1]["seq"] == L.statement("TSAP-CAP")[-1]["seq"])
ck("short statement not flagged", W.member_view("TSAP-R4-API")["statement_truncated"] is False)

# ---- payouts still closed
import referral as REF
ck("payouts still closed", REF.payouts_enabled() is False)
print("FAILED:", FAILED) if FAILED else print("ALL PASS")
sys.exit(1 if FAILED else 0)
