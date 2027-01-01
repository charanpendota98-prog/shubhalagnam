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
SUPPORT_REPLY_TO_ENV = "SUPPORT_REPLY_TO"  # no default: no monitored member mailbox exists yet
CHAT_PER_MIN = 12
CHAT_GLOBAL_PER_MIN = 600   # floor under the per-IP buckets: thousands of distinct IPs cannot flush them for free
ESCALATE_PER_HOUR_PER_IP = 2
PUBLIC_TICKET_PER_HOUR_PER_IP = 3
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


def _ticket_reply(tid: str, signed_in: bool, reachable: bool, contact: str,
                  reply_email: str = "") -> dict:
    """What the member is told, and where it points.

    The copy branches on ONE predicate, the address the reply would actually be sent to, so the
    sentence and the send cannot disagree: if this names an address, that is the address
    _send_ticket_reply uses. A phone number is not that address - nothing in this product sends
    SMS - so a phone-only ticket gets the no-email copy plus the next step, never a promise.

    Honesty and a next step, in that order: saying only that we cannot answer leaves the person
    at a dead end, and the copy this replaced at least told them what to do. So every no-email
    branch says what is true and then how to get an answer.
    """
    if reply_email:
        en = ("Ticket %s created. We will email our answer to %s." % (tid, reply_email))
        te = ("Ticket %s తయారైంది. మా team %s కి email లో answer పంపుతాం." % (tid, reply_email))
    elif signed_in:
        # A signed-in member's ticket carries their tsap_id, so the answer is in their account
        # whether or not any mail can leave: /me -> Support lists it. Saying only "we cannot send
        # you an answer" would now be false in the other direction.
        en = ("Ticket %s created. There is no email address on this ticket, so we cannot email you. "
              "Our answer will appear in your account under Support." % tid)
        te = ("Ticket %s తయారైంది. ఈ ticket కి email లేదు, కాబట్టి మేము email పంపలేము. "
              "మా answer మీ account లో చూడవచ్చు." % tid)
    else:
        en = ("Ticket %s created. There is no email address on this ticket, so we cannot send you an "
              "answer. Your question is recorded and our team can read it. Sign in with an email on "
              "your account and raise it again to get a reply." % tid)
        te = ("Ticket %s తయారైంది. ఈ ticket కి email లేదు, కాబట్టి మేము answer పంపలేము. మీ ప్రశ్న "
              "record అయింది, మా team చూడగలరు. Email ఉన్న account తో sign in చేసి, మళ్ళీ raise చేయండి." % tid)
    return {"success": True, "ticket_id": tid, "signed_in": bool(signed_in), "reachable": bool(reachable),
            "contact_given": bool(contact), "reply_email": reply_email,
            "message": {"en": en, "te": te}}


_NOSTORE_PREFIXES = ("/api/control/support-bot", "/api/admin/support-bot",
                     # a member's own tickets are per-session content, never a cacheable page
                     "/api/support-bot/my-tickets",
                     # a token in the path must never be cached or indexed
                     "/api/support-bot/public-ticket")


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


def _member_reply_address(ticket: Dict[str, Any], member_lookup=None) -> str:
    """Where a reply to this ticket can actually go, or "" when nowhere.

    A contact the visitor typed is the only route back to a ticket raised while signed out, so it
    wins when it is an email. A signed-in member's registered email is the second route. A phone
    number is NOT a route: nothing in this product sends SMS, so a phone-only ticket is recorded
    as undeliverable rather than quietly treated as sent.
    """
    contact = str((ticket or {}).get("contact") or "").strip()
    if contact and _EMAIL_RE.match(contact):
        return contact.lower()
    tid = str((ticket or {}).get("tsap_id") or "").strip().upper()
    if tid and member_lookup:
        try:
            member = member_lookup(tid)
        except Exception:
            member = None
        email = str((member or {}).get("email") or "").strip()
        if email and _EMAIL_RE.match(email):
            return email.lower()
    return ""


