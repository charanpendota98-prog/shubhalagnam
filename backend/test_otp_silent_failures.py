"""Phone OTP: every way this route fails must leave a trace.

Phone OTP is off by policy (`auth_policy.capabilities()["phone_otp"]` is a
constant False), so none of this is a live outage today. It is the state that
becomes live the day the route is switched on: five branches answered the caller
and wrote nothing down, so a member who could not get a code was the only record
that the route had failed.

Each check below is written to fail on the code as it was before the fix and pass
after it. No message is sent anywhere: `otp_channel_send` is replaced for every
case, and the delivery, save and throttle branches are driven directly.

Run: python backend/test_otp_silent_failures.py
"""
from __future__ import annotations

import io
import os
import sys
import contextlib
from datetime import datetime, timedelta
from unittest.mock import patch

os.environ.setdefault("TSAP_AUTH_MODE", "off")
os.environ.setdefault("WA_TEST_FAST", "1")
os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ.setdefault("STAFF_KEY", "otp-silent-failures-staff-key")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("otp-silent-failures")

import main  # noqa: E402
from testutil_client import TestClient  # noqa: E402

client = TestClient(main.app)
passed = 0
failed = 0


def check(name: str, cond: bool, detail=None) -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"  ✅ {name}")
    else:
        failed += 1
        print(f"  ❌ {name} — DETAIL: {detail}")


def snapshot() -> dict:
    try:
        return main.abuse_snapshot()
    except Exception as exc:  # pragma: no cover - a broken ledger is itself the finding
        print(f"  !! abuse_snapshot failed: {exc}")
        return {}


def counter(name: str) -> int:
    return int(snapshot().get(name, 0) or 0)


def events(kind: str) -> list:
    return [e for e in snapshot().get("recent", []) if isinstance(e, dict) and e.get("kind") == kind]


def send(phone: str, purpose: str = "login"):
    return client.post("/api/otp/send", json={"phone": phone, "purpose": purpose})


# ---------------------------------------------------------------------------
# 1. The gate refuses in production, and says so in the ledger.
# ---------------------------------------------------------------------------
print("\n=== 1. gate refusal (phone OTP off by policy) ===")
_before = counter("otp_gate_off")
_buf = io.StringIO()
with patch.object(main, "_is_production_environment", return_value=True), \
     patch.object(main.AUTH_POLICY, "capabilities", return_value={"phone_otp": False}), \
     contextlib.redirect_stdout(_buf):
    res = send("9000000001")
check("the gate still answers 503", res.status_code == 503, res.status_code)
check("the refusal increments otp_gate_off", counter("otp_gate_off") == _before + 1,
      {"before": _before, "after": counter("otp_gate_off")})
check("the refusal writes a ledger row", len(events("otp_gate_off")) >= 1, snapshot().get("recent", [])[-3:])
check("the refusal writes a process-log line",
      "[OTP] otp_gate_off" in _buf.getvalue() and "XXXXXX0001" in _buf.getvalue(), _buf.getvalue()[:200])
check("no code is stored for a refused send", "9000000001" not in main.DB_OTPS, list(main.DB_OTPS))

# ---------------------------------------------------------------------------
# 2. A delivery that never happened is recorded with the channel and reason.
# ---------------------------------------------------------------------------
print("\n=== 2. delivery failure ===")
_before = counter("otp_delivery_failed")
with patch.object(main, "_is_production_environment", return_value=False), \
     patch.object(main, "otp_channel_send",
                  return_value={"ok": False, "channel": "wa", "detail": "no_channel_configured"}):
    res = send("9000000002")
check("a failed delivery still answers 503", res.status_code == 503, res.status_code)
check("the failure increments otp_delivery_failed", counter("otp_delivery_failed") == _before + 1,
      {"before": _before, "after": counter("otp_delivery_failed")})
_row = events("otp_delivery_failed")
check("the ledger row names the channel and the reason",
      bool(_row) and "wa" in str(_row[-1]) and "no_channel_configured" in str(_row[-1]),
      _row[-1] if _row else None)
check("the undelivered code is not left behind", "9000000002" not in main.DB_OTPS, list(main.DB_OTPS))

# ---------------------------------------------------------------------------
# 3. A code that was delivered but could not be saved says exactly that.
# ---------------------------------------------------------------------------
print("\n=== 3. delivered, then the save failed ===")
_before = counter("otp_delivered_not_saved")
with patch.object(main, "_is_production_environment", return_value=False), \
     patch.object(main, "otp_channel_send", return_value={"ok": True, "channel": "email"}), \
     patch.object(main, "_persist_core_state", return_value=False):
    res = send("9000000003")
_detail = res.json().get("detail") if res.headers.get("content-type", "").startswith("application/json") else None
check("an unsaved code still answers 503", res.status_code == 503, res.status_code)
check("the response says the delivery is unconfirmed",
      isinstance(_detail, dict) and _detail.get("delivery_state") == "unconfirmed", _detail)
check("the response no longer claims nothing was sent",
      isinstance(_detail, dict) and "may have been sent" in str(_detail.get("message_en", "")), _detail)
check("the event is counted separately from a plain failure",
      counter("otp_delivered_not_saved") == _before + 1,
      {"before": _before, "after": counter("otp_delivered_not_saved")})
