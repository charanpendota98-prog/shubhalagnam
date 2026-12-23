"""
Support chatbot API (Tier 0, no LLM). OFF by default.

Enabled only when MANA_VIVAHA_SUPPORT_BOT_ENABLED=1 and the admin kill switch is
not on. Public answers only: no member data is read, identity is never taken
from the request body. Disabled routes return 404.
"""
from __future__ import annotations

import os
import re
import secrets
import threading
import time
from collections import OrderedDict, deque
from typing import Any, Callable, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, Response

import email_channel
import support_bot as BOT
import support_bot_store as STORE
import support_kb as KB
from hardening import client_ip, token_from_request

ENABLED_ENV = "MANA_VIVAHA_SUPPORT_BOT_ENABLED"
STAFF_EMAIL_ENV = "SUPPORT_STAFF_EMAIL"   # no default: the old one was a mailbox that bounced
CHAT_PER_MIN = 12
CHAT_GLOBAL_PER_MIN = 600   # floor under the per-IP buckets: thousands of distinct IPs cannot flush them for free
ESCALATE_PER_HOUR_PER_IP = 2
MAX_TRACKED = 5000
_RL: "OrderedDict[str, deque]" = OrderedDict()        # per-IP buckets
_RL_SID: "OrderedDict[str, deque]" = OrderedDict()    # per-session buckets: churning session ids can only evict these
_RL_LOCK = threading.Lock()
_SESSION_RE = re.compile(r"^[A-Za-z0-9_\-]{16,64}$")
_EMAIL_RE = re.compile(r"^[^@\s<>]{1,64}@[^@\s<>]+\.[^@\s<>]{2,}$")
TOPICS = ("payment", "refund", "account", "profile", "referral", "safety", "other")


def enabled() -> bool:
    return os.environ.get(ENABLED_ENV, "").strip() == "1" and not STORE.is_killed()


def _hit(key: str, limit: int, window: float) -> bool:
    """Sliding window with an LRU-capped table (1 GB VM). True means over the limit."""
    now = time.time()
    table = _RL_SID if key.startswith("chats:") else _RL
    with _RL_LOCK:
        b = table.get(key)
        if b is None:
            b = table[key] = deque()
            while len(table) > MAX_TRACKED:
                table.popitem(last=False)
        else:
            table.move_to_end(key)
        while b and b[0] < now - window:
            b.popleft()
        if len(b) >= limit:
            return True
        b.append(now)
        return False


def reset_limits() -> None:
    with _RL_LOCK:
        _RL.clear()
        _RL_SID.clear()


def _session(payload: dict) -> str:
    sid = str((payload or {}).get("session_id") or "")
    if not _SESSION_RE.match(sid):
        raise HTTPException(400, "invalid session")
    return sid


def _clean_contact(raw: Any) -> str:
    """The reply address a visitor typed, normalised, or "" when they left it blank.

    Only a phone number or an email is accepted: this value exists to answer one ticket, and staff
    cannot use a handle nobody can act on. A typo is refused rather than stored as a dead end.
    """
    v = str(raw or "").strip()[:120]
    if not v:
        return ""
    if _EMAIL_RE.match(v):
        return v.lower()
    plus = v.startswith("+")
    digits = re.sub(r"[\s\-().]", "", v.lstrip("+"))
    # A bare number is an Indian mobile: 10 digits. With a country code the local part can be shorter,
    # but not so short that "+91 98765" slips through as a reachable number.
    if digits.isdigit() and (8 if plus else 10) <= len(digits) <= 15:
        return digits
    raise HTTPException(400, "Please enter a phone number or an email we can reply to, or leave it blank")


