"""
🔔 PUSH EVENT TRIGGERS AND DELIVERY RULES — Mana Vivaha
======================================================
``advanced11`` owns the transport: a subscription list, a VAPID readiness check
and ``push_notify``. This module owns the decisions in front of it — which
events may become a notification, who may receive one, how often, and what the
message is allowed to say.

Three rules shape everything here.

1. **A notification may only tell the recipient something the recipient could
   see by opening the app.** The pages are the entitlement; the push is only a
   nudge toward them. That is why every payload carries the id of the record it
   is about, and why no payload carries a name, a phone number, a community or
   any other detail about the other member. Lock screens are read by whoever is
   holding the phone, and in a family product that is often not the member.

2. **Silence is the default and the flag is off.** ``PUSH_EVENTS`` must be set
   to on for any event to be considered, and match suggestions default to OFF
   per member even then. Generation is separated from sending, exactly as
   ``digest_engine`` does it, so a test can assert every decision without a
   single delivery.

3. **Nothing here may raise into a member's request.** An interest that is
   accepted must be recorded even if the notification path is broken, so every
   entry point swallows its own failures and reports them in the return value.

The transport is injected through :func:`configure` so this module can be tested
without the live app, and the live app wires it once at import.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, List, Optional

# IST has no DST, so a fixed offset is exact rather than an approximation.
IST_OFFSET = timedelta(minutes=330)

# Event kinds and the member-facing category each one belongs to. The category
# is what the member switches on or off; the kind is what the code decides.
KINDS: Dict[str, str] = {
    "interest_received": "activity",
    "interest_accepted": "activity",
    "match_digest": "match",
    "security": "security",
    "account": "security",
}

CATEGORIES = ("activity", "match", "security")

# Activity is the reason a member taps "turn alerts on", so it starts on.
# The daily match digest is the push a family uninstalls over, so it starts off
# and has to be asked for. Security and account messages concern the member's
# own account and never a third party, so they start on.
DEFAULT_PREFS: Dict[str, bool] = {"activity": True, "match": False, "security": True}

# Delivery rules. These are the same numbers the design report proposed, kept
# in code so no admin screen can quietly raise them.
MAX_PER_DAY = 3
MIN_GAP_MINUTES = 60
QUIET_START_IST = 21
QUIET_END_IST = 8
QUIET_EXEMPT = {"security", "account"}

FLAG_ENV = "PUSH_EVENTS"


# --------------------------------------------------------------------------- #
# 1. The flag and the member's preferences
# --------------------------------------------------------------------------- #
def flag_on(env: Optional[Dict[str, str]] = None) -> bool:
    value = (env if env is not None else os.environ).get(FLAG_ENV, "")
    return str(value).strip().lower() in ("1", "true", "on", "yes")


def prefs_for(user: Dict) -> Dict[str, bool]:
    """The member's categories, with defaults for anything never set.

    Stored on the member record as ``push_prefs``. A missing or malformed value
    falls back to the default for that category rather than failing closed on
    everything, because a broken flag must not silently disable security mail.
    """
    out = dict(DEFAULT_PREFS)
    stored = user.get("push_prefs") if isinstance(user, dict) else None
    if isinstance(stored, dict):
        for key in CATEGORIES:
            if isinstance(stored.get(key), bool):
                out[key] = stored[key]
    return out


def clean_prefs(patch: Any, current: Optional[Dict[str, bool]] = None) -> Dict[str, Any]:
    """Validate a member-supplied preference patch.

    Only known categories, only real booleans. A string "false" is rejected
    rather than guessed at, because a misread here means messages the member
    asked not to receive.
    """
    base = dict(current or DEFAULT_PREFS)
    if not isinstance(patch, dict) or not patch:
        return {"success": False, "reason": "empty_patch"}
    for key, value in patch.items():
        if key not in CATEGORIES:
            return {"success": False, "reason": "unknown_category", "category": str(key)[:20]}
        if not isinstance(value, bool):
            return {"success": False, "reason": "not_boolean", "category": key}
        base[key] = value
    return {"success": True, "prefs": base}


# --------------------------------------------------------------------------- #
# 2. The wiring the live app injects
# --------------------------------------------------------------------------- #
# blocked(recipient_id, actor_id) -> True when the pair is blocked (symmetric).
# visible(profile) -> True when the profile may be shown to another member.
# opted_out(user) -> True when the member has asked not to receive match mail.
# send(tsap_id, payload) -> the transport's result dict.
# queue() -> the transport's recorded sends, used for caps and duplicate checks.
_CTX: Dict[str, Optional[Callable]] = {
    "blocked": None, "visible": None, "opted_out": None, "send": None, "queue": None,
}


def configure(**kwargs: Optional[Callable]) -> None:
    for key in _CTX:
        if key in kwargs and kwargs[key] is not None:
            _CTX[key] = kwargs[key]


def reset() -> None:
    """Clear injected callables. Tests only."""
    for key in _CTX:
        _CTX[key] = None


def _queue() -> List[Dict[str, Any]]:
    if _CTX["queue"]:
        try:
            return list(_CTX["queue"]() or [])
        except Exception:
            return []
    try:
        import advanced11 as A11  # local import: advanced11 imports only the stdlib

        return list(getattr(A11, "PUSH_QUEUE", []) or [])
    except Exception:
        return []


def _default_send(tsap_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    import advanced11 as A11

    return A11.push_notify(
        tsap_id,
        str(payload.get("title", "")),
        str(payload.get("body", "")),
        str(payload.get("url", "/matches")),
        kind=str(payload.get("kind", "")),
        record_id=str(payload.get("record_id", "")),
        i18n=payload.get("i18n") or {},
    )


# --------------------------------------------------------------------------- #
# 3. Time, caps and duplicates
# --------------------------------------------------------------------------- #
def _parse(value: Any) -> Optional[datetime]:
    if isinstance(value, datetime):
        return value
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
    except Exception:
        return None


def ist_day_start(now: datetime) -> datetime:
    """Midnight IST for the member's day, expressed in the naive UTC the app stores."""
    ist = now + IST_OFFSET
    return ist.replace(hour=0, minute=0, second=0, microsecond=0) - IST_OFFSET


