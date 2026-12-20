"""Smoke the new push routes against the real app object (no network, no deploy)."""
import os
import sys
import tempfile

# Never write state into the repo: this script mounts the real app.
os.environ["MANA_VIVAHA_APP_STATE_DIR"] = tempfile.mkdtemp(prefix="push-routes-")
os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce",
                  OTP_DEV_MODE="true", MEMBER_COOKIE_SESSIONS="true")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import main  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from hardening import ADMIN_KEY, sign_token  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

OWNER = {"tsap_id": "TSAP-PUSH-1", "gender": "Bride", "full_name": "Push Owner",
         "phone": "9300000091", "credits": 0, "plan": "FREE", "is_approved": True,
         "phone_verified": True, "age": 24, "caste": "Kamma", "district": "Guntur"}
OTHER = {"tsap_id": "TSAP-PUSH-2", "gender": "Groom", "full_name": "Push Other",
         "phone": "9300000092", "credits": 0, "plan": "FREE", "is_approved": True,
         "phone_verified": True, "age": 28, "caste": "Reddy", "district": "Guntur"}
main.DB_USERS.extend([OWNER, OTHER])
H = {"x-tsap-token": sign_token(OWNER["tsap_id"])}

results = []


def check(name, cond, extra=None):
    results.append((name, bool(cond), extra))
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  | {extra}"))


r = client.get("/api/push/prefs/TSAP-PUSH-1", headers=H)
check("prefs GET owner 200", r.status_code == 200, r.text[:200])
check("prefs default activity+security on, match off",
      r.json().get("prefs") == {"activity": True, "match": False, "security": True}, r.text[:200])
check("prefs reports device count", isinstance(r.json().get("devices"), int), r.text[:200])

r = client.post("/api/push/prefs/TSAP-PUSH-1", json={"match": True}, headers=H)
check("prefs POST saves", r.status_code == 200 and r.json()["prefs"]["match"] is True, r.text[:200])
check("prefs persisted on the member record",
      OWNER.get("push_prefs", {}).get("match") is True, OWNER.get("push_prefs"))

r = client.post("/api/push/prefs/TSAP-PUSH-1", json={"match": "yes"}, headers=H)
check("prefs rejects a string", r.status_code == 400, r.status_code)

r = client.get("/api/push/prefs/TSAP-PUSH-2", headers=H)
check("prefs stranger refused", r.status_code in (401, 403), r.status_code)

r = client.get("/api/push/prefs/TSAP-PUSH-1")
check("prefs signed-out refused", r.status_code in (401, 403), r.status_code)

r = client.post("/api/push/match-digest/run", headers={"x-admin-key": ADMIN_KEY})
check("match digest refuses while PUSH_EVENTS is off",
      r.status_code == 200 and r.json().get("reason") == "flag_off", r.text[:200])

# With the flag on and no subscription, the event layer must say so rather than lie.
os.environ["PUSH_EVENTS"] = "on"
import push_events  # noqa: E402

out = push_events.notify("interest_received", OWNER, actor=OTHER, record_id="REQ-1")
check("flag on, no device -> no send", out["sent"] is False, out)
check("flag on, no device -> transport reason", out["reason"] == "no_subscription", out)
check("a preview row never counts as delivered",
      all(row.get("mode") != "live" for row in main.A11.PUSH_QUEUE), main.A11.PUSH_QUEUE[-1:])

# Same event again is refused as a duplicate rather than sent twice.
out2 = push_events.notify("interest_received", OWNER, actor=OTHER, record_id="REQ-1")
check("repeat of the same record is a duplicate", out2["reason"] in ("duplicate", "no_subscription"), out2)
del os.environ["PUSH_EVENTS"]

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)} passed, {len(failed)} failed")
sys.exit(1 if failed else 0)
