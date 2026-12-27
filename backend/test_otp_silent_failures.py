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
# The contract keeps the record so the hourly budget counts the attempt; what must be true is
# that the code it holds cannot verify. Asserting row absence here asserted the fail-open path.
check("the undelivered code is kept, and cannot verify",
      "9000000002" in main.DB_OTPS and main.DB_OTPS["9000000002"].get("delivered") is False,
      main.DB_OTPS.get("9000000002"))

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
      isinstance(_detail, dict) and "A code was sent" in str(_detail.get("detail_en", "")), _detail)
check("the response no longer claims nothing was sent",
      isinstance(_detail, dict) and "nothing was sent" not in str(_detail).lower()
      and "may already work" in str(_detail.get("detail_en", "")), _detail)
check("the event is counted separately from a plain failure",
      counter("otp_delivered_not_saved") == _before + 1,
      {"before": _before, "after": counter("otp_delivered_not_saved")})
# Delivered, so the record stays and the code still verifies: dropping it would throw away a
# code that is already on the member's phone.
check("the unusable code is kept, because it may already be on the phone",
      "9000000003" in main.DB_OTPS and main.DB_OTPS["9000000003"].get("delivered") is True,
      main.DB_OTPS.get("9000000003"))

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
# 7. The 3am question: what happened, to whom, and why.
# ---------------------------------------------------------------------------
print("\n=== 7. the observability route answers it ===")
with patch.object(main, "_is_production_environment", return_value=False), \
     patch.object(main, "otp_channel_send", return_value={"ok": True, "channel": "email"}), \
     patch.object(main, "_persist_core_state", return_value=True):
    send("9000000010")          # success
with patch.object(main, "_is_production_environment", return_value=False), \
     patch.object(main, "otp_channel_send", return_value={"ok": False, "channel": "wa", "detail": "no_channel_configured"}):
    send("9000000011")          # delivery failure
main.DB_OTPS["9000000012"] = {
    "code_hash": main._otp_digest("1234"),
    "expires": (datetime.utcnow() + timedelta(minutes=5)).isoformat(),
    "tries": 0,
    "sent_at": datetime.utcnow().isoformat(),
    "purpose": "login",
    "history": [],
}
client.post("/api/otp/verify", json={"phone": "9000000012", "code": "1234"})  # success
client.post("/api/otp/verify", json={"phone": "9000000013", "code": "1234"})  # no code issued

_admin = {"x-admin-key": main.TSAP_ADMIN_KEY}
res = client.get("/api/admin/otp/observability?minutes=60", headers=_admin)
_payload = res.json() if res.status_code == 200 else {}
check("the observability route answers for staff", res.status_code == 200, res.status_code)
check("sends are counted with failures separated",
      _payload.get("sends", {}).get("total", 0) >= 2 and _payload.get("sends", {}).get("failed", 0) >= 1, _payload.get("sends"))
check("verifies are counted with failures separated",
      _payload.get("verifies", {}).get("total", 0) >= 2 and _payload.get("verifies", {}).get("failed", 0) >= 1, _payload.get("verifies"))
check("the most common reason is named, with its specific cause",
      any(r.get("event") == "otp_delivery_failed" and r.get("reason") == "no_channel_configured"
          for r in _payload.get("top_reasons", [])), _payload.get("top_reasons"))
_rows = _payload.get("recent", [])
check("each record carries outcome, reason, member, timestamp and first-or-resend",
      bool(_rows) and all(k in _rows[0] for k in ("ts", "kind", "outcome", "reason", "member", "phone_last4", "resend")),
      _rows[0] if _rows else None)
check("a success and a failure are distinguishable in the same trace",
      {r["outcome"] for r in _rows} >= {"ok", "failed"}, {r["outcome"] for r in _rows})
check("no record carries the code or the full number",
      "code" not in (_rows[0] if _rows else {}) and all("9000000010" not in str(r) for r in _rows),
      _rows[0] if _rows else None)