def in_quiet_hours(now: datetime) -> bool:
    hour = (now + IST_OFFSET).hour
    return hour >= QUIET_START_IST or hour < QUIET_END_IST


def sent_today(tsap_id: str, now: datetime) -> List[Dict[str, Any]]:
    """Delivered pushes for this member today.

    Only ``mode == "live"`` counts. A preview entry means nothing left the box,
    so charging it against the member's daily allowance would let a
    misconfigured week look like a spammy one, and would hide real sends behind
    fake ones in any later review.
    """
    start = ist_day_start(now)
    rows = []
    for row in _queue():
        if str(row.get("tsap_id", "")).upper() != str(tsap_id).upper():
            continue
        if str(row.get("mode", "")) != "live":
            continue
        at = _parse(row.get("at"))
        if at is not None and at >= start:
            rows.append(row)
    return rows


def already_sent(tsap_id: str, kind: str, record_id: str) -> bool:
    """A record is announced once. Re-opening the app must not produce a second push."""
    if not record_id:
        return False
    for row in _queue():
        if str(row.get("tsap_id", "")).upper() != str(tsap_id).upper():
            continue
        if str(row.get("kind", "")) != kind:
            continue
        payload = row.get("payload") if isinstance(row.get("payload"), dict) else {}
        if str(payload.get("record_id", "")) == record_id:
            return True
    return False


def allow(tsap_id: str, kind: str, now: Optional[datetime] = None) -> Dict[str, Any]:
    """Whether one more push may go out right now, and why not when it may not."""
    now = now or datetime.utcnow()
    if kind not in KINDS:
        return {"allowed": False, "reason": "unknown_kind"}
    if kind not in QUIET_EXEMPT and in_quiet_hours(now):
        # Held, not queued: a 22:40 request is waiting in the app, and the daily
        # digest is the catch-up path. A push at that hour is how a parent
        # decides the site is noisy.
        return {"allowed": False, "reason": "quiet_hours"}
    rows = sent_today(tsap_id, now)
    if len(rows) >= MAX_PER_DAY:
        return {"allowed": False, "reason": "daily_cap"}
    if rows:
        last = max((_parse(r.get("at")) for r in rows if _parse(r.get("at"))), default=None)
        if last is not None and (now - last) < timedelta(minutes=MIN_GAP_MINUTES):
            return {"allowed": False, "reason": "min_gap"}
    if kind == "match_digest" and any(str(r.get("kind", "")) == "match_digest" for r in rows):
        return {"allowed": False, "reason": "one_match_push_per_day"}
    return {"allowed": True, "reason": "ok"}


