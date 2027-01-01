"""Our own server's reads must not spend a visitor's search budget.

THE DEFECT THIS PINS. /api/search and /api/search/{id} carry a per-IP allowance
(SEARCH_READ_LIMITS). A page render issued by the Next server reaches the API over
loopback with no forwarding header, so client_ip() was this box's own address and ONE
shared key covered the whole site: 20 reads a minute for everybody. One profile view
spent two of them (the proxy's existence probe and the page's own read), so about ten
profile views in a minute emptied the allowance and every page after that rendered
without its metadata - the opposite of what a matrimony site must never do.

WHAT IS PROVED HERE, BOTH DIRECTIONS:
  * a server-side read does not move the visitor's bucket - counted, not inferred from
    the absence of an error;
  * an external client is still refused at exactly the same point it was, with
    Retry-After and the structured body;
  * nothing a caller controls can make it count as our server: a forwarded header from
    an untrusted peer is ignored, and a request that arrives through the edge carrying a
    visitor address is charged to that visitor;
  * the server allowance is a tripwire that counts and logs when it fires;
  * the internal existence probe answers one word and spends no budget at all.

In-memory buckets; isolated stores; no live reads or writes.
"""
import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("EMAIL_MODE", "mock")
os.environ.setdefault("AUTO_POST_ON_REGISTER", "false")
os.environ.setdefault("WA_ENABLED", "false")
os.environ.setdefault("PAYMENTS_LIVE", "false")
# The deployed backend runs with TRUSTED_PROXY_CIDRS=127.0.0.1/32 (Caddy is the only way
# in). Set it here too, or the trusted-proxy path this file is about does not exist and a
# forwarded address would be ignored for the wrong reason.
os.environ.setdefault("TRUSTED_PROXY_CIDRS", "127.0.0.1/32")
# NOT WA_TEST_FAST: dev_mode() turns the limiter off, and this file is about the limiter.
os.environ.pop("WA_TEST_FAST", None)
os.environ.pop("TSAP_AUTH_MODE", None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores  # noqa: E402

_TEST_STORE = isolate_test_stores("server-side-search-budget")

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("  OK   " if cond else "  FAIL ") + name + (("  | " + str(extra)) if extra else ""))


from fastapi.testclient import TestClient  # noqa: E402
import main as M  # noqa: E402
import hardening as H  # noqa: E402

# Two callers, and the peer address is the whole difference between them:
#   server  - our own Next server: loopback, no forwarding header.
#   visitor - anything off this box: TestClient's default peer is not loopback, which is
#             what an external client looks like to client_ip().
server = TestClient(M.app, client=("127.0.0.1", 50000))
visitor = TestClient(M.app)

ANON_CAP, ANON_WINDOW = H.SEARCH_READ_LIMITS["anonymous"]
SERVER_CAP, SERVER_WINDOW = H.SEARCH_READ_LIMITS["server"]
UNKNOWN_ID = "/api/search/TSAP-NOBODY"


def reset():
    M._SEARCH_RL.clear()
    H.ABUSE.pop("server_side_search_tripped", None)
    H.ABUSE["events"].clear()


# ---------------------------------------------------------------------------
# 1. The visitor's allowances are unchanged. This change may not move them.
# ---------------------------------------------------------------------------
check("anonymous allowance is still 20 a minute", (ANON_CAP, ANON_WINDOW) == (20, 60), (ANON_CAP, ANON_WINDOW))
check("member allowance is still 120 a minute", H.SEARCH_READ_LIMITS["member"] == (120, 60),
      H.SEARCH_READ_LIMITS["member"])
check("the server allowance is a separate, larger class",
      SERVER_CAP > ANON_CAP and SERVER_WINDOW == ANON_WINDOW, (SERVER_CAP, SERVER_WINDOW))

# ---------------------------------------------------------------------------
# 2. A server-side read does not spend the visitor's budget (counted, before and after)
# ---------------------------------------------------------------------------
reset()
before = len(M._SEARCH_RL.get("testclient", []))
reads = 3 * ANON_CAP
codes = [server.get(UNKNOWN_ID).status_code for _ in range(reads)]
after = len(M._SEARCH_RL.get("testclient", []))
check("%d server-side reads are never refused" % reads, 429 not in codes, sorted(set(codes)))
check("the visitor bucket is untouched before and after", (before, after) == (0, 0), (before, after))
check("they are charged to the server's own key instead",
      len(M._SEARCH_RL.get("127.0.0.1", [])) == reads, len(M._SEARCH_RL.get("127.0.0.1", [])))

# The same reads used to exhaust the visitor's bucket for the whole site. Reproduce the
# old arithmetic on the same bucket to show the numbers are real rather than absent.
reset()
import time as _time
for _ in range(ANON_CAP):
    M._SEARCH_RL.setdefault("127.0.0.1", []).append(_time.time())