# The guard is require_admin; in a dev-mode test it passes by design, so the
# check is that the route actually calls it rather than that dev refuses.
from fastapi import HTTPException as _HTTPException  # noqa: E402
with patch.object(main, "require_admin", side_effect=_HTTPException(status_code=403, detail="staff only")):
    _guarded = client.get("/api/admin/otp/observability")
check("the route is behind require_admin",
      _guarded.status_code == 403, _guarded.status_code)

# ---------------------------------------------------------------------------
# 8. The probe, the health field, the honest unconfirmed and the code's age.
# ---------------------------------------------------------------------------
print("\n=== 8. would anything tell an operator before a member does ===")
_saved_channels = os.environ.get("OTP_CHANNELS")
os.environ["OTP_CHANNELS"] = "smss"
_state = main._phone_verification_state()
check("a misspelt channel name is reported as unknown, not as 'no channel configured'",
      _state.get("unknown") == ["smss"] and _state.get("configured") == ["smss"], _state.get("unknown"))
check("nothing is ready, so a send cannot be attempted", _state.get("can_attempt_send") is False, _state)
check("the health payload carries the phone_verification field",
      isinstance(main._operational_health_payload().get("phone_verification"), dict),
      list(main._operational_health_payload())[:8])
check("the probe reports whether the store is writable",
      _state.get("store_writable") is True, _state.get("store_writable"))

os.environ["OTP_CHANNELS"] = ","
_empty = main._phone_verification_state()
check("no channel configured and a misspelt name are different states",
      _empty.get("configured") == [] and _empty.get("unknown") == [], _empty.get("configured"))

# The alert is a hard line: off means no alert, on with nothing ready means one.
check("the alert stays quiet while the capability is off", _empty.get("alert", {}).get("fire") is False, _empty.get("alert"))
os.environ["OTP_CHANNELS"] = "smss"
with patch.object(main.AUTH_POLICY, "capabilities", return_value={"phone_otp": True}):
    _loud = main._phone_verification_state()
check("the alert fires when the capability is on and no configured channel can send",
      _loud.get("alert", {}).get("fire") is True and "no configured channel" in _loud["alert"]["line"],
      _loud.get("alert"))
if _saved_channels is None:
    os.environ.pop("OTP_CHANNELS", None)
else:
    os.environ["OTP_CHANNELS"] = _saved_channels

# An unparsed provider 200 is not a delivery, and the trace must not call it one.
_before_unconf = counter("otp_delivery_unconfirmed")
with patch.object(main, "_is_production_environment", return_value=False), \
     patch.object(main, "otp_channel_send",
                  return_value={"ok": False, "unconfirmed": True, "channel": "sms",
                                "detail": "sms_unconfirmed:ok"}):
    res = send("9000000014")
check("an unconfirmed delivery answers 503 like any other failure", res.status_code == 503, res.status_code)
check("it is recorded as unconfirmed, not as a healthy send and not as a plain failure",
      counter("otp_delivery_unconfirmed") == _before_unconf + 1, counter("otp_delivery_unconfirmed"))

# A code dropped by a restart must be separable from a wrong number.
main.DB_OTPS["9000000015"] = {
    "code_hash": main._otp_digest("1234"),
    "expires": (datetime.utcnow() + timedelta(minutes=5)).isoformat(),
    "tries": 0,
    "sent_at": (datetime.utcnow() - timedelta(seconds=90)).isoformat(),
    "purpose": "reset",
    "history": [],
}
client.post("/api/otp/verify", json={"phone": "9000000015", "code": "1234"})
_row = [r for r in main._OTP_EVENTS if r.get("phone_last4") == "0015"]
check("the no-code record carries the age of the last code issued to that number",
      bool(_row) and 60 <= int(_row[-1].get("extra", {}).get("last_code_age_s", -1)) <= 120,
      _row[-1].get("extra") if _row else None)
main.DB_OTPS.pop("9000000015", None)

# ---------------------------------------------------------------------------
# 9. Nothing above turned the feature on.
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