# --------------------------------------------------------------------------- #
# 4. What the member is told
# --------------------------------------------------------------------------- #
# Every body is generic on purpose. No name, no phone, no community, no caste,
# no salary, no "someone viewed you". The detail lives behind the tap, on a page
# that already enforces who may see it.
_COPY: Dict[str, Dict[str, Any]] = {
    "interest_received": {
        "title": "💌 మన వివాహ",
        "body": "మీ ప్రొఫైల్‌కు కొత్త interest request వచ్చింది. చూడటానికి తెరవండి.",
        "url": "/requests",
        "en": {"title": "💌 Mana Vivaha",
               "body": "A new interest request arrived for your profile. Open to see it."},
    },
    "interest_accepted": {
        "title": "🎉 మీ interest ఆమోదించబడింది",
        "body": "Contact details ఇప్పుడు మీ account లో ఉన్నాయి. తెరిచి చూడండి.",
        "url": "/requests",
        "en": {"title": "🎉 Your interest was accepted",
               "body": "The contact details are now in your account. Open to see them."},
    },
    "match_digest": {
        "title": "💍 ఈరోజు కొత్త matches",
        "body": "మీకు సరిపోలే కొత్త profiles ఉన్నాయి. చూడండి.",
        "url": "/matches",
        "en": {"title": "💍 New matches today",
               "body": "There are new profiles that fit what you are looking for. Open to see them."},
    },
    "account": {
        "title": "✅ మీ ప్రొఫైల్ ఆమోదించబడింది",
        "body": "ఇప్పుడు మీ ప్రొఫైల్ matches లో కనిపిస్తుంది.",
        "url": "/matches",
        "en": {"title": "✅ Your profile was approved",
               "body": "Your profile is now visible in matches."},
    },
    "security": {
        "title": "🔒 మీ account లో మార్పు",
        "body": "మీరు ఈ మార్పు చేయలేదా? వెంటనే support కి తెలియజేయండి.",
        "url": "/me",
        "en": {"title": "🔒 A change to your account",
               "body": "Did not make this change? Tell support right away."},
    },
}


def build_payload(kind: str, record_id: str = "", count: int = 0) -> Dict[str, Any]:
    copy = dict(_COPY.get(kind) or _COPY["interest_received"])
    body = copy["body"]
    if kind == "match_digest" and count > 0:
        body = f"మీకు సరిపోలే {int(count)} కొత్త profiles ఉన్నాయి. చూడండి."
        copy["en"] = dict(copy["en"])
        copy["en"]["body"] = f"{int(count)} new profiles fit what you are looking for. Open to see them."
    return {
        "title": copy["title"],
        "body": body,
        "url": copy["url"],
        "kind": kind,
        "record_id": str(record_id or ""),
        "i18n": {"en": copy["en"]},
    }


