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
from hardening import client_ip

ENABLED_ENV = "MANA_VIVAHA_SUPPORT_BOT_ENABLED"
CHAT_PER_MIN = 12
CHAT_GLOBAL_PER_MIN = 600   # floor under the per-IP buckets: thousands of distinct IPs cannot flush them for free
ESCALATE_PER_HOUR_PER_IP = 2
MAX_TRACKED = 5000
_RL: "OrderedDict[str, deque]" = OrderedDict()        # per-IP buckets
_RL_SID: "OrderedDict[str, deque]" = OrderedDict()    # per-session buckets: churning session ids can only evict these
_RL_LOCK = threading.Lock()
_SESSION_RE = re.compile(r"^[A-Za-z0-9_\-]{16,64}$")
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


def _ticket_reply(tid: str, notified: bool) -> dict:
    return {"success": True, "ticket_id": tid, "notified": notified,
            "mailto": "mailto:%s?subject=%s" % (KB.SUPPORT_EMAIL, tid),
            "message": {"en": "Ticket %s created. Write to %s quoting this ticket id and our team will reply." % (tid, KB.SUPPORT_EMAIL),
                        "te": "Ticket %s తయారైంది. ఈ ticket id తో %s కి email చేయండి, మా team reply ఇస్తుంది." % (tid, KB.SUPPORT_EMAIL)}}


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
        if honeypot:     # same shape and delay profile as a real ticket, nothing stored or mailed
            fake = "SB-%s-%s" % (time.strftime("%y%m%d", time.gmtime()), secrets.token_hex(4).upper())
            return _ticket_reply(fake, False)
        ok, ticket, err = STORE.create_ticket(sid, topic, note)
        if not ok:
            if err == "rate_limited":
                raise HTTPException(429, "Too many requests, please try later")
            raise HTTPException(503, "Could not create the ticket. Please email %s" % KB.SUPPORT_EMAIL)
        # Notification carries only the ticket id, topic and a staff link: no transcript, no contact.
        site = os.getenv("SITE_URL", "https://manavivaha.in").rstrip("/")
        sent = False
        slot = STORE.mail_reserve()      # global hourly/daily cap: a flood cannot fill the staff inbox
        if slot:
            res = email_channel.send_email(
                KB.SUPPORT_EMAIL, "Support chat ticket %s (%s)" % (ticket["id"], topic),
                "A support chat ticket was created.\nTicket: %s\nTopic: %s\nOpen it in the control panel: %s/control\n" % (ticket["id"], topic, site))
            sent = bool(res.get("ok"))
            if not sent:
                STORE.refund_mail(slot)   # give back exactly this send's slot
        STORE.mark_notified(ticket["id"], sent)
        return _ticket_reply(ticket["id"], sent)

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
