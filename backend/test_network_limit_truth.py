"""The 429 a member reads must be true about the member reading it.

Two defects, one place: the 429 built by hardening.too_many().

1. FALSE ATTRIBUTION. Every generic bucket is keyed on the client ADDRESS, and in
   India one public IPv4 is shared by a family, an office, a hostel or a carrier's
   CGNAT. A member who made ONE request could therefore be told they were the one
   going too fast, because a stranger on the same address spent the budget. The
   sentence has to say the limit is shared - the shape the registration quota
   already uses ("from this network this hour").

2. A RAW CODE ON SCREEN. The 429 carried message_telugu and no message_en, so an
   English member was shown the literal error code `rate_limited` as the sentence.

The email endpoints' own 10-per-address-per-hour 429 is the same family, narrower:
a bare detail string with no limit, no window, no Retry-After and no English.

Out of scope and asserted here as untouched: the per-member contact-token limit is
NOT shared, so it must not borrow the shared sentence.

In-memory buckets; isolated stores; no live writes.
"""
import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("EMAIL_MODE", "mock")
os.environ.setdefault("AUTO_POST_ON_REGISTER", "false")
os.environ.setdefault("WA_ENABLED", "false")
os.environ.setdefault("PAYMENTS_LIVE", "false")
# NOT WA_TEST_FAST: dev_mode() turns the middleware limiter off, and this file is
# about what the limiter says when it fires.
os.environ.pop("WA_TEST_FAST", None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores  # noqa: E402

_TEST_STORE = isolate_test_stores("network-limit-truth")

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("  OK   " if cond else "  FAIL ") + name + (("  | " + str(extra)) if extra else ""))


from fastapi.testclient import TestClient  # noqa: E402
import main as M  # noqa: E402
import hardening as H  # noqa: E402

client = TestClient(M.app)

SHARED_TE = "ఈ నెట్‌వర్క్ నుంచి"          # "from this network" - the shared sentence
ACCUSATION_TE = "చాలా fast గా try"          # the old sentence: "you are trying too fast"


def reset_buckets():
    with H._RL_LOCK:
        H._RL_BUCKETS.clear()
        H._RL_INFLIGHT.clear()
    M._EMAIL_IP_HITS.clear()
    M._SEARCH_RL.clear()


def post(path, payload=None, headers=None):
    return client.post(path, json=payload or {}, headers=headers or {})


# ---------------------------------------------------------------------------
# 1. The address-keyed middleware 429 says the limit is shared, in both languages
# ---------------------------------------------------------------------------
reset_buckets()
rule_limit = H.RL_RULES["POST /api/leads/quick"][0]
codes = [post("/api/leads/quick", {"phone": "9000000000"}).status_code for _ in range(rule_limit + 1)]
check("middleware limiter fires on the rule's own count",
      codes[:rule_limit] != [] and codes[-1] == 429 and 429 not in codes[:-1],
      codes)

# THE MEMBER'S REQUEST: this caller has made exactly one request to this route.
member = post("/api/leads/quick", {"phone": "9000000001"})
body = member.json()
check("a caller making its FIRST request on a spent address is refused", member.status_code == 429, member.status_code)
check("its Telugu sentence says the limit is on the network, not on the reader",
      SHARED_TE in str(body.get("message_telugu", "")) and ACCUSATION_TE not in str(body.get("message_telugu", "")),
      body.get("message_telugu"))
check("it carries a real English sentence, not the error code",
      isinstance(body.get("message_en"), str)
      and len(body["message_en"]) > 40
      and body["message_en"] != body.get("error")
      and "rate_limited" not in body["message_en"],
      body.get("message_en"))
check("the English sentence says the limit is shared",
      "shared" in str(body.get("message_en", "")).lower()
      and "same internet connection" in str(body.get("message_en", "")).lower(),
      body.get("message_en"))
check("the numbers behind the refusal travel with it",
      body.get("limit") == rule_limit and body.get("window_seconds") and body.get("retry_after"),
      {k: body.get(k) for k in ("limit", "window_seconds", "retry_after")})
check("Retry-After matches retry_after", member.headers.get("retry-after") == str(body.get("retry_after")),
      (member.headers.get("retry-after"), body.get("retry_after")))
