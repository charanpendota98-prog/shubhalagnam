"""A shared-address 429 must not tell the member they are the one going too fast.

Every middleware bucket is keyed on the effective client address, and one public address is
commonly shared by many subscribers behind carrier CGNAT, so a member who sent a single request
can be refused because a stranger on the same address filled the bucket. The old sentence said
"you are trying too fast", which is false about the person reading it, and the payload carried
no English message at all, so the web app showed the raw code `rate_limited` in English.

This program drives the real app over a real socket with distinct forwarded client addresses
(production shape: TRUSTED_PROXY_CIDRS=127.0.0.1/32) against an isolated synthetic store.

  PART 1  a bucket is filled from one address            -> 429
  PART 2  that 429 says the limit is shared, in both languages, with the wait
  PART 3  a different address is not affected by it
  PART 4  the email per-address 429 has the same shape (limit, window, Retry-After, both languages)

Run:  python3 test_rate_limit_message_truth.py        (from backend/)
"""
import os
import socket
import sys
import threading
import time

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ["TRUSTED_PROXY_CIDRS"] = "127.0.0.1/32"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("rate-limit-message-truth")

import httpx  # noqa: E402
import uvicorn  # noqa: E402

import main  # noqa: E402

BUSY = "203.0.113.21"     # the address whose bucket gets filled
OTHER = "198.51.100.31"   # a different member on a different address
TELUGU = range(0x0C00, 0x0C80)

PASS, FAIL, FAILED = 0, 0, []


def check(name, cond, extra=None):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS  {name}")
    else:
        FAIL += 1
        FAILED.append(name)
        print(f"  FAIL  {name} :: {str(extra)[:400]}")


def section(title):
    print(f"\n=== {title} ===")


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def has_telugu(text):
    return any(ord(ch) in TELUGU for ch in str(text or ""))


def main_run():
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    server = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=port,
                                           log_level="warning", access_log=False, workers=1))
    threading.Thread(target=server.run, daemon=True).start()
    deadline = time.time() + 90
    ready = False
    while time.time() < deadline:
        try:
            if httpx.get(base + "/api/health", timeout=1.0).status_code == 200:
                ready = True
                break
        except Exception:
            time.sleep(0.3)
    section("SETUP")
    check("app is serving on loopback", ready)
    if not ready:
        return

    def post(path, ip, body=None):
        return httpx.post(base + path, json=body or {}, headers={"X-Forwarded-For": ip}, timeout=30.0)

    try:
        section("PART 1  fill one address's bucket (POST /api/otp/send is 5 per 300 s)")
        codes = [post("/api/otp/send", BUSY, {"phone": "9876500101", "purpose": "login"}).status_code
                 for _ in range(6)]
        check("the sixth request from that address is refused", codes[-1] == 429, codes)
        r = post("/api/otp/send", BUSY, {"phone": "9876500101", "purpose": "login"})
        body = r.json()

        section("PART 2  the refusal is true about the reader, in both languages, with the wait")
        check("it is still a machine-readable rate_limited", body.get("error") == "rate_limited", body)
        en = str(body.get("message_en") or "")
        te = str(body.get("message_telugu") or "")
        check("English text is present and is not a code", bool(en) and not has_telugu(en), en)
        check("English says the limit is shared with the same connection",
              "shared by everyone" in en and "internet connection" in en, en)
        check("English does not blame the reader for going too fast",
              "too fast" not in en.lower() and "you are trying too fast" not in en.lower(), en)
        check("Telugu text says the limit is shared", "పంచుకున్న" in te, te)
        check("Telugu text names the wait in seconds", "సెకన్ల" in te, te)
        retry = body.get("retry_after")
        check("retry_after is a positive number", isinstance(retry, int) and retry > 0, retry)
        check("Retry-After header carries the same wait",
              r.headers.get("retry-after") == str(retry), (r.headers.get("retry-after"), retry))
        check("the sentence quotes that same wait", str(retry) in en and str(retry) in te, (en, te))

        section("PART 3  a different address is untouched by that bucket")
        r2 = post("/api/otp/send", OTHER, {"phone": "9876500102", "purpose": "login"})
        check("another address is not refused", r2.status_code != 429, r2.status_code)

        section("PART 4  the email per-address 429 has the same shape")
        codes = [post("/api/auth/forgot-email", BUSY, {"email": f"member{i}@example.invalid"}).status_code
                 for i in range(11)]
        check("the eleventh email request from that address is refused", codes[-1] == 429, codes)
        r3 = post("/api/auth/forgot-email", BUSY, {"email": "member11@example.invalid"})
        detail = (r3.json() or {}).get("detail")
        check("the email refusal carries a structured detail", isinstance(detail, dict), detail)
        detail = detail if isinstance(detail, dict) else {}
        check("it names the limit and the window", detail.get("limit") == 10 and detail.get("window_seconds") == 3600, detail)
        check("it carries both languages", bool(detail.get("message_en")) and bool(detail.get("message_telugu")), detail)
        check("its English is a sentence, not a code", not has_telugu(detail.get("message_en")), detail.get("message_en"))
        check("its Telugu says the limit is shared", "పంచుకున్న" in str(detail.get("message_telugu")), detail.get("message_telugu"))
        check("it carries Retry-After", (r3.headers.get("retry-after") or "").isdigit(),
              r3.headers.get("retry-after"))
    finally:
        server.should_exit = True
        time.sleep(0.5)


if __name__ == "__main__":
    main_run()
    print(f"\n{PASS} passed, {FAIL} failed")
    if FAILED:
        print("failed:", "; ".join(FAILED))
    sys.exit(1 if FAIL else 0)
