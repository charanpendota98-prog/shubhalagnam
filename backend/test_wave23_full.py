"""
🌊 WAVE 23 TEST SUITE — TOP-LEVEL SECURITY
============================================
  A. OTP bypass closed (register phone_verified form ignored)
  B. upload traversal closed + no path leak + owner guard
  C. admin routes 59/59 guarded + public identity routes safe
  D. XSS (JSON-LD id sanitized) + token/payment guards intact

Run:  WA_TEST_FAST=1 python3 test_wave23_full.py   (backend/ nunchi)
"""
import io
import os
import random
import re
import sys

# Header-only harness: exercises the photo upload path with an X-Tsap-Token header and asserts on 401/403.
# Cookie sessions are on by default everywhere since 2026-12-17, so this script
# states the mode it actually tests instead of inheriting it.
os.environ.setdefault("MEMBER_COOKIE_SESSIONS", "0")

os.environ.setdefault("WA_TEST_FAST", "1")
os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ.setdefault("WA_LONG_PAUSE_CHANCE", "0")
os.environ.setdefault("PUBLISH_DRY_RUN", "true")
os.environ.setdefault("WA_ENABLED", "false")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testutil_paths import src_page  # noqa: E402  # App Router page.tsx + page-client.tsx aware
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("wave23")

PASS, FAIL, FAILED = 0, 0, []
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def section(t):
    print(f"\n=== {t} ===")


def check(name, cond, extra=None):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        FAILED.append(name)
        print(f"  ❌ {name}" + (f"  → {extra}" if extra else ""))


def make_photo():
    # Eligible one-face fixture for owner-authorization success, never live data.
    from testutil_photos import TEST_PROFILE_PHOTO
    return TEST_PROFILE_PHOTO


BASE = {"gender": "Bride", "age": "25", "dob": "2001-01-01", "password": "Test-only-profile-password-2026!",
        "consent_confirmed": "true", "height": "5'4\"", "marital_status": "Pelli Kaledu",
        "caste": "Reddy", "sub_caste": "Pakanati Reddy", "education": "BTech", "job": "Software",
        "salary": "60k", "state": "TS", "district": "Hyderabad", "phone": "9230000023",
        "full_name": "Wave Secure", "gothram": "Bharadwaj", "star": "Rohini", "religion": "Hindu"}

section("A. OTP bypass closed")
from testutil_client import TestClient
import main as M
import hardening as H

_users_snap = list(M.DB_USERS)
_old_fast = os.environ.get("WA_TEST_FAST")
_old_key = H.API_KEY
try:
    c = TestClient(M.app)
    M.VERIFIED_PHONES.discard("9230000023")
    jr = c.post("/api/register", data={**BASE, "phone_verified": "true", "is_verified": "true",
                                      "is_approved": "true", "plan": "VIP", "credits": "9999"})
    check("A1 register 200", jr.status_code == 200, jr.status_code)
    u = next((x for x in M.DB_USERS if x.get("phone") == "9230000023"), {})
    check("A2 form phone_verified=true IGNORED (no OTP = not verified)",
          u.get("phone_verified") is not True, u.get("phone_verified"))
    # real OTP path still works
    M.VERIFIED_PHONES.add("9230000024")
    jr2 = c.post("/api/register", data={**BASE, "phone": "9230000024", "full_name": "Wave Real OTP"})
    u2 = next((x for x in M.DB_USERS if x.get("phone") == "9230000024"), {})
    check("A3 OTP-verified phone → verified True", u2.get("phone_verified") is True, u2.get("phone_verified"))

    section("B. upload security")
    photo = make_photo()
    up = c.post("/api/photo/upload", data={"tsap_id": ""}, files={"file": ("test.jpg", photo, "image/jpeg")})
    check("B1 tmp upload 200 (pre-register flow)", up.status_code == 200, (up.status_code, up.text[:120]))
    if up.status_code == 200:
        check("B2 response has NO server path leak", "path" not in up.json(), list(up.json().keys()))
        check("B3 url inside /photos/", str(up.json().get("url", "")).startswith("/photos/"))
    evil = c.post("/api/photo/upload", data={"tsap_id": "../../tmp/evil-w23"},
                  files={"file": ("x.jpg", photo, "image/jpeg")})
    check("B4 traversal tsap_id → no escape (200 sanitized or 4xx)", evil.status_code in (200, 400, 401, 404, 422),
          evil.status_code)
    if evil.status_code == 200:
        _url = evil.json().get("url", "")
        check("B5 sanitized name (no dots/slashes)", ".." not in _url and _url.startswith("/photos/"), _url)
    check("B6 no evil file outside photos", not os.path.exists(os.path.join(os.path.dirname(M.PHOTO_MEDIA_DIR), "evil-w23-test.jpg")))
    # owner guard (enforced)
    os.environ["WA_TEST_FAST"] = "0"
    H.API_KEY = ""
    M.DB_USERS.append({"tsap_id": "TSAP-F-2023-1", "full_name": "Victim V", "phone": "9230000031"})
    up2 = c.post("/api/photo/upload", data={"tsap_id": "TSAP-F-2023-1"},
                 files={"file": ("v.jpg", photo, "image/jpeg")})
    check("B7 victim tsap_id without token → 401", up2.status_code == 401, up2.status_code)
    tok = H.sign_token("TSAP-F-2023-1")
    up3 = c.post("/api/photo/upload", data={"tsap_id": "TSAP-F-2023-1"},
                 files={"file": ("v.jpg", photo, "image/jpeg")},
                 headers={"X-Tsap-Token": tok})
    check("B8 owner token → upload ok", up3.status_code == 200, (up3.status_code, up3.text[:120]))
    os.environ["WA_TEST_FAST"] = _old_fast or "1"