check("no Latin gloss inside the Telugu sentence",
      all(not ("a" <= ch.lower() <= "z") for ch in str(body.get("message_telugu", ""))),
      body.get("message_telugu"))
check("help text is Telugu in the Telugu field and English in the English field",
      str(body.get("help_telugu", "")) != ""
      and all(not ("a" <= ch.lower() <= "z") for ch in str(body.get("help_telugu", "")))
      and "anti-spam" in str(body.get("help_en", "")).lower(),
      (body.get("help_telugu"), body.get("help_en")))

# ---------------------------------------------------------------------------
# 2. The search surface, same bucket family, same truth
# ---------------------------------------------------------------------------
reset_buckets()
cap = H.SEARCH_READ_LIMITS["anonymous"][0]
codes = [client.get("/api/search/TSAP-NOBODY").status_code for _ in range(cap + 1)]
check("anonymous search limiter fires on its own count", codes[-1] == 429 and 429 not in codes[:-1], codes)
one = client.get("/api/search/TSAP-NOBODY")
sbody = one.json()
check("search 429 says the limit is shared, in both languages",
      one.status_code == 429
      and SHARED_TE in str(sbody.get("message_telugu", ""))
      and "shared" in str(sbody.get("message_en", "")).lower(),
      (sbody.get("message_telugu"), sbody.get("message_en")))

# ---------------------------------------------------------------------------
# 3. The email endpoints' own 10-per-address-per-hour 429
# ---------------------------------------------------------------------------
reset_buckets()
codes = [post("/api/auth/forgot-email", {"email": "nobody@example.com"}).status_code for _ in range(11)]
check("email limiter fires on the 11th call from one address", codes[:10] == [200] * 10 and codes[10] == 429, codes)
mail = post("/api/auth/forgot-email", {"email": "nobody@example.com"})
detail = (mail.json() or {}).get("detail")
check("email 429 detail is structured, not a bare string", isinstance(detail, dict), type(detail).__name__)
detail = detail if isinstance(detail, dict) else {}
check("email 429 states the numeric limit and the window",
      detail.get("limit") == 10 and detail.get("window_seconds") == 3600,
      {k: detail.get(k) for k in ("limit", "window_seconds")})
check("email 429 sends Retry-After", mail.headers.get("retry-after") == str(detail.get("retry_after")),
      (mail.headers.get("retry-after"), detail.get("retry_after")))
check("email 429 names its reason", detail.get("reason") == "EMAIL_IP_LIMIT", detail.get("reason"))
check("email 429 Telugu sentence says the limit is shared, not that the reader was too fast",
      SHARED_TE in str(detail.get("message_telugu", ""))
      and ACCUSATION_TE not in str(detail.get("message_telugu", "")),
      detail.get("message_telugu"))
check("email 429 carries a real English sentence",
      "shared" in str(detail.get("message_en", "")).lower()
      and "email code" in str(detail.get("message_en", "")).lower(),
      detail.get("message_en"))

# ---------------------------------------------------------------------------
# 4. The per-member contact-token limit is NOT shared and must not say it is
# ---------------------------------------------------------------------------
class _Req:
    """The two attributes viewer_rate_limit_hit reads."""

    class _URL:
        path = "/api/contact/resolve"

    method = "POST"
    url = _URL()

    class headers:
        @staticmethod
        def get(_name, default=""):
            return default

    cookies = {}
    client = None


reset_buckets()
envelope = None
for _ in range(3):
    envelope = H.viewer_rate_limit_hit(_Req(), "TSAP-MEMBER-1", 2, 600)
    if envelope:
        break
check("per-member limiter still refuses (unchanged)", envelope is not None, envelope)
check("per-member 429 does not borrow the shared-network sentence",
      envelope is not None and "message_en" not in envelope
      and SHARED_TE not in str(envelope.get("message_telugu", "")),
      envelope)

reset_buckets()
print()
print("=== RESULT: %d pass / %d fail ===" % (len(PASS), len(FAIL)))
if FAIL:
    raise SystemExit(1)
print("NETWORK LIMIT TRUTH PASS")