# --------------------------------------------------------------------------- #
# 5. One event, one decision
# --------------------------------------------------------------------------- #
def notify(kind: str, recipient: Dict, actor: Optional[Dict] = None, record_id: str = "",
           count: int = 0, now: Optional[datetime] = None,
           env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Decide whether this event becomes a push, and send it if it does.

    Returns a dict that always says what happened and why. It never raises: a
    member's accepted interest must be saved even when the push path is broken.
    """
    out: Dict[str, Any] = {"kind": kind, "sent": False, "reason": ""}
    try:
        if not flag_on(env):
            out["reason"] = "flag_off"
            return out
        if kind not in KINDS:
            out["reason"] = "unknown_kind"
            return out
        if not isinstance(recipient, dict) or not recipient.get("tsap_id"):
            out["reason"] = "no_recipient"
            return out
        rid = str(recipient.get("tsap_id", "")).upper()
        category = KINDS[kind]
        if not prefs_for(recipient).get(category, True):
            out["reason"] = "pref_off"
            return out

        aid = str((actor or {}).get("tsap_id", "")).upper() if isinstance(actor, dict) else ""
        if aid:
            blocked = _CTX["blocked"]
            if blocked is not None:
                try:
                    if blocked(rid, aid):
                        out["reason"] = "blocked_pair"
                        return out
                except Exception:
                    # A block check that cannot answer must not become a delivery.
                    out["reason"] = "block_check_failed"
                    return out
            visible = _CTX["visible"]
            if visible is not None and kind in ("interest_received", "interest_accepted"):
                try:
                    if not visible(actor):
                        # The recipient would open the app and find nothing they
                        # are entitled to see, which is the exact failure this
                        # whole module exists to prevent.
                        out["reason"] = "actor_not_visible"
                        return out
                except Exception:
                    out["reason"] = "visibility_check_failed"
                    return out

        if kind == "match_digest" and _CTX["opted_out"] is not None:
            try:
                if _CTX["opted_out"](recipient):
                    out["reason"] = "opted_out"
                    return out
            except Exception:
                out["reason"] = "opt_out_check_failed"
                return out

        if already_sent(rid, kind, record_id):
            out["reason"] = "duplicate"
            return out

        gate = allow(rid, kind, now)
        if not gate.get("allowed"):
            out["reason"] = gate.get("reason", "not_allowed")
            return out

        payload = build_payload(kind, record_id, count)
        send = _CTX["send"] or _default_send
        result = send(rid, payload) or {}
        out["mode"] = result.get("mode", "")
        out["queued"] = result.get("queued", 0)
        if result.get("success") and str(result.get("mode", "")) == "live":
            out["sent"] = True
            out["reason"] = "sent"
        elif result.get("success"):
            # Accepted by the transport with no live delivery path (keys absent).
            out["reason"] = "delivery_not_configured"
        else:
            out["reason"] = str(result.get("reason", "not_sent")) or "not_sent"
        return out
    except Exception as exc:  # pragma: no cover - defensive, exercised by design
        out["reason"] = "error"
        out["detail"] = str(exc)[:120]
        return out


# --------------------------------------------------------------------------- #
# 6. The daily match digest, one push per member
# --------------------------------------------------------------------------- #
def match_digest(users: List[Dict], profiles: List[Dict], digest_batch_fn: Callable[[], Dict],
                 now: Optional[datetime] = None, env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Turn today's personalized-digest queue into at most one push per member.

    ``digest_batch_fn`` is the app's existing ``_personal_digest_batch``. That
    function already applies the opt-out, engagement window, saved-search alert
    consent and dedup, so this layer adds only the push-specific decisions and
    does not grow a second opinion about who may be messaged.
    """
    if not flag_on(env):
        return {"success": True, "sent": 0, "reason": "flag_off", "results": []}
    try:
        batch = digest_batch_fn() or {}
    except Exception as exc:
        return {"success": False, "sent": 0, "reason": "digest_failed", "detail": str(exc)[:120],
                "results": []}
    by_id = {str(u.get("tsap_id", "")).upper(): u for u in users if isinstance(u, dict)}
    results = []
    sent = 0
    for rec in batch.get("queue", []) or []:
        if not isinstance(rec, dict):
            continue
        member = by_id.get(str(rec.get("tsap_id", "")).upper())
        if not member:
            continue
        count = int(rec.get("matches_count", 0) or 0) + int(rec.get("saved_hits", 0) or 0)
        decision = notify("match_digest", member, record_id=str(rec.get("dedup_key", "")),
                          count=count, now=now, env=env)
        if decision.get("sent"):
            sent += 1
        results.append({"tsap_id": rec.get("tsap_id"), **decision})
    return {"success": True, "sent": sent, "considered": len(batch.get("queue", []) or []),
            "results": results[-50:]}
