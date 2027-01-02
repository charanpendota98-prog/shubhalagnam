"""
🛡️ WAVE 9 — HARDENING LAYER (auth + validation + rate limit + anti-abuse)
=========================================================================
Ee module lo anni security/validation primitives okate chota:
  • HMAC signed auth tokens   → private endpoints ki ownership proof (IDOR fix)
  • Admin key                 → /api/admin/*, /api/leads, /api/moderation (PII leak fix)
  • Sliding-window rate limit → OTP/register/interest/webhook abuse fix
  • Input sanitization        → XSS / control chars / 10MB name fix
  • Strict validators         → phone / age / gender / int ranges (500 + bad-data fix)
  • Idempotency store         → payment replay (double credit) fix
  • Security headers          → clickjacking / MIME sniffing / referrer leak fix
  • Abuse ledger              → admin dashboard ki (429 count, OTP locks, webhook rejects)

Design rule: **tests/harness ki brake veyyakudadu** → WA_TEST_FAST=1 or TSAP_AUTH_MODE=off
unna appudu enforcement skip avutundi (documented, single place).
"""
from __future__ import annotations

from request_privacy import redact_review_tokens, safe_request_path, rate_limit_identity, redact_log_data, route_template
import base64
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import threading
import time
from collections import deque
from datetime import datetime, timedelta
from typing import Any, Deque, Dict, Iterable, List, Optional, Tuple
import sys
import os

_backend_dir = os.path.dirname(os.path.abspath(__file__))
_vendor_dir = os.path.join(_backend_dir, "vendor")
if os.path.isdir(_vendor_dir) and _vendor_dir not in sys.path:
    sys.path.insert(0, _vendor_dir)
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)
_vendor_dir = os.path.join(os.path.dirname(__file__), "vendor")
if os.path.isdir(_vendor_dir) and _vendor_dir not in sys.path:
    sys.path.insert(0, _vendor_dir)

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

try:
    import control_auth as CONTROL_AUTH
except Exception:  # keeps isolated utility tests importable
    CONTROL_AUTH = None

# ---------------------------------------------------------------------------
# 0. CONFIG
# ---------------------------------------------------------------------------
APP_VERSION = "2.2-hardened"


def _flag(name: str, default: str = "") -> str:
    return str(os.getenv(name, default)).strip().lower()


def dev_mode() -> bool:
    """Tests / local harness — enforcement skip (ఒక chota decide అవుతుంది).

    Never in production: a development switch left in a live environment is
    ignored here as well as in auth_policy, so one stale env var cannot open the
    site from either direction.
    """
    if PRODUCTION:
        return False
    return _flag("WA_TEST_FAST") in ("1", "true", "yes", "on") or _flag("TSAP_AUTH_MODE") in ("off", "dev", "test")


def auth_enforced() -> bool:
    from auth_policy import auth_enforced as policy_auth_enforced
    return policy_auth_enforced(os.environ)


SECRET = os.getenv("TSAP_AUTH_SECRET") or os.getenv("JWT_SECRET") or ""
if not SECRET:
    SECRET = "tsap-dev-secret-" + hashlib.sha256(b"manavivaha-local").hexdigest()[:12]
    SECRET_IS_DEV = True
else:
    SECRET_IS_DEV = False

ADMIN_KEY = os.getenv("ADMIN_KEY", "").strip()
PRODUCTION = _flag("APP_ENV") in ("production", "prod", "live")
if not ADMIN_KEY:
    if PRODUCTION:
        raise RuntimeError("ADMIN_KEY must be configured in production; refusing derived admin credentials")
    ADMIN_KEY = "tsap-admin-" + hmac.new(SECRET.encode(), b"admin", hashlib.sha256).hexdigest()[:10]
    ADMIN_KEY_IS_DERIVED = True
else:
    ADMIN_KEY_IS_DERIVED = False

if PRODUCTION and SECRET_IS_DEV:
    raise RuntimeError("TSAP_AUTH_SECRET/JWT_SECRET must be configured in production")

# 👤 WAVE 41 — STAFF ROLE: owner mathrame full admin; staff ki limited access
# (matchsend + daily matches + showcase + profiles + photos). Money/data/exports → owner only.
STAFF_KEY = os.getenv("STAFF_KEY", "").strip()

# Browser member sessions are HttpOnly, and they are on in every environment.
#
# They used to be production-only: `PRODUCTION or _flag("MEMBER_COOKIE_SESSIONS")`.
# Every preview and staging build therefore issued no session cookie at all while
# production did, and the difference was silent. The login route returned a bearer
# token in the JSON body, the app's session probe looked for the cookie, found none
# and correctly reported nobody signed in, so a staging build behaved like a
# signed-out production build and nothing said so. A screenshot harness captioned
# four signed-out images as the signed-in panel before anyone noticed.
#
# The default now matches production everywhere. The legacy header-only harness keeps
# a way out - MEMBER_COOKIE_SESSIONS=0 - but it is an explicit opt-out that says so at
# startup, not the shape of every environment that forgot to set a variable. Production
# ignores the opt-out entirely, so the flag can never weaken a live deployment.
MEMBER_COOKIE_SESSIONS_OPT_OUT = _flag("MEMBER_COOKIE_SESSIONS") in ("0", "false", "no", "off")
MEMBER_COOKIE_SESSIONS = PRODUCTION or not MEMBER_COOKIE_SESSIONS_OPT_OUT
MEMBER_SESSION_COOKIE = "mv_member_session"
# A closed account keeps the promise it was shown - "sign in and take the account
# back" - without keeping a session. Its token carries this scope, which opens
# nothing on its own: token_from_request refuses it everywhere, and only the two
# closed-account endpoints read it, through closed_identity().
CLOSED_SCOPE = "closed"
MEMBER_CSRF_COOKIE = "mv_member_csrf"

# automation key (bots / bridge / cron) — optional; set TSAP_API_KEY in prod
API_KEY = os.getenv("TSAP_API_KEY", "").strip()
DEFAULT_TOKEN_TTL_HOURS = 168  # 7 days; override with TSAP_TOKEN_TTL_HOURS


def _token_ttl_hours() -> int:
    """Member session lifetime in hours. A missing, non-numeric or out-of-range
    value falls back to the default instead of crashing at import (range 1h-30d)."""
    raw = str(os.getenv("TSAP_TOKEN_TTL_HOURS", "") or "").strip()
    try:
        hours = int(raw) if raw else DEFAULT_TOKEN_TTL_HOURS
    except ValueError:
        return DEFAULT_TOKEN_TTL_HOURS
    return hours if 1 <= hours <= 720 else DEFAULT_TOKEN_TTL_HOURS


TOKEN_TTL_SECONDS = _token_ttl_hours() * 3600