def _send_ticket_reply(ticket: Dict[str, Any], reply_text: str, member_lookup=None) -> Dict[str, Any]:
    """Send one reply to the member and record what the provider said. Never raises.

    Delivery is attempted on one condition - there is an address that can receive mail - and the
    result is written to the ticket either way, so the admin screen can say plainly that a reply
    was not delivered instead of leaving a staff member typing into a void.
    """
    to = _member_reply_address(ticket, member_lookup)
    if not to:
        STORE.mark_reply_sent(ticket.get("id", ""), False, "", "no_reachable_address")
        return {"delivered": False, "reason": "no_reachable_address", "to": ""}
    slot = STORE.mail_reserve()
    if not slot:
        STORE.mark_reply_sent(ticket.get("id", ""), False, to, "capped")
        return {"delivered": False, "reason": "capped", "to": to}
    site = os.getenv("SITE_URL", "https://manavivaha.in").rstrip("/")
    subject = "Reply to your support ticket %s" % ticket.get("id", "")
    body = _reply_body(ticket, reply_text, site)
    res = email_channel.send_email(to, subject, body, reply_to=_support_reply_to())
    accepted = bool(res.get("ok"))
    detail = str(res.get("detail") or "")
    if not accepted:
        STORE.refund_mail(slot)
    STORE.mark_reply_sent(ticket.get("id", ""), accepted, to if accepted else "", detail)
    return {"delivered": accepted, "reason": "" if accepted else (detail or "send_failed"),
            "to": to if accepted else ""}


def _support_reply_to() -> str:
    """The mailbox a member's answer would actually reach, or "" when there is none.

    Read at call time, not at import, because it is a configuration fact that changes: the day a
    monitored address exists, one env value turns the invitation back on. Empty is the honest
    default - the product has no mailbox anyone reads, so the mail must not ask for a reply.
    """
    return os.getenv(SUPPORT_REPLY_TO_ENV, "").strip()


def _reply_body(ticket: Dict[str, Any], reply_text: str, site: str) -> str:
    """What the member reads, containing only routes that exist.

    The old body ended "Ticket: <site>" (a label that promised the ticket and printed the home
    page) and "Reply to this email if you need anything else" while the message went out from
    noreply@ with no Reply-To - two instructions the member could not follow, in the one message
    they get after asking for help.

    So: the chat, which is the one route that exists for everybody and needs no login; the account
    page, which is where this reply already is, but only for a ticket that carries a member; and
    the email invitation only when SUPPORT_REPLY_TO names a mailbox, the same fact that puts the
    Reply-To header on the message. One predicate, so the sentence and the capability cannot
    disagree.
    """
    tid = str(ticket.get("id") or "")
    signed_in = bool(str(ticket.get("tsap_id") or "").strip())
    lines = [
        "A member of our team replied to your support ticket %s." % tid,
        "",
        reply_text.strip(),
        "",
        "Ticket %s." % tid,
    ]
    if signed_in:
        lines.append("Your answer is also in your account under Support: %s/me" % site)
        lines.append("మీ సమాధానం మీ account లో కూడా కనిపిస్తుంది: %s/me" % site)
    lines.append("If you need anything else, open the help chat on the site.")
    lines.append("ఇంకా సహాయం కోసం, హెల్ప్ chat తెరవండి.")
    if _support_reply_to():
        lines.append("You can reply to this email if you need anything else.")
    return "\n".join(lines) + "\n"