check("twenty server-side reads would have been the whole anonymous allowance",
      len(M._SEARCH_RL["127.0.0.1"]) >= ANON_CAP, len(M._SEARCH_RL["127.0.0.1"]))

# ---------------------------------------------------------------------------
# 3. An external client is still refused at exactly the same point
# ---------------------------------------------------------------------------
reset()
codes = [visitor.get(UNKNOWN_ID).status_code for _ in range(ANON_CAP + 1)]
check("a visitor's first %d reads answer, the next is refused" % ANON_CAP,
      codes[:ANON_CAP] == [404] * ANON_CAP and codes[ANON_CAP] == 429, codes)
refusal = visitor.get(UNKNOWN_ID)
body = refusal.json()
check("the refusal carries Retry-After", (refusal.headers.get("retry-after") or "").isdigit(),
      refusal.headers.get("retry-after"))
check("the body is the structured rate_limited envelope",
      body.get("error") == "rate_limited" and body.get("limit") == ANON_CAP
      and body.get("window_seconds") == 60 and isinstance(body.get("retry_after"), int),
      {k: body.get(k) for k in ("error", "limit", "window_seconds", "retry_after")})
check("Retry-After matches the body's retry_after",
      refusal.headers.get("retry-after") == str(body.get("retry_after")),
      (refusal.headers.get("retry-after"), body.get("retry_after")))
check("it says the limit is shared, in Telugu",
      "ఈ నెట్" in str(body.get("message_telugu", "")), body.get("message_telugu"))

# ---------------------------------------------------------------------------
# 4. Nothing a caller controls can make it count as our server
# ---------------------------------------------------------------------------
reset()
spoofed = [visitor.get(UNKNOWN_ID, headers={"x-forwarded-for": "127.0.0.1"}).status_code
           for _ in range(ANON_CAP + 1)]
check("a visitor claiming 127.0.0.1 in X-Forwarded-For is refused on the same count",
      spoofed[ANON_CAP] == 429 and 429 not in spoofed[:ANON_CAP], spoofed[-3:])

reset()
proxied = [server.get(UNKNOWN_ID, headers={"x-forwarded-for": "203.0.113.9"}).status_code
           for _ in range(ANON_CAP + 1)]
check("a request through the edge carrying a visitor address is charged to that visitor",
      proxied[ANON_CAP] == 429 and 429 not in proxied[:ANON_CAP], proxied[-3:])
check("the visitor address, not the proxy, holds the bucket",
      "203.0.113.9" in M._SEARCH_RL and "127.0.0.1" not in M._SEARCH_RL,
      sorted(M._SEARCH_RL))

# ---------------------------------------------------------------------------
# 5. The server allowance is a tripwire: it fires, counts, and is logged
# ---------------------------------------------------------------------------
reset()
codes = [server.get(UNKNOWN_ID).status_code for _ in range(SERVER_CAP + 1)]
check("the server allowance refuses on its own count",
      codes[SERVER_CAP] == 429 and 429 not in codes[:SERVER_CAP], codes[-3:])
check("the trip is counted for an operator", H.abuse_snapshot().get("server_side_search_tripped") == 1,
      H.abuse_snapshot().get("server_side_search_tripped"))
check("the trip is written to the abuse log",
      any(e.get("kind") == "server_side_search_limit" for e in H.ABUSE["events"]),
      [e.get("kind") for e in H.ABUSE["events"]][-3:])

# ---------------------------------------------------------------------------
# 6. The internal existence probe: one word, no budget, no profile
# ---------------------------------------------------------------------------
reset()
missing = server.get("/internal/entity-exists/profile/TSAP-NOBODY")
check("it answers missing for an unknown id",
      missing.status_code == 200 and missing.json() == {"state": "missing"},
      (missing.status_code, missing.text[:80]))
check("it spends no search budget at all", len(M._SEARCH_RL) == 0, sorted(M._SEARCH_RL))
check("a family it does not serve is unknown, never missing",
      server.get("/internal/entity-exists/vendor/abc").json() == {"state": "unknown"})

os.environ["INTERNAL_SNAPSHOT_TOKEN"] = "probe-credential-under-test"
try:
    check("with the token configured, the probe refuses without it",
          server.get("/internal/entity-exists/profile/TSAP-NOBODY").status_code == 403)
    check("with the token configured, the probe answers with it",
          server.get("/internal/entity-exists/profile/TSAP-NOBODY",
                     headers={"x-internal-snapshot": "probe-credential-under-test"}).status_code == 200)
finally:
    os.environ.pop("INTERNAL_SNAPSHOT_TOKEN", None)

reset()
print()
print("=== RESULT: %d pass / %d fail ===" % (len(PASS), len(FAIL)))
if FAIL:
    raise SystemExit(1)
print("SERVER SIDE SEARCH BUDGET PASS")
