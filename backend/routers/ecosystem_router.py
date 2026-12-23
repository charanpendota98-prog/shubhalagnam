"""
Modular FastAPI router for Ecosystem 3.0 endpoints (extracted from backend/main.py
to keep main.py lean while preserving 100% route & payload compatibility).
"""
from __future__ import annotations

import os
import threading
import time
from collections import deque

from typing import Any, Callable, Dict
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

import ecosystem3 as ECOSYSTEM3
import moderation_sla
import safety
import topmatch
from hardening import client_ip

# A ceiling under the per-IP limit, so a flood from thousands of addresses cannot
# fill the complaint queue or the state file. Counted per process, like the support
# bot's global chat budget, because this backend runs one process by design.
PUBLIC_COMPLAINT_GLOBAL_PER_HOUR = 60
_PUBLIC_COMPLAINT_HITS: "deque[float]" = deque()
_PUBLIC_COMPLAINT_LOCK = threading.Lock()


def _complaint_ceiling_hit() -> bool:
    now = time.time()
    with _PUBLIC_COMPLAINT_LOCK:
        while _PUBLIC_COMPLAINT_HITS and _PUBLIC_COMPLAINT_HITS[0] < now - 3600:
            _PUBLIC_COMPLAINT_HITS.popleft()
        if len(_PUBLIC_COMPLAINT_HITS) >= PUBLIC_COMPLAINT_GLOBAL_PER_HOUR:
            return True
        _PUBLIC_COMPLAINT_HITS.append(now)
        return False


# Status lookups are public and cheap, but a reference is a guessable token, so
# the lookup gets its own per-address budget: enough for a person refreshing
# their own reference, far too few to walk the space.
PUBLIC_STATUS_PER_HOUR_PER_IP = 60
_PUBLIC_STATUS_HITS: "Dict[str, deque]" = {}
_PUBLIC_STATUS_LOCK = threading.Lock()


def _status_lookup_hit(ip: str) -> bool:
    now = time.time()
    key = str(ip or "-")
    with _PUBLIC_STATUS_LOCK:
        bucket = _PUBLIC_STATUS_HITS.setdefault(key, deque())
        while bucket and bucket[0] < now - 3600:
            bucket.popleft()
        if len(bucket) >= PUBLIC_STATUS_PER_HOUR_PER_IP:
            return True
        bucket.append(now)
        if len(_PUBLIC_STATUS_HITS) > 5000:
            _PUBLIC_STATUS_HITS.clear()
        return False


def reset_status_lookup_budget() -> None:
    """Test hook: the budget is process state."""
    with _PUBLIC_STATUS_LOCK:
        _PUBLIC_STATUS_HITS.clear()


def reset_complaint_ceiling() -> None:
    """Test hook: the ceiling is process state, and a suite must start from zero."""
    with _PUBLIC_COMPLAINT_LOCK:
        _PUBLIC_COMPLAINT_HITS.clear()