def _ticket_reply(tid: str, signed_in: bool, reachable: bool, contact: str) -> dict:
    """What the member is told, and where it points.

    No address: there is no support mailbox this site can prove receives. A contact the visitor typed
    is the one route back to a signed-out ticket, so it is named first. With identity attached, staff
    answer on the member's registered details. With neither, the reply says so instead of promising a
    contact that cannot be made.
    """
    if contact:
        en = ("Ticket %s created. Our team will reply to the contact details you gave with this "
              "ticket." % tid)
        te = ("Ticket %s తయారైంది. ఈ ticket తో మీరు ఇచ్చిన contact కి మా team reply ఇస్తుంది." % tid)
    elif signed_in and reachable:
        en = ("Ticket %s created. Our team will contact you on the phone or email registered on your "
              "profile." % tid)
        te = ("Ticket %s తయారైంది. మీ profile లో నమోదు చేసిన phone లేదా email కి మా team మిమ్మల్ని "
              "సంప్రదిస్తుంది." % tid)
    elif signed_in:
        en = ("Ticket %s created. Keep this number: it is how our team finds your complaint. There is no "
              "phone or email on your profile, so we cannot reply to you about it." % tid)
        te = ("Ticket %s తయారైంది. ఈ నంబర్ ఉంచుకోండి: మా team మీ ఫిర్యాదును ఇదే నంబర్ తో కనుగొంటుంది. "
              "మీ profile లో phone లేదా email లేదు, కాబట్టి మేము మీకు reply ఇవ్వలేము." % tid)
    else:
        # A locked-out member is the person most likely to read this line, so it must
        # not tell them to sign in: that is the one thing they cannot do.
        en = ("Ticket %s created. Keep this number: it is how our team finds your complaint. You are not "
              "signed in and no contact was given, so we cannot reply to you. Give a phone number or "
              "email with the complaint, or send this number with a contact later, and we can answer." % tid)
        te = ("Ticket %s తయారైంది. ఈ నంబర్ ఉంచుకోండి: మా team మీ ఫిర్యాదును ఇదే నంబర్ తో కనుగొంటుంది. "
              "మీరు sign in చేయలేదు, contact ఇవ్వలేదు, కాబట్టి మేము reply ఇవ్వలేము. ఫిర్యాదుతో phone లేదా "
              "email ఇవ్వండి, లేదా తర్వాత ఈ నంబర్ తో పాటు contact పంపండి, అప్పుడు మేము సమాధానం ఇవ్వగలం." % tid)
    return {"success": True, "ticket_id": tid, "signed_in": bool(signed_in), "reachable": bool(reachable),
            "contact_given": bool(contact), "message": {"en": en, "te": te}}


_NOSTORE_PREFIXES = ("/api/control/support-bot", "/api/admin/support-bot")


def _nostore_dep(request: Request, response: Response) -> None:
    """Router-wide: every staff support-bot route (GET and POST) answers with no-store."""
    # Only staff routes; /api/support-bot/* (public) never matches these prefixes in practice, but the
    # check keeps the intent explicit if a public route is ever added under the same router.
    if request.url.path.startswith(_NOSTORE_PREFIXES):
        response.headers["Cache-Control"] = "no-store"


# NOTE: FastAPI discards a header set by a dependency when the handler raises HTTPException, so the guard
# denial and the post-auth 404 below set no-store on the exception itself. Do not "simplify" those away.
def _guarded(guard, request, mutating: bool) -> None:
    """Run the control guard; its 401/403 also ships no-store so a proxy cannot cache a denial."""
    try:
        guard(request, mutating=mutating)
    except HTTPException as exc:
        exc.headers = {**(exc.headers or {}), "Cache-Control": "no-store"}  # replaces any guard value on purpose
        raise


def _audit(action: str, request, **meta) -> None:
    try:
        import control_auth
        control_auth.audit(action, "support_bot_admin", request, **meta)
    except Exception:
        pass


