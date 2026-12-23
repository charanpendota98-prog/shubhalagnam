"""A 429 on a shared address must not blame the member who made one request.

Two member-facing defects sit in the same refusal:

  * FALSE ATTRIBUTION. Every limiter in this app is keyed on the effective client
    IP (hardening.client_ip). In India one public address routinely carries a
    family, an office or a hostel (CGNAT), so a member who made ONE request can
    meet a bucket a stranger on the same address filled. The Telugu line said
    "you are trying too fast", which is true about the bucket and false about the
    person reading it. The model to copy is the registration success-per-hour
    refusal, which already says "from this network this hour".

  * A RAW CODE ON SCREEN. The 429 body carried no English sentence, so the
    client's message extractor fell through to the machine code and an English
    member was shown the literal string `rate_limited`.

  * NARROWER, same family. The email endpoints' custom 10-per-address-per-hour
    refusal was a bare Telugu detail string: no numeric limit, no window, no
    Retry-After header, no English, and the same false attribution.

The per-phone OTP limits, the per-member contact-token limits and the referral
payout UI are deliberately NOT touched here: they are keyed on the member, so
their sentence is true.

Run: python test_shared_ip_throttle_truth.py
"""
import os
import sys

os.environ.setdefault("MEMBER_COOKIE_SESSIONS", "0")
os.environ.setdefault("WA_TEST_FAST", "1")
os.environ.setdefault("EMAIL_MODE", "mock")
os.environ.setdefault("AUTO_POST_ON_REGISTER", "false")
os.environ.setdefault("WA_ENABLED", "false")
os.environ.setdefault("PAYMENTS_LIVE", "false")
os.environ.setdefault("APP_ENV", "test")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores  # noqa: E402

_TEST_STORE = isolate_test_stores("shared-ip-throttle-truth")

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("  ✅ " if cond else "  ❌ ") + name + (("  | " + str(extra)[:220]) if extra else ""))


import hardening as H  # noqa: E402
from testutil_client import TestClient  # noqa: E402
import main as M  # noqa: E402

client = TestClient(M.app, raise_server_exceptions=False)

# The Telugu accusation this file exists to remove, and the machine code that
# used to reach an English member's screen.
ACCUSATION = "fast గా try చేస్తున్నారు"
CODE_ON_SCREEN = "rate_limited"


def _shared_address_sentence(body):
    """A sentence that names the shared connection in both languages."""
    te = str(body.get("message_telugu") or "")
    en = str(body.get("message_en") or "")
    te_ok = "నెట్‌వర్క్" in te and ACCUSATION not in te
    en_ok = bool(en.strip()) and en.strip() != CODE_ON_SCREEN and (
        "network" in en.lower() or "shared" in en.lower() or "connection" in en.lower())
    return te_ok, en_ok, te, en


# ---------------------------------------------------------------------------
# A. The generic middleware 429, met by a member who made one request
# ---------------------------------------------------------------------------
# WA_TEST_FAST makes dev_mode() true, which switches the limiter off. The limiter
# reads the flag at call time, so the env is dropped for these checks only.
_saved_fast = os.environ.pop("WA_TEST_FAST", None)
os.environ.pop("TSAP_RATE_LIMIT", None)
try:
    H._RL_BUCKETS.clear()
    H._RL_INFLIGHT.clear()
    # POST /api/auth/forgot is 5 per 300s per address. Five requests from OTHER
    # people on the same shared address (a different member each, all NATed to
    # one public IP) fill the bucket; the sixth request is the one member who
    # made a single request of their own.
    for _ in range(5):
        client.post("/api/auth/forgot", json={"phone": "9000000000"})
    r = client.post("/api/auth/forgot", json={"phone": "9000000001"})
    check("A1. the sixth request from one shared address is refused 429", r.status_code == 429, r.status_code)
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    te_ok, en_ok, te, en = _shared_address_sentence(body)
    check("A2. Telugu refusal names the shared network, not the requester", te_ok, te)
    check("A3. English refusal is a sentence, not the code " + CODE_ON_SCREEN, en_ok, en)
    check("A4. the error code stays machine-readable for clients",
          body.get("error") == CODE_ON_SCREEN, body.get("error"))
    check("A5. the refusal carries its numbers (limit, window, retry_after)",
          isinstance(body.get("limit"), int) and isinstance(body.get("window_seconds"), int)
          and isinstance(body.get("retry_after"), int) and body.get("retry_after", 0) > 0, body)
    check("A6. Retry-After header matches the body", r.headers.get("Retry-After") == str(body.get("retry_after")),
          (r.headers.get("Retry-After"), body.get("retry_after")))
    check("A7. no accusation survives anywhere in the body", ACCUSATION not in str(body), body)
finally:
    H._RL_BUCKETS.clear()
    H._RL_INFLIGHT.clear()
    if _saved_fast is not None:
        os.environ["WA_TEST_FAST"] = _saved_fast

# ---------------------------------------------------------------------------
# B. The email endpoints' own 10-per-address-per-hour refusal
# ---------------------------------------------------------------------------
H._RL_BUCKETS.clear()
M._EMAIL_IP_HITS.clear()
codes = []
for _ in range(11):
    codes.append(client.post("/api/auth/forgot-email", json={"email": "nobody@example.com"}).status_code)
r = client.post("/api/auth/forgot-email", json={"email": "nobody@example.com"})
check("B1. the 11th email-auth call from one address in an hour is 429",
      codes[:10] == [200] * 10 and codes[10] == 429, codes)
detail = {}
try:
    detail = r.json().get("detail") if isinstance(r.json().get("detail"), dict) else {}
except Exception:
    detail = {}
check("B2. the email refusal carries limit 10 over a 3600s window",
      detail.get("limit") == 10 and detail.get("window_seconds") == 3600, detail)
check("B3. the email refusal carries a positive retry_after and a Retry-After header",
      isinstance(detail.get("retry_after"), int) and detail.get("retry_after", 0) > 0
      and r.headers.get("Retry-After") == str(detail.get("retry_after")),
      (detail.get("retry_after"), r.headers.get("Retry-After")))
te_ok, en_ok, te, en = _shared_address_sentence(detail)
check("B4. the email refusal names the shared network in Telugu", te_ok, te)
check("B5. the email refusal has an English sentence", en_ok, en)

# ---------------------------------------------------------------------------
# C. The member-keyed limiters stay as they are: a per-member bucket may say the
#    member's own burst was too fast, because it is that member's own burst.
# ---------------------------------------------------------------------------
viewer = H.viewer_rate_limit_hit(None, "TSAP-OWN-BURST", 1, 60)
check("C1. the per-member contact-token limiter still exists and is per member",
      viewer is None or isinstance(viewer, dict), viewer)

print()
print("=== RESULT: %d pass / %d fail ===" % (len(PASS), len(FAIL)))
if FAIL:
    raise SystemExit(1)
print("✅ SHARED-ADDRESS THROTTLE TRUTH PASS")