check("the unusable code is not left behind", "9000000003" not in main.DB_OTPS, list(main.DB_OTPS))

# ---------------------------------------------------------------------------
# 4. A successful send is counted, and the cooldown that follows is counted.
# ---------------------------------------------------------------------------
print("\n=== 4. success counter and cooldown ===")
_sent_before = counter("otp_sent")
_cooldown_before = counter("otp_cooldown")
with patch.object(main, "_is_production_environment", return_value=False), \
     patch.object(main, "otp_channel_send", return_value={"ok": True, "channel": "email"}), \
     patch.object(main, "_persist_core_state", return_value=True):
    first = send("9000000004")
    second = send("9000000004")
check("a delivered code answers 200", first.status_code == 200, first.status_code)
check("a delivered code increments otp_sent", counter("otp_sent") == _sent_before + 1,
      {"before": _sent_before, "after": counter("otp_sent")})
check("the resend inside the cooldown answers 429", second.status_code == 429, second.status_code)
check("the cooldown increments otp_cooldown", counter("otp_cooldown") == _cooldown_before + 1,
      {"before": _cooldown_before, "after": counter("otp_cooldown")})
check("the cooldown writes a ledger row", bool(events("otp_cooldown")), snapshot().get("recent", [])[-3:])

# ---------------------------------------------------------------------------
# 5. The hourly cap is counted, not just mentioned.
# ---------------------------------------------------------------------------
print("\n=== 5. hourly cap ===")
_hour_before = counter("otp_hour_limit")
_now = datetime.utcnow()
main.DB_OTPS["9000000005"] = {
    "code_hash": "x",
    "expires": (_now + timedelta(minutes=10)).isoformat(),
    "tries": 0,
    "sent_at": (_now - timedelta(minutes=5)).isoformat(),
    "purpose": "login",
    "history": [(_now - timedelta(minutes=m)).isoformat() for m in (2, 4, 6, 8, 10)],
}
with patch.object(main, "_is_production_environment", return_value=False):
    res = send("9000000005")
check("the sixth send in an hour answers 429", res.status_code == 429, res.status_code)
check("the cap increments otp_hour_limit", counter("otp_hour_limit") == _hour_before + 1,
      {"before": _hour_before, "after": counter("otp_hour_limit")})
check("the cap writes a ledger row", bool(events("otp_hour_limit")), snapshot().get("recent", [])[-3:])
main.DB_OTPS.pop("9000000005", None)

# ---------------------------------------------------------------------------
# 6. The verify side is silent in the same way, and it is the branch every
#    attempt lands on while the feature is off.
# ---------------------------------------------------------------------------
print("\n=== 6. verify failures leave a trace ===")
_no_code_before = counter("otp_verify_no_code")
res = client.post("/api/otp/verify", json={"phone": "9000000006", "code": "1234"})
check("verifying with no issued code answers 400", res.status_code == 400, res.status_code)
check("it increments otp_verify_no_code", counter("otp_verify_no_code") == _no_code_before + 1,
      {"before": _no_code_before, "after": counter("otp_verify_no_code")})

_expired_before = counter("otp_verify_expired")
main.DB_OTPS["9000000007"] = {
    "code_hash": main._otp_digest("1234"),
    "expires": (datetime.utcnow() - timedelta(minutes=1)).isoformat(),
    "tries": 0,
    "sent_at": (datetime.utcnow() - timedelta(minutes=11)).isoformat(),
    "purpose": "login",
    "history": [],
}
res = client.post("/api/otp/verify", json={"phone": "9000000007", "code": "1234"})
check("an expired code answers 400", res.status_code == 400, res.status_code)
check("it increments otp_verify_expired", counter("otp_verify_expired") == _expired_before + 1,
      {"before": _expired_before, "after": counter("otp_verify_expired")})
check("the expired code is dropped", "9000000007" not in main.DB_OTPS, list(main.DB_OTPS))

_rejected_before = counter("otp_verify_rejected")
main.DB_OTPS["9000000008"] = {
    "code_hash": main._otp_digest("1234"),
    "expires": (datetime.utcnow() + timedelta(minutes=5)).isoformat(),
    "tries": 0,
    "sent_at": datetime.utcnow().isoformat(),
    "purpose": "login",
    "history": [],
}
res = client.post("/api/otp/verify", json={"phone": "9000000008", "code": "9999"})
check("a wrong code answers 400", res.status_code == 400, res.status_code)
check("it increments otp_verify_rejected", counter("otp_verify_rejected") == _rejected_before + 1,
      {"before": _rejected_before, "after": counter("otp_verify_rejected")})
check("the member is still told how many tries are left",
      res.json().get("tries_left") == 4, res.json())
main.DB_OTPS.pop("9000000008", None)

# ---------------------------------------------------------------------------
# 7. Nothing above turned the feature on.
# ---------------------------------------------------------------------------
print("\n=== 7. the feature is still off ===")
check("phone_otp is still False in the policy",
      main.AUTH_POLICY.capabilities(os.environ)["phone_otp"] is False,
      main.AUTH_POLICY.capabilities(os.environ))
check("the gate is still in front of the send",
      "phone_otp" in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py"),
                          encoding="utf-8").read().split("def otp_send")[1][:400], None)

print(f"\n=== RESULT: {passed} passed, {failed} failed ===")
sys.exit(1 if failed else 0)