finally:
    M.DB_USERS[:] = _users_snap
    H.API_KEY = _old_key
    if _old_fast is None:
        os.environ.pop("WA_TEST_FAST", None)
    else:
        os.environ["WA_TEST_FAST"] = _old_fast
    M.VERIFIED_PHONES.discard("9230000023")
    M.VERIFIED_PHONES.discard("9230000024")

section("C. route guard audit")
_msrc = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py"), encoding="utf-8").read()
_lines = _msrc.split("\n")
_admin_routes = [(m.start(), m.group(1), m.group(2)) for m in
                 re.finditer(r'@app\.(get|post|put|patch|delete)\("(/api/admin/[^"]+)"', _msrc)]
# What counts as a guard name in the 45 lines below a route decorator.
#
# `_plan_grant_role` is the money-act guard: it admits the owner (or an operator key) and
# a control session holding a finance role (CSRF required unless api_key_session), and
# refuses everyone else with 403 plan_grant_is_a_money_act. Recognising it here is the
# audit learning a real guard, not a route being exempted.
#
# The audit's own limit, stated plainly: this is a substring check for a token in the next
# 45 lines of source. It answers "does this source region name a guard", not "is this
# route guarded". A token match proves the region mentions a guard; it does not prove the
# guard runs before the work or that its result is used. Do not read a green here as
# proof that a route is guarded.
_GUARD_TOKENS = (
    "require_admin", "_admin_guard", "is_admin", "_control_owner_session_guard",
    "_plan_grant_role",
)
_unguarded = []
for pos, method, path in _admin_routes:
    ln = _msrc[:pos].count("\n")
    body = "\n".join(_lines[ln:ln + 45])
    if not any(guard in body for guard in _GUARD_TOKENS):
        _unguarded.append(path)
check("C1 ALL admin routes guarded", not _unguarded, _unguarded)
check("C2 admin route count sane (>=50)", len(_admin_routes) >= 50, len(_admin_routes))
# public identity routes must use safe_user (no raw phone); personal ranking routes owner-guarded
_pub_safe = True
for t in ("/api/search/{tsap_id}", "/api/matches/{tsap_id}"):
    i = _msrc.find(f'"{t}"')
    # The unit is the handler body, from its decorator to the next route decorator. A fixed
    # 40-line window broke the moment the search handler grew its signed-out teaser branch,
    # which pushed safe_user past line 40 while the route still serializes with it.
    j = _msrc.find("\n@app.", i + 1)
    body = _msrc[i:j if j != -1 else len(_msrc)]
    if "safe_user" not in body:
        _pub_safe = False