print(f"[HARDENING] auth={'ENFORCED' if auth_enforced() else 'dev/test bypass'} | "
      f"secret={'env' if not SECRET_IS_DEV else 'derived(dev)'} | "
      f"admin_key={'env' if not ADMIN_KEY_IS_DERIVED else 'derived'} | token_ttl={TOKEN_TTL_SECONDS // 3600}h | "
      f"cookie_sessions={'ON' if MEMBER_COOKIE_SESSIONS else 'OFF'}")
if MEMBER_COOKIE_SESSIONS_OPT_OUT and not PRODUCTION:
    print("[HARDENING] WARNING: MEMBER_COOKIE_SESSIONS is explicitly disabled in a non-production "
          "environment. Login will issue no mv_member_session cookie, so this build will look signed "
          "out wherever production looks signed in. Nothing here behaves like production.",
          file=sys.stderr)


# ---------------------------------------------------------------------------
# 1. AUTH TOKENS (HMAC-SHA256, stateless)
#    token = base64url(payload).base64url(sig)   payload = tsap_id|exp|scope|tv|nonce
# ---------------------------------------------------------------------------
def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _b64d(txt: str) -> bytes:
    pad = "=" * (-len(txt) % 4)
    return base64.urlsafe_b64decode(txt + pad)


# ---------------------------------------------------------------------------
# 1b. TOKEN REVOCATION ("logout everywhere" / force-logout a compromised
#     account) — Phase 14 fix. Before that change, tokens were stateless HMAC
#     with no server-side session table, so a token stayed valid until its
#     natural TTL (TSAP_TOKEN_TTL_HOURS, default 168h / 7 days) even after a password reset or compromise.
#     The per-user version counter below enables early revocation without
#     tracking individual sessions.
#
#     Design: a per-user monotonic "token version" counter, persisted to a
#     small JSON file. Production requires TSAP_TOKEN_VERSIONS_FILE to point
#     inside the durable state volume, so container replacement cannot undo a
#     revocation. Local development defaults to this module's gitignored file;
#     tests point it to disposable state. sign_token() stamps the current
#     version into every token; verify_token() rejects older versions. The file
#     is validated on load, atomically replaced with private permissions, and
#     write failures do not report a successful revocation.
# ---------------------------------------------------------------------------
_TOKEN_VERSIONS_CONFIG = os.getenv("TSAP_TOKEN_VERSIONS_FILE", "").strip()
if PRODUCTION and not _TOKEN_VERSIONS_CONFIG:
    raise RuntimeError("TSAP_TOKEN_VERSIONS_FILE must point to durable storage in production")
TOKEN_VERSIONS_PATH = os.path.abspath(
    _TOKEN_VERSIONS_CONFIG or os.path.join(os.path.dirname(os.path.abspath(__file__)), "token_versions.json")
)
if os.path.isdir(TOKEN_VERSIONS_PATH):
    raise RuntimeError("TSAP_TOKEN_VERSIONS_FILE must name a JSON file, not a directory")
if PRODUCTION:
    _state_config = os.getenv("MANA_VIVAHA_STATE_DIR", "").strip()
    if not _state_config or not os.path.isabs(_state_config):
        raise RuntimeError("MANA_VIVAHA_STATE_DIR must be configured before loading token revocation state")
    try:
        _token_state_in_state_dir = os.path.commonpath((
            os.path.realpath(_state_config), os.path.realpath(TOKEN_VERSIONS_PATH)
        )) == os.path.realpath(_state_config)
    except ValueError:
        _token_state_in_state_dir = False
    if not _token_state_in_state_dir:
        raise RuntimeError("TSAP_TOKEN_VERSIONS_FILE must be inside MANA_VIVAHA_STATE_DIR")
_TOKEN_VERSIONS_PATH = TOKEN_VERSIONS_PATH
_TOKEN_VERSIONS: Dict[str, int] = {}
_TOKEN_VERSIONS_LOCK = threading.RLock()
_TOKEN_VERSIONS_MAX_BYTES = 16 * 1024 * 1024


def _load_token_versions() -> None:
    """Load the durable revocation index; corrupt/unreadable state must fail closed."""
    try:
        with open(TOKEN_VERSIONS_PATH, "rb") as handle:
            raw = handle.read(_TOKEN_VERSIONS_MAX_BYTES + 1)
    except FileNotFoundError:
        # A brand-new isolated environment has no revocations yet.
        return
    except OSError as exc:
        raise RuntimeError("Token-version state cannot be read; refusing to ignore revocations") from exc
    if os.name == "posix":
        try:
            os.chmod(TOKEN_VERSIONS_PATH, 0o600)
        except OSError as exc:
            raise RuntimeError("Token-version state permissions cannot be restricted") from exc
    if len(raw) > _TOKEN_VERSIONS_MAX_BYTES:
        raise RuntimeError("Token-version state exceeds the safety limit; refusing to ignore revocations")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("Token-version state is corrupt; refusing to ignore revocations") from exc
    if not isinstance(data, dict):
        raise RuntimeError("Token-version state must be a JSON object; refusing to ignore revocations")

    loaded: Dict[str, int] = {}
    for key, value in data.items():
        if not isinstance(key, str) or not key.strip():
            raise RuntimeError("Token-version state contains an invalid profile ID")
        if isinstance(value, bool):
            raise RuntimeError("Token-version state contains an invalid version")
        if isinstance(value, int):
            version = value
        elif isinstance(value, str) and value.isdigit():
            version = int(value)
        else:
            raise RuntimeError("Token-version state contains an invalid version")
        tid = key.strip().upper()
        if version < 0 or tid in loaded:
            raise RuntimeError("Token-version state contains a negative or duplicate version")
        loaded[tid] = version
    with _TOKEN_VERSIONS_LOCK:
        _TOKEN_VERSIONS.update(loaded)


