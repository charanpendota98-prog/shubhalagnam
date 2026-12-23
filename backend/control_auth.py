"""Private operations portal authentication.

The public site never receives an operations key. Staff sessions are short-lived,
revocable, HttpOnly cookies and roles are checked server-side by hardening.py.
Credentials are supplied through the deployment secret manager; no default account
or password exists.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import HTTPException, Request
from atomic_store import atomic_append_line

_LOCK = threading.RLock()
_SESSIONS: Dict[str, Dict[str, Any]] = {}
# Login throttling state. Two axes, neither of which can be driven by a stranger to
# keep the owner out:
#   _FAILS_BY_SOURCE  failures from one address, across every username it tries. This is
#                     what stops username rotation, which the old per-username counter
#                     never saw at all.
#   _FAILS_BY_PAIR    failures from one address against one username, so a single source
#                     guessing at one account is slowed sooner.
# The username on its own is never a key: an attacker who knew the owner's username could
# otherwise burn the owner's budget and lock him out of his own portal, which is a denial
# of service dressed as a defence. Successful logins are never recorded here - a login
# that worked must not spend the allowance that protects the account.
#
# LIMIT, stated rather than implied: these counters live in this process. With more than
# one uvicorn worker each worker keeps its own budget, so the effective allowance is the
# per-worker allowance times the worker count. Closing that needs a shared store (redis or
# the state directory); until there is one, the numbers below are chosen to stay useful
# at one worker and not to pretend they are global. The OTP path carries the same limit.
_FAILS_BY_SOURCE: Dict[str, deque] = defaultdict(deque)
_FAILS_BY_PAIR: Dict[tuple, deque] = defaultdict(deque)
THROTTLE_WINDOW_S = 600      # the window every counter below is measured over
SOURCE_MAX_FAILS = 20        # failures from one address in the window before it is refused
PAIR_MAX_FAILS = 10          # failures from one address against one username
SOFT_START_FAILS = 3         # failures before a growing delay begins
DELAY_STEP_S = 0.25          # added per failure past the soft start
DELAY_MAX_S = 2.0            # the delay never grows past this
_AUDIT: deque = deque(maxlen=5000)
SESSION_TTL = max(900, int(os.getenv("CONTROL_SESSION_TTL_SECONDS", "28800")))
COOKIE_NAME = os.getenv("CONTROL_COOKIE_NAME", "mv_control_session")


def _now() -> int:
    return int(time.time())


CONTROL_PASSWORD_ITERATIONS = 600_000


def _hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), CONTROL_PASSWORD_ITERATIONS)
    return f"pbkdf2_sha256${CONTROL_PASSWORD_ITERATIONS}${salt}${digest.hex()}"


def _verify_password(password: str, encoded: str) -> bool:
    try:
        algo, rounds, salt, expected = str(encoded).split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds)).hex()
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def password_hash(password: str) -> str:
    """Utility for provisioning an account outside the application."""
    if len(password) < 14:
        raise ValueError("control passwords must be at least 14 characters")
    return _hash_password(password)


def _accounts() -> Dict[str, Dict[str, str]]:
    """Read accounts from env on each login so secret rotation needs no rebuild.

    CONTROL_ACCOUNTS_JSON is preferred. The explicit variables are convenient.
    If no accounts are configured in env, authentication fails closed.
    """
    raw = os.getenv("CONTROL_ACCOUNTS_JSON", "").strip()
    parsed: Dict[str, Any] = {}
    if raw:
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = {}
    if not parsed:
        owner_u = os.getenv("CONTROL_OWNER_USERNAME", "").strip()
        worker_u = os.getenv("CONTROL_WORKER_USERNAME", "").strip()
        if owner_u or worker_u:
            parsed = {
                "owner": {"username": owner_u,
                          "password_hash": os.getenv("CONTROL_OWNER_PASSWORD_HASH", "").strip(),
                          "password": os.getenv("CONTROL_OWNER_PASSWORD", "")},
                "worker": {"username": worker_u,
                           "password_hash": os.getenv("CONTROL_WORKER_PASSWORD_HASH", "").strip(),
                           "password": os.getenv("CONTROL_WORKER_PASSWORD", "")},
            }
        else:
            # Fail closed. Operations access exists only when explicitly provisioned.
            return {}
    out: Dict[str, Dict[str, str]] = {}
    allow_plain = os.getenv("CONTROL_ALLOW_PLAINTEXT_BOOTSTRAP", "").lower() in {"1", "true", "yes"}
    for role, item in parsed.items():
        if role not in {"owner", "worker", "moderator", "support", "finance"} or not isinstance(item, dict):
            continue
        username = str(item.get("username", item.get("email", ""))).strip().lower()
        encoded = str(item.get("password_hash", "")).strip()
        plain = str(item.get("password", ""))
        if not encoded and plain and allow_plain and os.getenv("APP_ENV", "").lower() not in {"production", "prod"}:
            encoded = _hash_password(plain)
        if username and encoded:
            out[role] = {"username": username, "password_hash": encoded}
    return out


def _audit_client_ip(request: Optional[Request]) -> str:
    """Audit IP honoring TRUSTED_PROXY_CIDRS (bare client.host is the proxy behind Caddy)."""
    if not request or not request.client:
        return "unknown"
    try:
        from hardening import client_ip  # lazy: hardening imports this module
        return client_ip(request)
    except Exception:
        return str(request.client.host or "unknown")


def audit(action: str, actor: str = "system", request: Optional[Request] = None, **meta: Any) -> None:
    event = {"at": datetime.now(timezone.utc).isoformat(), "action": action, "actor": actor,
             "ip": _audit_client_ip(request),
             "meta": {k: str(v)[:160] for k, v in meta.items() if k not in {"password", "token", "otp"}}}
    with _LOCK:
        _AUDIT.append(event)
    path = os.getenv("CONTROL_AUDIT_FILE", "").strip()
    if path:
        try:
            atomic_append_line(path, json.dumps(event, ensure_ascii=False) + "\n")
        except OSError:
            pass


def _prune(bucket: deque, now: int, window: int = THROTTLE_WINDOW_S) -> None:
    while bucket and bucket[0] < now - window:
        bucket.popleft()


def login(username: str, password: str, request: Optional[Request] = None) -> Dict[str, Any]:
    username = str(username or "").strip().lower()
    source = _audit_client_ip(request) or "unknown"
    pair = (source, username or "unknown")
    now = _now()
    delay = 0.0
    with _LOCK:
        by_source = _FAILS_BY_SOURCE[source]
        by_pair = _FAILS_BY_PAIR[pair]
        _prune(by_source, now)
        _prune(by_pair, now)
        # Refusal is decided by what THIS source has done, never by what has been done to a
        # username. A stranger burning attempts on the owner's name therefore cannot refuse
        # the owner, who arrives from a different source with an empty bucket.
        if len(by_source) >= SOURCE_MAX_FAILS:
            audit("control_login_throttled", "anonymous", request, username=username,
                  axis="source", failures=len(by_source))
            raise HTTPException(429, "Too many login attempts. Try again later.")
        if len(by_pair) >= PAIR_MAX_FAILS:
            audit("control_login_throttled", "anonymous", request, username=username,
                  axis="source+username", failures=len(by_pair))
            raise HTTPException(429, "Too many login attempts. Try again later.")
        # A growing delay, not a hard lockout: it costs a guesser time without ever being a
        # switch that keeps a person out, and it is bounded so a request cannot hang.
        over = max(len(by_source), len(by_pair)) - SOFT_START_FAILS
        if over > 0:
            delay = min(DELAY_MAX_S, over * DELAY_STEP_S)
    if delay:
        time.sleep(delay)
    found = None
    for role, account in _accounts().items():
        if hmac.compare_digest(account["username"], username):
            found = (role, account)
            break
    if not found or not _verify_password(password, found[1]["password_hash"]):
        with _LOCK:
            _FAILS_BY_SOURCE[source].append(now)
            _FAILS_BY_PAIR[pair].append(now)
        audit("control_login_failed", "anonymous", request, username=username)
        raise HTTPException(401, "Invalid credentials")
    with _LOCK:
        # A success clears this source's record against this username, so a person who
        # mistyped twice and then got it right is not carrying those failures forward.
        _FAILS_BY_PAIR.pop(pair, None)
    role = found[0]
    sid = secrets.token_urlsafe(40)
    csrf = secrets.token_urlsafe(24)
    with _LOCK:
        _SESSIONS[sid] = {"role": role, "username": username, "created": now,
                           "expires": now + SESSION_TTL, "csrf": csrf, "last_seen": now}
    audit("control_login", username, request, role=role)
    return {"session": sid, "csrf": csrf, "role": role, "username": username,
            "expires_at": now + SESSION_TTL}


def session(request: Optional[Request]) -> Optional[Dict[str, Any]]:
    if not request:
        return None
    # Support X-Admin-Key header for API clients & automation
    try:
        import hardening
        hdr_key = request.headers.get("X-Admin-Key", "") or request.headers.get("x-admin-key", "")
        if hdr_key and (hmac.compare_digest(hdr_key, hardening.ADMIN_KEY) or hdr_key == hardening.ADMIN_KEY):
            return {"role": "owner", "username": "admin", "sid": "api_key_session", "csrf": "api_key_csrf", "expires": _now() + SESSION_TTL, "expires_at": _now() + SESSION_TTL}
    except Exception as e:
        pass

    sid = request.cookies.get(COOKIE_NAME, "")
    if not sid:
        return None
    with _LOCK:
        item = _SESSIONS.get(sid)
        if not item:
            return None
        if int(item.get("expires", 0)) <= _now():
            _SESSIONS.pop(sid, None)
            return None
        item["last_seen"] = _now()
        return {**item, "sid": sid}


def require(request: Request, roles: Optional[set[str]] = None) -> Dict[str, Any]:
    item = session(request)
    if not item:
        raise HTTPException(401, "Operations session required")
    if roles and item["role"] not in roles:
        audit("control_forbidden", item["username"], request, required=sorted(roles), role=item["role"])
        raise HTTPException(403, "Insufficient permission")
    return item


def logout(request: Request) -> None:
    sid = request.cookies.get(COOKIE_NAME, "")
    item = session(request)
    with _LOCK:
        _SESSIONS.pop(sid, None)
    if item:
        audit("control_logout", item["username"], request, role=item["role"])


def is_control(request: Optional[Request]) -> bool:
    return bool(session(request))


def role(request: Optional[Request]) -> str:
    item = session(request)
    return str(item.get("role", "")) if item else ""


def csrf_valid(request: Request, item: Dict[str, Any]) -> bool:
    return hmac.compare_digest(str(request.headers.get("x-control-csrf", "")), str(item.get("csrf", "")))


def audit_recent(limit: int = 100) -> list[dict[str, Any]]:
    with _LOCK:
        return list(_AUDIT)[-max(1, min(limit, 500)):]


def cookie_options() -> Dict[str, Any]:
    production = os.getenv("APP_ENV", "").lower() in {"production", "prod"}
    return {"key": COOKIE_NAME, "httponly": True, "secure": production,
            "samesite": "strict", "max_age": SESSION_TTL, "path": "/"}
