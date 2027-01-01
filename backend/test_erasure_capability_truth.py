"""The page's promise and the route's answer are the same answer.

The erasure control on the account page and the erasure paragraph on /privacy are
claims about a door the delete route either opens or refuses. Before this, the flag
was off by default and the pages said whatever the copy author remembered; a comment
promised the shipping release would set it. An environment variable a page's truth
depends on is one bad deploy away from a page that lies.

What is asserted here:
  1. the capability answer exists and is ON by default (the feature ships with it),
  2. when an operator switches it off, the answer is False AND the route refuses -
     the two agree, because both read one function,
  3. the account page renders the erase card only on a positive answer, and the
     privacy page carries both variants and chooses on the same answer,
  4. the privacy page's self-service paragraph keeps the 14-day window and the
     "you can take the account back until then" sentence, because that is the part
     a member needs BEFORE they press, not after.

Run from the repository root: python backend/test_erasure_capability_truth.py
"""
from __future__ import annotations

import re

import io
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["EMAIL_MODE"] = "off"
os.environ["APP_ENV"] = "test"
os.environ.pop("MANA_VIVAHA_ACCOUNT_ERASURE", None)   # the product default
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("erasure-capability")
from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token  # noqa: E402
import main  # noqa: E402

PASS, FAIL = [], []


def check(name: str, ok: bool, detail=None) -> None:
    if ok:
        PASS.append(name)
        print("  OK   " + name)
    else:
        FAIL.append(name)
        print("  FAIL " + name + ("" if detail is None else "  | %s" % (detail,)))


ROOT = BACKEND_DIR.parent
ME = ROOT / "frontend" / "src" / "app" / "(telugu)" / "me" / "page-client.tsx"
PRIVACY = ROOT / "frontend" / "src" / "app" / "(telugu)" / "privacy" / "page-client.tsx"
me_src = io.open(ME, encoding="utf-8").read()
privacy_src = io.open(PRIVACY, encoding="utf-8").read()

with TestClient(main.app, raise_server_exceptions=False) as client:
    print("=== 1. The default answer is ON, and the route agrees ===")
    os.environ.pop("MANA_VIVAHA_ACCOUNT_ERASURE", None)
    caps = client.get("/api/auth/capabilities").json()
    check("the capability is published", "erasure_self_service" in caps, list(caps))
    check("it is on by default", caps.get("erasure_self_service") is True, caps.get("erasure_self_service"))
    check("the route's own function says the same",
          main._destructive_delete_enabled() is True)

    print("=== 2. Switched off, the answer is off and the door refuses ===")
    os.environ["MANA_VIVAHA_ACCOUNT_ERASURE"] = "0"
    try:
        caps_off = client.get("/api/auth/capabilities").json()
        check("the capability follows the switch", caps_off.get("erasure_self_service") is False,
              caps_off.get("erasure_self_service"))
        tid = "CAP-001"
        main.DB_USERS[:] = [{
            "tsap_id": tid, "full_name": "Capability Member", "gender": "Bride", "age": 29,
            "phone": "9100077701", "email": "cap@test.invalid", "email_verified": True,
            "password_hash": main._hash_password_blocking("Member@Pass2026!"),
            "status": "approved", "is_approved": True, "is_active": True, "is_banned": False,
            "credits": 3, "plan": "FREE", "wallet": 0, "caste": "Reddy", "district": "Hyderabad",
            "state": "TS", "photo_url": "/photos/cap.jpg", "photo_urls": ["/photos/cap.jpg"],
            "photo_status": "approved",
        }]
        main._reindex_users()
        refused = client.post("/api/user/delete-account",
                              json={"tsap_id": tid, "reason": "privacy_other", "intent": "delete"},
                              headers={"Authorization": "Bearer " + sign_token(tid)})
        check("the route refuses while the answer is off", refused.status_code == 403, refused.status_code)
        check("the refusal says the feature is not enabled",
              "erasure_not_enabled" in refused.text, refused.text[:120])
    finally:
        os.environ.pop("MANA_VIVAHA_ACCOUNT_ERASURE", None)

    print("=== 3. The pages read the same answer ===")
    check("the account page asks for the capability",
          "useErasureSelfService" in me_src, "the page does not read the capability")
    check("the erase card renders only on a positive answer",
          "erasureSelfService === true && (" in me_src, "the card is not gated")
    check("the privacy page asks for the capability",
          "useErasureSelfService" in privacy_src, "the page does not read the capability")
    # Keyed on !== true, not === false: the hook answers null until capabilities
    # replies, and the off-variant is the honest one while the answer is unknown,
    # because it must never promise a door the route has not confirmed it has.
    check("the privacy erasure paragraph has both variants",
          "erasureSelfService !== true ?" in privacy_src, "no off-variant on /privacy")
    check("the off-variant is the default before the capability answers",
          "erasureSelfService === false ?" not in privacy_src,
          "the promise renders while the capability is still unknown")
    # The literal sentence this used to require ("Self-service erase is switched off")
    # was true only while the feature was off; the unknown state renders the
    # off-variant too, so for a deployment with the feature on it denied a right. The
    # assertion holds the invariant instead: the off-variant must not promise the
    # self-service route and must name the way to request erasure.
    _off = re.search(r'erasureSelfService !== true \? "((?:[^"\\]|\\.)*)"', privacy_src)
    check("the off-variant is readable as a string", _off is not None)
    _off_text = _off.group(1) if _off else ""
    check("the off-variant does not promise the self-service route",
          "Delete my account" not in _off_text, _off_text[:120])
    check("the off-variant names the way to request erasure",
          "erasure request" in _off_text, _off_text[:120])

    print("=== 4. The pre-press sentence keeps the window and the way back ===")
    check("the erasure paragraph states the 14-day window",
          "14 days after you confirm" in privacy_src)
    check("the erasure paragraph says the account can be taken back until then",
          "take the account back" in privacy_src)
    check("the erasure paragraph says erasure is not a stronger Close",
          "not a stronger Close" in privacy_src)

print()
print("%d passed, %d failed" % (len(PASS), len(FAIL)))
if FAIL:
    print("FAILED: " + "; ".join(FAIL))
    sys.exit(1)