def _save_token_versions() -> None:
    """Atomically persist the complete revocation index with private permissions."""
    parent = os.path.dirname(TOKEN_VERSIONS_PATH)
    os.makedirs(parent, mode=0o700, exist_ok=True)
    tmp = f"{TOKEN_VERSIONS_PATH}.tmp.{os.getpid()}.{secrets.token_hex(8)}"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(_TOKEN_VERSIONS, handle, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, TOKEN_VERSIONS_PATH)
        try:
            dir_fd = os.open(parent, os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            # Some filesystems do not support directory fsync; atomic replace
            # and fsync of the file still protect the state contents.
            pass
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


_load_token_versions()


def token_version(tsap_id: str) -> int:
    """Current live token-version for this user (0 if never revoked)."""
    tid = str(tsap_id or "").strip().upper()
    with _TOKEN_VERSIONS_LOCK:
        return int(_TOKEN_VERSIONS.get(tid, 0))


def revoke_all_tokens(tsap_id: str) -> int:
    """🔐 Force-logout every device/session for this user: bump their token
    version so every token issued before this call stops verifying,
    immediately. Call this on password reset, a user-initiated "log out
    everywhere", or an admin response to a compromised/reported account.
    The new version is returned only after its durable write succeeds."""
    tid = str(tsap_id or "").strip().upper()
    if not tid:
        return 0
    with _TOKEN_VERSIONS_LOCK:
        previous = int(_TOKEN_VERSIONS.get(tid, 0))
        _TOKEN_VERSIONS[tid] = previous + 1
        try:
            _save_token_versions()
        except Exception:
            if previous:
                _TOKEN_VERSIONS[tid] = previous
            else:
                _TOKEN_VERSIONS.pop(tid, None)
            raise
        return _TOKEN_VERSIONS[tid]


def sign_token(tsap_id: str, ttl_seconds: int = TOKEN_TTL_SECONDS, scope: str = "user") -> str:
    """User కి signed token — private endpoints కి proof (IDOR fix)."""
    exp = int(time.time()) + int(ttl_seconds)
    tv = token_version(tsap_id)
    payload = f"{tsap_id}|{exp}|{scope}|{tv}|{secrets.token_hex(4)}"
    sig = hmac.new(SECRET.encode(), payload.encode(), hashlib.sha256).digest()
    return f"{_b64e(payload.encode())}.{_b64e(sig)}"


def verify_token(token: str) -> Optional[Dict[str, Any]]:
    """Valid token → {'tsap_id', 'exp', 'scope'} , else None (tamper/expire/revoked)."""
    try:
        p_b64, s_b64 = str(token or "").split(".", 1)
        payload = _b64d(p_b64).decode()
        sig = _b64d(s_b64)
        expect = hmac.new(SECRET.encode(), payload.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(sig, expect):
            return None
        parts = payload.split("|")
        # New tokens: tsap_id|exp|scope|tv|nonce (5 parts).
        # Old tokens signed before the revocation feature: tsap_id|exp|scope|nonce
        # (4 parts, no tv) — treat as version 0 so they still get checked
        # against the live counter (any revoke_all_tokens() call invalidates
        # them too, same as new-format tokens).
        if len(parts) >= 5:
            tsap_id, exp, scope, tv_s = parts[0], parts[1], parts[2], parts[3]
            tv = int(tv_s) if tv_s.lstrip("-").isdigit() else 0
        else:
            tsap_id, exp, scope, *_ = (parts + ["", "0", "user"])[:4]
            tv = 0
        if int(exp) < int(time.time()):
            return None
        if tv < token_version(tsap_id):
            return None  # 🔐 revoked — a logout-everywhere/reset happened after this token was issued
        return {"tsap_id": tsap_id, "exp": int(exp), "scope": scope or "user"}
    except Exception:
        return None


def _header_token(request: Request) -> str:
    h = request.headers if request is not None else {}
    raw = (h.get("x-tsap-token") or h.get("authorization") or "").strip()
    if raw.lower().startswith("bearer "):
        raw = raw[7:].strip()
    return raw


def member_credential_presented(request: Request) -> bool:
    """True when the request carried a member credential at all, valid or not.

    Lets a route tell "nobody signed in" apart from "someone presented a bad
    credential": the first is an ordinary anonymous request, the second is an
    authentication failure.
    """
    if request is None:
        return False
    if _header_token(request):
        return True
    return bool(MEMBER_COOKIE_SESSIONS and request.cookies.get(MEMBER_SESSION_COOKIE))


def token_from_request(request: Request) -> Optional[Dict[str, Any]]:
    raw = _header_token(request)
    if not raw and MEMBER_COOKIE_SESSIONS and request is not None:
        raw = str(request.cookies.get(MEMBER_SESSION_COOKIE) or "").strip()
    if not raw:
        return None
    ident = verify_token(raw)
    # A closed account's credential is a key to one door, not a session. Refusing
    # it here rather than in each handler means no route can open by forgetting to
    # check: every caller that asks who this is gets "nobody", and the closed
    # screen is the only thing that reads it, through closed_identity().
    if ident and str(ident.get("scope") or "") == CLOSED_SCOPE:
        return None
    return ident


def closed_identity(request: Request) -> Optional[Dict[str, Any]]:
    """The identity behind a closed-account credential, and only that credential.

    Returns None for an ordinary member token, so a live session can never be
    mistaken for a closed one and a closed credential cannot be used to widen a
    normal session.
    """
    raw = _header_token(request)
    if not raw and MEMBER_COOKIE_SESSIONS and request is not None:
        raw = str(request.cookies.get(MEMBER_SESSION_COOKIE) or "").strip()
    if not raw:
        return None
    ident = verify_token(raw)
    if not ident or str(ident.get("scope") or "") != CLOSED_SCOPE:
        return None
    return ident


def member_cookie_is_used(request: Request) -> bool:
    """True only when auth came from the browser cookie, not a legacy header."""
    return bool(MEMBER_COOKIE_SESSIONS and request is not None
                and not _header_token(request)
                and request.cookies.get(MEMBER_SESSION_COOKIE))


def member_csrf_valid(request: Request) -> bool:
    """Double-submit CSRF check for cookie-authenticated state changes."""
    if not member_cookie_is_used(request):
        return True
    cookie_value = str(request.cookies.get(MEMBER_CSRF_COOKIE) or "")
    header_value = str(request.headers.get("x-csrf-token") or "")
    if not cookie_value or not header_value or len(cookie_value) > 160 or len(header_value) > 160:
        return False
    return _ct_eq(cookie_value, header_value)


def _ct_eq(a: str, b: str) -> bool:
    """Constant-time compare that never raises on non-ASCII header text
    (hmac.compare_digest raises TypeError for non-ASCII str, which became a 500)."""
    return hmac.compare_digest(str(a).encode("utf-8"), str(b).encode("utf-8"))


def is_admin(request: Request) -> bool:
    if request is None:
        return False
    # Private control session is the preferred production path. Legacy headers
    # remain only for backwards compatibility and are never exposed by the UI.
    if CONTROL_AUTH and CONTROL_AUTH.role(request) == "owner":
        return True
    key = (request.headers.get("x-admin-key") or "").strip()
    if key and _ct_eq(key, ADMIN_KEY):
        return True
    api_key = (request.headers.get("x-api-key") or "").strip()
    if API_KEY and api_key and _ct_eq(api_key, API_KEY):
        return True
    return False


def is_staff(request: Request) -> bool:
    """Worker/control roles can only use endpoints explicitly marked staff_ok."""
    if request is None:
        return False
    if CONTROL_AUTH and CONTROL_AUTH.role(request) in {"worker", "moderator", "support"}:
        return True
    if not STAFF_KEY:
        return False
    key = (request.headers.get("x-admin-key") or "").strip()
    return bool(key) and not is_admin(request) and _ct_eq(key, STAFF_KEY)


def admin_role(request: Request) -> str:
    """'owner' | 'staff' | '' — frontend tab gating + endpoint permissions ki."""
    if is_admin(request):
        return "owner"
    if is_staff(request):
        return "staff"
    return ""


def is_automation(request: Request) -> bool:
    if request is None or not API_KEY:
        return False
    return _ct_eq((request.headers.get("x-api-key") or "").strip(), API_KEY)


# ---------------------------------------------------------------------------
# 2. ABUSE LEDGER (admin dashboard ki) + rate limit
# ---------------------------------------------------------------------------
ABUSE: Dict[str, Any] = {
    "rate_limited": 0, "rate_limit_by_route": {}, "otp_locked": 0, "otp_sent": 0,
    "webhook_rejected": 0, "webhook_replay": 0, "auth_denied": 0, "admin_denied": 0,
    "validation_errors": 0, "validation_by_field": {}, "blocked_interest": 0,
    "duplicate_phone_registers": 0, "sanitized_inputs": 0,
    # A request that looks like a browser but classified as our own server: the
    # signature of the edge having stopped adding X-Forwarded-For.
    "server_class_visitor_shaped": 0, "events": deque(maxlen=200),
}
_RL_BUCKETS: Dict[str, Deque[float]] = {}
_RL_INFLIGHT: Dict[str, int] = {}  # reserved-not-yet-charged success slots per identity
_RL_LOCK = threading.RLock()

# Never trust a caller-controlled X-Forwarded-For value by default.  A public
# reverse proxy must be explicitly listed here (for example,
# TRUSTED_PROXY_CIDRS=10.0.0.0/8,192.0.2.10/32) before its forwarded client
# address is used for abuse limits or analytics.  Without this allow-list the
# direct peer address is used, which is fail-closed against header spoofing.
def _trusted_proxy_networks() -> Tuple[Any, ...]:
    networks = []
    for raw in str(os.getenv("TRUSTED_PROXY_CIDRS", "") or "").split(","):
        value = raw.strip()
        if not value:
            continue
        try:
            networks.append(ipaddress.ip_network(value, strict=False))
        except ValueError:
            # A bad optional entry must not disable rate limiting.
            continue
    return tuple(networks)


_TRUSTED_PROXY_NETWORKS = _trusted_proxy_networks()


def trusted_proxy_posture() -> Dict[str, Any]:
    """Whether the visitor's forwarded address is usable at all.

    TRUSTED_PROXY_CIDRS is the only thing that lets client_ip() believe the
    X-Forwarded-For the edge sends. Unset, every request behind Caddy buckets on
    the proxy's own address, so the anonymous allowance becomes one shared bucket
    for the whole site - a limit that is far too tight rather than one that does
    not bind. Nothing refuses a boot without it, so the health payload reports it
    rather than leaving it to be discovered by a page that renders wrong.
    """
    return {"configured": bool(_TRUSTED_PROXY_NETWORKS), "count": len(_TRUSTED_PROXY_NETWORKS)}


# Read routes that carry member data (/api/search, /api/search/{id}).
# The generic rate_limit_hit() keys its bucket on the raw request path, so a
# dynamic-id route would give every id a fresh bucket and a walk would never
# trip it. These limits are therefore applied by the search routes themselves,
# keyed on the client IP, from this one table so there is still a single place
# to tune them.
#
# The third class is our own server. A page render issued by the Next server reaches
# the API over loopback with no forwarding header, so it has no visitor to bucket; see
# server_side_request() below. Charging those reads to the anonymous class gave the
# whole site ONE bucket of 20 a minute - about ten profile page views - after which
# every profile page rendered without its metadata. This allowance is a tripwire, not
# a visitor control: ten times the anonymous one, above anything ordinary traffic
# does, so a runaway render loop reaches it, is counted in
# abuse_snapshot()["server_side_search_tripped"], and is logged. The anonymous and
# member allowances are unchanged.
SEARCH_READ_LIMITS: Dict[str, Tuple[int, int]] = {
    "anonymous": (20, 60), "member": (120, 60), "server": (600, 60),
}

RL_RULES: Dict[str, Tuple[int, int]] = {          # route-prefix → (max hits, window seconds)
    "POST /api/otp/send": (5, 300),
    "POST /api/otp/verify": (15, 300),
    "POST /api/auth/login-password": (20, 300),
    "POST /api/auth/forgot": (5, 300),
    "POST /api/auth/reset": (10, 300),
    "POST /api/register": (40, 3600),   # attempts incl. validation rejections; successes use SUCCESS_QUOTAS
    "POST /api/profile/update": (30, 3600),
    "POST /api/photo/upload": (20, 3600),
    "POST /api/verify/selfie": (10, 3600),
    "POST /api/referral/click/": (30, 300),
    "POST /api/interest/send": (40, 3600),
    "POST /api/payment/webhook": (60, 60),
    "POST /api/leads/quick": (10, 600),
    "POST /api/vendors/register": (10, 3600),
    "POST /api/report": (20, 3600),
    "POST /api/track": (120, 60),
    # 🌊 WAVE 26 — money routes (order spam / verify brute / claim flood / payout spam)
    "POST /api/pay/order": (20, 600),
    "POST /api/pay/verify": (30, 300),
    "POST /api/pay/claim": (10, 600),
    "POST /api/pay/webhook": (120, 60),
    "POST /api/referral/payout": (10, 3600),
    "GET /api/search": (120, 60),
    "GET /api/facets": (120, 60),
    "GET /api/promo/apply": (30, 60),
    # Public referral/profile image surfaces are CPU- and enumeration-sensitive.
    # Keep the exact lookup rule before the prefix rule below.
    "GET /api/referral/lookup": (20, 60),
    "GET /api/referral/": (60, 60),
    "GET /api/og/profile/": (30, 60),
    # Contact reveal: token issue is consent-gated member work; resolve is the
    # single-use phone-adjacent read, so both stay tight.
    "POST /api/unlock": (30, 3600),
    # Per-IP ceilings are loose (families share a NAT); the tight cap is per
    # signed-in viewer, via viewer_rate_limit_hit().
    "POST /api/contact/token": (60, 3600),
    "POST /api/contact/resolve": (120, 600),
}
RL_DEFAULT = (120, 60)
# Quotas charged by the handler only after the action succeeded (name -> (max, window seconds)).
SUCCESS_QUOTAS: Dict[str, Tuple[int, int]] = {"register": (12, 3600)}
RL_DISABLED = _flag("TSAP_RATE_LIMIT") in ("0", "false", "no", "off")


def client_ip(request: Request) -> str:
    """Return a rate-limit identity without accepting spoofed proxy headers.

    ``X-Forwarded-For`` is only meaningful when the immediate peer is one of
    the explicitly configured trusted proxies.  Direct deployments and test
    clients therefore use ``request.client.host`` even when an attacker sends
    an arbitrary forwarding header.
    """
    try:
        peer = str(request.client.host if request and request.client else "unknown").strip()
        if _TRUSTED_PROXY_NETWORKS:
            try:
                peer_ip = ipaddress.ip_address(peer)
            except ValueError:
                peer_ip = None
            if peer_ip is not None and any(peer_ip in network for network in _TRUSTED_PROXY_NETWORKS):
                forwarded = request.headers.get("x-forwarded-for", "") if request else ""
                candidates = []
                for candidate in str(forwarded).split(","):
                    candidate = candidate.strip()
                    try:
                        candidate_ip = ipaddress.ip_address(candidate)
                    except ValueError:
                        continue
                    candidates.append((candidate, candidate_ip))
                # Walk from the proxy inward.  If the edge appends to a
                # client-supplied chain, the right-most non-proxy address is
                # still the real client rather than the spoofed first entry.
                for candidate, candidate_ip in reversed(candidates):
                    if not any(candidate_ip in network for network in _TRUSTED_PROXY_NETWORKS):
                        return candidate
        return peer or "unknown"
    except Exception:
        return "unknown"


LOOPBACK_ADDRESSES = frozenset({"127.0.0.1", "::1", "::ffff:127.0.0.1"})


def server_side_request(request: Request) -> bool:
    """True when this request was issued by a process on this box, not by a visitor.

    Two conditions, both required:

      * the immediate peer is a loopback address. Nothing outside this machine can
        connect from one, and no header can change a peer address; and
      * no X-Forwarded-For arrived. Caddy adds that header to every request it
        forwards, so a request that carries one came through the edge and belongs to a
        visitor. A request without one was made straight at the loopback listener,
        which in this deployment is our own Next server rendering a page.

    Deliberately NOT "client_ip() returned a loopback address": client_ip() also
    returns the peer when a forwarding header names only trusted proxies, and that
    shape is reachable through a misconfigured edge. This function cannot be satisfied
    by any header at all - only by the absence of one, from a loopback peer.
    """
    try:
        peer = str(request.client.host if request and request.client else "").strip()
    except Exception:
        return False
    if peer not in LOOPBACK_ADDRESSES:
        return False
    try:
        forwarded = (request.headers.get("x-forwarded-for") or "").strip()
    except Exception:
        forwarded = ""
    if forwarded:
        return False
    # Classified as ours. If it nevertheless looks like a browser, the edge has
    # stopped adding the header and every visitor is now sharing the server
    # allowance. Nothing here changes the classification - failing closed would
    # key every visitor on 127.0.0.1 and collapse the site into one bucket, which
    # is the outage this class exists to end. It counts instead, so the change is
    # visible in abuse_snapshot() and in the health payload within a minute.
    if visitor_shaped_request(request):
        abuse_count("server_class_visitor_shaped")
        _log_visitor_shaped_once(request)
    return True


# Browser-shaped means a User-Agent a browser would send, or any cookie. Our own
# Next render sends neither a browser UA nor a visitor's session cookie; a person
# on the site sends both.
_BROWSER_UA_HINTS = ("mozilla/", "chrome/", "safari/", "firefox/", "edg/", "opera/")


def visitor_shaped_request(request: Any) -> bool:
    """True when the request carries the marks of a person's browser, not our render."""
    try:
        ua = str(request.headers.get("user-agent") or "").strip().lower()
    except Exception:
        ua = ""
    if ua and any(hint in ua for hint in _BROWSER_UA_HINTS):
        return True
    try:
        cookie = str(request.headers.get("cookie") or "").strip()
    except Exception:
        cookie = ""
    return bool(cookie)


_VISITOR_SHAPED_LAST_LOG = [0.0]


def _log_visitor_shaped_once(request: Any) -> None:
    """One line a minute, not one a request: this fires on every page view when it fires."""
    import time as _time

    now = _time.time()
    if now - _VISITOR_SHAPED_LAST_LOG[0] < 60:
        return
    _VISITOR_SHAPED_LAST_LOG[0] = now
    try:
        where = str(getattr(request, "url", "") or "")[:200]
    except Exception:
        where = ""
    abuse_log(
        "server_class_visitor_shaped",
        where,
        {"note": "a browser-shaped request arrived on loopback with no X-Forwarded-For - the edge may have stopped adding the header"},
    )


def network_limit_messages(retry_after: int, subject_en: str = "requests",
                           subject_te: str = "రిక్వెస్ట్‌లు") -> Dict[str, str]:
    """The 429 sentence for a bucket keyed on the client ADDRESS.

    One public IPv4 is shared in India: a family, an office, a hostel, and every
    subscriber a carrier's CGNAT puts behind the same address. The reader may have
    made one request while someone else on that address spent the budget, so the
    sentence says the limit is shared, the same shape as the registration quota's
    "from this network this hour", instead of telling the reader they were the one
    going too fast. Only an address-keyed bucket may use it: viewer_rate_limit_hit()
    is keyed on the member and is not shared, so it must not borrow this sentence.
    """
    seconds = int(retry_after)
    return {
        "message_en": (f"Too many {subject_en} from this network right now. This limit is shared by "
                       f"everyone on the same internet connection, so someone else may have used it. "
                       f"Try again in {seconds} seconds."),
        "message_telugu": (f"ఈ నెట్‌వర్క్ నుంచి ఇప్పుడు {subject_te} చాలా ఎక్కువగా వెళ్తున్నాయి. "
                           f"ఈ పరిమితి ఒకే ఇంటర్నెట్ కనెక్షన్ వాడే అందరికీ కలిపి ఉంటుంది. "
                           f"మీరు కాకుండా మరొకరు వాడి ఉండొచ్చు. {seconds} సెకన్ల తర్వాత మళ్లీ ప్రయత్నించండి."),
    }


def rate_limit_hit(request: Request, extra_key: str = "") -> Optional[Dict[str, Any]]:
    """Sliding window. Limit cross అయితే dict return (caller 429 isthadu), else None."""
    if RL_DISABLED or dev_mode():
        return None
    # 🛡️ admin/bridge key unte bypass — ops/testing ki (admin key secret, evariki telidu).
    #    Maa smoke/verify scripts 10/hour vendor-register limit ni tagulukokunda run avvali.
    try:
        from hardening import is_admin as _ia, is_automation as _iau
        if _ia(request) or _iau(request):
            return None
    except Exception:
        pass
    rule_key = f"{request.method} {route_template(safe_request_path(request))}"
    rule = RL_RULES.get(rule_key)
    if rule is None:
        # Dynamic routes (for example /api/referral/click/{code}) share an
        # explicit prefix rule instead of silently falling back to the broad
        # default burst limit.
        for prefix, candidate_rule in RL_RULES.items():
            if prefix.endswith("/") and rule_key.startswith(prefix):
                rule = candidate_rule
                break
    max_hits, window = rule or RL_DEFAULT
    identity = client_ip(request)
    ident = f"{identity}|{rule_key}|{rate_limit_identity(request.url.path)}|{rate_limit_identity(extra_key)}"
    now = time.time()
    # The middleware runs concurrently under ASGI.  Protect the check-and-append
    # pair, otherwise two requests can both observe the same bucket length and
    # exceed the advertised limit during a burst.
    with _RL_LOCK:
        bucket = _RL_BUCKETS.setdefault(ident, deque())
        while bucket and bucket[0] < now - window:
            bucket.popleft()
        if len(bucket) >= max_hits:
            retry = int(window - (now - bucket[0])) + 1
            ABUSE["rate_limited"] += 1
            ABUSE["rate_limit_by_route"][rule_key] = ABUSE["rate_limit_by_route"].get(rule_key, 0) + 1
            abuse_log("rate_limit", f"{request.method} {safe_request_path(request)}", {"ip": identity, "retry_after": retry})
            return {"limit": max_hits, "window_seconds": window, "retry_after": retry,
                    **network_limit_messages(retry)}
        bucket.append(now)
    return None


def _success_bypass(request: Request) -> bool:
    if RL_DISABLED or dev_mode():
        return True
    try:
        from hardening import is_admin as _ia, is_automation as _iau
        return bool(_ia(request) or _iau(request))
    except Exception:
        return False


def success_quota_exceeded(request: Request, name: str) -> Optional[Dict[str, Any]]:
    """Peek: has this IP already used up its SUCCESS quota? Charges nothing."""
    if _success_bypass(request):
        return None
    max_hits, window = SUCCESS_QUOTAS[name]
    ident = f"success|{name}|{client_ip(request)}"
    now = time.time()
    with _RL_LOCK:
        bucket = _RL_BUCKETS.get(ident)
        if bucket is None:
            return None
        while bucket and bucket[0] < now - window:
            bucket.popleft()
        if len(bucket) >= max_hits:
            retry = int(window - (now - bucket[0])) + 1
            return {"limit": max_hits, "window_seconds": window, "retry_after": retry,
                    "message_telugu": f"ఈ గంటలో చాలా నమోదులు జరిగాయి — {retry} sec తర్వాత మళ్లీ try చెయ్యండి"}
    return None


def reserve_success_slot(request: Request, name: str) -> Optional[Dict[str, Any]]:
    """Atomically reserve one success slot: completed + in-flight must fit the
    quota, checked and incremented in a single locked step. Returns an error
    dict when the quota is full, otherwise a reservation token that MUST be
    passed to charge_success_quota() on durable success or
    release_success_slot() on any failure."""
    if _success_bypass(request):
        return {"reserved": True, "bypass": True}
    max_hits, window = SUCCESS_QUOTAS[name]
    ident = f"success|{name}|{client_ip(request)}"
    now = time.time()
    with _RL_LOCK:
        bucket = _RL_BUCKETS.setdefault(ident, deque())
        while bucket and bucket[0] < now - window:
            bucket.popleft()
        pending = _RL_INFLIGHT.get(ident, 0)
        if len(bucket) + pending >= max_hits:
            retry = int(window - (now - bucket[0])) + 1 if bucket else window
            return {"limit": max_hits, "window_seconds": window, "retry_after": retry,
                    "message_telugu": f"ఈ గంటలో చాలా నమోదులు జరిగాయి — {retry} sec తర్వాత మళ్లీ try చెయ్యండి"}
        _RL_INFLIGHT[ident] = pending + 1
    return {"reserved": True, "bypass": False, "ident": ident}


def release_success_slot(request: Request, name: str, reservation: Optional[Dict[str, Any]]) -> None:
    """Give back a reserved slot that was never charged (any failure path)."""
    if not reservation or reservation.get("bypass") or not reservation.get("reserved"):
        return
    ident = str(reservation.get("ident") or f"success|{name}|{client_ip(request)}")
    with _RL_LOCK:
        left = _RL_INFLIGHT.get(ident, 0) - 1
        if left > 0:
            _RL_INFLIGHT[ident] = left
        else:
            _RL_INFLIGHT.pop(ident, None)


def charge_success_quota(request: Request, name: str, reservation: Optional[Dict[str, Any]] = None) -> None:
    """Record one successful action (call only after it is durable). Converts
    the reservation into a completed entry; without a reservation it charges
    directly (legacy callers)."""
    if _success_bypass(request):
        return
    if reservation and reservation.get("reserved") and not reservation.get("bypass"):
        ident = str(reservation["ident"])
    else:
        ident = f"success|{name}|{client_ip(request)}"
    with _RL_LOCK:
        if reservation and reservation.get("reserved") and not reservation.get("bypass"):
            left = _RL_INFLIGHT.get(ident, 0) - 1
            if left > 0:
                _RL_INFLIGHT[ident] = left
            else:
                _RL_INFLIGHT.pop(ident, None)
        _RL_BUCKETS.setdefault(ident, deque()).append(time.time())


def viewer_rate_limit_hit(request: Request, viewer_id: str, max_hits: int, window: int) -> Optional[Dict[str, Any]]:
    """Sliding window keyed by the authenticated member, not the shared IP.
    Same dict-or-None contract as rate_limit_hit()."""
    if RL_DISABLED or dev_mode() or not viewer_id:
        return None
    # An admin/automation key can act for any viewer_id; it must never burn a
    # member's personal quota.
    if is_admin(request) or is_automation(request):
        return None
    ident = f"viewer:{str(viewer_id).upper()}|{request.method} {safe_request_path(request).split('/api/contact/')[0]}/api/contact/"
    now = time.time()
    with _RL_LOCK:
        bucket = _RL_BUCKETS.setdefault(ident, deque())
        while bucket and bucket[0] < now - window:
            bucket.popleft()
        if len(bucket) >= max_hits:
            retry = int(window - (now - bucket[0])) + 1
            ABUSE["rate_limited"] += 1
            return {"limit": max_hits, "window_seconds": window, "retry_after": retry,
                    "message_telugu": f"చాలా fast గా try చేస్తున్నారు — {retry} sec తర్వాత మళ్లీ try చెయ్యండి"}
        bucket.append(now)
    return None


def abuse_log(kind: str, where: str, data: Optional[Dict[str, Any]] = None) -> None:
    ABUSE["events"].append({"at": datetime.utcnow().isoformat(), "kind": kind, "where": redact_review_tokens(where),
                            "data": redact_log_data({k: v for k, v in (data or {}).items() if k not in ("phone", "otp")})})


def abuse_count(kind: str, n: int = 1) -> None:
    """Counter penchadam (webhook replay, OTP locks, blocked attempts…) — admin dashboard కి."""
    ABUSE[kind] = int(ABUSE.get(kind, 0)) + int(n)


def abuse_snapshot() -> Dict[str, Any]:
    """Admin dashboard ki summary (PII ledu)."""
    return {
        "rate_limited": ABUSE["rate_limited"], "rate_limit_by_route": dict(ABUSE["rate_limit_by_route"]),
        "otp_locked": ABUSE["otp_locked"], "otp_sent": ABUSE["otp_sent"],
        "webhook_rejected": ABUSE["webhook_rejected"], "webhook_replay": ABUSE["webhook_replay"],
        "auth_denied": ABUSE["auth_denied"], "admin_denied": ABUSE["admin_denied"],
        "validation_errors": ABUSE["validation_errors"], "validation_by_field": dict(ABUSE["validation_by_field"]),
        "blocked_interest": ABUSE["blocked_interest"], "duplicate_phone_registers": ABUSE["duplicate_phone_registers"],
        "sanitized_inputs": ABUSE["sanitized_inputs"], "recent": list(ABUSE["events"])[-25:],
        # A server-side search caller that trips its allowance means our own render is
        # looping or a page went back onto a visitor's budget. Operator-visible, because
        # a counter nobody reads is the same as no counter.
        "server_side_search_tripped": int(ABUSE.get("server_side_search_tripped", 0)),
        # Zero in a healthy deployment. Non-zero means visitor traffic is being
        # classified as our own server, which silently lifts the anonymous
        # allowance; see server_side_request().
        "server_class_visitor_shaped": int(ABUSE.get("server_class_visitor_shaped", 0)),
    }


# ---------------------------------------------------------------------------
# 3. SANITIZATION + VALIDATORS (Telugu error messages, kabatti user ki clear)
# ---------------------------------------------------------------------------
_TAG_RE = re.compile(r"<[^>]*>")
_SCRIPT_RE = re.compile(r"(?i)(javascript:|data:text/html|<script|</script|onerror=|onload=|onclick=)")
_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTISPACE_RE = re.compile(r"[ \t]{2,}")
PHONE_RE = re.compile(r"^[6-9]\d{9}$")
NAME_RE = re.compile(r"^[A-Za-z\u0C00-\u0C7F .'\-]{2,60}$")
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{4,255}$")


def clean(value: Any, max_len: int = 200, field: str = "", allow_newlines: bool = False) -> str:
    """HTML/script/control chars theesi, length cap చేసి safe string."""
    try:
        s = "" if value is None else str(value)
    except Exception:
        return ""
    original = s
    s = _CTRL_RE.sub("", s)
    s = _TAG_RE.sub("", s)
    if _SCRIPT_RE.search(s):
        s = _SCRIPT_RE.sub("", s)
        ABUSE["events"].append({"at": datetime.utcnow().isoformat(), "kind": "sanitize_xss",
                                "where": field or "input", "data": {"sample": s[:40]}})
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    if not allow_newlines:
        s = s.replace("\n", " ")
    s = _MULTISPACE_RE.sub(" ", s).strip()
    if len(s) > max_len:
        s = s[:max_len].strip()
    if s != original:
        ABUSE["sanitized_inputs"] += 1
    return s


def req_text(value: Any, field: str, min_len: int = 1, max_len: int = 200, required: bool = True,
             allow_newlines: bool = False, pattern: Optional[re.Pattern] = None,
             pattern_msg: str = "") -> str:
    s = clean(value, max_len=max_len, field=field, allow_newlines=allow_newlines)
    if required and len(s) < min_len:
        validation_error(field, f"⚠️ {field} సరిగ్గా ఇవ్వండి ({min_len}-{max_len} characters)")
    if s and pattern is not None and not pattern.match(s):
        validation_error(field, pattern_msg or f"⚠️ {field} format tappu")
    return s


def req_phone(value: Any, field: str = "phone") -> str:
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    if digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if not PHONE_RE.match(digits):
        validation_error(field, "⚠️ 10 digit mobile number ఇవ్వండి (6/7/8/9 తో start అవ్వాలి)")
    return digits


def req_int(value: Any, field: str, lo: int, hi: int, default: Optional[int] = None) -> int:
    if value in (None, "", "None"):
        if default is not None:
            return default
        validation_error(field, f"⚠️ {field} ఇవ్వండి")
    try:
        if isinstance(value, bool):
            raise ValueError
        s = str(value).strip()
        if s.lower() in ("nan", "inf", "-inf", "none", "null"):
            raise ValueError
        n = int(float(s))
    except Exception:
        validation_error(field, f"⚠️ {field} number గా ఉండాలి")
    if n < lo or n > hi:
        validation_error(field, f"⚠️ {field} {lo}–{hi} madhya లో ఉండాలి (మీరు icchindi: {n})")
    return n


def clamp_int(value: Any, field: str, lo: int, hi: int, default: int) -> int:
    """Range బయట ఉంటే **clamp** (400 కాదు) — limit=-5 → 1, limit=99999 → hi. Junk అయితే 400."""
    if value in (None, "", "None"):
        return default
    try:
        if isinstance(value, bool):
            raise ValueError
        s = str(value).strip()
        if s.lower() in ("nan", "inf", "-inf", "none", "null"):
            raise ValueError
        n = int(float(s))
    except Exception:
        validation_error(field, f"⚠️ {field} number గా ఉండాలి")
    return max(lo, min(hi, n))


def req_choice(value: Any, field: str, allowed: Iterable[str], required: bool = True,
               default: str = "") -> str:
    allowed_list = [str(a) for a in allowed]
    s = clean(value, max_len=60, field=field)
    if not s:
        if required:
            validation_error(field, f"⚠️ {field} select చెయ్యండి ({', '.join(allowed_list[:6])}…)")
        return default
    low = {a.lower(): a for a in allowed_list}
    if s.lower() not in low:
        validation_error(field, f"⚠️ {field} కి '{s}' valid కాదు — ఇవి మాత్రమే: {', '.join(allowed_list[:6])}")
    return low[s.lower()]


def req_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in ("1", "true", "yes", "on", "y")


def is_explicit_true(value: Any) -> bool:
    """Read-side true spellings, without treating arbitrary legacy values as true."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value == 1
    return isinstance(value, str) and value.strip().lower() in {"1", "true", "yes", "on", "y"}


def req_bool_strict(value: Any, field: str = "boolean") -> bool:
    """Normalize a boolean field without silently turning typos into false."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    normalized = str(value).strip().lower() if value is not None else ""
    if normalized in {"1", "true", "yes", "on", "y"}:
        return True
    if normalized in {"0", "false", "no", "off", "n"}:
        return False
    validation_error(field, f"{field} must be a boolean")
    return False


def validation_error(field: str, message: str) -> None:
    ABUSE["validation_errors"] += 1
    ABUSE["validation_by_field"][field] = ABUSE["validation_by_field"].get(field, 0) + 1
    abuse_log("validation_error", field)
    raise HTTPException(400, message)


# ---------------------------------------------------------------------------
# 4. GUARDS (ownership + admin)
# ---------------------------------------------------------------------------
def require_owner(request: Request, tsap_id: str) -> None:
    """Private data (inbox/credits/views…) — token lekapote 401. IDOR fix."""
    if not auth_enforced() or is_admin(request) or is_automation(request):
        return
    ident = token_from_request(request)
    if ident and str(ident.get("tsap_id")) == str(tsap_id):
        return
    ABUSE["auth_denied"] += 1
    abuse_log("auth_denied", request.url.path if request else "?", {"has_token": bool(ident)})
    # Signed in, but as somebody else: the request has a session, so telling this member to
    # "log in" is a wrong instruction - they are logged in, and the sentence makes them think
    # their session died. The decision (refuse) was always right; the message was not. No
    # session at all still gets the sign-in message, because there the instruction is true.
    if ident:
        raise HTTPException(403, {
            "reason": "not_record_owner",
            "message_en": "This record belongs to another account. You are signed in, but you cannot act on it.",
            "message_te": "ఈ record వేరే ఖాతాకు చెందినది. మీరు లాగిన్ అయ్యారు, కానీ దీనిపై మీరు చర్య తీసుకోలేరు.",
        })
    # The Telugu below is the sentence this guard already wrote; it was sitting in an unlabelled
    # `detail`, where the client rejects it in BOTH locales - Telugu because an unlabelled field
    # containing Latin letters is refused, English because any text containing Telugu is refused.
    # Labelling it puts the sentence the server already wrote in front of the Telugu visitor, and
    # gives the English visitor the same fact instead of a generic line. `en` is the key the
    # English extractor reads inside an object (it reads `detail_en` only at the top level of a
    # body, which an HTTPException detail is not).
    raise HTTPException(401, {
        "detail_te": "🔒 మీ account కి login చెయ్యండి — ఫోన్ నంబర్ మరియు పాస్‌వర్డ్ (OTP ఉపయోగించబడదు). Token లేకపోతే ఈ data చూడలేరు.",
        "detail_en": "Sign in to your account with your phone number and password (OTP is not used). Without a token this data is not visible.",
        "en": "Sign in to your account with your phone number and password (OTP is not used). Without a token this data is not visible.",
    })


def require_admin(request: Request, staff_ok: bool = False) -> str:
    """Admin/leads/moderation — key lekapote 403. PII leak fix.
    👤 WAVE 41: staff_ok=True aite staff key kooda chali (profiles/matchsend/daily/showcase).
    Returns role: 'owner' | 'staff' (dev bypass → owner)."""
    if dev_mode():
        return "owner"
    role = admin_role(request)
    if role == "owner" or (staff_ok and role == "staff"):
        return role
    ABUSE["admin_denied"] += 1
    abuse_log("admin_denied", request.url.path if request else "?")
    if role == "staff":
        raise HTTPException(403, "🔒 ఇది owner-only section — staff కి money/data permissions లేవు")
    raise HTTPException(403, "🔒 Admin access — X-Admin-Key కావాలి (lekapote మీ team కి చెప్పండి)")


def vendor_token(vendor_id: str) -> str:
    """Vendor కి signed token (vendor dashboard own data — vendor users కి phone OTP లేదు)."""
    return sign_token(f"vendor:{vendor_id}", scope="vendor")


def require_vendor(request: Request, vendor_id: str) -> None:
    """Vendor dashboard — X-Vendor-Token కావాలి (lekapote 401). Vendor data leak fix."""
    if not auth_enforced() or is_admin(request) or is_automation(request):
        return
    raw = ""
    if request is not None:
        raw = (request.headers.get("x-vendor-token") or "").strip()
    ident = verify_token(raw) if raw else None
    if ident and str(ident.get("tsap_id")) == f"vendor:{vendor_id}":
        return
    ABUSE["auth_denied"] += 1
    abuse_log("vendor_auth_denied", vendor_id)
    raise HTTPException(401, "🔒 Vendor dashboard కి మీ vendor token కావాలి (register లో వచ్చింది) — support కి చెప్పండి")


def require_self_credit(request: Request, user: Dict[str, Any]) -> None:
    """Credits balance కి owner token (lekapote balance gurinchi cheppakudadu)."""
    require_owner(request, str((user or {}).get("tsap_id", "")))


# ---------------------------------------------------------------------------
# 5. SECURITY HEADERS + SAFE RESPONSES
# ---------------------------------------------------------------------------
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "SAMEORIGIN",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "X-Permitted-Cross-Domain-Policies": "none",
}
HSTS_HEADER = "Strict-Transport-Security"


def apply_security_headers(headers) -> None:
    for k, v in SECURITY_HEADERS.items():
        headers.setdefault(k, v)


def too_many(limit_info: Dict[str, Any]) -> JSONResponse:
    """The one 429 body. Whatever the limiter decided travels in limit_info.

    A limiter that knows why it refused adds message_en and message_telugu, and the
    client shows the sentence in the member's language. Without message_en an English
    member was shown the bare error code (rate_limited) as the sentence, which says
    nothing about what happened or what to do.
    """
    return JSONResponse(status_code=429, content={
        "success": False, "error": "rate_limited", **limit_info,
        "help_telugu": "స్పామ్ ఆపడానికి ఇది పెట్టాం — కొంచెం ఆగి మళ్లీ ప్రయత్నించండి.",
        "help_en": "This is anti-spam protection. Wait a moment and try again."},
        headers={"Retry-After": str(limit_info.get("retry_after", 60))})


# ---------------------------------------------------------------------------
# 6. IDEMPOTENCY (payment replay fix)
# ---------------------------------------------------------------------------
_SEEN_KEYS: Dict[str, float] = {}
_IDEMPOTENCY_TTL = 30 * 24 * 3600


def seen(key: str) -> bool:
    """True = idi ముందు already process అయ్యింది (replay!)."""
    if not key:
        return False
    now = time.time()
    for k in [k for k, t in _SEEN_KEYS.items() if t < now - _IDEMPOTENCY_TTL][:200]:
        _SEEN_KEYS.pop(k, None)
    if key in _SEEN_KEYS:
        return True
    _SEEN_KEYS[key] = now
    return False


def seen_count() -> int:
    return len(_SEEN_KEYS)


# ---------------------------------------------------------------------------
# 7. SECURITY POSTURE (public endpoint ki)
# ---------------------------------------------------------------------------
def posture() -> Dict[str, Any]:
    return {
        "version": APP_VERSION,
        "auth_enforced": auth_enforced(),
        "admin_key_set": bool(ADMIN_KEY),
        "api_key_set": bool(API_KEY),
        "rate_limit": "off" if RL_DISABLED else "sliding-window",
        "rate_rules": len(RL_RULES),
        "token_ttl_hours": TOKEN_TTL_SECONDS // 3600,
        "headers": sorted(list(SECURITY_HEADERS.keys()) + [HSTS_HEADER]),
        "idempotency_entries": seen_count(),
        "numbers_policy": "🔒 Phone numbers public profile/search లో లేవు. Owner acceptance accepted-request account views లో contact access ఇస్తుంది; notification delivery నిర్ధారణ కాదు.",
    }