def build_support_bot_router(ctx: Dict[str, Callable[..., Any] | Any]) -> APIRouter:
    router = APIRouter(tags=["support-bot"], dependencies=[Depends(_nostore_dep)])
    require_admin = ctx["require_admin"]
    control_guard = ctx["control_owner_session_guard"]   # owner session cookie; writes also need the CSRF header
    member_lookup = ctx.get("find_user")                 # tsap_id -> member record, for the reachable flag

    def _need_enabled():
        if not enabled():
            raise HTTPException(404, "Not found")

    def _overview(limit: int = 50) -> Dict[str, Any]:
        """overview() plus the one fact the panel must not work out for itself.

        reply_email is _member_reply_address - the function _send_ticket_reply uses to choose its
        recipient - so the "this reply will not be delivered" warning and the send cannot disagree.
        The panel used to derive it from `reachable`, which is phone OR email while the send is
        email only, so the ordinary ticket here (signed-in member, phone on file, no email, nothing
        typed) carried no warning at all: staff typed, and only the result line said NOT delivered.
        """
        data = STORE.overview(limit)
        for t in data.get("tickets") or []:
            t["reply_email"] = _member_reply_address(t, member_lookup)
        return data

    @router.get("/api/support-bot/config")
    def api_bot_config():
        on = enabled()
        # No support mailbox is published (the old address hard-bounced on 20 December
        # 2026). The widget renders the ticket route instead of a mailto, so this stays
        # empty until a verified address exists.
        return {"success": True, "enabled": on, "support_email": "",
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
            return _ticket_reply(fake, bool(tsap_id), reachable, contact,
                                 _member_reply_address({"contact": contact, "tsap_id": tsap_id},
                                                       member_lookup))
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
        return _ticket_reply(ticket["id"], bool(tsap_id), reachable, contact,
                             _member_reply_address(ticket, member_lookup))

    # ------------------------------------------------------------------ the member's own view
    @router.get("/api/support-bot/my-tickets")
    def api_my_bot_tickets(request: Request):
        """The member's own help-chat tickets: their question, and the answer to it.

        Identity is the session token and only that. The path carries no tsap_id and no query
        parameter is read, so there is no key here for a caller to swap; the store filters on the
        tsap_id the token proves. A family or collaborator token is refused rather than filtered,
        because its tsap_id is the family scope and not a member's.

        Deliberately NOT behind enabled(): a ticket already raised has to stay readable when the
        bot is switched off or killed, which is exactly when a member goes looking for the answer.
        """
        who = token_from_request(request) or {}
        tid = str(who.get("tsap_id") or "").strip().upper()
        scope = str(who.get("scope") or "")
        if not tid or scope == "family" or tid.startswith("FAMILY:"):
            raise HTTPException(401, "Sign in to see your support requests",
                                headers={"Cache-Control": "no-store"})
        rows = STORE.tickets_for(tid)
        return {"success": True, "count": len(rows), "tickets": rows}

    # ------------------------------------------------------------------ no session at all
    def _public_copy(tid: str, status_path: str) -> Dict[str, str]:
        """What the person is told after filing, in both locales.

        The link is the point: it is the only way back to the ticket for someone who cannot sign
        in, so the sentence has to say that plainly and tell them to keep it to themselves.
        Telugu reuses only words already in the product; the keep-it-private half is English for
        now and belongs in the native copy pass with the rest.
        """
        site = os.getenv("SITE_URL", "https://manavivaha.in").rstrip("/")
        link = site + status_path
        return {
            "en": ("Ticket %s raised. Our team can read it, and our answer will appear here: %s "
                   "Keep this link to yourself - anyone who has it can read this ticket." % (tid, link)),
            "te": ("Ticket %s తయారైంది. మా team చూడగలరు. మా answer ఇక్కడ కనిపిస్తుంది: %s" % (tid, link)),
            "status_path": status_path,
            "status_url": link,
        }

    @router.post("/api/support-bot/public-ticket")
    def api_public_ticket(payload: dict, request: Request = None):
        """Raise a ticket with no session at all.

        This is the route for the person the product had no way to serve: locked out, logged out
        and harassed, or erased and trying to reach a human. No token, no profile id, no chat turn
        - just what they typed and, if they gave one, an address to answer on.

        Abuse is bounded by what already exists rather than a new service: the per-IP sliding
        window, the honeypot field that stores nothing, and the store's own retention. An
        unauthenticated ticket can never trigger an account action - it creates a request a human
        reads, and the human verifies identity before doing anything.
        """
        d = payload or {}
        ip = client_ip(request) if request is not None else "-"
        if str(d.get("website") or ""):        # honeypot: real people never fill this
            fake = "SB-%s-%s" % (time.strftime("%y%m%d", time.gmtime()), secrets.token_hex(4).upper())
            return {"success": True, "ticket_id": fake, "token": secrets.token_urlsafe(32),
                    "message": _public_copy(fake, "/support/ticket/" + "0" * 24)}
        if _hit("pub:" + ip, PUBLIC_TICKET_PER_HOUR_PER_IP, 3600):
            raise HTTPException(429, "Too many requests, please try later")
        note, _ = BOT.redact(str(d.get("note") or "")[:1000])
        contact = _clean_contact(d.get("contact"))
        topic = str(d.get("topic") or "other").lower()
        topic = topic if topic in TOPICS else "other"
        ok, ticket, token, err = STORE.create_public_ticket(note, topic=topic, contact=contact)
        if not ok:
            if err == "too_short":
                raise HTTPException(400, "Please write a little more so we can act on it")
            raise HTTPException(503, "Could not create the ticket. Please try again.")
        return {"success": True, "ticket_id": ticket["id"], "token": token,
                "message": _public_copy(ticket["id"], "/support/ticket/" + token)}

    @router.get("/api/support-bot/public-ticket/{token}")
    def api_public_ticket_read(token: str, response: Response):
        """The one ticket this token opens. Nothing else, ever.

        A wrong token gets 404 rather than 403, so a guess learns nothing about whether a ticket
        exists. The token is the only credential, so the response is not cacheable, not indexable
        and sends no referrer.
        """
        t = STORE.ticket_by_token(str(token or "")[:120])
        if not t:
            raise HTTPException(404, "Not found", headers={"Cache-Control": "no-store",
                                                            "X-Robots-Tag": "noindex, nofollow",
                                                            "Referrer-Policy": "no-referrer"})
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        response.headers["Referrer-Policy"] = "no-referrer"
        return {"success": True, "ticket": t}

    # ------------------------------------------------------------------ admin
    @router.get("/api/admin/support-bot/overview")
    def api_admin_bot_overview(request: Request = None):
        require_admin(request, staff_ok=False)
        return {"success": True, "enabled_env": os.environ.get(ENABLED_ENV, "").strip() == "1", **_overview()}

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

    @router.post("/api/admin/support-bot/ticket/{ticket_id}/reply")
    def api_admin_bot_ticket_reply(ticket_id: str, payload: dict, request: Request = None):
        role = require_admin(request, staff_ok=False)
        d = payload or {}
        tid = ticket_id[:40]
        ticket = STORE.get_ticket(tid)
        if not ticket:
            raise HTTPException(404, "Ticket not found")
        text = str(d.get("reply") or "").strip()[:2000]
        if not STORE.add_reply(tid, text, str(d.get("responder") or role or "staff")):
            raise HTTPException(400, "Reply text required")
        sent = _send_ticket_reply(ticket, text, member_lookup)
        _audit("support_bot_ticket_reply", request, ticket=tid,
               delivered=bool(sent.get("delivered")), reason=str(sent.get("reason") or "")[:40], via="admin")
        return {"success": True, "delivered": bool(sent.get("delivered")),
                "reason": sent.get("reason", ""), "to": sent.get("to", ""),
                "ticket": STORE.get_ticket(tid)}

    @router.post("/api/admin/support-bot/ticket/{ticket_id}/called")
    def api_admin_bot_ticket_called(ticket_id: str, payload: dict = None, request: Request = None):
        """A person rang this member. The only route that exists when the ticket has no address."""
        role = require_admin(request, staff_ok=False)
        tid = ticket_id[:40]
        ok = STORE.mark_called(tid, str((payload or {}).get("by") or role or "staff"))
        if not ok:
            raise HTTPException(404, "Ticket not found")
        _audit("support_bot_ticket_called", request, ticket=tid, via="admin")
        return {"success": True, "ticket": STORE.get_ticket(tid)}

    # ------------------------------------------------------------------ /control (owner session cookie + CSRF)
    @router.get("/api/control/support-bot/overview")
    def api_control_bot_overview(request: Request):
        _guarded(control_guard, request, False)
        return {"success": True, "enabled_env": os.environ.get(ENABLED_ENV, "").strip() == "1", **_overview()}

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

    @router.post("/api/control/support-bot/ticket/{ticket_id}/reply")
    def api_control_bot_ticket_reply(ticket_id: str, payload: dict, request: Request):
        _guarded(control_guard, request, True)
        d = payload or {}
        tid = ticket_id[:40]
        ticket = STORE.get_ticket(tid)
        if not ticket:
            raise HTTPException(404, "Ticket not found")
        text = str(d.get("reply") or "").strip()[:2000]
        if not STORE.add_reply(tid, text, str(d.get("responder") or "control")):
            raise HTTPException(400, "Reply text required")
        sent = _send_ticket_reply(ticket, text, member_lookup)
        _audit("support_bot_ticket_reply", request, ticket=tid,
               delivered=bool(sent.get("delivered")), reason=str(sent.get("reason") or "")[:40], via="control")
        return {"success": True, "delivered": bool(sent.get("delivered")),
                "reason": sent.get("reason", ""), "to": sent.get("to", ""),
                "ticket": STORE.get_ticket(tid)}

    @router.post("/api/control/support-bot/ticket/{ticket_id}/called")
    def api_control_bot_ticket_called(ticket_id: str, payload: dict, request: Request):
        """A person rang this member. The only route that exists when the ticket has no address."""
        _guarded(control_guard, request, True)
        tid = ticket_id[:40]
        ok = STORE.mark_called(tid, str((payload or {}).get("by") or "control"))
        if not ok:
            raise HTTPException(404, "Ticket not found")
        _audit("support_bot_ticket_called", request, ticket=tid, via="control")
        return {"success": True, "ticket": STORE.get_ticket(tid)}

    return router