def build_support_bot_router(ctx: Dict[str, Callable[..., Any] | Any]) -> APIRouter:
    router = APIRouter(tags=["support-bot"], dependencies=[Depends(_nostore_dep)])
    require_admin = ctx["require_admin"]
    control_guard = ctx["control_owner_session_guard"]   # owner session cookie; writes also need the CSRF header
    member_lookup = ctx.get("find_user")                 # tsap_id -> member record, for the reachable flag

    def _need_enabled():
        if not enabled():
            raise HTTPException(404, "Not found")

    @router.get("/api/support-bot/config")
    def api_bot_config():
        on = enabled()
        return {"success": True, "enabled": on, "support_email": KB.SUPPORT_EMAIL if on else "",
                "chips": ["register", "plans", "referral", "safety", "human"] if on else []}

    @router.post("/api/support-bot/chat")
    def api_bot_chat(payload: dict, request: Request = None):
        _need_enabled()
        sid = _session(payload)
        msg = payload.get("message")
        if not isinstance(msg, str) or not msg.strip():
            raise HTTPException(400, "message required")
        if len(msg) > 2000:
            raise HTTPException(400, "message too long")
        ip = client_ip(request) if request is not None else "-"
        ip_over, sid_over = _hit("chat:" + ip, CHAT_PER_MIN, 60), _hit("chats:" + sid, CHAT_PER_MIN, 60)
        if ip_over or sid_over:
            raise HTTPException(429, "Too many messages, please wait a minute")
        # Charged only for requests that passed the per-IP and per-session checks, so one client's
        # rejected requests cannot drain the global budget.
        if _hit("chatglobal", CHAT_GLOBAL_PER_MIN, 60):
            raise HTTPException(429, "Too many messages, please wait a minute")
        ans = BOT.answer(msg)
        saved, mid = STORE.log_turn(sid, ans)
        out = {"success": True, "message_id": mid, "type": ans["type"], "lang": ans["lang"], "handoff": ans["handoff"],
               "confidence": ans["confidence"], "cards": ans["cards"]}
        if ans.get("text"):
            out["text"] = ans["text"]
        if ans.get("stale_note"):
            out["stale_note"] = ans["stale_note"]
        if ans["type"] == "pii_warning":
            out["masked"] = ans["redacted"]
        return out

    @router.post("/api/support-bot/feedback")
    def api_bot_feedback(payload: dict, request: Request = None):
        _need_enabled()
        sid = _session(payload)
        value = "down" if payload.get("value") == "down" else "up"
        ok = STORE.feedback(sid, str(payload.get("message_id") or "")[:40], value, bool(payload.get("wrong_answer")))
        return {"success": ok}

    @router.post("/api/support-bot/delete")
    def api_bot_delete(payload: dict, request: Request = None):
        _need_enabled()
        removed, saved = STORE.delete_session(_session(payload))
        if not saved:
            raise HTTPException(503, "Could not delete right now, please try again")
        return {"success": True, "removed": removed}

    @router.post("/api/support-bot/escalate")
    def api_bot_escalate(payload: dict, request: Request = None):
        _need_enabled()
        sid = _session(payload)
        honeypot = bool(str(payload.get("website") or ""))   # real users never fill this
        ip = client_ip(request) if request is not None else "-"
        if not STORE.session_turns(sid):
            raise HTTPException(400, "Please ask your question in the chat first")
        if _hit("esc:" + ip, ESCALATE_PER_HOUR_PER_IP, 3600):
            raise HTTPException(429, "Too many requests, please try later")
        topic = str(payload.get("topic") or "other").lower()
        topic = topic if topic in TOPICS else "other"
        note, _ = BOT.redact(str(payload.get("note") or "")[:500])
        contact = _clean_contact(payload.get("contact"))
        # Identity comes from the credential on the request, never from the body: a caller cannot name
        # someone else as the ticket's owner. No token means an anonymous ticket with no route back.
        who = token_from_request(request) or {}
        tsap_id = str(who.get("tsap_id") or "")[:40]
        member = member_lookup(tsap_id) if (member_lookup and tsap_id) else None
        reachable = bool(member and (str(member.get("phone") or "").strip() or str(member.get("email") or "").strip()))
        if honeypot:     # same shape and delay profile as a real ticket, nothing stored or mailed
            fake = "SB-%s-%s" % (time.strftime("%y%m%d", time.gmtime()), secrets.token_hex(4).upper())
            return _ticket_reply(fake, bool(tsap_id), reachable, contact)
        ok, ticket, err = STORE.create_ticket(sid, topic, note, tsap_id=tsap_id, reachable=reachable,
                                             contact=contact)
        if not ok:
            if err == "rate_limited":
                raise HTTPException(429, "Too many requests, please try later")
            if err == "empty_ticket":
                raise HTTPException(400, "Please type your question in the chat first")
            raise HTTPException(503, "Could not create the ticket. Please try again.")
        # Staff surface: the ticket is in the store the control panel reads, so staff have it the moment
        # it is saved. Mail is an extra, sent only to an address configured for it, and the record below
        # says provider acceptance, never delivery. Nothing here writes "a person was told".
        site = os.getenv("SITE_URL", "https://manavivaha.in").rstrip("/")
        to = os.getenv(STAFF_EMAIL_ENV, "").strip()
        accepted, detail = False, "no_staff_address"
        if to:
            slot = STORE.mail_reserve()      # global hourly/daily cap: a flood cannot fill the staff inbox
            if slot:
                res = email_channel.send_email(
                    to, "Support chat ticket %s (%s)" % (ticket["id"], topic),
                    "A support chat ticket was created.\nTicket: %s\nTopic: %s\nOpen it in the control panel: %s/control\n" % (ticket["id"], topic, site))
                accepted = bool(res.get("ok"))
                detail = str(res.get("detail") or "")
                if not accepted:
                    STORE.refund_mail(slot)   # give back exactly this send's slot
            else:
                detail = "capped"
        STORE.mark_email_sent(ticket["id"], accepted, to if accepted else "", detail)
        return _ticket_reply(ticket["id"], bool(tsap_id), reachable, contact)

    # ------------------------------------------------------------------ admin
    @router.get("/api/admin/support-bot/overview")
    def api_admin_bot_overview(request: Request = None):
        require_admin(request, staff_ok=False)
        return {"success": True, "enabled_env": os.environ.get(ENABLED_ENV, "").strip() == "1", **STORE.overview()}

    @router.get("/api/admin/support-bot/ticket/{ticket_id}")
    def api_admin_bot_ticket(ticket_id: str, request: Request = None):
        require_admin(request, staff_ok=False)
        t = STORE.get_ticket(ticket_id[:40])
        if not t:
            raise HTTPException(404, "Ticket not found", headers={"Cache-Control": "no-store"})
        return {"success": True, "ticket": t}

    @router.post("/api/admin/support-bot/kill")
    def api_admin_bot_kill(payload: dict, request: Request = None):
        require_admin(request, staff_ok=False)
        ok = STORE.set_killed(bool(payload.get("killed")))
        _audit("support_bot_kill", request, killed=STORE.is_killed(), via="admin")
        return {"success": ok, "killed": STORE.is_killed()}

    @router.post("/api/admin/support-bot/ticket/{ticket_id}/status")
    def api_admin_bot_ticket_status(ticket_id: str, payload: dict, request: Request = None):
        require_admin(request, staff_ok=False)
        ok = STORE.set_ticket_status(ticket_id[:40], str(payload.get("status") or ""))
        _audit("support_bot_ticket_status", request, ticket=ticket_id[:40], status=str(payload.get("status") or "")[:20], via="admin")
        return {"success": ok}

    # ------------------------------------------------------------------ /control (owner session cookie + CSRF)
    @router.get("/api/control/support-bot/overview")
    def api_control_bot_overview(request: Request):
        _guarded(control_guard, request, False)
        return {"success": True, "enabled_env": os.environ.get(ENABLED_ENV, "").strip() == "1", **STORE.overview()}

    @router.get("/api/control/support-bot/ticket/{ticket_id}")
    def api_control_bot_ticket(ticket_id: str, request: Request):
        _guarded(control_guard, request, False)
        t = STORE.get_ticket(ticket_id[:40])
        if not t:
            raise HTTPException(404, "Ticket not found", headers={"Cache-Control": "no-store"})
        return {"success": True, "ticket": t}

    @router.post("/api/control/support-bot/kill")
    def api_control_bot_kill(payload: dict, request: Request):
        _guarded(control_guard, request, True)
        ok = STORE.set_killed(bool(payload.get("killed")))
        _audit("support_bot_kill", request, killed=STORE.is_killed(), via="control")
        return {"success": ok, "killed": STORE.is_killed()}

    @router.post("/api/control/support-bot/ticket/{ticket_id}/status")
    def api_control_bot_ticket_status(ticket_id: str, payload: dict, request: Request):
        _guarded(control_guard, request, True)
        ok = STORE.set_ticket_status(ticket_id[:40], str(payload.get("status") or ""))
        _audit("support_bot_ticket_status", request, ticket=ticket_id[:40], status=str(payload.get("status") or "")[:20], via="control")
        return {"success": ok}

    return router
