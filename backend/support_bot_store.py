"""
SUPPORT BOT STORE: redacted 7-day chat log, feedback, escalation tickets, kill switch.

Stores only redacted text (see support_bot.redact). No IP and no profile data: a
ticket carries the signed-in member's tsap_id when the caller presented a valid
token, plus a boolean saying whether staff have a phone or email on file to
answer on. The panel looks the member up by tsap_id, so the profile's phone and
email are never copied into this file. The one contact value this file can hold
is the reply address a visitor chooses to type into the escalation form, kept
only to answer that ticket and purged with it after TICKET_RETENTION_DAYS.
Session ids are salted hashes. Chat text is purged after CHAT_RETENTION_DAYS;
only aggregate counters survive (kept 12 months). Tickets keep the redacted
turns of their session; they are staff-visible only.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import unicodedata
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import atomic_store

CHAT_RETENTION_DAYS = 7
AGG_RETENTION_DAYS = 365
TURNS_PER_TICKET = 12
MAX_TICKETS = 500
TICKET_RETENTION_DAYS = 90
MAIL_PER_HOUR = 6
MAIL_PER_DAY = 20
TICKET_MIN_CHARS = 10   # a ticket has to carry something to act on, not a name
TICKET_MIN_WORDS = 2
MAX_ROWS = 20000
_LOCK = threading.Lock()
_STATE: Optional[Dict[str, Any]] = None
_PATH: Optional[str] = None


def _path() -> str:
    explicit = os.getenv("MANA_VIVAHA_SUPPORT_BOT_FILE", "").strip()
    if explicit:
        return os.path.abspath(explicit)
    state_dir = os.getenv("MANA_VIVAHA_STATE_DIR", "").strip()
    base = state_dir or os.path.dirname(os.path.abspath(__file__))
    return os.path.abspath(os.path.join(base, "support_bot_state.json"))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: Optional[datetime] = None) -> str:
    return (dt or _now()).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fresh() -> Dict[str, Any]:
    return {"version": 1, "salt": secrets.token_hex(16), "killed": False, "chats": [], "tickets": [], "daily": {}, "mail": []}


def _prune_backups(p: str, keep: int = 3) -> None:
    import glob
    for f in sorted(glob.glob(p + ".corrupt-*"))[:-keep]:
        try:
            os.remove(f)
        except Exception:
            pass


def _shape_ok(d: Any) -> bool:
    """Valid JSON is not enough: every container, counter and row field the code indexes must have its
    expected type. salt and version are checked only when present: an older file without them is valid
    and is filled from _fresh(), never treated as corrupt (that would silently rotate the salt)."""
    if not isinstance(d, dict):
        return False
    for k, kind in (("chats", list), ("tickets", list), ("mail", list), ("daily", dict)):
        if k in d and not isinstance(d[k], kind):
            return False
    if "killed" in d and not isinstance(d["killed"], bool):
        return False
    if "salt" in d and not (isinstance(d["salt"], str) and d["salt"]):
        return False
    if "version" in d and (not isinstance(d["version"], int) or isinstance(d["version"], bool)):
        return False
    if not all(isinstance(m, str) for m in d.get("mail", [])):
        return False
    for day in d.get("daily", {}).values():
        if not isinstance(day, dict) or not all(isinstance(v, int) and not isinstance(v, bool) for v in day.values()):
            return False
    for c in d.get("chats", []):
        if not isinstance(c, dict):
            return False
        if not all(isinstance(c.get(k), str) for k in ("id", "sid", "q", "at")):
            return False
        if not isinstance(c.get("cards"), list) or not all(isinstance(x, str) for x in c["cards"]):
            return False
        if any(k in c and c[k] is not None and not isinstance(c[k], str) for k in ("type", "reason", "fb", "lang")):
            return False
        if any(k in c and not isinstance(c[k], bool) for k in ("handoff", "wrong")):
            return False
        if "kinds" in c and not isinstance(c["kinds"], list):
            return False
    for t in d.get("tickets", []):
        if not isinstance(t, dict) or not all(isinstance(t.get(k), str) for k in ("id", "sid", "at", "topic", "status")):
            return False
        # notified is the pre-identity email flag; staff_visible is the panel record. A file with
        # either, both or neither is valid: an older ticket keeps its own field and is never rewritten.
        for k in ("notified", "staff_visible", "email_accepted", "reachable"):
            if k in t and not isinstance(t[k], bool):
                return False
        if any(k in t and not isinstance(t[k], str) for k in ("tsap_id", "email_to", "email_detail", "contact")):
            return False
        if "turns" in t and (not isinstance(t["turns"], list) or not all(isinstance(x, dict) for x in t["turns"])):
            return False
        if "note" in t and not isinstance(t["note"], str):
            return False
    return True


def _load() -> Dict[str, Any]:
    global _STATE, _PATH
    p = _path()
    if _STATE is not None and _PATH == p:
        return _STATE
    st = _fresh()
    if os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8") as fh:
                loaded = json.load(fh)
            if not _shape_ok(loaded):
                raise ValueError("wrong shape")   # valid JSON of the wrong shape is corrupt too
            st.update({k: loaded[k] for k in st if k in loaded})
            # A saltless legacy file gets its generated salt in memory only. It reaches disk with the next
            # _save(), which runs under _LOCK and writes the current state, so no read path writes the file.
        except Exception:
            # Corrupt file: keep a backup, fail closed (bot off), never rotate the salt silently.
            try:
                os.replace(p, "%s.corrupt-%d" % (p, int(time.time())))
            except Exception:
                pass
            st["killed"] = True
            st["corrupt_recovered"] = True
            try:       # persist the closed state now so a restart cannot silently re-enable the bot
                atomic_store.atomic_write_bytes(p, json.dumps(st, ensure_ascii=False).encode("utf-8"))
            except Exception:
                pass
            _prune_backups(p)
    _STATE, _PATH = st, p
    return st


def _save(st: Dict[str, Any]) -> bool:
    try:
        atomic_store.atomic_write_bytes(_path(), json.dumps(st, ensure_ascii=False).encode("utf-8"))
        return True
    except Exception:
        return False


def reset_for_tests() -> None:
    global _STATE, _PATH
    with _LOCK:
        _STATE, _PATH = None, None


def session_hash(session_id: str) -> str:
    st = _load()
    return hmac.new(st["salt"].encode(), str(session_id or "")[:80].encode(), hashlib.sha256).hexdigest()[:20]


def _purge(st: Dict[str, Any]) -> None:
    cutoff = _iso(_now() - timedelta(days=CHAT_RETENTION_DAYS))
    st["chats"] = [c for c in st["chats"] if c["at"] >= cutoff][-MAX_ROWS:]
    tcut = _iso(_now() - timedelta(days=TICKET_RETENTION_DAYS))
    st["tickets"] = [t for t in st["tickets"] if t.get("at", "") >= tcut][-MAX_TICKETS:]
    st["mail"] = [m for m in st.get("mail", []) if m >= _iso(_now() - timedelta(days=1))]
    dcut = (_now() - timedelta(days=AGG_RETENTION_DAYS)).strftime("%Y-%m-%d")
    st["daily"] = {d: v for d, v in st["daily"].items() if d >= dcut}


def _bump(st: Dict[str, Any], **inc: int) -> None:
    day = _now().strftime("%Y-%m-%d")
    row = st["daily"].setdefault(day, {})
    for k, v in inc.items():
        row[k] = row.get(k, 0) + v


# ------------------------------------------------------------------ switches
def is_killed() -> bool:
    with _LOCK:
        return bool(_load()["killed"])


def set_killed(value: bool) -> bool:
    with _LOCK:
        st = _load()
        old = st["killed"]
        st["killed"] = bool(value)
        if not _save(st):
            st["killed"] = old
            return False
        return True


# ------------------------------------------------------------------ chat log
def log_turn(session_id: str, ans: Dict[str, Any]) -> Tuple[bool, str]:
    """Store one redacted turn. Returns (saved, message_id). A failed save never blocks the answer."""
    mid = "m_" + secrets.token_hex(6)
    row = {
        "id": mid, "at": _iso(), "sid": session_hash(session_id), "lang": ans.get("lang"),
        "q": ans.get("redacted", ""), "type": ans.get("type"), "reason": ans.get("reason"),
        "cards": [c["id"] for c in ans.get("cards", [])], "conf": ans.get("confidence"),
        "handoff": bool(ans.get("handoff")), "fb": None, "wrong": False, "kinds": ans.get("kinds", []),
    }
    with _LOCK:
        st = _load()
        st["chats"].append(row)
        _bump(st, turns=1, **{"t_" + str(ans.get("type")): 1})
        _purge(st)
        ok = _save(st)
    return ok, mid


def session_turns(session_id: str) -> List[Dict[str, Any]]:
    sid = session_hash(session_id)
    with _LOCK:
        return [dict(c) for c in _load()["chats"] if c["sid"] == sid]


def feedback(session_id: str, message_id: str, value: str, wrong: bool) -> bool:
    sid = session_hash(session_id)
    with _LOCK:
        st = _load()
        for c in st["chats"]:
            if c["id"] == message_id and c["sid"] == sid:
                c["fb"] = "down" if value == "down" else "up"
                c["wrong"] = bool(wrong)
                _bump(st, **{"fb_" + c["fb"]: 1, **({"wrong_answer": 1} if wrong else {})})
                return _save(st)
    return False


def delete_session(session_id: str) -> Tuple[int, bool]:
    sid = session_hash(session_id)
    with _LOCK:
        st = _load()
        keep = [c for c in st["chats"] if c["sid"] != sid]
        removed = len(st["chats"]) - len(keep)
        to_scrub = [t for t in st["tickets"] if t.get("sid") == sid and (t.get("turns") or t.get("note"))]
        if not removed and not to_scrub:
            return 0, True       # nothing to delete: no copy, no write, no long lock hold
        old_chats = st["chats"]                                   # the old list object is not mutated below
        old_tickets = [(t, t.get("turns"), t.get("note")) for t in to_scrub]
        st["chats"] = keep
        for t in to_scrub:
            t["turns"], t["note"] = [], ""
        if not _save(st):
            # Same rule as set_killed and create_ticket: a failed save must not leave memory ahead
            # of disk, or a retry would report a false success.
            st["chats"] = old_chats
            for t, turns, note in old_tickets:
                t["turns"], t["note"] = turns, note
            return 0, False
        return removed, True


# ------------------------------------------------------------------ tickets
def _wordish(text: str) -> int:
    """Words that carry something: at least one letter, mark or digit.

    Telugu vowel signs are Mn/Mc, so a word is counted by any L/M/N character in it. str.isalnum()
    is False for a bare combining sign, which would drop a Telugu word to nothing.
    """
    n = 0
    for w in str(text or "").split():
        if any(unicodedata.category(ch)[0] in ("L", "M", "N") for ch in w):
            n += 1
    return n


def ticket_substance(note: str, turns: List[Dict[str, Any]]) -> str:
    """The text a ticket actually carries: its note plus its most recent chat turn.

    Returns "" when there is something to act on, else the error the caller reports. A single word
    ("Karth") is not a question, however the topic is set.
    """
    last = ""
    for t in reversed(list(turns or [])):
        if isinstance(t, dict) and str(t.get("q") or "").strip():
            last = str(t.get("q"))
            break
    text = " ".join(x for x in (str(note or "").strip(), last.strip()) if x)
    if len(text.strip()) < TICKET_MIN_CHARS or _wordish(text) < TICKET_MIN_WORDS:
        return "empty_ticket"
    return ""


def create_ticket(session_id: str, topic: str, note: str, now_ts: Optional[float] = None,
                  tsap_id: str = "", reachable: bool = False,
                  contact: str = "") -> Tuple[bool, Dict[str, Any], str]:
    """Create an escalation ticket. Limit: 2 per session per hour. Returns (ok, ticket, error).

    The ticket carries the signed-in member's tsap_id when the caller presented a valid token, and a
    reachable flag saying whether staff have a phone or email on file to answer on. Neither profile
    value is copied here: the panel resolves the member by tsap_id. contact is the reply address the
    visitor chose to type in, which is the only way back to a ticket raised while signed out.
    """
    sid = session_hash(session_id)
    cutoff = _iso(_now() - timedelta(hours=1))
    with _LOCK:
        st = _load()
        recent = [t for t in st["tickets"] if t["sid"] == sid and t["at"] >= cutoff]
        if len(recent) >= 2:
            return False, {}, "rate_limited"
        turns = [{"q": c["q"], "type": c["type"], "cards": c["cards"], "at": c["at"]}
                 for c in st["chats"] if c["sid"] == sid][-TURNS_PER_TICKET:]
        reason = ticket_substance(note, turns)
        if reason:
            return False, {}, reason
        t = {"id": "SB-%s-%s" % (_now().strftime("%y%m%d"), secrets.token_hex(4).upper()), "at": _iso(), "sid": sid,
             "topic": topic, "note": note, "status": "open", "turns": turns,
             "staff_visible": True,        # this file is what the control panel lists, so the row is on a staff surface
             "tsap_id": str(tsap_id or "")[:40], "reachable": bool(reachable),
             "contact": str(contact or "")[:120],
             "email_accepted": False, "email_to": "", "email_detail": ""}
        st["tickets"].append(t)
        _purge(st)
        _bump(st, escalations=1)
        if not _save(st):
            st["tickets"].remove(t)
            return False, {}, "save_failed"
        return True, dict(t), ""


def mail_reserve() -> Optional[str]:
    """Global cap on staff notification mail, independent of caller-supplied ids.
    Records the send and returns its slot id, or None when over the cap or the slot cannot be saved."""
    with _LOCK:
        st = _load()
        now = _now()
        hcut, dcut = _iso(now - timedelta(hours=1)), _iso(now - timedelta(days=1))
        sent = [m for m in st.setdefault("mail", []) if m >= dcut]
        if len(sent) >= MAIL_PER_DAY or len([m for m in sent if m >= hcut]) >= MAIL_PER_HOUR:
            st["mail"] = sent
            return None
        slot = "%s~%s" % (_iso(now), secrets.token_hex(3))   # unique id, still sorts by time
        sent.append(slot)
        st["mail"] = sent
        if not _save(st):
            st["mail"] = sent[:-1]
            return None       # cannot record the send: fail closed rather than lose the cap
        return slot


def refund_mail(slot: Optional[str]) -> bool:
    """Give back one slot after a failed send. Only a slot that mail_reserve() handed out can be refunded."""
    if not slot:
        return False
    with _LOCK:
        st = _load()
        mail = st.get("mail", [])
        if slot not in mail:
            return False
        before = list(mail)
        mail.remove(slot)
        if not _save(st):
            st["mail"] = before      # disk still holds the slot, so memory must too
            return False
        return True


def mark_email_sent(ticket_id: str, accepted: bool, to: str = "", detail: str = "") -> bool:
    """Record what a staff mail attempt got: provider acceptance, never delivery.

    A ticket is staff-visible because it is in this store, which the control panel reads. This field
    only says whether the mail provider took the message, and to which address, so nothing here reads
    as "a person was told" when the address is one that bounces.
    """
    with _LOCK:
        st = _load()
        for t in st["tickets"]:
            if t["id"] == ticket_id:
                t["email_accepted"] = bool(accepted)
                t["email_to"] = str(to or "")[:120]
                t["email_detail"] = str(detail or "")[:40]
                return _save(st)
    return False


def add_reply(ticket_id: str, text: str, responder: str = "") -> bool:
    """Record a staff reply on a ticket. Recording and sending are separate on purpose.

    The reply is on the ticket whether or not anything can be sent, so a staff member's words are
    never lost; whether a member was actually reachable is recorded by mark_reply_sent, and the
    admin screen reads both. Nothing here claims delivery.
    """
    body = str(text or "").strip()[:2000]
    if not body:
        return False
    with _LOCK:
        st = _load()
        for t in st["tickets"]:
            if t["id"] == ticket_id:
                t.setdefault("replies", []).append({
                    "at": _iso(), "author": str(responder or "staff")[:60], "text": body,
                })
                if t.get("status") == "open":
                    t["status"] = "in_progress"
                return _save(st)
    return False


def mark_reply_sent(ticket_id: str, accepted: bool, to: str = "", detail: str = "") -> bool:
    """Record what the member-side send got: provider acceptance, never delivery.

    Same rule as mark_email_sent: the field says the provider took the message and to which
    address, so a bounce is not written down as "the member was told".
    """
    with _LOCK:
        st = _load()
        for t in st["tickets"]:
            if t["id"] == ticket_id:
                t["reply_accepted"] = bool(accepted)
                t["reply_to"] = str(to or "")[:120]
                t["reply_detail"] = str(detail or "")[:120]
                t["reply_at"] = _iso()
                return _save(st)
    return False


def set_ticket_status(ticket_id: str, status: str) -> bool:
    if status not in ("open", "in_progress", "closed"):
        return False
    with _LOCK:
        st = _load()
        for t in st["tickets"]:
            if t["id"] == ticket_id:
                t["status"] = status
                return _save(st)
    return False


# ------------------------------------------------------------------ admin views
def overview(limit: int = 50) -> Dict[str, Any]:
    limit = max(1, min(int(limit), 50))
    with _LOCK:
        st = _load()
        chats = list(st["chats"])
        unanswered: "OrderedDict[str, int]" = OrderedDict()
        off_topic = 0
        off_q: Dict[str, int] = {}
        for c in chats:
            if c.get("reason") == "off_topic":     # tagged, shown in the same ranked list
                off_topic += 1
                off_q[c["q"]] = off_q.get(c["q"], 0) + 1
            elif c.get("type") in ("unsure", "did_you_mean"):
                unanswered[c["q"]] = unanswered.get(c["q"], 0) + 1
        merged = [(q, n, False) for q, n in unanswered.items()] + [(q, n, True) for q, n in off_q.items()]
        merged.sort(key=lambda x: -x[1])      # one list by count: off-topic is tagged, never hidden
        top_unanswered = merged[:limit]
        down = [c for c in chats if c.get("fb") == "down" or c.get("wrong")][-limit:]
        # replies and the reply_* outcome are part of the row on purpose: a queue whose history
        # disappears on refresh is a queue staff stop trusting, and "answered" is exactly the
        # history they need. called_at/called_by are here for the same reason - a phone-only
        # ticket someone rang must not look like one nobody touched.
        tickets = [{k: t.get(k) for k in ("id", "at", "topic", "status", "notified", "staff_visible",
                                          "tsap_id", "reachable", "contact", "email_accepted", "email_to",
                                          "replies", "reply_accepted", "reply_to", "reply_detail", "reply_at",
                                          "called_at", "called_by")}
                   for t in st["tickets"][-limit:]]
        return {
            "killed": st["killed"], "retention_days": CHAT_RETENTION_DAYS,
            "turns_kept": len(chats), "off_topic_count": off_topic, "daily": dict(sorted(st["daily"].items())[-30:]),
            "top_unanswered": [({"q": q, "count": n, "off_topic": True} if off else {"q": q, "count": n}) for q, n, off in top_unanswered],
            "thumbs_down": [{"id": c["id"], "at": c["at"], "q": c["q"], "cards": c["cards"], "wrong": bool(c.get("wrong"))} for c in down],
            "tickets": tickets,
        }


def get_ticket(ticket_id: str) -> Optional[Dict[str, Any]]:
    with _LOCK:
        for t in _load()["tickets"]:
            if t["id"] == ticket_id:
                return json.loads(json.dumps(t))
    return None


def _member_view(t: Dict[str, Any]) -> Dict[str, Any]:
    """The field set a member may see for one ticket: their question and the answer to it.

    Used by the session read (tickets_for) and by the token read (ticket_by_token), so the two
    surfaces cannot drift apart - one definition of what a member is allowed to see.
    """
    return {
        "id": str(t.get("id") or ""),
        "at": str(t.get("at") or ""),
        "topic": str(t.get("topic") or ""),
        "status": str(t.get("status") or ""),
        "note": str(t.get("note") or ""),
        "replies": [{"at": str(r.get("at") or ""), "text": str(r.get("text") or "")}
                    for r in (t.get("replies") or [])],
    }


def tickets_for(tsap_id: str) -> List[Dict[str, Any]]:
    """Every ticket this member raised, newest first, in the shape a member may see.

    The caller has already proved the tsap_id - the router takes it from the session token and
    honours no other source - so this function does no identity work: it filters, and it returns
    the member's field set, not the operator's. Nothing here carries the contact a visitor typed,
    the session id, the chat turns, or anything about the staff-side send. A member may see their
    own question and the answer to it, and nothing else.
    """
    tid = str(tsap_id or "").strip().upper()
    if not tid:
        return []
    with _LOCK:
        st = _load()
        rows = [t for t in st["tickets"] if str(t.get("tsap_id") or "").strip().upper() == tid]
    return [_member_view(t) for t in sorted(rows, key=lambda x: str(x.get("at", "")), reverse=True)]


def _token_hash(token: str) -> str:
    """What the store keeps for a ticket token: a hash, never the token itself.

    Same rule as a password: a store read or a backup restore must not hand someone every live
    ticket. The prefix keeps this hash out of any other digest in the file.
    """
    return hashlib.sha256(("support-ticket-token:" + str(token or "")).encode("utf-8")).hexdigest()


def create_public_ticket(note: str, topic: str = "other", contact: str = "",
                         now_ts: Optional[float] = None) -> Tuple[bool, Dict[str, Any], str, str]:
    """A ticket from someone with no session at all. Returns (ok, ticket, token, error).

    The person who needs this is the one who cannot sign in: locked out, harassed and logged out,
    or erased and trying to reach a human. So there is no tsap_id, no session and no chat turn -
    only what they typed and, if they gave one, an address to answer on. The token is the only way
    back to the ticket, handed out once and stored as a hash.
    """
    text = str(note or "").strip()
    if len(text) < TICKET_MIN_CHARS or _wordish(text) < TICKET_MIN_WORDS:
        return False, {}, "", "too_short"
    body = text            # the router redacts before calling: same redactor the chat route uses
    token = secrets.token_urlsafe(32)
    now = _iso(_now())
    with _LOCK:
        st = _load()
        t = {"id": "SB-%s-%s" % (_now().strftime("%y%m%d"), secrets.token_hex(4).upper()),
             "at": now, "sid": "", "topic": str(topic or "other")[:20], "note": body,
             "status": "open", "turns": [], "staff_visible": True,
             "tsap_id": "", "reachable": False, "contact": str(contact or "")[:120],
             "source": "public", "token_hash": _token_hash(token), "token_at": now,
             "email_accepted": False, "email_to": "", "email_detail": ""}
        st["tickets"].append(t)
        _purge(st)
        _bump(st, escalations=1)
        if not _save(st):
            st["tickets"].remove(t)
            return False, {}, "", "save_failed"
        return True, dict(t), token, ""


def ticket_by_token(token: str) -> Optional[Dict[str, Any]]:
    """The one ticket this token opens, or None. A wrong token learns nothing.

    Compared in constant time against the stored hash, and the record is returned through the
    same member view the session read uses, so the token page cannot show more than /me does.
    """
    raw = str(token or "").strip()
    if len(raw) < 20:
        return None
    want = _token_hash(raw)
    with _LOCK:
        for t in _load()["tickets"]:
            stored = str(t.get("token_hash") or "")
            if stored and hmac.compare_digest(stored, want):
                return _member_view(t)
    return None


def mark_called(ticket_id: str, by: str = "") -> bool:
    """Record that a person rang this member.

    A ticket with no address has no channel, so a call is the only route that exists. Without
    this field the ticket of a member someone actually rang is indistinguishable from one nobody
    touched - which is the same "we cannot say whether a human acted" gap as a send that records
    provider acceptance instead of delivery.
    """
    with _LOCK:
        st = _load()
        for t in st["tickets"]:
            if t["id"] == ticket_id:
                t["called_at"] = _iso()
                t["called_by"] = str(by or "staff")[:60]
                return _save(st)
    return False