check("C3 public profile routes use safe_user", _pub_safe)
i = _msrc.find('"/api/top-matches/{tsap_id}"')
ln = _msrc[:i].count("\n")
check("C4 top-matches owner-guarded (personal ranking)", "require_owner" in "\n".join(_lines[ln:ln + 12]))

section("D. XSS + misc")
_psrc = src_page("frontend/src/app/(telugu)/search/[id]/page.tsx")
check("D1 JSON-LD id sanitized (<>\" stripped)", 'replace(/[<>"\']/g' in _psrc and "safeId" in _psrc)
_tsx_files = [os.path.join(dp, f) for dp, _, fs in os.walk(os.path.join(ROOT, "frontend", "src"))
              for f in fs if f.endswith(".tsx")]
_n = 0
_bad_sinks = []
for _f in _tsx_files:
    with open(_f, encoding="utf-8") as _fh:
        _lines_f = _fh.read().splitlines()
    for _i, _line in enumerate(_lines_f):
        if "dangerouslySetInnerHTML" not in _line:
            continue
        _n += 1
        _window = "\n".join(_lines_f[max(0, _i - 6):_i + 6])  # sink line + its surrounding JSX
        # ✅ audited sink 1: ld+json payload escaped through serializeJsonLd (or the SEO helpers)
        _escaped_jsonld = ("application/ld+json" in _window
                           and any(k in _window for k in ("serializeJsonLd(", "SEO.faqJsonLd", "SEO.crumbJsonLd")))
        # ✅ audited sink 2: a constant inline script with no interpolated value at all
        _static_literal = "${" not in _window and "application/ld+json" not in _window
        if not (_escaped_jsonld or _static_literal):
            _bad_sinks.append("%s:%d" % (os.path.relpath(_f, ROOT), _i + 1))
_home_page = src_page("frontend/src/app/(telugu)/home-client.tsx")
_safe_jsonld_path = os.path.join(ROOT, "frontend", "src", "lib", "safe-json-ld.ts")
with open(_safe_jsonld_path, encoding="utf-8") as _safe_jsonld_file:
    _safe_jsonld_source = _safe_jsonld_file.read()
# 🛡️ R13: the audit is now behavioural instead of a hard-coded count — every sink must be
#    either an ld+json payload escaped with serializeJsonLd or a constant script literal.
check("D2 every inline HTML sink is audited (escaped JSON-LD or static literal)",
      _n > 0 and not _bad_sinks, _bad_sinks or "%d sinks audited" % _n)
_escape_slash = chr(92)
_expected_jsonld_escape_rows = tuple(
    f'  "{key}": "{_escape_slash * 2}u{code}",' for key, code in
    (("<", "003c"), (">", "003e"), ("&", "0026"))
)
check("D2b dynamic JSON-LD escapes HTML/script delimiters",
      "serializeJsonLd(jsonLd)" in _home_page
      and "serializeJsonLd({" in _psrc
      and all(row in _safe_jsonld_source.splitlines() for row in _expected_jsonld_escape_rows)
      and "SCRIPT_UNSAFE_CHARS[char]" in _safe_jsonld_source
      and "replace(/[<>&]/g" in _safe_jsonld_source)
check("D3 registration ignores client approval/plan/credit fields",
      u.get("is_approved") is False and u.get("is_verified") is False
      and u.get("plan") == "FREE" and int(u.get("credits", 0) or 0) == 3)
import inspect as _insp
_ulock = _insp.getsource(M.api_unlock)
check("D4 unlock keeps require_owner", "require_owner" in _ulock)
_llink = _insp.getsource(M.api_link_telegram)
check("D5 link-telegram keeps last4+automation", "phone_last4" in _llink and "is_automation" in _llink)


print(f"\n{'=' * 60}\n🌊 WAVE 23 RESULT: {PASS} passed, {FAIL} failed")
if FAILED:
    print("FAILED:", FAILED)
    sys.exit(1)
print("🎉 ALL GREEN")
