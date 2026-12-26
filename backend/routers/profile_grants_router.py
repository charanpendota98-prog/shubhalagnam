"""Member-facing routes for per-viewer grants (gap P1-9).

Two things a member can do here, and one thing a viewer can do:

  * the member sets, per field, whether it is public or shared per viewer;
  * the member grants or revokes one viewer's access to their birth details or
    their photo, and reads the log of who looked;
  * a viewer reads the birth details they were granted, and gets 403 otherwise.

Every read below goes through ``profile_grants``, which is also where the audit
row is written. No route here returns a granted value without a live grant, and no
route here trusts a client to hide a field it was sent.
"""
from __future__ import annotations

from typing import Any, Callable, Dict

from fastapi import APIRouter, HTTPException, Request

import profile_grants as GRANTS


def _store_failure(error: Exception) -> HTTPException:
    """A corrupt store or a failed audit row is a 503, never a silent success."""
    return HTTPException(503, str(error))


# The one sentence a caller sees when birth details are not shared with them. A blocked
# viewer and an ungranted stranger both get it, and the bytes have to stay identical:
# backend/test_block_indistinguishable.py asserts equality, not just equal status codes.
_NOT_SHARED = "This member has not shared their birth details with you"


def build_profile_grants_router(ctx: Dict[str, Callable[..., Any] | Any]) -> APIRouter:
    router = APIRouter(tags=["profile-grants"])

    clean = ctx["clean"]
    find_user = ctx["find_user"]
    require_owner = ctx["require_owner"]
    token_from_request = ctx["token_from_request"]
    is_approved_profile = ctx["is_approved_profile"]
    is_synthetic_profile = ctx["is_synthetic_profile"]
    get_state = ctx["get_state"]
    require_session = ctx["require_session_before_lookup"]

    def _blocks():
        try:
            return get_state().get("blocks") or []
        except Exception:
            return []

    def _viewer_id(request: Request) -> str:
        identity = token_from_request(request) if request is not None else None
        candidate = str((identity or {}).get("tsap_id") or "").strip().upper()
        if not candidate or candidate.startswith("VENDOR:"):
            return ""
        return candidate

    def _member_or_404(tsap_id: str) -> Dict[str, Any]:
        member = find_user(clean(tsap_id, 40, "tsap_id").upper())
        if not member or is_synthetic_profile(member):
            raise HTTPException(404, "Profile not found")
        return member

    def _assert_viewer_is_a_member(viewer_id: str, owner_id: str) -> Dict[str, Any]:
        """A grant is only meaningful between two real, visible members."""
        if not GRANTS.valid_member_id(viewer_id):
            raise HTTPException(400, "viewer_id is not a valid member ID")
        if viewer_id == owner_id:
            raise HTTPException(400, "A member cannot grant access to their own record")
        viewer = find_user(viewer_id)
        if not viewer or is_synthetic_profile(viewer) or not _is_visible(viewer):
            # A reason code, not a sentence: the screen picks its own wording in the
            # member's language, and a reworded message here cannot silently turn a
            # specific refusal into a generic one.
            raise HTTPException(404, {"reason": "unknown_viewer"})
        try:
            import safety
            if safety.is_blocked(owner_id, viewer_id, _blocks()):
                # Non-disclosing by construction: same code, same status and same
                # wording as the birth-details GET gives for a pair with no grant, so
                # neither answer tells the member that a block exists.
                raise HTTPException(400, {"reason": "blocked_viewer"})
        except HTTPException:
            raise
        except Exception:
            # If the block relation cannot be read, refuse rather than grant blind.
            raise HTTPException(503, "Could not verify the block list; try again")
        return viewer

    def _is_visible(member: Dict[str, Any]) -> bool:
        try:
            return bool(is_approved_profile(member))
        except Exception:
            return False

    @router.get("/api/profile/{tsap_id}/grants")
    def api_list_grants(tsap_id: str, request: Request = None, limit: int = 100):
        """The owner's own settings, grants and access log. Owner only."""
        require_session(request)
        member = _member_or_404(tsap_id)
        owner_id = str(member.get("tsap_id", "")).strip().upper()
        require_owner(request, owner_id)
        return {
            "success": True,
            "settings": GRANTS.settings_for_owner(owner_id),
            "fields": list(GRANTS.FIELDS),
            "modes": list(GRANTS.MODES),
            "grants": GRANTS.grants_for_owner(owner_id),
            "log": GRANTS.log_for_owner(owner_id, limit),
            # The log keeps recent activity, not a lifetime history; the page must not
            # imply otherwise, so the sentence travels with the data.
            "log_note_en": GRANTS.LOG_KEPT_NOTE_EN,
            "log_note_telugu": GRANTS.LOG_KEPT_NOTE_TE,
            # How the audit trail itself is doing: a member can see a degraded log.
            "audit": GRANTS.audit_health(),
        }

    @router.post("/api/profile/{tsap_id}/grants/settings")
    def api_set_grant_setting(tsap_id: str, payload: dict, request: Request = None):
        """Switch one field between public and per-viewer sharing."""
        require_session(request)
        member = _member_or_404(tsap_id)
        owner_id = str(member.get("tsap_id", "")).strip().upper()
        require_owner(request, owner_id)
        body = payload or {}
        field = str(body.get("field") or "").strip().lower()
        mode = str(body.get("mode") or "").strip().lower()
        try:
            settings = GRANTS.set_setting(owner_id, field, mode)
        except (GRANTS.StoreUnreadable, GRANTS.AuditWriteFailed, OSError) as error:
            raise _store_failure(error)
        except ValueError as error:
            raise HTTPException(400, str(error))
        return {"success": True, "settings": settings}

    @router.post("/api/profile/{tsap_id}/grants")
    def api_create_grant(tsap_id: str, payload: dict, request: Request = None):
        """Let one named viewer see one field of this member's record."""
        require_session(request)
        member = _member_or_404(tsap_id)
        owner_id = str(member.get("tsap_id", "")).strip().upper()
        require_owner(request, owner_id)
        body = payload or {}
        viewer_id = str(body.get("viewer_id") or "").strip().upper()
        field = str(body.get("field") or "").strip().lower()
        _assert_viewer_is_a_member(viewer_id, owner_id)
        days = body.get("days")
        if days in ("", None):
            days = None
        try:
            record = GRANTS.grant(owner_id, viewer_id, field, days=days,
                                  note=str(body.get("note") or ""))
        except (GRANTS.StoreUnreadable, GRANTS.AuditWriteFailed, OSError) as error:
            raise _store_failure(error)
        except ValueError as error:
            raise HTTPException(400, str(error))
        return {"success": True, "grant": record, "settings": GRANTS.settings_for_owner(owner_id)}

    @router.post("/api/profile/{tsap_id}/grants/revoke")
    def api_revoke_grant(tsap_id: str, payload: dict, request: Request = None):
        """Take one viewer's access back. Immediate: the next read fails closed."""
        require_session(request)
        member = _member_or_404(tsap_id)
        owner_id = str(member.get("tsap_id", "")).strip().upper()
        require_owner(request, owner_id)
        body = payload or {}
        viewer_id = str(body.get("viewer_id") or "").strip().upper()
        field = str(body.get("field") or "").strip().lower()
        if not GRANTS.valid_member_id(viewer_id) or field not in GRANTS.FIELDS:
            raise HTTPException(400, "viewer_id and field are required")
        try:
            result = GRANTS.revoke(owner_id, viewer_id, field)
        except GRANTS.StoreUnreadable as error:
            raise _store_failure(error)
        except OSError as error:
            raise _store_failure(error)
        body = {"success": True, "revoked": result["revoked"],
                "grants": GRANTS.grants_for_owner(owner_id)}
        if result["revoked"] and not result["audited"]:
            # The access is gone; the record of it is late. Say so instead of pretending.
            body["audited"] = False
            body["warning_en"] = ("Access was removed. The activity log could not be written "
                                  "just now; this removal is recorded as a gap for the operator.")
            body["warning_telugu"] = ("యాక్సెస్ తొలగించబడింది. యాక్టివిటీ లాగ్ ఇప్పుడు రాయలేకపోయాము; "
                                      "ఈ తొలగింపు gap గా నమోదు అవుతుంది.")
        return body

    @router.get("/api/profile/{tsap_id}/grants/log")
    def api_grant_log(tsap_id: str, request: Request = None, limit: int = 100,
                      field: str = ""):
        """Recent activity: who was granted, who looked, when — across the log generations
        the store keeps, not a lifetime history. Never the value that was looked at.

        ``field`` narrows it to one field, so the member can ask the two questions the log
        exists to answer - who saw my birth details, who saw my photo - without reading
        every row. An unknown field name is refused rather than silently returning the
        whole log, because a filter that quietly ignores itself reads as a complete answer.
        """
        require_session(request)
        member = _member_or_404(tsap_id)
        owner_id = str(member.get("tsap_id", "")).strip().upper()
        require_owner(request, owner_id)
        wanted = str(field or "").strip().lower()
        if wanted and wanted not in GRANTS.LOG_FIELDS:
            raise HTTPException(400, {"reason": "unknown_field", "field": wanted,
                                      "known": list(GRANTS.LOG_FIELDS)})
        rows = GRANTS.log_for_owner(owner_id, limit if not wanted else max(limit, GRANTS.LOG_READ_LIMIT))
        if wanted:
            rows = [row for row in rows if str(row.get("field") or "") == wanted][:limit]
        return {"success": True, "log": rows, "field": wanted or "all",
                "log_note_en": GRANTS.LOG_KEPT_NOTE_EN,
                "log_note_telugu": GRANTS.LOG_KEPT_NOTE_TE}

    @router.get("/api/profile/{tsap_id}/birth-details")
    def api_birth_details(tsap_id: str, request: Request = None):
        """The full birth bundle: the owner always, a viewer only with a live grant."""
        require_session(request)
        member = _member_or_404(tsap_id)
        owner_id = str(member.get("tsap_id", "")).strip().upper()
        viewer_id = _viewer_id(request)
        if viewer_id and viewer_id == owner_id:
            # The owner always sees their own data, before any grant, visibility or block
            # logic runs. A member is never a stranger to their own record, and the bundle
            # is built from the member row itself rather than through the grant module, so
            # an empty, unreadable or wrong grant store cannot lock someone out of their
            # own birth details. This branch does not log a read: the owner looking at
            # their own record is not a disclosure to anyone.
            details = {key: member.get(key, "") for key in GRANTS.BIRTH_DETAIL_KEYS}
            return {
                "success": True,
                "tsap_id": owner_id,
                "birth_details": details,
                "shared_with_viewer": False,
                "note_en": "This is your own record.",
                "note_telugu": "ఇది మీ సొంత రికార్డు.",
            }
        if not viewer_id:
            raise HTTPException(401, "Sign in to view this profile")
        if not _is_visible(member):
            raise HTTPException(404, "Profile not found")
        try:
            import safety
            _blocked = bool(safety.is_blocked(viewer_id, owner_id, _blocks()))
        except Exception:
            _blocked = True          # fail closed: an unreadable block list denies
        if _blocked:
            # Exactly the answer an ungranted stranger gets, in status and in bytes, so
            # the refusal cannot be used to learn that a block exists. The block itself
            # still holds: this is a read surface, and every route that can act on the
            # pair refuses separately.
            raise HTTPException(403, _NOT_SHARED)
        details = GRANTS.birth_details_for(owner_id, viewer_id, member, surface="birth_details")
        if details is None:
            raise HTTPException(403, _NOT_SHARED)
        return {
            "success": True,
            "tsap_id": owner_id,
            "birth_details": details,
            "shared_with_viewer": True,
            "note_en": "This member chose to share these with you. This site does not forward or sell them, and shows them only to a viewer the member granted; it cannot control what a viewer does next.",
            "note_telugu": "ఈ వివరాలను ఆ సభ్యుడు మీతో పంచుకోవాలని ఎంచుకున్నారు. ఈ సైట్ వాటిని ఫార్వర్డ్ చేయదు, అమ్మదు; సభ్యుడు అనుమతి ఇచ్చిన వ్యక్తికి మాత్రమే చూపిస్తుంది. ఆ తర్వాత వాటిని ఎలా ఉపయోగిస్తారనేది సైట్ నియంత్రణలో లేదు.",
        }

    return router