def build_ecosystem_router(ctx: Dict[str, Callable[..., Any] | Any]) -> APIRouter:
    router = APIRouter(tags=["ecosystem3"])

    clean = ctx["clean"]
    find_user = ctx["find_user"]
    require_owner = ctx["require_owner"]
    require_admin = ctx["require_admin"]
    is_admin = ctx["is_admin"]
    token_from_request = ctx["token_from_request"]
    persist_core_state = ctx["persist_core_state"]
    core_save_lock = ctx.get("core_save_lock", threading.RLock())

    def verification_recovery():
        if not os.path.exists(ECOSYSTEM3._review_journal_path()):
            return
        with core_save_lock:
            if not ECOSYSTEM3.recover_verification_review(get_state()["users"], persist_core_state):
                raise HTTPException(503, "Verification review recovery is pending. Reload before retrying.")
    log_consent = ctx["log_consent"]
    media_filename = ctx["media_filename"]
    is_approved_profile = ctx["is_approved_profile"]
    safe_user = ctx["safe_user"]
    vendor_is_active_listing = ctx["vendor_is_active_listing"]
    get_state = ctx["get_state"]

    def appeal_recovery():
        if not os.path.exists(ECOSYSTEM3._appeal_journal_path()):
            return
        with core_save_lock:
            if not ECOSYSTEM3.recover_appeal_resolution(get_state()["users"], persist_core_state):
                raise HTTPException(503, "Appeal resolution recovery is pending. Reload before retrying.")

    @router.get("/api/verification/{tsap_id}/badges")
    def api_member_badges(tsap_id: str, request: Request = None):
        """A member's verification badges: their own, and nobody else's.

        The badge set names what this member proved to staff - government ID, selfie,
        education, employment - and two of those (education, employment) are published
        on no other surface. This route answered any caller, signed in or not, with the
        whole set: an anonymous request for a tsap_id returned another member's
        verification record with a 200. There is no grant a member can give for their
        badges, so until there is one, the member and staff are the only readers, and
        everyone else gets the same 404 an unknown id gets so the answer cannot be used
        to learn that a member exists.
        """
        tid = clean(tsap_id, 40, "tsap_id").upper()
        ident = token_from_request(request)
        is_self = bool(ident and str(ident.get("tsap_id", "")).upper() == tid)
        if not is_self and not is_admin(request):
            # Decided before the member is looked up: an id that never existed, a pending
            # member and a real member all answer the same 404 to a caller who is neither
            # the member nor staff, so the refusal cannot be used to learn that someone
            # is there.
            raise HTTPException(404, "Profile not found")
        u = find_user(tid)
        if not u:
            raise HTTPException(404, "Profile not found")
        verification_recovery()
        data = ECOSYSTEM3.member_badges(u)
        return {"success": True, **data}

    @router.post("/api/verification/{tsap_id}/submit")
    def api_submit_verification_evidence(tsap_id: str, payload: dict, request: Request = None):
        tid = clean(tsap_id, 40, "tsap_id").upper()
        require_owner(request, tid)
        u = find_user(tid)
        if not u:
            raise HTTPException(404, "Profile not found")
        d = payload or {}
        summary = str(d.get("summary") or d.get("evidence_note") or "")
        doc_type = str(d.get("document_type") or d.get("badge_type") or "")
        verification_recovery()
        ok, msg, rec = ECOSYSTEM3.submit_verification_evidence(
            u,
            badge_type=str(d.get("badge_type", "")),
            summary=summary,
            document_type=doc_type,
        )
        if not ok:
            raise HTTPException(503 if msg.startswith("Verification submission could not be saved safely.") else 400, msg)
        return {
            "success": True,
            "status": msg,
            "record": rec,
            "message_en": "Submitted for manual staff review. Badges are granted only after verification.",
            "message_telugu": "✅ మాన్యువల్ రివ్యూ కోసం నమోదు అయింది — బృందం రివ్యూ చేసిన తర్వాతే బ్యాడ్జ్ వస్తుంది.",
        }

    @router.get("/api/admin/verification/queue")
    def api_admin_verification_queue(status: str = "pending", request: Request = None):
        require_admin(request, staff_ok=True)
        verification_recovery()
        norm = "pending" if status in ("pending", "pending_review") else status
        items = ECOSYSTEM3.list_verification_queue(norm)
        return {"success": True, "count": len(items), "items": items}

    @router.post("/api/admin/verification/{record_id}/review")
    def api_admin_verification_review(record_id: str, payload: dict, request: Request = None):
        role = require_admin(request, staff_ok=True)
        d = payload or {}
        st = get_state()
        with core_save_lock:
            ok, msg, rec = ECOSYSTEM3.review_verification_durable(
                record_id, str(d.get("decision", "")), str(d.get("reviewer") or role),
                str(d.get("rejection_reason") or d.get("reason") or ""), st["users"], persist_core_state,
            )
        if not ok:
            raise HTTPException(503 if msg.startswith(("Verification review could not", "Verification review recovery")) else 400, msg)
        return {"success": True, "decision": msg, "record": rec}

    @router.post("/api/safety/appeal")
    def api_submit_appeal(payload: dict, request: Request = None):
        d = payload or {}
        tid = clean(d.get("tsap_id", ""), 40, "tsap_id").upper()
        require_owner(request, tid)
        u = find_user(tid)
        if not u:
            raise HTTPException(404, "Profile not found")
        reason = str(d.get("reason") or d.get("statement") or "")
        ctx_note = str(d.get("context_note") or d.get("statement") or "")
        appeal_recovery()
        ok, msg, rec = ECOSYSTEM3.submit_appeal(u, reason, ctx_note)
        if not ok:
            raise HTTPException(503 if msg.startswith("Appeal could not be saved safely.") else 400, msg)
        return {
            "success": True,
            "kind": msg,
            "appeal": rec,
            "message_en": "Appeal recorded for human moderation review.",
            "message_telugu": "✅ మీ అప్పీల్ మాన్యువల్ రివ్యూ కోసం నమోదు అయింది.",
        }

    @router.get("/api/safety/appeals/{tsap_id}")
    def api_member_appeals(tsap_id: str, request: Request = None):
        """The member's own appeals, each with how long it has waited.

        The clock and the published window come from moderation_sla, so the member
        and the reviewer see the same arithmetic about the same wait.
        """
        tid = clean(tsap_id, 40, "tsap_id").upper()
        require_owner(request, tid)
        appeal_recovery()
        items = ECOSYSTEM3.list_member_appeals(tid)
        published = moderation_sla.sla()
        for item in items:
            open_now = str(item.get("status") or "open") == "open"
            item["wait"] = (moderation_sla.wait_clock(item.get("created_at"),
                                                     limit_hours=published["appeal_decision_days"] * 24)
                            if open_now else moderation_sla.wait_clock(
                                item.get("created_at"), now=moderation_sla.parse(item.get("resolved_at"))))
            item["decided"] = not open_now
            item["next_step_en"] = published["appeal_next_step_en"]
            item["next_step_telugu"] = published["appeal_next_step_telugu"]
        return {"success": True, "count": len(items), "items": items, "appeals": items,
                "sla": published}

    @router.get("/api/admin/appeals")
    def api_admin_appeals(status: str = "open", request: Request = None):
        require_admin(request, staff_ok=True)
        appeal_recovery()
        norm = "open" if status in ("open", "pending") else status
        items = ECOSYSTEM3.list_admin_appeals(norm)
        published = moderation_sla.sla()
        for item in items:
            open_now = str(item.get("status") or "open") == "open"
            item["wait"] = (moderation_sla.wait_clock(item.get("created_at"),
                                                     limit_hours=published["appeal_decision_days"] * 24)
                            if open_now else moderation_sla.wait_clock(
                                item.get("created_at"), now=moderation_sla.parse(item.get("resolved_at"))))
            item["decided"] = not open_now
        # Oldest first: the queue is ordered by who has waited longest, not by id.
        items.sort(key=lambda a: -(a.get("wait") or {}).get("hours") or 0)
        return {"success": True, "count": len(items), "items": items, "appeals": items,
                "sla": published}

    @router.post("/api/admin/appeals/{appeal_id}/resolve")
    def api_admin_resolve_appeal(appeal_id: str, payload: dict, request: Request = None):
        role = require_admin(request, staff_ok=True)
        d = payload or {}
        st = get_state()
        outcome = str(d.get("outcome") or d.get("decision") or "")
        with core_save_lock:
            ok, msg, rec = ECOSYSTEM3.resolve_appeal_durable(
                appeal_id, outcome, str(d.get("reviewer") or role), str(d.get("note", "")),
                st["users"], persist_core_state,
            )
        if not ok:
            code = 503 if msg.startswith(("Appeal resolution could not", "Appeal resolution recovery")) else 409 if msg.startswith(("Appeal was already", "This profile cannot")) else 400
            raise HTTPException(code, msg)
        return {"success": True, "outcome": msg, "appeal": rec}

    @router.post("/api/photo/access/request")
    def api_photo_access_request(payload: dict, request: Request = None):
        d = payload or {}
        vid = clean(d.get("viewer_id", ""), 40, "viewer_id").upper()
        oid = clean(d.get("owner_id", ""), 40, "owner_id").upper()
        require_owner(request, vid)
        if not find_user(vid) or not find_user(oid):
            raise HTTPException(404, "Profile not found")
        st = get_state()
        if safety.is_blocked(vid, oid, st["blocks"]):
            raise HTTPException(403, "Action unavailable")
        ok, msg, rec = ECOSYSTEM3.request_photo_access(vid, oid, str(d.get("note", "")))
        if not ok:
            raise HTTPException(400, msg)
        log_consent("photo_access_requested", vid, oid, note="Member requested private photo viewing permission.")
        return {"success": True, "status": msg, "grant": rec}

    @router.post("/api/photo/access/respond")
    def api_photo_access_respond(payload: dict, request: Request = None):
        d = payload or {}
        oid = clean(d.get("owner_id", ""), 40, "owner_id").upper()
        require_owner(request, oid)
        # The window is clamped in one place (ecosystem3.clamp_grant_days) so the
        # number the member is shown and the number stored cannot drift apart.
        try:
            days = ECOSYSTEM3.clamp_grant_days(d.get("days"))
        except ValueError as error:
            raise HTTPException(400, str(error))
        ok, msg, rec = ECOSYSTEM3.respond_photo_access(
            oid,
            grant_id=clean(d.get("grant_id", ""), 40, "grant_id"),
            decision=str(d.get("decision", "")),
            days=days,
        )
        if not ok:
            raise HTTPException(400, msg)
        log_consent(f"photo_access_{msg}", oid, str(rec.get("viewer_id", "")), note=f"Owner set private photo access to {msg}.")
        return {"success": True, "status": msg, "grant": rec}

    @router.get("/api/photo/access/{tsap_id}")
    def api_photo_access_list(tsap_id: str, request: Request = None):
        tid = clean(tsap_id, 40, "tsap_id").upper()
        require_owner(request, tid)
        return {"success": True, **ECOSYSTEM3.list_photo_access_for_member(tid)}

    @router.post("/api/photo/access/signed-url")
    def api_photo_signed_url(payload: dict, request: Request = None):
        d = payload or {}
        vid = clean(d.get("viewer_id", ""), 40, "viewer_id").upper()
        oid = clean(d.get("owner_id", ""), 40, "owner_id").upper()
        require_owner(request, vid)
        owner = find_user(oid)
        st = get_state()
        if (not owner or safety.is_blocked(vid, oid, st["blocks"])
                or (vid != oid and (not is_approved_profile(owner)
                                    or owner.get("photo_status") != "approved"))):
            raise HTTPException(404, "Photo not found")
        if vid != oid and not ECOSYSTEM3.has_photo_access(vid, oid):
            raise HTTPException(403, "Photo access has not been granted by the profile owner.")
        fn = media_filename(owner.get("photo_url"), "/photos/")
        if not fn:
            raise HTTPException(404, "Photo not found")
        try:
            ttl = ECOSYSTEM3.clamp_link_seconds(d.get("ttl_seconds"))
        except ValueError as error:
            raise HTTPException(400, str(error))
        tok = ECOSYSTEM3.create_signed_photo_token(fn, vid, oid, ttl_seconds=ttl)
        return {"success": True, "signed_url": f"/photos/{fn}?access_token={tok}", "expires_in_seconds": ttl}

    @router.get("/api/credits/{tsap_id}/ledger")
    def api_member_credit_ledger(tsap_id: str, request: Request = None):
        tid = clean(tsap_id, 40, "tsap_id").upper()
        require_owner(request, tid)
        u = find_user(tid)
        if not u:
            raise HTTPException(404, "Profile not found")
        data = ECOSYSTEM3.member_credit_ledger(u)
        persist_core_state()
        return {"success": True, **data}

    @router.get("/api/payments/{tsap_id}/receipts")
    def api_member_receipts(tsap_id: str, request: Request = None):
        tid = clean(tsap_id, 40, "tsap_id").upper()
        require_owner(request, tid)
        u = find_user(tid)
        if not u:
            raise HTTPException(404, "Profile not found")
        st = get_state()
        receipts = ECOSYSTEM3.build_member_receipts(u, st["payments"], st["paypro_orders"])
        return {"success": True, "tsap_id": tid, "count": len(receipts), "receipts": receipts}

    @router.post("/api/family/{tsap_id}/invite")
    def api_family_invite(tsap_id: str, payload: dict, request: Request = None):
        tid = clean(tsap_id, 40, "tsap_id").upper()
        require_owner(request, tid)
        u = find_user(tid)
        if not u:
            raise HTTPException(404, "Profile not found")
        d = payload or {}
        ok, msg, inv = ECOSYSTEM3.invite_family_member(
            u,
            collaborator_name=str(d.get("name", "")),
            relation=str(d.get("relation", "parent")),
            can_shortlist=bool(d.get("can_shortlist", True)),
            can_suggest=bool(d.get("can_suggest", True)),
            can_draft_preferences=bool(d.get("can_draft_preferences", False)),
        )
        if not ok:
            raise HTTPException(400, msg)
        log_consent("family_invite_created", tid, tid, note=f"Owner invited {inv['collaborator_name']} ({inv['relation']}).")
        return {"success": True, "invite": inv}

    @router.post("/api/family/accept-invite")
    def api_family_accept_invite(payload: dict):
        d = payload or {}
        ok, msg, res = ECOSYSTEM3.accept_family_invite(str(d.get("invite_code", "")))
        if not ok:
            raise HTTPException(400, msg)
        collab = res["collaborator"]
        log_consent("family_invite_accepted", collab["owner_tsap_id"], collab["owner_tsap_id"],
                    note=f"Family collaborator {collab['name']} accepted invite.")
        return {"success": True, **res}

    @router.get("/api/family/{tsap_id}")
    def api_family_hub(tsap_id: str, request: Request = None):
        tid = clean(tsap_id, 40, "tsap_id").upper()
        ident = token_from_request(request)
        is_family_collab = bool(
            ident and str(ident.get("scope", "")) == "family"
            and str(ident.get("tsap_id", "")).startswith(f"family:{tid}:")
        )
        if not is_family_collab:
            require_owner(request, tid)
        if not find_user(tid):
            raise HTTPException(404, "Profile not found")
        snapshot = ECOSYSTEM3.family_hub_snapshot(tid)
        if is_family_collab:
            collaborator_id = str(ident.get("tsap_id", "")).removeprefix(f"family:{tid}:")
            active = next((row for row in snapshot["collaborators"]
                           if row.get("collaborator_id") == collaborator_id and row.get("status") == "active"), None)
            if not active:
                raise HTTPException(403, "Collaborator access is not active.")
            # Invite credentials belong to the profile owner, never collaborators.
            snapshot = {**snapshot, "pending_invites": []}
        return {"success": True, **snapshot}

    @router.post("/api/family/{tsap_id}/revoke/{collaborator_id}")
    def api_family_revoke(tsap_id: str, collaborator_id: str, request: Request = None):
        tid = clean(tsap_id, 40, "tsap_id").upper()
        require_owner(request, tid)
        ok, msg = ECOSYSTEM3.revoke_family_member(tid, collaborator_id)
        if not ok:
            raise HTTPException(404, msg)
        log_consent("family_collaborator_revoked", tid, tid, note=f"Revoked collaborator {collaborator_id}.")
        return {"success": True, "status": msg}

    @router.post("/api/family/{tsap_id}/suggest")
    def api_family_suggest_match(tsap_id: str, payload: dict, request: Request = None):
        tid = clean(tsap_id, 40, "tsap_id").upper()
        d = payload or {}
        ident = token_from_request(request)
        actor = "Owner"
        if ident and str(ident.get("scope", "")) == "family" and str(ident.get("tsap_id", "")).startswith(f"family:{tid}:"):
            collab_id = str(ident.get("tsap_id", "")).split(":")[-1]
            snap = ECOSYSTEM3.family_hub_snapshot(tid)
            active = next((c for c in snap["collaborators"] if c.get("collaborator_id") == collab_id and c.get("status") == "active"), None)
            if not active or not active.get("permissions", {}).get("can_suggest", True):
                raise HTTPException(403, "Collaborator access revoked or lacks suggest permission.")
            actor = f"{active.get('name')} ({active.get('relation')})"
        else:
            require_owner(request, tid)
        cid = clean(d.get("candidate_tsap_id", ""), 40, "candidate_tsap_id").upper()
        if not find_user(cid):
            raise HTTPException(404, "Candidate profile not found")
        ok, msg, rec = ECOSYSTEM3.suggest_match_for_family(tid, cid, actor, str(d.get("note", "")))
        if not ok:
            raise HTTPException(400, msg)
        return {"success": True, "suggestion": rec}

    @router.post("/api/support/tickets")
    def api_create_support_ticket(payload: dict, request: Request = None):
        d = payload or {}
        tid = clean(d.get("tsap_id", ""), 40, "tsap_id").upper()
        require_owner(request, tid)
        u = find_user(tid)
        if not u:
            raise HTTPException(404, "Profile not found")
        ok, msg, rec = ECOSYSTEM3.create_support_ticket(
            u,
            category=str(d.get("category", "general")),
            subject=str(d.get("subject", "")),
            message=str(d.get("message", "")),
        )
        if not ok:
            raise HTTPException(503 if "could not be saved" in msg else 400, msg)
        return {"success": True, "ticket": rec}

    @router.post("/api/complaints")
    def api_public_complaint(payload: dict, request: Request):
        """Raise a complaint without an account, and get a reference back.

        The member route above needs a session, which is correct for a member asking
        about their own profile and useless for the people who most need a complaints
        route: a banned member, someone locked out, a registration that never
        completed, a vendor, a relative writing on someone's behalf, or anyone with a
        legal complaint. This route takes no identity from the body, reads no member
        record, and writes an ordinary ticket into the queue staff already work.

        Abuse controls, all of them doing something rather than looking like it:
          * per-IP 5/hour from RL_RULES in hardening (the middleware applies it);
          * a global hourly ceiling below, so a flood from many addresses cannot fill
            the queue or the disk;
          * a honeypot field that rejects the submission without storing anything;
          * a minimum of 4 characters of subject and 10 of message, so a stray tap is
            not a ticket;
          * duplicate suppression: the same words from the same sender inside an hour
            returns the first reference instead of a second ticket;
          * the contact is parsed as an email or an Indian phone number or refused.
        """
        d = payload or {}
        ip = client_ip(request) if request is not None else "-"
        # A real person never fills a field that is hidden from them.
        if str(d.get("website") or "").strip():
            raise HTTPException(400, detail={
                "en": "Your complaint was not recorded. Please reload the form and try again.",
                "te": "మీ ఫిర్యాదు మా దగ్గరికి రాలేదు. ఫారం మళ్లీ తెరిచి పంపండి."})
        if _complaint_ceiling_hit():
            raise HTTPException(429, detail={
                "en": "Too many complaints are being received right now. Please try again in a few minutes.",
                "te": "ఇప్పుడు చాలా ఫిర్యాదులు వస్తున్నాయి. కొన్ని నిమిషాల తర్వాత మళ్లీ ప్రయత్నించండి."})
        try:
            ok, reason, rec = ECOSYSTEM3.create_public_complaint(
                subject=str(d.get("subject") or ""),
                message=str(d.get("message") or ""),
                category=str(d.get("category") or "general"),
                contact=str(d.get("contact") or ""),
                profile_reference=str(d.get("profile_reference") or ""),
                ip_key=ECOSYSTEM3.complaint_ip_key(ip),
            )
        except ValueError:
            raise HTTPException(400, detail={
                "en": "Enter a phone number or an email we can reply to, or leave that box empty.",
                "te": "మేము రిప్లై ఇవ్వగలిగే ఫోన్ నంబర్ లేదా ఈమెయిల్ ఇవ్వండి, లేదా ఆ బాక్స్ ఖాళీగా వదిలెయ్యండి."})
        if not ok:
            if reason == "too_short":
                raise HTTPException(400, detail={
                    "en": "Write a subject and what happened (at least 10 characters).",
                    "te": "విషయం మరియు ఏం జరిగిందో రాయండి (కనీసం 10 అక్షరాలు)."})
            raise HTTPException(503, detail={
                "en": "Your complaint could not be saved. Please try again.",
                "te": "మీ ఫిర్యాదు రికార్డ్ కాలేదు. మళ్లీ ప్రయత్నించండి."})
        tid = str(rec.get("ticket_id") or "")
        reachable = bool(rec.get("reachable"))
        # An email is only a reply route once the person confirms it, so the receipt
        # says what was sent and what it is for. Nothing about the complaint goes
        # into that message: the address is unverified by definition.
        verification_sent = False
        if reason == "created" and rec.get("contact_kind") == "email":
            ok_v, _msg, token, _rec = ECOSYSTEM3.start_complaint_contact_verification(tid, actor="public_form")
            if ok_v and token:
                link = ECOSYSTEM3.send_complaint_contact_link(rec, token)
                verification_sent = bool(isinstance(link, dict) and link.get("ok"))
        if reachable:
            en = "We saved your complaint for staff to review. Keep reference %s." % tid
            te = "మీ ఫిర్యాదు మా దగ్గరికి వచ్చింది. ఈ నంబర్ రాసుకోండి: %s." % tid
            if verification_sent:
                en += (" We sent a confirmation link to %s; open it and we can reply there." % rec.get("contact"))
                te += (" %s కి confirmation లింక్ పంపాం; దాన్ని తెరిచాక మేము మీకు రిప్లై ఇవ్వగలం." % rec.get("contact"))
        else:
            en = "We saved your complaint. Keep reference %s. Without a phone number or email, we have no way to reply." % tid
            te = "మీ ఫిర్యాదు మా దగ్గరికి వచ్చింది. ఈ నంబర్ రాసుకోండి: %s. ఫోన్ లేదా ఈమెయిల్ ఇవ్వలేదు కాబట్టి మీకు రిప్లై ఇవ్వలేం." % tid
        return JSONResponse({"success": True, "reference": tid, "duplicate": reason == "duplicate",
                             "contact_reachable": reachable, "message": {"en": en, "te": te},
                             "copy": {"subject": rec["subject"], "message": rec["messages"][0]["text"]}},
                            headers={"Cache-Control": "no-store"})

    @router.get("/api/complaints/{reference}/status")
    def api_public_complaint_status(reference: str, request: Request = None):
        """Did you get it, and is anyone on it. Nothing else.

        The reference is a token, not a credential, so this returns status and
        dates only: no complaint body, no contact, no staff notes.
        """
        ip = client_ip(request) if request is not None else "-"
        if _status_lookup_hit(ip):
            raise HTTPException(429, detail={"en": "Too many lookups. Please try again later.",
                                             "te": "చాలా సార్లు చూశారు. కొంత సేపటి తర్వాత ప్రయత్నించండి."})
        row = ECOSYSTEM3.complaint_status(reference)
        if not row:
            raise HTTPException(404, detail={"en": "No complaint was found for that reference.",
                                             "te": "ఈ నంబర్ కి ఫిర్యాదు కనిపించలేదు."})
        return JSONResponse({"success": True, **row},
                            headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"})

    @router.get("/api/complaints/verify")
    def api_public_complaint_verify(token: str = "", request: Request = None):
        """Where the confirmation link lands. Says nothing about the complaint."""
        ok, msg, _rec = ECOSYSTEM3.confirm_complaint_contact(token)
        if ok:
            if msg == "already confirmed":
                body = ("<h1>This address is confirmed</h1><p>We can reply to it. "
                        "Nothing else changed, and this page is safe to close.</p>")
            else:
                body = ("<h1>Email confirmed</h1><p>We can reply to this address now. "
                        "Your complaint itself is unchanged.</p>")
            status = 200
        else:
            body = ("<h1>This link did not work</h1><p>%s</p>" % msg.replace("<", "&lt;"))
            status = 400
        return HTMLResponse("<!doctype html><meta charset=utf-8><title>Email confirmation</title>"
                            "<body style=\"font-family:system-ui;max-width:32rem;margin:3rem auto;padding:0 1rem\">"
                            + body + "</body>", status_code=status,
                            headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"})

    @router.get("/api/support/tickets/{tsap_id}")
    def api_member_support_tickets(tsap_id: str, request: Request = None):
        tid = clean(tsap_id, 40, "tsap_id").upper()
        require_owner(request, tid)
        items = ECOSYSTEM3.list_member_tickets(tid)
        return {"success": True, "count": len(items), "tickets": items}

    @router.get("/api/admin/support/tickets")
    def api_admin_support_tickets(status: str = "open", request: Request = None):
        require_admin(request, staff_ok=True)
        items = ECOSYSTEM3.list_admin_tickets(status)
        return {"success": True, "count": len(items), "tickets": items}

    @router.post("/api/admin/support/tickets/{ticket_id}/contact")
    def api_admin_attach_contact(ticket_id: str, payload: dict, request: Request = None):
        """Staff add a reply route to a complaint that arrived without one.

        Validated like the public form, recorded with who did it and when, and it
        will not silently overwrite a contact that is already there. An email is
        sent the same confirmation link the form sends, so nothing goes to an
        address until the person confirms it.
        """
        role = require_admin(request, staff_ok=True)
        d = payload or {}
        try:
            ok, msg, rec = ECOSYSTEM3.attach_public_complaint_contact(
                ticket_id, str(d.get("contact") or ""), actor=str(role),
                replace=bool(d.get("replace")),
            )
        except ValueError:
            raise HTTPException(400, "Enter a phone number or an email we can reply to.")
        if not ok:
            raise HTTPException(400 if "already has a contact" in msg or "required" in msg else 404, msg)
        verification_sent = False
        if rec.get("contact_kind") == "email":
            ok_v, _m, token, rec = ECOSYSTEM3.start_complaint_contact_verification(ticket_id, actor=str(role))
            if ok_v and token:
                link = ECOSYSTEM3.send_complaint_contact_link(rec, token)
                verification_sent = bool(isinstance(link, dict) and link.get("ok"))
        return {"success": True, "ticket": rec, "verification_sent": verification_sent}

    @router.post("/api/admin/support/tickets/{ticket_id}/reply")
    def api_admin_reply_support_ticket(ticket_id: str, payload: dict, request: Request = None):
        role = require_admin(request, staff_ok=True)
        d = payload or {}
        ok, msg, rec = ECOSYSTEM3.reply_support_ticket(
            ticket_id,
            reply_text=str(d.get("reply", "")),
            responder=str(role),
            status=str(d.get("status", "answered")),
            public_action=str(d.get("public_action", "save_note")),
        )
        if not ok:
            raise HTTPException(503 if "could not be saved" in msg else 400, msg)
        return {"success": True, "ticket": rec}

    @router.post("/api/vendors/{vendor_id}/quote")
    def api_vendor_quote_request(vendor_id: str, payload: dict, request: Request = None):
        d = payload or {}
        tid = clean(d.get("tsap_id", ""), 40, "tsap_id").upper()
        require_owner(request, tid)
        member = find_user(tid)
        if not member:
            raise HTTPException(404, "Member profile not found")
        vid_clean = clean(vendor_id, 40, "vendor_id").upper()
        st = get_state()
        v_row = next(
            (x for x in st["vendors"]
             if str(x.get("id", "")).upper() == vid_clean and vendor_is_active_listing(x)),
            None,
        )
        if not v_row:
            raise HTTPException(404, "Active vendor not found")
        ok, msg, rec = ECOSYSTEM3.submit_vendor_quote_request(
            member,
            v_row,
            event_date=str(d.get("event_date", "")),
            city=str(d.get("city", "")),
            guest_count=int(d.get("guest_count", 0) or 0),
            budget_range=str(d.get("budget_range") or d.get("budget_inr") or ""),
            notes=str(d.get("notes") or d.get("requirements") or ""),
        )
        if not ok:
            raise HTTPException(400, msg)
        return {"success": True, "quote": rec}

    @router.get("/api/vendors/{vendor_id}/reviews")
    def api_list_vendor_reviews(vendor_id: str):
        return {"success": True, **ECOSYSTEM3.list_vendor_reviews(vendor_id)}

    @router.post("/api/vendors/{vendor_id}/reviews")
    def api_submit_vendor_review(vendor_id: str, payload: dict, request: Request = None):
        d = payload or {}
        tid = clean(d.get("tsap_id", ""), 40, "tsap_id").upper()
        require_owner(request, tid)
        member = find_user(tid)
        if not member:
            raise HTTPException(404, "Member profile not found")
        vid_clean = clean(vendor_id, 40, "vendor_id").upper()
        st = get_state()
        v_row = next(
            (x for x in st["vendors"]
             if str(x.get("id", "")).upper() == vid_clean and vendor_is_active_listing(x)),
            None,
        )
        if not v_row:
            raise HTTPException(404, "Active vendor not found")
        review_text = str(d.get("review_text") or d.get("comment") or "")
        ok, msg, rec = ECOSYSTEM3.submit_verified_vendor_review(
            member, vid_clean, int(d.get("rating", 0) or 0), review_text, vendor_leads=st["vendor_leads"]
        )
        if not ok:
            raise HTTPException(403, msg)
        return {"success": True, "kind": msg, "review": rec}

    @router.get("/api/matches/{tsap_id}/categories")
    def api_categorized_matches(tsap_id: str, per_category: int = 12, request: Request = None):
        tid = clean(tsap_id, 40, "tsap_id").upper()
        require_owner(request, tid)
        u = find_user(tid)
        if not u:
            raise HTTPException(404, "Profile not found")
        st = get_state()
        eligible = [
            p for p in st["users"]
            if is_approved_profile(p) and not safety.is_blocked(tid, str(p.get("tsap_id", "")), st["blocks"])
        ]
        my_saved = [s for s in st["saved_searches"] if str(s.get("tsap_id", "")).upper() == tid]
        raw = topmatch.categorize_matches_v3(u, eligible, saved_searches=my_saved, per_category_limit=per_category)
        for cat in raw.get("categories", {}).values():
            for row in cat.get("items", []):
                if isinstance(row.get("profile"), dict):
                    row["profile"] = safe_user(row["profile"])
        return {"success": True, "tsap_id": tid, **raw}

    @router.get("/api/me/{tsap_id}/data-export")
    def api_member_data_export(tsap_id: str, request: Request = None):
        tid = clean(tsap_id, 40, "tsap_id").upper()
        require_owner(request, tid)
        u = find_user(tid)
        if not u:
            raise HTTPException(404, "Profile not found")
        log_consent("member_data_export", tid, tid, note="Member downloaded self-service JSON data export.")
        st = get_state()
        export_payload = ECOSYSTEM3.build_member_data_export(
            u,
            interests=st["interests"],
            payments=st["payments"],
            saved_searches=st["saved_searches"],
            consent_ledger=st["consent_ledger"],
            blocks=st["blocks"],
        )
        return JSONResponse(
            content=export_payload,
            headers={
                "Content-Disposition": f'attachment; filename="mana-vivaha-data-{tid}.json"',
                "Cache-Control": "private, no-store",
            },
        )

    return router
