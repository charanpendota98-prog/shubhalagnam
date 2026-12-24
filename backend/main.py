"""
TSAP Matrimony — FastAPI Backend — Pin-to-Pin Perfect Advanced
All endpoints: Register, ID Search, Matches, Credits, Referral, Bureau, Admin, Payment, Channels auto-post
"""
import asyncio
import logging
import sys, os
# The production runner imports backend.main; legacy feature modules import
# main lazily. Both names must resolve to this same application/store object.
if __name__ in {"main", "backend.main"}:
    _app_module = sys.modules[__name__]
    _app_alias = "main" if __name__ == "backend.main" else "backend.main"
    if _app_alias in sys.modules and sys.modules[_app_alias] is not _app_module:
        raise RuntimeError("Conflicting application modules: refusing split stores")
    sys.modules[_app_alias] = _app_module
_backend_dir = os.path.dirname(os.path.abspath(__file__))
_vendor_dir = os.path.join(_backend_dir, "vendor")
if os.path.isdir(_vendor_dir) and _vendor_dir not in sys.path:
    sys.path.insert(0, _vendor_dir)
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

from fastapi import FastAPI, HTTPException, Request, UploadFile, File, Form, Body
from starlette.concurrency import run_in_threadpool
from photo_face import check_photo_face
import queue_age
import review_gate
import photo_dup
import photo_quality
import trust_signals
from photo_text import check_photo_text
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from request_privacy import redact_review_tokens, safe_request_path, install_review_log_filters
install_review_log_filters()
from atomic_store import atomic_json_dump, atomic_write_bytes
from typing import Any, Dict, List, Optional
from contextlib import asynccontextmanager
import os, random, json, re, hashlib, hmac, urllib.parse, time, secrets, copy
import threading
from concurrent.futures import ThreadPoolExecutor as _ThreadPoolExecutor
from collections import defaultdict
from datetime import datetime, timedelta, timezone

MEDIA_ROOT = os.path.realpath(os.getenv("MANA_VIVAHA_MEDIA_DIR", "/tmp"))
CARD_MEDIA_DIR = os.path.join(MEDIA_ROOT, "cards")
PHOTO_MEDIA_DIR = os.path.join(MEDIA_ROOT, "photos")
VOICE_MEDIA_DIR = os.path.join(MEDIA_ROOT, "voice")
JATHAKAM_MEDIA_DIR = os.path.join(MEDIA_ROOT, "jathakam")

# Import our modules
from models import (RegisterResponse, SearchResponse, MatchResult,
                    is_never_married_status, marital_status_matches)
from card_generator import generate_profile_id
from credits import PLANS, can_view_number, deduct_credit, add_credits
from referral import (
    generate_referral_code, get_leaderboard, parse_referral_type,
    ensure_referrer_profile, validate_referral, attach_referral, referral_dashboard,
    share_kit as referral_share_kit,
    payout_request, payout_action, payout_queue, pay_wallet_full, track_click, referral_terms_telugu,
    reverse_referral_payment, load_state as referral_load_state, stats_of as referral_stats_of,
    find_referrer as referral_find_referrer, _code_of as referral_code_of,
    referrer_join_text, referrer_commission_text, referee_welcome_text,
    mask_payout as referral_mask_payout,
    tier_of as referral_tier_of, MILESTONES as REFERRAL_MILESTONES, TIERS as REFERRAL_TIERS,
    FIRST_PAY_COMMISSION, MIN_PAYOUT, QUALIFYING_PLAN_CODES,
    qualifying_commission_entries as referral_qualifying_commissions,
)  # noqa: E402
import refpartners as RP19  # noqa: E402  # 🌊 WAVE 19 — referral partners
import spotlight  # 🌟 WAVE 42 — Profiles of the Day & Spotlight Engine
from vendors import (                                                        # 🏪 vendor ads + promotions
    register_vendor, activate_vendor, reject_vendor, expire_due_vendors, vendors_directory,
    ad_rotation, track_vendor_click, vendor_lead, promo_post, vendor_dashboard,
    vendor_queue, vendor_revenue, packages_public as vendor_packages_public,
    vendor_stats, public_vendor, explicit_whatsapp_number as vendor_whatsapp_number,
    is_active_listing as vendor_is_active_listing,
    category_label as vendor_category_label,
    SHARE_KIT_CODES as VENDOR_SHARE_KIT_CODES,
    CATEGORIES as VENDOR_CATEGORIES, PACKAGES as VENDOR_PACKAGES, SLOTS as VENDOR_SLOTS,
    load_state as vendors_load_state, save_state as vendors_save_state,
)
from channels_config import (
    CHANNELS, channel_stats, channels_by_tier, route_profile, build_caption,
    build_hashtags, live_channels, pending_channels, all_channels, resolve_caste_key,
    setup_plan as channels_config_setup_plan, caste_split_report, channel_health_report,
    channel_links, BOT_USERNAME, _routing_is_explicit, is_public_channel,
    public_channels, public_channel_stats, caste_matches,
)
try:
    from card_pro import create_pro_card, has_telugu_font  # full-detail neat card
except Exception:  # fonts/PIL lekapoyina server padipodu
    create_pro_card = None
    def has_telugu_font():
        return False

import growth
import publisher as PUBLISHER
import wa_antiban as WA_ANTIBAN
import vendors as VENDOR_STORE
import quality as QUALITY
import creator_campaigns as CREATOR
import referral as REFERRAL
from growth import (namaste_text, admin_new_profile_text, lead_followup_text,
                      track_visit, save_lead, lead_stats, leads_list, share_kit, inventory_status)
from publisher import (dead_letters, requeue_dead,
    enqueue, publish_profile, publish_status, read_log, start_worker, worker_running,
    build_whatsapp_text, build_share_text, config as publish_config,
    enqueue_whatsapp, wa_queue_stats, worker_ops_status, start_wa_worker, whatsapp_link, WA_QUEUE, WA_DEAD,
)
from wa_antiban import ENGINE as WA_ENGINE
# 🛡️ WAVE 9 — hardening layer (auth tokens, admin key, rate limit, validation, abuse ledger)
import db_store as DBSTORE  # noqa: E402  # 🌊 WAVE 22 — core DB persistence
import control_auth as CONTROL_AUTH  # private operations portal sessions
import money_audit as MAUD  # noqa: E402  # 🌊 WAVE 26 — money audit trail
import member_audit as MEMBER_AUDIT  # noqa: E402  # durable member lifecycle trail
import retention as RETENTION  # 🗑️ WAVE 40: 3-year profile auto-delete (archive first)
import erasure as ERASURE  # 🧾 DPDP self-service erasure: hide keeps, delete erases
import erasure_ledger as ERASURE_LEDGER  # 🧾 erased ids that survive a restore, and the replay that re-erases them
from hardening import (
    auth_enforced, require_owner, require_admin, rate_limit_hit, success_quota_exceeded, charge_success_quota, reserve_success_slot, release_success_slot, viewer_rate_limit_hit, too_many, client_ip, member_credential_presented,
    apply_security_headers, posture as security_posture, abuse_snapshot, abuse_log,
    sign_token, verify_token, token_from_request, closed_identity, is_admin, is_automation, clean, req_text,
    require_vendor, vendor_token, admin_role, revoke_all_tokens, token_version,
    req_phone, req_int, req_choice, req_bool, req_bool_strict, validation_error, seen as idem_seen, abuse_count, clamp_int,
    ADMIN_KEY as TSAP_ADMIN_KEY, NAME_RE, PHONE_RE, dev_mode,
    TOKEN_VERSIONS_PATH, TOKEN_TTL_SECONDS, MEMBER_COOKIE_SESSIONS, MEMBER_SESSION_COOKIE, PRODUCTION,
    MEMBER_CSRF_COOKIE, member_cookie_is_used, member_csrf_valid, CLOSED_SCOPE,
    SEARCH_READ_LIMITS, network_limit_messages,
)
import production_gates as PRODUCTION_GATES
import auth_policy as AUTH_POLICY
import observability as OBS  # optional scrape surface; no PII labels
import ecosystem3 as ECOSYSTEM3
import profile_grants as PROFILE_GRANTS  # P1-9 per-viewer grants + access log
import profile_history as PROFILE_HISTORY  # append-only field-change trail; never quotes a contact value
import identity_repo as IDENTITY_REPO
import phase2_store as PHASE2
import enterprise_sql as ESQL
import enterprise_ops as EOPS
from routers.ecosystem_router import build_ecosystem_router
from routers.phase2_router import build_phase2_router
from routers.enterprise_router import build_enterprise_router
from routers.support_bot_router import build_support_bot_router
from routers.profile_grants_router import build_profile_grants_router

_PRODUCTION_ENV_NAMES = {"production", "prod", "live"}
_WA_PAIRING_COOLDOWNS: Dict[tuple[str, str], float] = {}
_WA_PAIRING_INFLIGHT: set[tuple[str, str]] = set()
_WA_PAIRING_LOCK = threading.RLock()
_WA_PAIRING_COOLDOWN_SECONDS = max(30, int(os.getenv("WA_PAIRING_COOLDOWN_SECONDS", "60")))


def _destructive_delete_enabled() -> bool:
    """Whether DELETE MY ACCOUNT may reach the destructive branch at all.

    The branch exists because the erasure work is built on it - the ledger, the
    sweep and the restore replay all re-run the real erasure - and it must stay
    real. The screen that sends it ships with this feature, so the door is ON by
    default: a member holding photographs and identity details should be able to
    erase their own data rather than email support for it. It is off only when an
    operator says so in words - MANA_VIVAHA_ACCOUNT_ERASURE=0/false/no/off - which
    is the state a rollback needs.
    The account page's control and the privacy copy read this same answer through
    /api/auth/capabilities. One flag, read by the route, the control and the copy:
    a comment promising someone will set it is not a source of truth, and the
    page's honesty depends on the answer being live.
    """
    return str(os.getenv("MANA_VIVAHA_ACCOUNT_ERASURE", "")).strip().lower() not in {"0", "false", "no", "off"}


def _is_production_environment() -> bool:
    return str(os.getenv("APP_ENV", "")).strip().lower() in _PRODUCTION_ENV_NAMES


def _set_member_session_cookie(response: Response, token: str) -> None:
    """Issue a browser session without exposing the durable credential to JS."""
    if not MEMBER_COOKIE_SESSIONS or not token:
        return
    response.set_cookie(
        key=MEMBER_SESSION_COOKIE,
        value=token,
        max_age=TOKEN_TTL_SECONDS,
        httponly=True,
        secure=_is_production_environment(),
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        key=MEMBER_CSRF_COOKIE,
        value=secrets.token_urlsafe(32),
        max_age=TOKEN_TTL_SECONDS,
        httponly=False,
        secure=_is_production_environment(),
        samesite="lax",
        path="/",
    )


def _clear_member_session_cookie(response: Response) -> None:
    if not MEMBER_COOKIE_SESSIONS:
        return
    response.delete_cookie(MEMBER_SESSION_COOKIE, path="/")
    response.delete_cookie(MEMBER_CSRF_COOKIE, path="/")


def _browser_auth_token(token: str) -> str:
    """Keep bearer credentials out of JavaScript once cookie sessions are live."""
    return "" if MEMBER_COOKIE_SESSIONS else token


def _test_payment_fixtures_enabled() -> bool:
    """Only explicit isolated tests may synthesize paid results; never preview or live."""
    fixture_flag = str(os.getenv("MANA_TEST_PAYMENT_FIXTURES", "")).strip().lower()
    environment = str(os.getenv("APP_ENV", "")).strip().lower()
    isolated_data_dir = str(os.getenv("MANA_VIVAHA_TEST_DATA_DIR", "")).strip()
    return (
        dev_mode()
        and environment in {"", "test"}
        and bool(isolated_data_dir)
        and fixture_flag in {"1", "true", "yes", "on"}
    )


# ⭐ profiles quality + saved searches + consent ledger + templates
from quality import (
    profile_completeness, templates as quality_templates, facets as search_facets,
    save_search, saved_for, delete_search, set_search_alert, new_matches_for, mark_alerted, matches_filters,
    log_consent, consent_for, load_saved_searches, load_consent_ledger, save_consent_ledger, CONSENT_LEDGER,
    SAVED_SEARCHES,
)
import member_intel
from interest import (
    PLANS as INTEREST_PLANS, plan_list, get_plan, plan_by_amount, apply_payment,
    can_send_interest, create_interest, respond_interest, expire_old,
    _EXPIRY_LOCK as INTEREST_RETURN_LOCK,
    interest_to_owner_text, interest_accepted_text, interest_accepted_owner_text, interest_declined_text,
    interest_notify_text, inbox_for, sent_for, has_expirable, safe_user, sanitize_public_text, sanitize_public_payload,
    MAX_PER_DAY as INTEREST_MAX_PER_DAY, EXPIRY_DAYS as INTEREST_EXPIRY_DAYS,
    REFUND_ON_DECLINE as INTEREST_REFUND_ON_DECLINE, mask_phone,
)
import interest as interest_rules
import topmatch, safety, preview, bot_pool, wa_pool
import matchbot  # 🧠 Smart Match Assistant — personalized daily briefing + tips
import digest_engine  # 📬 personalized daily digest engine (generate queue, gated send)
import smart12 as S12  # 🔒 WAVE 12: masked captions + unlock/entitlement + ₹500 assisted
import contact_reveal  # 🔒 short-lived single-use contact QR tokens
import astro as AST      # 🪐 WAVE 13: astrology evidence + Jathakam review
import ads as ADS        # 📢 WAVE 13: vendor ad campaigns
import matchpro as MP      # factual age/location helpers; no compatibility ranking
from community_catalog import subcastes_for as community_subcastes_for
from location_catalog import (
    TS_DISTRICTS as CANONICAL_TS_DISTRICTS,
    AP_DISTRICTS as CANONICAL_AP_DISTRICTS,
    canonicalize_district,
)


def _production_storage_paths() -> list:
    state_value = os.getenv("MANA_VIVAHA_STATE_DIR", "").strip()
    import backup39 as BACKUP
    paths = [
        ("state directory", state_value, True),
        ("core profiles/payments database", DBSTORE.DB_FILE, False),
        ("token-revocation versions", TOKEN_VERSIONS_PATH, False),
        ("payment/offer state", PP.PERSIST_FILE, False),
        ("ad campaigns", ADS.PERSIST_FILE, False),
        ("astrology records", AST.PERSIST_FILE, False),
        ("CMS content", CMS.PERSIST_FILE, False),
        ("channel overrides", CHAN.PERSIST_FILE, False),
        ("consent ledger", QUALITY.CONSENT_STATE_FILE, False),
        ("saved searches", QUALITY.SAVED_STATE_FILE, False),
        ("ecosystem 3.0 state", ECOSYSTEM3._resolve_state_file(), False),
        ("phase 2 state", PHASE2.resolve_phase2_state_file(), False),
        ("phase 2 identity db", IDENTITY_REPO.resolve_identity_db_path(), False),
        ("enterprise state", EOPS.resolve_enterprise_state_file(), False),
        ("stories", A11.STORIES_FILE, False),
        ("push subscriptions", A11.PUSH_FILE, False),
        ("money audit", MAUD.AUDIT_FILE, False),
        ("publisher log", PUBLISHER.LOG_FILE, False),
        ("referrals", REFERRAL.STATE_FILE, False),
        ("creator campaigns", REFERRAL.STATE_FILE + ".campaigns.json", False),
        ("referral partners", RP19.JSON_FILE, False),
        ("referral partner export", RP19.CSV_FILE, False),
        ("erasure ledger", ERASURE_LEDGER.ledger_path(), False),
        ("erasure audit log", ERASURE.audit_log_path(), False),
        ("retention log", RETENTION.LOG_FILE, False),
        ("retention archives", RETENTION.BACKUP_DIR, True),
        ("smart reveal state", S12.PERSIST_FILE, False),
        ("spotlight state", spotlight.SPOTLIGHT_FILE, False),
        ("vendor state", VENDOR_STORE.STATE_FILE, False),
        ("WhatsApp anti-abuse state", WA_ANTIBAN.STATE_FILE, False),
        ("WhatsApp instance state", wa_pool.STATE_FILE, False),
        ("daily matches", DAILY_FILE, False),
        ("weekly showcase", SHOWCASE_FILE, False),
        ("backup snapshots", BACKUP.BACKUP_DIR, True),
        ("control audit", os.getenv("CONTROL_AUDIT_FILE", "").strip(), False),
        ("media root", MEDIA_ROOT, True),
        ("profile cards", CARD_MEDIA_DIR, True),
        ("profile photos", PHOTO_MEDIA_DIR, True),
        ("voice introductions", VOICE_MEDIA_DIR, True),
        ("jathakam uploads", JATHAKAM_MEDIA_DIR, True),
        ("vendor poster output", os.getenv("VENDOR_POSTER_DIR", "").strip(), True),
        ("referral poster output", os.getenv("REFERRAL_POSTER_DIR", "").strip(), True),
    ]

    return paths


def _validate_production_storage() -> dict:
    paths = _production_storage_paths()
    # Before the durable-volume check: a store resolving inside the code directory
    # is a writable release tree, which is persistence rather than a misplacement.
    PRODUCTION_GATES.assert_paths_outside_code(
        paths, code_dir=os.path.dirname(os.path.abspath(__file__)),
        environment="production")
    return PRODUCTION_GATES.validate_storage(paths, TOKEN_VERSIONS_PATH)


def _validate_production_core_database() -> dict:
    return PRODUCTION_GATES.validate_core_database(DBSTORE.DB_FILE)


def _is_synthetic_profile(profile: Optional[Dict]) -> bool:
    return PRODUCTION_GATES.is_synthetic_profile(profile)


def _require_session_before_lookup(request: Optional[Request], closed_door: bool = False) -> None:
    """Refuse an anonymous caller before a member id is looked up.

    A route that resolves the member first and checks the session second answers 401 for
    an id that exists and 404 for one that does not, so the status alone tells a stranger
    whether the id is real. Member ids are MV plus six digits over a 900,000-value space,
    so that difference is a walk, not a guess. Thirty routes were built that way and every
    member in the store - approved, pending, banned, deleted - was discoverable by it.

    Call this as the first statement of a handler that takes a member id. Anonymous is
    then the same 401 for every id, the sign-in sentence stays the one require_owner
    already raises (same bytes, one source of truth), and the 404 is only ever seen by a
    caller who is entitled to know. Staff and automation keys are not anonymous callers.

    closed_door=True is for the routes a closed-account credential must reach, and for no
    other route. That credential is deliberately invisible to token_from_request - it is a
    key to one door, not a session - so without the flag this helper reads a closed member
    as anonymous and refuses the one route the credential exists to open. The flag is
    narrow on purpose: a blanket "a closed credential is a caller" would make it a caller
    on every guarded route and rely on each handler's own check to refuse it, and nothing
    has shown that all of them do. Only restore_profile_visibility passes it, because the
    closed screen's data source takes no member id and so has no prologue to bypass.

    tests/test_member_endpoint_guards.py::test_anonymous_caller_cannot_tell_a_real_id_from_a_fake_one
    is the gate: it asks an unapproved member's id and an absent id the same question and
    refuses a different status or a different body. Its companion,
    test_a_closed_credential_is_refused_everywhere_but_the_restore, enumerates the guarded
    routes and fails if a closed credential is accepted on any of them, so the day someone
    copies closed_door=True onto another route a test goes red instead of a door opening.
    """
    if request is None or not auth_enforced():
        return
    if is_admin(request) or is_automation(request):
        return
    if token_from_request(request):
        return
    if closed_door and closed_identity(request):
        return
    require_owner(request, "")   # raises the one sign-in 401, identical everywhere


def _startup_quarantine(reason: str, records: Dict) -> str:
    """Preserve rows removed during startup hygiene instead of dropping them silently.

    Writes a timestamped, never-loaded JSON manifest so an owner can audit or
    recover records after the fact. The default location is OUTSIDE the repo
    (which is public and could be committed accidentally), under the process
    user's home with owner-only permissions. Returns "" on failure - callers
    MUST treat that as "cannot clean up safely" and defer, never drop anyway.
    """
    try:
        qdir = os.getenv("MANA_VIVAHA_QUARANTINE_DIR", "").strip() or os.path.join(
            os.path.expanduser("~"), ".local", "share", "manavivaha", "quarantine")
        os.makedirs(qdir, mode=0o700, exist_ok=True)
        slug = re.sub(r"[^a-z0-9-]+", "-", reason.lower()).strip("-")[:40] or "startup"
        path = os.path.join(
            qdir, "quarantine-%s-%s.json" % (datetime.utcnow().strftime("%Y%m%d-%H%M%S"), slug))
        atomic_json_dump(path, {
            "manifest": {
                "reason": reason,
                "at": datetime.utcnow().isoformat(),
                "note": "Rows removed by startup hygiene, preserved for owner audit. Never loaded by the app.",
            },
            "records": records,
        }, ensure_ascii=False, indent=1)
        return path
    except Exception as e:
        print("[DB] quarantine write failed:", str(e)[:120])
        return ""


# --- 🚫 A ban is one answer, whichever field says it ---
BANNED_STATUSES = frozenset({"banned"})


def is_banned_member(user: Dict[str, Any]) -> bool:
    """Whether this member is banned.

    The status string is the ban: it is the field both stores carry (the SQLite identity
    mirror has a status column and no is_banned column at all, so a flag-only ban could never
    reach it) and the field every read path already understands.

    ``is_banned`` is a legacy flag. No live record carries one, and nothing writes a new one;
    it is still honoured here so a record from an older era cannot stay approvable because the
    ban happens to sit in the field this function stopped writing.
    """
    if not isinstance(user, dict):
        return False
    if bool(user.get("is_banned")):
        return True
    return str(user.get("status") or "").strip().lower() in BANNED_STATUSES


# --- 🚪 A closed record is not work, and it is not a live member either ---
DEPARTED_STATUSES = frozenset({"deleted", "departed", "inactive"})


def is_departed_member(user: Dict[str, Any]) -> bool:
    """Whether this record's account is closed: deleted, departed, or deactivated.

    Narrower than ``_is_approved_profile`` on purpose, and not that predicate reused:
    candidate selection also rejects banned, pending, rejected, married_fixed and
    hidden, and three of those are records this work must keep. A banned member is
    kept because a ban can be appealed and lifted. A married_fixed member is a live
    member whose status is a real state. A pending member is work the queue exists
    for.

    Erasure is read first because "Delete my account" sets the status to "deleted"
    and then keeps the record through the grace window: a record inside that window,
    or one already erased, has left. ``account_closed`` and the erasure states are
    checked as well, so a record whose status a later action overwrote is still
    closed rather than live.
    """
    if not isinstance(user, dict):
        return False
    if ERASURE.is_pending(user) or ERASURE.is_erased(user):
        return True
    if user.get("account_closed") is True:
        return True
    if str(user.get("account_status") or "").strip().lower() in {"erasure_pending", "erasure_erased"}:
        return True
    return str(user.get("status") or "").strip().lower() in DEPARTED_STATUSES


def member_state(user: Dict[str, Any]) -> str:
    """One derived word for a record's state: active, pending, banned or departed.

    A staff row used to carry only ``is_approved`` and ``is_banned``, and those two
    fields answer the same way about a departed member, a banned member and a member
    awaiting review: false, false. Three states, one payload. The raw status string
    is not a substitute either - it carries eight values, and "deleted" does not say
    whether the erasure is pending or done, which is the distinction a data request
    turns on.

    Order matters. A record that was closed and then banned is still closed, so
    departed wins over banned: it must not appear on a call sheet, and "departed" is
    the word a support lookup needs. ``married_fixed`` is active - that member is
    live and the status is a real state.
    """
    if not isinstance(user, dict):
        return "pending"
    if is_departed_member(user):
        return "departed"
    if is_banned_member(user):
        return "banned"
    if str(user.get("status") or "").strip().lower() in {"approved", "married_fixed"}:
        return "active"
    flag = user.get("is_approved")
    if flag is True or str(flag).strip().lower() in {"1", "true", "yes", "approved"}:
        return "active"
    return "pending"


def is_call_sheet_member(user: Dict[str, Any]) -> bool:
    """Whether this record belongs on a list somebody will telephone.

    A call sheet is not a record view, so it does not answer the way ``member_state`` does.
    Two states that are live on a record are still not people to ring:

    * ``married_fixed`` - the member is live, and their record is real, so an export keeps
      them and the directory shows them. But calling someone who has just married to sell
      them matrimony is the worst call this product can make, and worse than calling a
      departed member because the person is still there to be embarrassed by it.
    * ``banned`` - the site team removed them. Nobody rings a banned member to sell them a
      membership, whatever can be appealed later.

    Departed covers the rest: they left. The three answers differ because the questions do,
    and keeping them in one function is what stops a second list appearing beside this one.
    """
    if not isinstance(user, dict):
        return False
    if member_state(user) in {"departed", "banned"}:
        return False
    return str(user.get("status") or "").strip().lower() != "married_fixed"


def is_marketplace_demand(user: Dict[str, Any]) -> bool:
    """Whether this record counts as demand in the marketplace aggregate.

    The demand matrix answers "who is looking", and three kinds of record are not, for three
    different reasons that happen to share an answer:

    * departed - they have left. There is nobody to be looking.
    * married_fixed - they are live and their record is real, but a member who has just
      married is not looking for a match. Counting them makes a community look supplied by
      people who are no longer in the market.
    * banned - they cannot send an interest request, answer one, or appear to anyone, so they
      are neither looking nor available to be looked at. Counting them inflates the number in
      the one direction a reader would never check.

    The numbers here decide where effort is spent and are the kind a client reads as evidence
    the site is working, so a wrong figure is a decision made on a wrong number rather than a
    cosmetic one. The call sheet excludes the same three for a different question - who to
    telephone - and the two predicates are kept apart on purpose so neither reason has to be
    bent to fit the other.
    """
    if not isinstance(user, dict):
        return False
    if is_departed_member(user):
        return False
    if is_banned_member(user):
        return False
    return str(user.get("status") or "").strip().lower() != "married_fixed"


def _write_ban_fields(user: Dict[str, Any], banned: bool) -> None:
    """Write the ban where it lives: the status.

    A new record does not get an ``is_banned`` key. Writing one would create a second home for
    the ban on a record that never had one, which is how the two answers drifted apart in the
    first place. A record that already carries the legacy flag has it kept in step, because a
    reader that only knows the flag must not see a stale one.

    ``status_before_ban`` is a record of what the record said when it was banned, not a value
    to restore. An unban re-approves, so the status is derived from the approval being written
    in the same act. Restoring the stored string would resurrect whatever state the member was
    in when they were banned, including a closed one, which is the same bug in a smaller form.
    """
    if banned:
        prior = str(user.get("status") or "").strip().lower()
        if prior and prior not in BANNED_STATUSES:
            user["status_before_ban"] = prior
        user["status"] = "banned"
        if "is_banned" in user:
            user["is_banned"] = True
        return
    user["status"] = "approved" if user.get("is_approved") else "pending"
    if "is_banned" in user:
        user["is_banned"] = False
    user.pop("status_before_ban", None)


def _is_approved_profile(profile: Optional[Dict]) -> bool:
    """Fail closed for public listings, including accounts explicitly deactivated by their owner."""
    if not isinstance(profile, dict) or profile.get("is_banned") or _is_synthetic_profile(profile):
        return False
    status = str(profile.get("status") or "").strip().lower()
    if status in {"pending", "rejected", "deleted", "married_fixed", "banned", "inactive", "hidden"}:
        return False
    active = profile.get("is_active")
    if active is not None and str(active).strip().lower() not in {"1", "true", "yes", "on", "active", "approved"}:
        return False
    flag = profile.get("is_approved")
    if flag is not None:
        return flag is True or str(flag).strip().lower() in {"1", "true", "yes", "approved"}
    return status == "approved"


def _is_public_referral_profile(profile: Optional[Dict]) -> bool:
    """Referral assets are public marketing material only after approval and consent.

    ``_is_approved_profile`` is deliberately not the only check: a member may
    be approved for discovery while explicitly disabling referral promotion.
    Unknown/legacy values fail closed only when they are an explicit privacy or
    referral opt-out; existing approved profiles retain the historical default.
    """
    if not _is_approved_profile(profile):
        return False
    profile = profile or {}
    if profile.get("referral_public") is False or profile.get("referral_private") is True:
        return False
    privacy = str(profile.get("privacy_mode") or "").strip().lower()
    if privacy in {"private", "hidden", "deleted", "inactive"}:
        return False
    return True


def _is_nri(u: Dict) -> bool:  # 🌊 WAVE 14 adapter: stored flag + detect_nri fallback
    try:
        return MP.profile_is_nri(u)
    except Exception:
        return False


def _prof_label(u: Dict) -> str:
    """Return the member-entered profession without inferring a job category."""
    return str((u or {}).get("job") or "").strip()
import paypro as PP        # 🌊 WAVE 14: safe-pay + festival offers
from device_fp import device_hash_from_headers  # v2.3 step 6b: store-only device signal
import duplicate_pairs  # staff decisions about a PAIR of look-alike profiles
import moderation_sla  # published SLA, waiting clock, monthly summary
import unicodedata
import cms as CMS            # 📝 WAVE 15: pages + stories + banners
import chanmap as CHAN         # 📡 WAVE 15: channel links + import + coverage
from interest import ADDONS, RENEWALS, is_addon, get_addon, get_renewal, plan_list_with_free, addon_list, renewal_offer, bureau_list
from photo_validate import validate_photo, sanitize_photo  # 🌊 WAVE 17 — photo validation pipeline
from otp_channels import send_otp as otp_channel_send, CHANNEL_TELUGU  # 🌊 WAVE 18 — free OTP

from webauthn import (
    generate_registration_options,
    verify_registration_response,
    generate_authentication_options,
    verify_authentication_response,
)
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)
from webauthn.helpers.options_to_json import options_to_json
from webauthn.helpers import bytes_to_base64url, base64url_to_bytes
import secrets

import email_channel  # 📧 WAVE 22 — email delivery (verification/OTP/reset), fail closed
from channels_config import post_targets, caste_channel_links, channel_links, WA_OFFICIAL_LINK
# 🎁 WAVE 10 — register avvagane "3 profiles + caste channel links" WhatsApp ki
from welcome_pack import build_welcome_pack, pack_public, channels_count as wa_links_stats
# 🚀 WAVE 11 — additional tools (gothram text comparison, stories, streak, push, voice, boosts)
import advanced11 as A11

@asynccontextmanager
async def _app_lifespan(_application):
    """Run startup gates before advertising readiness, then flush on shutdown.

    Only work a request depends on may run here. uvicorn binds the listening
    socket after this function's startup half returns, so every second spent
    here is a second Caddy has no upstream and answers 502 to visitors. The
    boot snapshot therefore runs as a background task, started after the port
    is open (2026-12-15: two deploys showed visitors a 502 error page).
    """
    install_review_log_filters()
    # One line so an operator (or the backup agent) can see where the staff
    # duplicate-pair decisions are stored, and whether the backup writer covers
    # that directory. A path outside MANA_VIVAHA_STATE_DIR survives restarts but
    # is absent from backups, which would silently lose every dismissal.
    try:
        _pair_store = duplicate_pairs.describe()
        print("[PAIR-DISMISSALS] %s (source=%s, backup=%s)"
              % (_pair_store["path"], _pair_store["source"],
                 "covered" if _pair_store["covered_by_backup"] else "NOT COVERED - " + _pair_store["note"]))
    except Exception:
        pass
    _application.state.ready = False
    OBS.set_ready(False)
    await _startup_publisher()
    # Rows a mutation recorded while the primary log was failing survive in the gap
    # file; folding them here is the only moment they land without somebody opening a
    # log page (profile_grants.fold_leftovers). A hard kill leaves nothing else behind:
    # the read queue lived in the dead process's memory.
    try:
        _folded_gaps = PROFILE_GRANTS.fold_leftovers()
        if _folded_gaps:
            print("[PROFILE-GRANTS] folded %d audit row(s) left by the previous run" % _folded_gaps)
    except Exception as _exc:  # a boot must not fail because the gap file could not be read
        print("[PROFILE-GRANTS] STARTUP FOLD FAILED: %r - gap rows stay in the gap file, where "
              "nothing folds them until the next boot" % (_exc,), file=sys.stderr)
    # A restore can bring back an account erased after the snapshot was taken. The
    # ledger lives outside the restored set, so replaying it here is what makes
    # "erased" survive a restore rather than a hope.
    try:
        _replay = ERASURE_LEDGER.replay(DB_USERS, _erase_account_now, source="boot")
        # stderr and flushed on purpose: this is the only line that says the replay ran, and
        # stdout on a redirected or piped descriptor is block-buffered, so an operator grepping
        # the boot log can see nothing at all and read that silence as "nothing to replay".
        # entries=0 is printed like any other count: a zero is a fact, an absence is not.
        print("[ERASURE-LEDGER] %s (entries=%d replayed=%d absent=%d conflicts=%d failed=%d)"
              % (ERASURE_LEDGER.describe()["path"], _replay["ledger_entries"], len(_replay["replayed"]),
                 len(_replay["skipped_absent"]), len(_replay["conflicts"]), len(_replay["failed"])),
              file=sys.stderr, flush=True)
    except Exception as _exc:
        print("[ERASURE-LEDGER] boot replay skipped: %r" % (_exc,), file=sys.stderr)
    _application.state.ready = True
    OBS.set_ready(True)
    snapshot_task = asyncio.create_task(_startup_backup39())
    _application.state.startup_snapshot_task = snapshot_task
    queue_task = asyncio.create_task(_queue_age_reporter())
    _application.state.queue_age_task = queue_task
    try:
        yield
    finally:
        _application.state.ready = False
        OBS.set_ready(False)
        # Never wait for the snapshot on the way down: it writes a private tmp
        # file and renames it into place, so a cancelled copy leaves no partial
        # zip, and a deploy must not be held up by it.
        snapshot_task.cancel()
        queue_task.cancel()
        # Read rows since the last flush exist only in this process's memory. pm2
        # restarts the backend on every deploy, so a shutdown that skips them loses up
        # to 24 rows (profile_grants rule 7). Flush before the database save so one
        # failing does not skip the other.
        try:
            PROFILE_GRANTS.flush_views()
        except Exception as _exc:  # a shutdown must not fail because a log could not be written
            # Silent loss is the defect this flush exists to prevent, one layer down. The
            # print is the only trace this path can leave: audit_health counts failed rows
            # during operation and does not cover the shutdown path (rule 7).
            print("[PROFILE-GRANTS] SHUTDOWN FLUSH FAILED: %r - up to 24 queued read row(s) are "
                  "lost, and no health check reports it" % (_exc,), file=sys.stderr)
        await _shutdown_flush_db()


app = FastAPI(title="TSAP Matrimony API — Ultra Advanced", version="2.0", lifespan=_app_lifespan)
app.state.ready = False


# ---------------------------------------------------------------------------
# PRIVATE CONTROL PORTAL — one login, server-side roles, no public admin key
# ---------------------------------------------------------------------------
@app.post("/api/control/login")
def control_login(payload: dict, request: Request, response: Response):
    result = CONTROL_AUTH.login((payload or {}).get("username", ""), (payload or {}).get("password", ""), request)
    response.set_cookie(**CONTROL_AUTH.cookie_options(), value=result.pop("session"))
    return {"success": True, **result, "message": "Authenticated"}


@app.get("/api/control/me")
def control_me(request: Request):
    item = CONTROL_AUTH.require(request)
    return {"success": True, "role": item["role"], "username": item["username"],
            "expires_at": item.get("expires", item.get("expires_at", 0)), "csrf": item.get("csrf", "")}


@app.post("/api/control/logout")
def control_logout(request: Request, response: Response):
    item = CONTROL_AUTH.require(request)
    if not CONTROL_AUTH.csrf_valid(request, item):
        raise HTTPException(403, "CSRF validation failed")
    CONTROL_AUTH.logout(request)
    response.delete_cookie(CONTROL_AUTH.COOKIE_NAME, path="/")
    return {"success": True}


@app.get("/api/control/summary")
def control_summary(request: Request):
    item = CONTROL_AUTH.require(request)
    # Workers receive counts only; no phone/email/payment values are serialized.
    result = {"success": True, "role": item["role"], "profiles": len(DB_USERS),
              "pending_profiles": sum(1 for u in DB_USERS if str(u.get("status", "pending")) == "pending"),
              "open_reports": sum(1 for r in DB_REPORTS if str(r.get("status", "open")) == "open")}
    if item["role"] == "owner":
        result.update({"payments": len(DB_PAYMENTS), "audit": CONTROL_AUTH.audit_recent(50)})
    return result


@app.get("/api/control/profile-queue")
def control_profile_queue(request: Request, status: str = "pending", limit: int = 50, q: str = "", page: int = 1, page_size: Optional[int] = None):
    """Safe operations queue. This endpoint deliberately has no phone/email/payment fields."""
    item = CONTROL_AUTH.require(request)
    if status not in {"pending", "approved", "rejected", "all"}:
        raise HTTPException(400, "Invalid queue status")
    if item["role"] != "owner" and status != "pending":
        raise HTTPException(403, "Moderation staff can view pending profiles only")
    limit = max(1, min(int(limit), 100))
    size = max(1, min(int(page_size if page_size is not None else limit), 100))
    query = str(q or "").strip().casefold()[:120]
    rows = []
    for user in DB_USERS:
        current = str(user.get("status", "pending"))
        if status != "all" and current != status:
            continue
        if status == "all" and is_departed_member(user):
            # The queue is work: approve, reject, and the duplicate hint that rides the
            # approval row. A member who has left is not work, and this endpoint carries
            # no phone or email to begin with, so there is nothing here to label instead.
            # A banned member is kept, the same way the admin review queue keeps one.
            continue
        if query and not any(query in str(user.get(k, "")).casefold() for k in ("tsap_id", "full_name", "district")):
            continue
        # A possible duplicate belongs on the approval row: a human approves every
        # account anyway, so this is the moment they are already looking at it. It
        # names the other profile id (a profile id, not contact data), never a phone
        # or an email, and it is evidence - the approve button still decides.
        _person = (user.get("person_staff_hints") or {}).get("possible_duplicate")
        _dup_of, _dup_fields = "", []
        if isinstance(_person, dict) and _person.get("tsap_id"):
            _other = str(_person.get("tsap_id") or "")
            if _other and not duplicate_pairs.is_resolved(str(user.get("tsap_id", "")), _other):
                _dup_of = _other
                _dup_fields = [str(f) for f in (_person.get("matched") or [])]
        rows.append({"tsap_id": str(user.get("tsap_id", "")),
                     "full_name": str(user.get("full_name", ""))[:120],
                     "gender": str(user.get("gender", ""))[:20],
                     "age": user.get("age"),
                     "district": str(user.get("district", ""))[:80],
                     "status": current,
                     "member_state": member_state(user),
                     "photo_status": str(user.get("photo_status", "none")),
                     "duplicate_of": _dup_of,
                     "duplicate_matched": _dup_fields,
                     # Why this row may not be approved yet, or "" when it may. A
                     # reviewer sees the disagreement in the queue instead of
                     # discovering it when the approval is refused.
                     "gender_review": _gender_review_block(user),
                     "created_at": user.get("created_at", "")})
    matched = len(rows)
    pages = max(1, (matched + size - 1) // size)
    page = max(1, min(page, pages))
    rows = rows[(page - 1) * size:page * size]
    CONTROL_AUTH.audit("control_queue_view", item["username"], request, status=status, count=len(rows))
    return JSONResponse({"success": True, "items": rows, "role": item["role"],
                         "matched": matched, "page": page, "pages": pages, "page_size": size},
                        headers={"Cache-Control": "no-store"})


# ---------------------------------------------------------------------------
# 🎛️ ADVANCED CONTROL PORTAL — analytics + safe actions (session-authed, RBAC)
# All endpoints below authenticate via the control SESSION cookie (require()),
# enforce CSRF on writes, and audit every action. Workers get moderation-only
# powers; owners get finance + analytics. No phone/email/payment PII is ever
# serialized to a worker session.
# ---------------------------------------------------------------------------
_CONTROL_WRITE_ROLES = {"owner", "worker", "moderator", "support"}
_CONTROL_FINANCE_ROLES = {"owner", "finance"}
_CONTROL_OWNER_ROLES = {"owner"}


def _control_write_guard(request: Request, roles: Optional[set] = None) -> dict:
    """Require a valid control session + valid CSRF header for any mutating action."""
    item = CONTROL_AUTH.require(request, roles=roles)
    if item.get("sid") == "api_key_session":
        raise HTTPException(403, "An owner session cookie is required for this control action")
    if not CONTROL_AUTH.csrf_valid(request, item):
        raise HTTPException(403, "CSRF validation failed")
    return item


def _staff_actor_id(request: Request) -> str:
    """Who on the team is acting, as far as the session can say."""
    try:
        item = CONTROL_AUTH.session(request)
        name = str((item or {}).get("username") or "").strip()
        if name:
            return "control:%s" % name
    except Exception:
        pass
    return "control:api_key"


def _lifecycle_actor(request: Request, member_id: str):
    """Who is acting on this member, and the authorization that allows it.

    Returns (actor_kind, actor_id). A member acting on their own account is recorded
    as the member and never as staff, because the two are different events and the
    trail has to say which. A control session or the operator key is staff. Anyone
    else keeps the existing refusal and its message.
    """
    if request is not None:
        ident = token_from_request(request)
        if ident and str(ident.get("tsap_id") or "") == str(member_id):
            return "member", member_id
        try:
            control_session = CONTROL_AUTH.session(request)
        except Exception:
            control_session = None
        if control_session:
            if str(control_session.get("sid") or "") == "api_key_session":
                # The legacy operator key has no person behind it to name.
                return "staff", "control:api_key"
            # A control session must present the same CSRF header as every other
            # control write. Acting on a member is not exempt because the route
            # started life as a member-only endpoint.
            item = _control_write_guard(request)
            return "staff", "control:%s" % str(item.get("username") or "unknown")
    if is_admin(request) or is_automation(request) or not auth_enforced():
        return "staff", _staff_actor_id(request)
    require_owner(request, member_id)
    return "member", member_id


def _control_owner_session_guard(request: Request, *, mutating: bool = False) -> dict:
    """Vendor review is restricted to an owner session cookie; writes also need CSRF."""
    item = CONTROL_AUTH.require(request, roles=_CONTROL_OWNER_ROLES)
    if item.get("sid") == "api_key_session":
        raise HTTPException(403, "Owner session cookie required")
    if mutating and not CONTROL_AUTH.csrf_valid(request, item):
        raise HTTPException(403, "CSRF validation failed")
    return item


@app.get("/api/control/operations")
def control_operations(request: Request):
    """Owner-session-only aggregate review. Does not disclose records or execute actions."""
    item = _control_owner_session_guard(request)
    from owner_operations import snapshot
    import referral as referral_store
    try:
        coverage = CHAN.coverage()
        # Strict read here: malformed spotlight storage must not masquerade as zero.
        if os.path.exists(spotlight.SPOTLIGHT_FILE):
            with open(spotlight.SPOTLIGHT_FILE, encoding="utf-8") as handle:
                spotlights = json.load(handle)
        else:
            spotlights = []
        result = snapshot(DB_USERS, growth.DB_VISITORS, growth.DB_LEADS, RP19.PARTNERS,
                          referral_store.PAYOUTS, A11.STORIES, spotlights, coverage)
    except (OSError, ValueError, TypeError, KeyError):
        raise HTTPException(503, "Operations snapshot is unavailable. Please retry.")
    CONTROL_AUTH.audit("control_operations_view", item["username"], request)
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


@app.get("/api/control/bureaus")
def control_bureaus(request: Request, q: str = "", page: int = 1, page_size: int = 20):
    """Platform owner aggregate inventory only; never grants tenant access."""
    item = _control_owner_session_guard(request)
    try:
        result = PHASE2.bureau_operations_overview(q, page, page_size)
    except (OSError, ValueError, TypeError):
        raise HTTPException(503, "Bureau overview is unavailable. Please retry.")
    CONTROL_AUTH.audit("control_bureau_overview", item["username"], request,
                       count=len(result["items"]), matched=result["matched"])
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


@app.get("/api/control/analytics")
def control_analytics(request: Request):
    """Rich, privacy-safe operations analytics for the advanced dashboard."""
    item = CONTROL_AUTH.require(request)
    owner = item["role"] == "owner"
    finance_access = item["role"] in _CONTROL_FINANCE_ROLES
    now = datetime.utcnow()

    def _parse(dt):
        try:
            return datetime.fromisoformat(str(dt).replace("Z", ""))
        except Exception:
            return None

    total = len(DB_USERS)
    pending = sum(1 for u in DB_USERS if str(u.get("status", "pending")) == "pending")
    approved = sum(1 for u in DB_USERS if u.get("is_approved") or str(u.get("status")) == "approved")
    rejected = sum(1 for u in DB_USERS if str(u.get("status")) == "rejected")
    with_photo = sum(1 for u in DB_USERS if str(u.get("photo_status", "none")) not in {"none", ""})
    recorded_checks = sum(1 for u in DB_USERS if safety.has_verification_evidence(u))

    # gender split
    males = sum(1 for u in DB_USERS if str(u.get("gender", "")).lower().startswith("m"))
    females = sum(1 for u in DB_USERS if str(u.get("gender", "")).lower().startswith("f"))

    # signups last 14 days (sparkline)
    days = []
    for i in range(13, -1, -1):
        day = (now - timedelta(days=i)).date()
        c = 0
        for u in DB_USERS:
            d = _parse(u.get("created_at"))
            if d and d.date() == day:
                c += 1
        days.append({"date": day.isoformat(), "count": c})
    signups_today = days[-1]["count"] if days else 0
    signups_7d = sum(d["count"] for d in days[-7:])

    # top castes / states / districts
    def _top(field, n=8):
        counts: dict = {}
        for u in DB_USERS:
            key = str(u.get(field, "") or "—").strip() or "—"
            counts[key] = counts.get(key, 0) + 1
        return sorted(({"label": k, "count": v} for k, v in counts.items()),
                      key=lambda x: -x["count"])[:n]

    open_reports = sum(1 for r in DB_REPORTS if str(r.get("status", "open")) == "open")
    photos_pending = sum(1 for u in DB_USERS if str(u.get("photo_status", "none")) == "pending")

    # ⏳ Queue aging — an operations count, never a member-level list. How long
    # pending profiles have been waiting is the most actionable number here.
    AGING_BUCKETS = [("under_24h", 0, 24), ("1_3_days", 24, 72),
                     ("3_7_days", 72, 168), ("over_7_days", 168, None)]
    aging = [{"label": label, "count": 0} for label, _, _ in AGING_BUCKETS]
    oldest_hours = 0.0
    pending_with_date = 0
    for u in DB_USERS:
        if str(u.get("status", "pending")) != "pending":
            continue
        created = _parse(u.get("created_at"))
        if not created:
            continue
        pending_with_date += 1
        hours = max(0.0, (now - created).total_seconds() / 3600.0)
        oldest_hours = max(oldest_hours, hours)
        for index, (_label, low, high) in enumerate(AGING_BUCKETS):
            if hours >= low and (high is None or hours < high):
                aging[index]["count"] += 1
                break

    # 📉 Funnel — where members stall. Aggregate counts only, in descending
    # order; a later step can never exceed an earlier one because every step is
    # a subset of the members counted in the step before it.
    photo_ids = {str(u.get("tsap_id", "")).upper() for u in DB_USERS
                 if str(u.get("photo_status", "none")) not in {"none", ""}}
    approved_ids = {str(u.get("tsap_id", "")).upper() for u in DB_USERS
                    if u.get("is_approved") or str(u.get("status")) == "approved"}
    interest_senders = {str(r.get("from_id", "")).upper() for r in DB_INTERESTS}
    funnel = [
        {"step": "registered", "count": total},
        {"step": "photo_added", "count": len(photo_ids)},
        {"step": "approved", "count": len(approved_ids)},
        {"step": "sent_first_interest", "count": len(interest_senders & approved_ids)},
    ]

    # 💬 Engagement — request outcomes are reported as what members did, never
    # as an outcome or success signal about a person.
    interest_status: dict = {}
    for row in DB_INTERESTS:
        key = str(row.get("status", "pending")).strip().lower() or "pending"
        interest_status[key] = interest_status.get(key, 0) + 1
    saved_total = len(SAVED_SEARCHES)
    alerts_on = sum(1 for row in SAVED_SEARCHES
                    if row.get("alert") is True and str(row.get("alert_consent_at") or "").strip())
    trend_previous = sum(d["count"] for d in days[-14:-7])

    # The photo queue runs on its own clock: approving a photo does not approve
    # the profile, and the two waits are worked on two different screens.
    _photo_queue_age = queue_age.snapshot(DB_USERS, now)

    result = {
        "success": True, "role": item["role"], "generated_at": now.isoformat(),
        "totals": {
            "profiles": total, "pending": pending, "approved": approved, "rejected": rejected,
            "with_photo": with_photo, "recorded_checks": recorded_checks, "males": males, "females": females,
            "open_reports": open_reports, "photos_pending": photos_pending,
            "interests": len(DB_INTERESTS), "posts": len(DB_POSTS),
        },
        "signups": {"today": signups_today, "last_7d": signups_7d, "series": days},
        "top_castes": _top("caste"),
        "top_states": _top("state", 6),
        "top_districts": _top("district"),
        "queue_health": {
            "pending": pending, "photos_pending": photos_pending, "open_reports": open_reports,
        },
        "queue_aging": {
            "buckets": aging,
            # The flat keys below are the profile-approval side, which is what
            # this endpoint aged before the photo queue had an age of its own.
            "oldest_pending_hours": round(oldest_hours, 1),
            "pending_with_date": pending_with_date,
            "photos": {
                "oldest_pending_hours": _photo_queue_age["oldest_photo_hours"],
                "pending_with_date": _photo_queue_age["photos_pending_dated"],
            },
        },
        "funnel": funnel,
        "engagement": {
            "interests_total": len(DB_INTERESTS),
            "interest_status": [{"label": key, "count": value}
                                for key, value in sorted(interest_status.items(), key=lambda kv: -kv[1])],
            "saved_searches": saved_total,
            "saved_search_alerts_on": alerts_on,
            "shortlist_entries": len(DB_SAVES),
        },
        "trend": {"last_7d": signups_7d, "previous_7d": trend_previous,
                  "delta": (signups_7d - trend_previous)},
    }
    if finance_access:
        # Finance totals are aggregate-only; no per-user payment details are returned.
        # The checkout ledger and core DB historically used separate stores. Merge
        # by order id so the dashboard cannot under-count PayBox transactions or
        # double-count the mirrored row.
        core_rows = list(DB_PAYMENTS)
        core_keys = {str(row.get("pay_order_id") or row.get("order_id") or "")
                     for row in core_rows if str(row.get("pay_order_id") or row.get("order_id") or "")}
        checkout_rows = []
        for order in PP.PAY_ORDERS:
            order_key = str(order.get("id") or order.get("pay_order_id") or "")
            if order_key and order_key not in core_keys and str(order.get("status", "")).lower() in {"paid", "refunded"}:
                checkout_rows.append({
                    "order_id": order_key,
                    "amount": order.get("final_amount", order.get("amount", 0)),
                    "status": order.get("status"),
                    "paid_at": order.get("paid_at", ""),
                    "purpose": order.get("purpose", ""),
                })
        finance_rows = core_rows + checkout_rows
        paid = [p for p in finance_rows if str(p.get("status", "")).lower() in {"paid", "success", "captured", "completed"}]
        refunded = [p for p in finance_rows if str(p.get("status", "")).lower() == "refunded"]
        revenue = sum(float(p.get("amount", p.get("final_amount", 0)) or 0) for p in paid)
        plan_split: dict = {}
        for u in DB_USERS:
            pl = str(u.get("plan", "FREE") or "FREE")
            plan_split[pl] = plan_split.get(pl, 0) + 1
        result["revenue"] = {
            "total": round(revenue, 2), "payments": len(paid), "attempts": len(finance_rows),
            "refunded": len(refunded),
            "plan_split": [{"label": k, "count": v} for k, v in sorted(plan_split.items(), key=lambda x: -x[1])],
            "reconciliation": {
                "core_records": len(core_rows),
                "checkout_records": len(PP.PAY_ORDERS),
                "unmirrored_checkout_records": len(checkout_rows),
                "refunded_records": len(refunded),
                "pending_orders": sum(1 for o in PP.PAY_ORDERS if str(o.get("status")) in {"created", "claimed"}),
                "history_note": "Checkout orders are merged by order ID; an unmirrored record requires operator reconciliation.",
            },
        }
    if owner:
        result["audit"] = CONTROL_AUTH.audit_recent(30)
    return result


def _queue_approved_profile_publication(user: dict) -> dict:
    """Queue approved profile content only; a queue entry is not proof of delivery."""
    if not user or not user.get("is_approved"):
        return {"queued": False, "targets": [], "reason": "profile_not_approved"}
    if not publish_config().get("auto_post_on_approval", False):
        return {"queued": False, "targets": [], "reason": "auto_publish_disabled"}

    plan = post_targets(user)
    if not plan.get("routing_candidates"):
        return {"queued": False, "targets": [], "reason": "no_routing_destinations"}

    tsap_id = str(user.get("tsap_id", ""))
    private_photo = bool(user.get("photo_private") or user.get("privacy_mode") == "private")
    candidate_card = os.path.join(CARD_MEDIA_DIR, f"{tsap_id}.png")
    photo_path = candidate_card if not private_photo and os.path.isfile(candidate_card) else None
    result = enqueue(user, tsap_id, photo_path=photo_path)
    result["reason"] = "queued_for_delivery" if result.get("queued") else "queue_failed"
    user["publish_queued"] = bool(result.get("queued"))
    user["publish_targets"] = result.get("targets", [])
    user["publish_status"] = result["reason"]
    return result


@app.post("/api/control/profile/{tsap_id}/action")
def control_profile_action(tsap_id: str, payload: dict, request: Request):
    """Worker/owner: approve (auto-post) or reject a profile. Session + CSRF authed."""
    item = _control_write_guard(request, roles=_CONTROL_WRITE_ROLES)
    action = str((payload or {}).get("action", "")).strip().lower()
    note = str((payload or {}).get("note", ""))[:200]
    if action not in {"approve", "reject", "pending"}:
        raise HTTPException(400, "Invalid action — approve / reject / pending")
    user = next((u for u in DB_USERS if str(u.get("tsap_id")) == str(tsap_id)), None)
    if not user:
        raise HTTPException(404, "Profile not found")
    if item["role"] != "owner":
        if action not in {"approve", "reject"}:
            raise HTTPException(403, "Moderation staff may only approve or reject pending profiles")
        if str(user.get("status", "pending")) != "pending":
            raise HTTPException(409, "Only pending profiles can be changed by moderation staff")
    if action == "reject" and not note:
        raise HTTPException(400, "A rejection reason is required")
    if action == "approve":
        # A row whose gender disagrees with what the member submitted, or that a
        # reviewer flagged, is not approved on a guess. The member confirms first.
        _require_gender_confirmed(user)

    user_before = copy.deepcopy(user)
    publication: dict = {"queued": False, "targets": [], "reason": "not_applicable"}
    if action == "approve" and user.get("is_approved") and str(user.get("status") or "") == "approved":
        # A second approve is a no-op, not a second approval. Re-running it re-queues the
        # publish targets and writes a second audit row, so a double-click published twice
        # and read as two decisions. 200 with an explicit message, because the member is in
        # the state the caller asked for; the caller is told nothing changed.
        return {"success": True, "tsap_id": tsap_id, "status": "approved", "already_approved": True,
                "posted_to": [], "publish_targets": user.get("publish_targets", []),
                "publish_queued": bool(user.get("publish_queued")),
                "publish_reason": user.get("publish_status", ""), "count": 0,
                "message": "Already approved - nothing changed"}
    if action == "approve":
        _photo_gate = _photo_approval_gate(user)
        if not _photo_gate["ok"]:
            raise HTTPException(409, {
                "reason": _photo_gate["reason"],
                "photo_status": _photo_gate["photo_status"],
                "message_en": "This profile cannot be approved without its photo: approve the photo, or ask the member for one that passes.",
                "message_te": "ఫోటో లేకుండా ఈ ప్రొఫైల్‌ను ఆమోదించలేము. ఫోటో ఆమోదించండి లేదా సభ్యుడిని మంచి ఫోటో అడగండి.",
            })
        # Before the card rebuild below, so the card is built from an approved photo.
        _approve_photo_in_the_same_act(user)
        user["is_approved"] = True
        user["status"] = "approved"
        # An approved member must not be shown the reason they were rejected earlier: the
        # rejection is history, and the member's own page renders reject_note verbatim.
        # History is kept, not deleted - staff still need to see why the member was once
        # rejected - so the note and its date move to internal keys and the member-facing
        # pair is cleared.  The member payload is built from the profile fields the page
        # reads, not from every key on the record, so the moved note stays staff-side.
        if user.get("reject_note"):
            user["reject_note_before_approval"] = user.get("reject_note")
        if user.get("rejected_at"):
            user["rejected_at_before_approval"] = user.get("rejected_at")
        user["reject_note"] = ""
        user["rejected_at"] = ""
        try:
            route = route_profile(user)
            user["post_hashtags"] = route.get("hashtags", [])
        except Exception:
            user["post_hashtags"] = []
        user["posted_channels"] = []  # queued targets are not published results
        # Approval is the first point at which reviewed, non-private media may
        # enter a shareable card.  Rebuild from a transient validated path; the
        # path itself is never persisted.
        if not _regenerate_profile_card(user):
            user.clear()
            user.update(user_before)
            raise HTTPException(503, "Profile card could not be regenerated safely. Please try again.")
        # Commit the privacy-sensitive approval before any external publication
        # queue side effect. A failed core save must never report approval.
        if not _persist_core_state():
            user.clear()
            user.update(user_before)
            _regenerate_profile_card(user)
            raise HTTPException(503, "Profile moderation could not be saved safely. Please try again.")
        publication = _queue_approved_profile_publication(user)
        if not _persist_core_state():
            # Approval is already durable; discard only non-authoritative queue
            # metadata so a restart cannot claim delivery that was not recorded.
            for key in ("publish_queued", "publish_targets", "publish_status"):
                if key in user_before:
                    user[key] = user_before[key]
                else:
                    user.pop(key, None)
    elif action == "reject":
        user["is_approved"] = False
        user["status"] = "rejected"
        # The note is shown to the member verbatim, and the date with it: a note
        # with no date reads as a standing judgement rather than a decision made
        # on a day. The note itself is never rewritten here or on a resubmission.
        user["reject_note"] = note
        user["rejected_at"] = datetime.now(timezone.utc).isoformat()
        user["publish_queued"] = False
        if not _persist_core_state():
            user.clear()
            user.update(user_before)
            raise HTTPException(503, "Profile moderation could not be saved safely. Please try again.")
    else:
        user["status"] = "pending"
        if not _persist_core_state():
            user.clear()
            user.update(user_before)
            raise HTTPException(503, "Profile moderation could not be saved safely. Please try again.")

    targets = publication.get("targets", [])
    CONTROL_AUTH.audit("control_profile_" + action, item["username"], request,
                       tsap_id=tsap_id, queue_targets=len(targets), queued=bool(publication.get("queued")), note=note)
    if action == "approve":
        message = (f"✅ Approved — publish job queued for {len(targets)} configured destinations; delivery is not confirmed"
                   if publication.get("queued") else f"✅ Approved — not queued ({publication.get('reason')})")
    else:
        message = {"reject": "❌ Rejected", "pending": "↩️ Pending కి మార్చాం"}[action]
    return {"success": True, "tsap_id": tsap_id, "status": user.get("status"),
            "posted_to": [], "publish_targets": targets, "publish_queued": bool(publication.get("queued")),
            "publish_reason": publication.get("reason"), "count": len(targets), "message": message}


@app.post("/api/control/profile/{tsap_id}/upgrade")
def control_profile_upgrade(tsap_id: str, payload: dict, request: Request):
    """Staff plan activation uses the same four paid packs; plan credits never verify a profile."""
    item = _control_write_guard(request, roles=_CONTROL_FINANCE_ROLES)
    d = payload or {}
    plan_code = str(d.get("plan", "S_99")).strip().upper()
    paid_codes = {"S_99", "S_199", "S_299", "S_499"}
    if plan_code not in paid_codes:
        raise HTTPException(400, "Only the current paid consumer plans can be activated here")
    plan = INTEREST_PLANS[plan_code]
    expected_credits = int(plan["profiles"])
    if d.get("credits") is not None:
        try:
            submitted_credits = int(d["credits"])
        except (TypeError, ValueError):
            raise HTTPException(400, "Plan credits must be a number")
        if submitted_credits != expected_credits:
            raise HTTPException(400, f"{plan_code} includes exactly {expected_credits} interest-request credits")

    payment_mode = str(d.get("payment_mode", "") or "").strip().upper()
    allowed_payment_modes = {"UPI_QR", "PHONEPE", "GPAY", "BANK_TRANSFER", "CASH", "ADMIN_COMPLIMENTARY"}
    if payment_mode not in allowed_payment_modes:
        raise HTTPException(400, "Choose a recognized payment source before activating a plan")
    is_comped = payment_mode == "ADMIN_COMPLIMENTARY"
    amount = 0 if is_comped else int(plan["price"])
    try:
        submitted_amount = int(d["amount"]) if d.get("amount") is not None else amount
    except (TypeError, ValueError):
        raise HTTPException(400, "Payment amount must be a number")
    if not is_comped and submitted_amount != amount:
        raise HTTPException(400, f"{plan_code} price is ₹{amount}; amount mismatch")
    # A staff activation is an accounting action, not a free-form status toggle.
    # Paid/manual modes need a non-placeholder UTR, receipt, or proof reference;
    # complimentary grants require an explicit reason instead.
    utr = str(d.get("utr", "") or d.get("payment_proof", "") or "").strip()
    notes = str(d.get("notes", "") or "").strip()
    if is_comped:
        if len(notes) < 8:
            raise HTTPException(400, "A reason of at least 8 characters is required for a complimentary grant")
        utr = ""
    else:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ./_:-]{5,63}", utr) or not any(ch.isdigit() for ch in utr):
            raise HTTPException(400, "A valid UTR, receipt, or payment-proof reference is required for paid activation")
        duplicate_proof = any(
            str(row.get("utr", "") or "").strip().upper() == utr.upper()
            and str(row.get("status", "")).lower() not in {"refunded", "reversed"}
            for row in DB_PAYMENTS
        ) or any(
            str(row.get("utr", "") or "").strip().upper() == utr.upper()
            and str(row.get("status", "")).lower() not in {"refunded", "reversed"}
            for row in PP.PAY_ORDERS
        )
        if duplicate_proof:
            raise HTTPException(409, "This payment proof reference was already recorded; reconcile it before retrying")

    user = _find_user(tsap_id)
    if not user:
        raise HTTPException(404, f"Profile ID '{tsap_id}' not found")
    user_refs_before = list(DB_USERS)
    users_before = copy.deepcopy(DB_USERS)
    payments_before = copy.deepcopy(DB_PAYMENTS)
    pay_orders_before = copy.deepcopy(PP.PAY_ORDERS)

    user["plan"] = plan_code
    user["is_premium"] = True
    if not is_comped:
        user["has_paid"] = True
    user["credits"] = int(user.get("credits", 0) or 0) + expected_credits
    user["plan_expiry"] = (datetime.utcnow() + timedelta(days=int(plan["validity_days"]))).isoformat()
    user.setdefault("credit_history", []).append({
        "at": datetime.utcnow().isoformat(),
        "change": expected_credits,
        "reason": ("admin_complimentary_plan_" if is_comped else "admin_grant_") + plan_code,
        "by": item["username"],
        "mode": payment_mode,
        "utr": utr,
        "note": notes or f"Admin {('complimentary ' if is_comped else 'manual ')}plan grant: {plan_code} (+{expected_credits} request credits)",
    })

    order_id = f"ORD_MANUAL_{int(time.time())}_{random.randint(100, 999)}"
    pay_order = {
        "id": order_id,
        "order_id": order_id,
        "pay_order_id": order_id,
        "purpose": "credits",
        "ref": plan_code,
        "final_amount": amount,
        "tsap_id": user.get("tsap_id"),
        "full_name": user.get("full_name"),
        "phone": user.get("phone"),
        "plan": plan_code,
        "amount": amount,
        "status": "comped" if is_comped else "paid",
        "paid_via": payment_mode,
        "utr": utr,
        "payment_proof": utr,
        "payment_proof_status": "operator_recorded" if not is_comped else "not_applicable_complimentary",
        "created_at": datetime.utcnow().isoformat(),
        "notes": notes,
        "operator": item["username"],
    }
    PP.PAY_ORDERS.append(pay_order)
    DB_PAYMENTS.append(pay_order)

    plan_title = f"{plan['label']} (₹{plan['price']})"
    wa_text = (
        f"💐 నమస్కారం {user.get('full_name')} గారు!\n\n"
        f"మన వివాహ లో మీ {plan_title} plan యాక్టివేట్ అయ్యింది.\n"
        f"🪙 {expected_credits} interest-request credits జోడించబడ్డాయి; గడువు {plan['validity_days']} రోజులు.\n"
        "Plan activation does not verify identity or approve a profile. Contact details require profile-owner acceptance.\n"
        "Payment / complimentary status: " + ("complimentary grant — reason recorded" if is_comped else "payment proof recorded; provider confirmation is not implied")
    )
    wa_text_en = (
        f"💐 Hello {user.get('full_name')},\n\n"
        f"Your {plan_title} plan on Mana Vivaha has been activated.\n"
        f"🪙 {expected_credits} interest-request credits were added; the plan is valid for {plan['validity_days']} days.\n"
        "Plan activation does not verify identity or approve a profile. Contact details require profile-owner acceptance.\n"
        "Payment / complimentary status: " + ("complimentary grant — reason recorded" if is_comped else "payment proof recorded; provider confirmation is not implied")
    )
    if not _persist_core_state() or not PP._persist():
        _restore_user_snapshot(users_before, user_refs_before)
        DB_PAYMENTS[:] = payments_before
        PP.PAY_ORDERS[:] = pay_orders_before
        # Best-effort restoration of the two ledgers after an injected/storage failure.
        _persist_core_state()
        PP._persist()
        raise HTTPException(503, "Plan grant could not be saved safely. Please try again.")
    CONTROL_AUTH.audit("control_profile_upgrade", item["username"], request,
                       tsap_id=tsap_id, plan=plan_code, amount=amount, comped=is_comped,
                       payment_mode=payment_mode, proof_recorded=bool(utr),
                       reason_recorded=bool(notes), credits_added=expected_credits)

    return {
        "success": True, "tsap_id": user.get("tsap_id"), "full_name": user.get("full_name"),
        "plan": plan_code, "plan_title": plan_title, "credits": user["credits"],
        "credits_added": expected_credits, "plan_expiry": user.get("plan_expiry"),
        "comped": is_comped, "verification": safety.verification_badge(user),
        "wa_message": wa_text, "wa_message_en": wa_text_en,
        "message_telugu": f"{user.get('tsap_id')} కి {plan_title} active అయ్యింది (+{expected_credits} interest-request credits, {plan['validity_days']} రోజులు). Profile approval / identity verification వేరుగా ఉంటుంది.",
    }


@app.post("/api/control/profile/{tsap_id}/counselor-note")
def control_add_counselor_note(tsap_id: str, payload: dict, request: Request):
    """Admin/Worker Counselor Log: add timestamped call notes, interaction status & next callback date."""
    item = _control_write_guard(request, roles=_CONTROL_OWNER_ROLES)
    d = payload or {}
    stage = str(d.get("stage", "call_completed")).strip().lower()
    note_text = str(d.get("note", "") or "").strip()
    callback_at = str(d.get("callback_at", "") or "").strip()

    user = _find_user(tsap_id)
    if not user:
        raise HTTPException(404, f"Profile '{tsap_id}' not found")

    entry = {
        "id": f"NOTE_{int(time.time())}_{random.randint(100, 999)}",
        "at": datetime.utcnow().isoformat(),
        "operator": item["username"],
        "stage": stage,
        "note": note_text,
        "callback_at": callback_at
    }
    user.setdefault("counselor_notes", []).append(entry)
    user["crm_stage"] = stage
    user["crm_last_updated"] = datetime.utcnow().isoformat()
    if callback_at:
        user["crm_callback_at"] = callback_at

    CONTROL_AUTH.audit("counselor_note_added", item["username"], request,
                       tsap_id=tsap_id, stage=stage)
    try:
        DBSTORE.save(DBSTORE.snapshot(DB_USERS, DB_INTERESTS, DB_PAYMENTS, DB_OTPS,
                                      VERIFIED_PHONES, DB_VIEWS, DB_SAVES, DB_DIGEST, DB_REPORTS, DB_BLOCKS), force=True)
    except Exception:
        pass

    return {
        "success": True,
        "message": "కౌన్సిలర్ నోట్ విజయవంతంగా నమోదైంది",
        "entry": entry,
        "notes": user.get("counselor_notes", [])
    }


@app.get("/api/control/profile/{tsap_id}/counselor-notes")
def control_get_counselor_notes(tsap_id: str, request: Request):
    """Owner-only access to counselor notes and interaction history."""
    item = CONTROL_AUTH.require(request, roles=_CONTROL_OWNER_ROLES)
    user = _find_user(tsap_id)
    if not user:
        raise HTTPException(404, f"Profile '{tsap_id}' not found")
    return {
        "success": True,
        "tsap_id": tsap_id,
        "full_name": user.get("full_name"),
        "crm_stage": user.get("crm_stage", "new_lead"),
        "notes": user.get("counselor_notes", [])
    }


@app.get("/api/control/reports")
def control_reports(request: Request, limit: int = 50):
    """Session-authenticated moderation queue with reporter identity withheld from staff."""
    item = CONTROL_AUTH.require(request)
    limit = max(1, min(int(limit), 100))
    try:
        result = safety.moderation_queue(DB_REPORTS, DB_USERS, limit, member_state=member_state)
        if item["role"] != "owner":
            for report in result.get("items", []):
                report.pop("reporter_id", None)
        return {"success": True, **result}
    except Exception:
        return {"success": True, "items": [], "open": 0, "actions": []}


@app.post("/api/control/reports/{report_id}/resolve")
def control_report_resolve(report_id: str, payload: dict, request: Request):
    """Resolve a report with role-appropriate actions (session + CSRF protected)."""
    item = _control_write_guard(request, roles=_CONTROL_WRITE_ROLES)
    d = payload or {}
    action = str(d.get("action", "")).strip().lower()
    note = str(d.get("note", "")).strip()[:200]
    if action == "ban" and item["role"] != "owner":
        raise HTTPException(403, "Only an owner may permanently ban a profile")
    if not note:
        raise HTTPException(400, "A specific moderation note is required")
    # Resolution can update a target and bulk-close its other reports. Keep
    # original object identities so member indexes cannot retain a failed edit.
    selected = next((report for report in DB_REPORTS if isinstance(report, dict)
                     and str(report.get("id", "")) == str(report_id)), {})
    target_id = str(selected.get("target_id", ""))
    users_before = [(user, copy.deepcopy(user)) for user in DB_USERS
                    if target_id and str(user.get("tsap_id", "")) == target_id]
    reports_before = [(report, copy.deepcopy(report)) for report in DB_REPORTS
                      if isinstance(report, dict) and (report is selected or
                         (target_id and str(report.get("target_id", "")) == target_id
                          and str(report.get("status", "")) == "open"))]
    ok, msg, rec = safety.resolve_report(report_id, action, note,
                                         reports=DB_REPORTS, users=DB_USERS)
    if not ok:
        raise HTTPException(400, msg)
    if not _persist_core_state():
        for current, before in users_before + reports_before:
            if isinstance(current, dict):
                current.clear()
                current.update(before)
        raise HTTPException(503, "Report resolution could not be saved safely. Please retry.")
    CONTROL_AUTH.audit("control_report_resolve", item["username"], request,
                       report_id=report_id, moderation_action=action, note=note)
    return {"success": True, "action": msg, "report": rec}


@app.get("/api/control/spotlight/queue")
def control_spotlight_queue(request: Request, status: str = "all", limit: int = 50):
    """Owner-only queue for paid spotlight submissions and payment references."""
    item = CONTROL_AUTH.require(request, roles=_CONTROL_OWNER_ROLES)
    limit = max(1, min(int(limit), 100))
    all_promos = spotlight._load_spotlights()
    if status != "all":
        filtered = [p for p in all_promos if p.get("status") == status]
    else:
        filtered = all_promos
    filtered.sort(key=lambda x: str(x.get("submitted_at", "")), reverse=True)
    CONTROL_AUTH.audit("control_spotlight_queue", item["username"], request, status=status, count=len(filtered[:limit]))
    return {"success": True, "items": filtered[:limit], "total": len(filtered), "role": item["role"]}


@app.post("/api/control/spotlight/{promo_id}/action")
def control_spotlight_action(promo_id: str, payload: dict, request: Request):
    """Owner-only approval actions for paid spotlight promotions."""
    item = _control_write_guard(request, roles=_CONTROL_OWNER_ROLES)
    d = payload or {}
    action = str(d.get("action", "")).strip().lower()
    notes = str(d.get("notes", "")).strip()
    override_days = int(d.get("days", 0)) or None
    try:
        updated = spotlight.moderate_spotlight(
            promo_id=promo_id,
            action=action,
            moderator=item["username"],
            notes=notes,
            override_days=override_days
        )
        CONTROL_AUTH.audit("control_spotlight_action", item["username"], request, promo_id=promo_id, spotlight_action=action)
        return {"success": True, "item": updated, "message": f"Spotlight promotion {action}d successfully"}
    except Exception as e:
        raise HTTPException(400, str(e))


@app.get("/api/control/channels/coverage")
def control_channels_coverage(request: Request):
    """Owner view of how many channel destinations are actually configured.

    Counts configuration, not availability: a configured link is a link an
    operator saved, never proof that the Telegram or WhatsApp destination is
    live or that the bot can post to it.
    """
    item = CONTROL_AUTH.require(request, roles=_CONTROL_OWNER_ROLES)
    cov = CHAN.coverage()
    pending: list[str] = []
    for tier, row in (cov.get("by_tier") or {}).items():
        for key in row.get("pending_keys", [])[:8]:
            pending.append(f"{tier}:{key}")
    CONTROL_AUTH.audit("control_channels_coverage", item["username"], request,
                       total=cov.get("total", 0), routing_eligible=cov.get("routing_eligible", 0))
    return {
        "success": True,
        "total": cov.get("total", 0),
        "routing_eligible": cov.get("routing_eligible", 0),
        "with_whatsapp": cov.get("with_whatsapp", 0),
        "customized": cov.get("customized", 0),
        "by_tier": cov.get("by_tier", {}),
        "critical_gaps": cov.get("critical_gaps", []),
        "whatsapp_gaps": cov.get("whatsapp_gaps", []),
        "pending_sample": pending,
        "external_status_checked": False,
        "note": "Counts are configuration only. No external availability, bot permission "
                "or reachability is checked; blank WhatsApp destinations remain blank and are never guessed.",
    }


@app.get("/api/control/stories")

def control_stories(request: Request, status: str = "pending", limit: int = 50):
    """Owner-only member-story moderation queue (control session, not admin key)."""
    item = CONTROL_AUTH.require(request, roles=_CONTROL_OWNER_ROLES)
    status = (status or "").strip().lower()
    if status and status not in ("pending", "approved", "rejected"):
        raise HTTPException(400, "status: pending/approved/rejected (khali = anni)")
    limit = clamp_int(limit, "limit", 1, 200, 50)
    rows = [x for x in A11.STORIES if not status or x.get("status") == status]
    rows = list(reversed(rows[-limit:]))
    CONTROL_AUTH.audit("control_stories", item["username"], request, status=status or "all", count=len(rows))
    return {
        "success": True, "status": status or "all", "count": len(rows), "stories": rows,
        "review_note": "Approval is a publication decision only. Identity and relationship "
                       "details are not verified, and names are whatever the submitter supplied.",
    }


@app.post("/api/control/stories/{story_id}/action")
def control_story_action(story_id: str, payload: dict, request: Request):
    """Owner-only approve/reject for a member story (CSRF protected)."""
    item = _control_write_guard(request, roles=_CONTROL_OWNER_ROLES)
    d = payload or {}
    action = str(d.get("action", "")).strip().lower()
    note = str(d.get("note", "")).strip()
    try:
        updated = A11.review_story(story_id, action, note)
        CONTROL_AUTH.audit("control_story_action", item["username"], request,
                           story_id=story_id, story_action=action, note=note[:60])
        out = {"success": True, "story": updated,
               "message": f"Story {action}d successfully",
               "publication_note": "Approval publishes the story as submitted; it does not "
                                   "verify identity, relationship or consent."}
        if action == "approve":
            out["share_text"] = A11.story_share_text(updated)
        return out
    except Exception as e:
        raise HTTPException(400, str(e))


@app.get("/api/control/payouts/queue")
def control_payouts_queue(request: Request, status: str = "requested"):
    """Finance-only queue of referral payout requests and payment details."""
    item = CONTROL_AUTH.require(request, roles=_CONTROL_FINANCE_ROLES)
    res = payout_queue(status if status != "all" else "")
    CONTROL_AUTH.audit("control_payouts_queue", item["username"], request, status=status, count=res.get("count", 0))
    return {"success": True, **res, "role": item["role"]}


@app.post("/api/control/payouts/{request_id}/action")
def control_payout_action(request_id: str, payload: dict, request: Request):
    """Finance-only payout settlement (CSRF protected)."""
    item = _control_write_guard(request, roles=_CONTROL_FINANCE_ROLES)
    d = payload or {}
    action = str(d.get("action", "")).strip().lower()
    utr = str(d.get("utr", "")).strip()
    reason = str(d.get("reason", "")).strip()
    res = payout_action(request_id, action, DB_USERS, utr=utr, reason=reason)
    if not res.get("ok"):
        status_code = 503 if res.get("reason") == "persistence_failed" else 400
        raise HTTPException(status_code, res.get("message_telugu") or "Payout action failed")
    CONTROL_AUTH.audit("control_payout_action", item["username"], request, request_id=request_id, payout_action=action)
    return {"success": True, **res}


# ---------------------------------------------------------------- referral admin (plan v2.3 step 9)

def _referral_conn():
    import referral_ledger as RL
    return RL.connect()


@app.get("/api/control/referral/overview")
def control_referral_overview(request: Request):
    """Referral program overview: budget + daily-cap usage, pending totals,
    active bans, flagged members, kill-switch state."""
    item = CONTROL_AUTH.require(request)
    import referral_admin as RAdmin
    conn = _referral_conn()
    try:
        res = {
            "budget": RAdmin.budget_status(conn),
            "pending": RAdmin.pending_summary(conn),
            "active_bans": len(RAdmin.list_bans(conn, active_only=True)),
            "flagged_members": RAdmin.review_queue(conn)["count"],
            "rewards_killed": RAdmin.rewards_killed(conn),
        }
    finally:
        conn.close()
    CONTROL_AUTH.audit("control_referral_overview", item["username"], request)
    return {"success": True, **res, "role": item["role"]}


@app.get("/api/control/referral/review")
def control_referral_review(request: Request):
    """Review queue: members with an active engine flag (refund-rate freeze,
    early-cohort review) awaiting admin clear."""
    item = CONTROL_AUTH.require(request)
    import referral_admin as RAdmin
    conn = _referral_conn()
    try:
        res = RAdmin.review_queue(conn)
    finally:
        conn.close()
    CONTROL_AUTH.audit("control_referral_review", item["username"], request, count=res["count"])
    return {"success": True, **res, "role": item["role"]}


@app.post("/api/control/referral/member/{member_id}/flag-action")
def control_referral_flag_action(member_id: str, payload: dict, request: Request):
    """Admin clears an engine flag (freeze release / early-cohort clear).
    The engine re-arms on the next threshold crossing (CSRF protected)."""
    item = _control_write_guard(request, roles=_CONTROL_WRITE_ROLES)
    import referral_admin as RAdmin
    import referral_ledger as RL
    d = payload or {}
    action = str(d.get("action", "clear_flag")).strip().lower()
    flag = str(d.get("flag", "")).strip()
    reason = str(d.get("reason", "")).strip()
    if action != "clear_flag":
        raise HTTPException(400, "unknown flag action")
    conn = _referral_conn()
    try:
        try:
            res = RAdmin.admin_clear_flag(
                conn, member=member_id, flag=flag,
                admin=item["username"], reason=reason)
        except RL.LedgerError as exc:
            raise HTTPException(400, str(exc))
    finally:
        conn.close()
    CONTROL_AUTH.audit("control_referral_flag_action", item["username"], request,
                       member_id=member_id, flag=flag, cleared=res["cleared"])
    return {"success": True, **res}


@app.get("/api/control/referral/bans")
def control_referral_bans(request: Request, active: str = ""):
    """Cluster bans (active by default; active=all includes lifted)."""
    item = CONTROL_AUTH.require(request)
    import referral_admin as RAdmin
    conn = _referral_conn()
    try:
        bans = RAdmin.list_bans(conn, active_only=(active != "all"))
    finally:
        conn.close()
    CONTROL_AUTH.audit("control_referral_bans", item["username"], request, count=len(bans))
    return {"success": True, "bans": bans, "count": len(bans), "role": item["role"]}


@app.post("/api/control/referral/bans")
def control_referral_ban_create(payload: dict, request: Request):
    """Ban one cluster identifier (member / phone / device_hash /
    payer_instrument / payout_destination). Bans follow the identifier to
    any account that shares it (CSRF protected)."""
    item = _control_write_guard(request, roles=_CONTROL_WRITE_ROLES)
    import referral_admin as RAdmin
    import referral_ledger as RL
    d = payload or {}
    conn = _referral_conn()
    try:
        try:
            res = RAdmin.ban_cluster(
                conn, kind=str(d.get("kind", "")), value=str(d.get("value", "")),
                reason=str(d.get("reason", "")), admin=item["username"])
        except RL.LedgerError as exc:
            raise HTTPException(400, str(exc))
    finally:
        conn.close()
    CONTROL_AUTH.audit("control_referral_ban_create", item["username"], request,
                       kind=str(d.get("kind", "")), created=res["created"],
                       ban_id=res["ban"]["ban_id"])
    return {"success": True, **res}


@app.post("/api/control/referral/bans/{ban_id}/lift")
def control_referral_ban_lift(ban_id: str, payload: dict, request: Request):
    """Lift an active cluster ban (CSRF protected)."""
    item = _control_write_guard(request, roles=_CONTROL_WRITE_ROLES)
    import referral_admin as RAdmin
    import referral_ledger as RL
    d = payload or {}
    conn = _referral_conn()
    try:
        try:
            res = RAdmin.lift_ban(
                conn, ban_id=ban_id, admin=item["username"],
                reason=str(d.get("reason", "")))
        except RL.LedgerError as exc:
            raise HTTPException(400, str(exc))
    finally:
        conn.close()
    CONTROL_AUTH.audit("control_referral_ban_lift", item["username"], request,
                       ban_id=ban_id, lifted=res["lifted"])
    return {"success": True, **res}


@app.post("/api/control/referral/adjust")
def control_referral_adjust(payload: dict, request: Request):
    """Finance-only signed wallet adjustment in integer paise (positive
    credits, negative debits; applies to available immediately). Idempotent
    on adjust_id when the client supplies one (CSRF protected)."""
    item = _control_write_guard(request, roles=_CONTROL_FINANCE_ROLES)
    import referral_admin as RAdmin
    import referral_ledger as RL
    d = payload or {}
    amount = d.get("amount_paise")
    if isinstance(amount, bool) or not isinstance(amount, int):
        CONTROL_AUTH.audit("control_referral_adjust_rejected", item["username"], request,
                           member_id=str(d.get("member_id", "")),
                           reason="amount_paise must be integer paise")
        raise HTTPException(400, "amount_paise must be integer paise")
    resolved = referral_find_referrer(str(d.get("member_id", "")), DB_USERS)
    # Canonical wallet key: the resolved member's tsap_id (partner_id for
    # referral partners). An alias/phone/case-variant must credit the SAME
    # wallet the engine mints to, never a shadow key under the raw string.
    canonical = str((resolved or {}).get("tsap_id") or (resolved or {}).get("partner_id") or "").strip()
    if not canonical:
        # Ghost-recipient guard: never post a wallet entry to a member id
        # that resolves to nobody (typo protection on a money write).
        CONTROL_AUTH.audit("control_referral_adjust_rejected", item["username"], request,
                           member_id=str(d.get("member_id", "")), amount_paise=amount,
                           reason="unknown member_id")
        raise HTTPException(400, "unknown member_id")
    conn = _referral_conn()
    try:
        try:
            res = RAdmin.post_admin_adjust(
                conn, member=canonical, amount_paise=amount,
                reason=str(d.get("reason", "")), admin=item["username"],
                adjust_id=(str(d["adjust_id"]).strip() or None) if d.get("adjust_id") else None)
        except RL.LedgerError as exc:
            # Rejected money writes are audited too (9b config pattern): an
            # admin attempting an out-of-policy adjustment leaves a trace.
            CONTROL_AUTH.audit("control_referral_adjust_rejected", item["username"], request,
                               member_id=canonical, amount_paise=amount, reason=str(exc))
            raise HTTPException(400, str(exc))
    finally:
        conn.close()
    CONTROL_AUTH.audit("control_referral_adjust", item["username"], request,
                       member_id=str(d.get("member_id", "")), canonical=canonical,
                       amount_paise=amount, created=res["created"], key=res["key"])
    return {"success": True, **res}


@app.get("/api/control/referral/kill-switch")
def control_referral_kill_state(request: Request):
    """Kill-switch state: the admin pause on reward MINTS (clawbacks are
    never gated). The env flag stays the master enable."""
    item = CONTROL_AUTH.require(request)
    import referral_admin as RAdmin
    conn = _referral_conn()
    try:
        killed = RAdmin.rewards_killed(conn)
    finally:
        conn.close()
    CONTROL_AUTH.audit("control_referral_kill_state", item["username"], request)
    return {"success": True, "killed": killed, "role": item["role"]}


@app.post("/api/control/referral/kill-switch")
def control_referral_kill_set(payload: dict, request: Request):
    """Owner-only: pause or resume reward mints (CSRF protected)."""
    item = _control_write_guard(request, roles=_CONTROL_OWNER_ROLES)
    import referral_admin as RAdmin
    d = payload or {}
    killed = d.get("killed")
    if not isinstance(killed, bool):
        # Strict boolean: a truthy string/int must not silently pause mints.
        CONTROL_AUTH.audit("control_referral_kill_set_rejected", item["username"], request,
                           killed=killed)
        raise HTTPException(400, "killed must be a boolean")
    conn = _referral_conn()
    try:
        res = RAdmin.set_rewards_kill(conn, killed=killed, admin=item["username"])
    finally:
        conn.close()
    CONTROL_AUTH.audit("control_referral_kill_set", item["username"], request, killed=killed)
    return {"success": True, **res}


@app.get("/api/control/referral/config")
def control_referral_config_get(request: Request):
    """Amount config: hard caps, amounts effective today, scheduled
    lower-only overrides (effective the next UTC day)."""
    item = CONTROL_AUTH.require(request)
    import referral_admin as RAdmin
    conn = _referral_conn()
    try:
        res = RAdmin.get_config(conn)
    finally:
        conn.close()
    CONTROL_AUTH.audit("control_referral_config_get", item["username"], request)
    return {"success": True, **res, "role": item["role"]}


@app.post("/api/control/referral/config")
def control_referral_config_set(payload: dict, request: Request):
    """Owner-only: schedule a LOWER-ONLY amount override (integer paise,
    strictly below the current effective value, effective the next UTC
    day; past ledger rows never change). CSRF protected."""
    item = _control_write_guard(request, roles=_CONTROL_OWNER_ROLES)
    import referral_admin as RAdmin
    import referral_ledger as RL
    d = payload or {}
    value = d.get("value_paise")
    if isinstance(value, bool) or not isinstance(value, int):
        raise HTTPException(400, "value_paise must be integer paise")
    conn = _referral_conn()
    try:
        try:
            res = RAdmin.set_config(
                conn, key=str(d.get("key", "")), value_paise=value,
                reason=str(d.get("reason", "")), admin=item["username"])
        except RL.LedgerError as exc:
            # Rejected config writes are audited too (Arena R1): an admin
            # attempting an out-of-policy amount must leave a trace.
            CONTROL_AUTH.audit("control_referral_config_set_rejected",
                               item["username"], request,
                               key=str(d.get("key", "")), value_paise=value,
                               reason=str(exc))
            raise HTTPException(400, str(exc))
    finally:
        conn.close()
    CONTROL_AUTH.audit("control_referral_config_set", item["username"], request,
                       key=str(d.get("key", "")), value_paise=value)
    return {"success": True, **res}


@app.post("/api/control/referral/reconcile")
def control_referral_reconcile_run(request: Request):
    """Owner|finance: run step-10 reconciliation now. A mint-side mismatch
    pauses mints (kill switch, admin='reconciliation'); never auto-clears."""
    item = _control_write_guard(request, roles=_CONTROL_FINANCE_ROLES)
    import referral_reconcile as REC
    import referral_bind as RBmod
    import referral_attribute as RA
    conn = _referral_conn()
    try:
        store = RBmod.LiveStore(DB_USERS, PP.PAY_ORDERS, REFERRAL.PAYOUTS)
        # Reason-preserving attribution seam: 'repeat_commission' against an
        # existing pair is the consistent state, and the check reads why.
        res = REC.run_reconciliation(
            conn, attribute_fn=lambda ev: RA.evaluate(ev, store), orders=PP.PAY_ORDERS)
    finally:
        conn.close()
    CONTROL_AUTH.audit("control_referral_reconcile", item["username"], request,
                       ok=res["ok"], froze_mints=res["froze_mints"])
    return {"success": True, **res}


@app.post("/api/control/referral/backfill")
def control_referral_backfill(payload: dict, request: Request):
    """Owner-only: mint the commission a capture lost to the order-hold aging
    (Arena #293). One payment id per call; runs the ordinary mint path
    (budget, freezes, duplicate guard) after re-checking eligibility NOW.
    Honours an owner freeze, never clears one. CSRF protected, audited."""
    item = _control_write_guard(request, roles=_CONTROL_OWNER_ROLES)
    import referral_backfill as BF
    import referral_bind as RBmod
    import referral_attribute as RA
    pid = (payload or {}).get("payment_id")
    if not isinstance(pid, str) or not pid.strip() or len(pid.strip()) > 128:
        raise HTTPException(400, "payment_id must be a non-empty string")
    conn = _referral_conn()
    try:
        store = RBmod.LiveStore(DB_USERS, PP.PAY_ORDERS, REFERRAL.PAYOUTS)
        res = BF.backfill_aged_capture(
            conn, payment_id=pid.strip(), attribute_fn=lambda ev: RA.evaluate(ev, store))
    finally:
        conn.close()
    CONTROL_AUTH.audit("control_referral_backfill" if res["ok"] else "control_referral_backfill_refused",
                       item["username"], request, payment_id=pid.strip(),
                       reason=res["reason"])
    return {"success": bool(res["ok"]), **res}


@app.post("/api/control/referral/reconcile/ack")
def control_referral_reconcile_ack(payload: dict, request: Request):
    """Owner-only: acknowledge a PENDING reconciliation item (aged capture or
    pre-baseline unrecorded skip). Append-only; mismatches and freezes are
    never ackable. CSRF protected, audited."""
    item = _control_write_guard(request, roles=_CONTROL_OWNER_ROLES)
    import referral_reconcile as REC
    import referral_bind as RBmod
    import referral_attribute as RA
    payload = payload or {}
    kind, pid, note = payload.get("kind"), payload.get("payment_id"), payload.get("note", "")
    if not isinstance(kind, str) or not isinstance(pid, str) or not isinstance(note, str):
        raise HTTPException(400, "kind, payment_id and note must be strings")
    conn = _referral_conn()
    try:
        store = RBmod.LiveStore(DB_USERS, PP.PAY_ORDERS, REFERRAL.PAYOUTS)
        res = REC.acknowledge_pending(
            conn, kind=kind, payment_id=pid, admin=item["username"], note=note,
            attribute_fn=lambda ev: RA.evaluate(ev, store), orders=PP.PAY_ORDERS)
    finally:
        conn.close()
    CONTROL_AUTH.audit("control_referral_reconcile_ack" if res["ok"] else "control_referral_reconcile_ack_refused",
                       item["username"], request, kind=kind, payment_id=pid.strip()[:128],
                       reason=res["reason"])
    return {"success": bool(res["ok"]), **res}


@app.get("/api/control/referral/reconcile")
def control_referral_reconcile_latest(request: Request):
    """Latest persisted reconciliation run. Any control role reads the
    summary; mismatch DETAIL (per-member balances, payment/referrer ids) is
    owner|finance only (Arena #293 R1: worker/moderator/support must not
    read wallet internals)."""
    item = CONTROL_AUTH.require(request)
    import referral_reconcile as REC
    conn = _referral_conn()
    try:
        res = REC.latest_run(conn)
    finally:
        conn.close()
    if item["role"] not in _CONTROL_FINANCE_ROLES:
        res = {"run_id": res["run_id"], "at": res["at"], "ok": res["ok"],
               "checks": {name: {"ok": c["ok"]} for name, c in res["checks"].items()},
               "detail_restricted": True}
    CONTROL_AUTH.audit("control_referral_reconcile_get", item["username"], request)
    return {"success": True, **res, "role": item["role"]}


@app.get("/api/control/castes")
def control_castes_list(request: Request):
    """Control Portal: Castes & Community Hubs overview with counts and subcastes."""
    item = CONTROL_AUTH.require(request)
    from channels_config import CASTE_CLUSTERS, CHANNELS, _routing_is_explicit
    clusters_data = []
    for cl in CASTE_CLUSTERS:
        key = cl["key"]
        en = cl["en"]
        te = cl["te"]
        cat = cl.get("category", "OC")
        members = list(cl.get("members", []))
        males = sum(1 for u in DB_USERS if (str(u.get("caste", "")).lower() in [m.lower() for m in members] or key in str(u.get("caste", "")).lower()) and str(u.get("gender", "")).lower() in ["groom", "male"])
        females = sum(1 for u in DB_USERS if (str(u.get("caste", "")).lower() in [m.lower() for m in members] or key in str(u.get("caste", "")).lower()) and str(u.get("gender", "")).lower() in ["bride", "female"])
        mixed_channel = CHANNELS.get(f"c_{key}")
        bride_channel = CHANNELS.get(f"c_{key}_bride") or mixed_channel
        groom_channel = CHANNELS.get(f"c_{key}_groom") or mixed_channel
        clusters_data.append({
            "key": key,
            "en": en,
            "te": te,
            "category": cat,
            "members": members,
            "split": cl.get("split", False),
            "males": males,
            "females": females,
            "total": males + females,
            "routing_eligible": bool(
                (bride_channel and _routing_is_explicit(bride_channel))
                or (groom_channel and _routing_is_explicit(groom_channel))
            ),
            "channel_bride": (bride_channel or {}).get("username", ""),
            "channel_groom": (groom_channel or {}).get("username", ""),
        })
    return {"success": True, "castes": clusters_data, "total_castes": len(clusters_data)}


@app.get("/api/control/matchmaker/{profile_id}")
def control_matchmaker(
    profile_id: str,
    request: Request,
    caste: str = "",
    district: str = "",
    state: str = "",
    education: str = "",
    job: str = "",
    min_score: int = 0,
    age_min: int = 0,
    age_max: int = 0,
    salary_min: int = 0,
    photo_only: int = 0,
    verified_only: int = 0,
    limit: int = 50,
):
    """Owner-only match search by an exact profile ID; returns protected contact details."""
    item = CONTROL_AUTH.require(request, roles=_CONTROL_OWNER_ROLES)
    pid = profile_id.strip().upper()
    me = next((u for u in DB_USERS if str(u.get("tsap_id", "")).strip().upper() == pid), None)
    if not _is_approved_profile(me):
        raise HTTPException(404, "Approved profile ID not found")

    target_gender = "Groom" if str(me.get("gender", "")).lower() in ["bride", "female"] else "Bride"
    pool = [
        u for u in DB_USERS
        if _is_approved_profile(u)
        and u.get("tsap_id") != me.get("tsap_id")
        and (not u.get("gender") or str(u.get("gender", "")).lower() == target_gender.lower())
        and not safety.is_blocked(me["tsap_id"], u.get("tsap_id", ""), DB_BLOCKS)
    ]

    # Member-entered name/gothram text never determines profile eligibility.
    kept = list(pool)

    # Filter conditions
    _fcastes = [x.strip().lower() for x in (caste or "").split(",") if x.strip()]
    _fdists = [x.strip().lower() for x in (district or "").split(",") if x.strip()]
    _fedu = [x.strip().lower() for x in (education or "").split(",") if x.strip()]
    _fjobs = [x.strip().lower() for x in (job or "").split(",") if x.strip()]

    def _sal_val(v):
        try:
            return float(str(v).replace(",", "").strip().split()[0])
        except Exception:
            return 0.0

    filtered = []
    for c in kept:
        try:
            _age = int(interest_rules.member_age(c) or 0)
        except Exception:
            _age = 0
        if age_min and _age and _age < age_min:
            continue
        if age_max and _age and _age > age_max:
            continue
        if _fcastes and str(c.get("caste", "")).lower() not in _fcastes:
            continue
        if _fdists and str(c.get("district", "")).lower() not in _fdists:
            continue
        if state and str(c.get("state", "")) != state:
            continue
        if _fedu and str(c.get("education", "")).lower() not in _fedu:
            continue
        if _fjobs and str(c.get("job", "")).lower() not in _fjobs:
            continue
        if salary_min and _sal_val(c.get("salary", 0)) < salary_min:
            continue
        if photo_only and not _has_profile_photo(c):
            continue
        if verified_only and not safety.has_verification_evidence(c):
            continue
        filtered.append(c)

    # Filtered member profiles; a separately purchased, active boost may affect placement.
    matches = topmatch.find_top_matches_v2(me, filtered, limit=min(limit, 100), min_score=min_score)
    matches.sort(key=lambda r: A11.boost_rank_key(r.get("profile", {})), reverse=True)

    results = []
    for m in matches:
        p = m.pop("profile", {})
        # Astrology output is deliberately unavailable here. Search must not turn
        # member-entered star/rasi fields into a compatibility number or a chart.
        # The real-document review flow lives at /porutham and is owner-gated.
        guna_res = None

        # Facts listed by both members; no inferred match reasons or suitability verdict.
        observations = list(m.get("observations") or [])[:4]
        details_summary = " • ".join(observations[:3]) if observations else "తనిఖీ చేయడానికి రెండు profiles లో వివరాలు లేవు"

        m.update({
            "tsap_id": p.get("tsap_id"),
            "full_name": p.get("full_name"),
            "phone": p.get("phone", ""),
            "gender": p.get("gender"),
            "age": p.get("age"),
            "height": p.get("height", ""),
            "caste": p.get("caste"),
            "sub_caste": p.get("sub_caste", ""),
            "gothram": p.get("gothram", ""),
            "star": p.get("star", ""),
            "rasi": p.get("rasi", ""),
            "district": p.get("district"),
            "state": p.get("state"),
            "education": p.get("education"),
            "job": p.get("job"),
            "salary": p.get("salary", ""),
            "marital_status": p.get("marital_status"),
            "photo_url": p.get("photo_url") or (p.get("photo_urls", [None])[0] if isinstance(p.get("photo_urls"), list) and p.get("photo_urls") else None),
            "is_verified": safety.has_verification_evidence(p),
            "verification": safety.verification_badge(p)["level"],
            "ashtakoota_total_36": None,
            "porutham_checks_passed": None,
            "porutham_checks_total": None,
            "gunamelanam_basis": None,
            "gunamelanam_doshas": [],
            "jathakam_status": "review_required",
            "observations": observations,
            "details_summary": details_summary,
            "recommendation_telugu": "ℹ️ సభ్యులు అందించిన వివరాలను పరిశీలించి, కుటుంబంతో మాట్లాడి మీ నిర్ణయం తీసుకోండి; ఇది match verdict కాదు.",
        })
        results.append(m)

    # Build ready-to-copy Notepad lines
    copy_notepad_lines = [
        f"{r['full_name']} -- {r['phone']} ({r['tsap_id']} • {r['caste']} • {r['age']}y • {r['job']})"
        for r in results
    ]

    CONTROL_AUTH.audit("control_matchmaker_view", item["username"], request, target_id=me.get("tsap_id"), matches_count=len(results))
    return {
        "success": True,
        "candidate": {
            "tsap_id": me.get("tsap_id"),
            "full_name": me.get("full_name"),
            "gender": me.get("gender"),
            "age": me.get("age"),
            "height": me.get("height", ""),
            "caste": me.get("caste"),
            "sub_caste": me.get("sub_caste", ""),
            "gothram": me.get("gothram", ""),
            "star": me.get("star", ""),
            "rasi": me.get("rasi", ""),
            "district": me.get("district"),
            "state": me.get("state"),
            "education": me.get("education"),
            "job": me.get("job"),
            "salary": me.get("salary", ""),
            "phone": me.get("phone", ""),
            "photo_url": me.get("photo_url") or (me.get("photo_urls", [None])[0] if isinstance(me.get("photo_urls"), list) and me.get("photo_urls") else None),
            "is_verified": safety.has_verification_evidence(me),
            "verification": safety.verification_badge(me)["level"],
        },
        "count": len(results),
        "results": results,
        "copy_notepad_text": "\n".join(copy_notepad_lines),
        "message_telugu": f"🎯 {me.get('full_name')} ({me.get('tsap_id')}) కి {len(results)} అనుకూలమైన సంబంధాలు దొరికాయి",
    }


@app.get("/api/control/directory")
def control_directory(
    request: Request,
    q: str = "",
    gender: str = "",
    caste: str = "",
    district: str = "",
    status: str = "all",
    date_range: str = "all",
    date_from: str = "",
    date_to: str = "",
    payment_status: str = "all",
    verification_status: str = "all",
    photo_filter: str = "all",
    marital_filter: str = "all",
    profession_filter: str = "all",
    include_contact: bool = False,
    limit: int = 100,
    offset: int = 0,
):
    """Owner-only directory; contact disclosure is an explicit audited action."""
    item = CONTROL_AUTH.require(request, roles=_CONTROL_OWNER_ROLES)
    limit = max(1, min(int(limit), 500))
    if include_contact:
        CONTROL_AUTH.audit("control_directory_contact_view", item.get("username", "owner"), request,
                          query=q[:80], returned_limit=limit, offset=offset)
    offset = max(0, int(offset))

    today_str = datetime.utcnow().strftime("%Y-%m-%d")
    yesterday_str = (datetime.utcnow() - timedelta(days=1)).strftime("%Y-%m-%d")
    week_ago_str = (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%d")
    month_prefix = today_str[:7]

    summary = {
        "total_all": len(DB_USERS),
        "today_count": sum(1 for u in DB_USERS if str(u.get("created_at", ""))[:10] == today_str),
        "yesterday_count": sum(1 for u in DB_USERS if str(u.get("created_at", ""))[:10] == yesterday_str),
        "last_7days_count": sum(1 for u in DB_USERS if str(u.get("created_at", ""))[:10] >= week_ago_str),
        "paid_count": sum(1 for u in DB_USERS if u.get("is_premium") or str(u.get("plan", "FREE")).upper() not in ("FREE", "", "NONE")),
        "unpaid_count": sum(1 for u in DB_USERS if not (u.get("is_premium") or str(u.get("plan", "FREE")).upper() not in ("FREE", "", "NONE"))),
        "verified_count": sum(1 for u in DB_USERS if safety.has_verification_evidence(u)),
        "photo_count": sum(1 for u in DB_USERS if _has_profile_photo(u)),
        "pending_count": sum(1 for u in DB_USERS if str(u.get("status", "pending")) == "pending"),
    }

    items = list(DB_USERS)

    # 1. Status filter
    if status and status != "all":
        items = [u for u in items if str(u.get("status", "pending")) == status or (status == "approved" and u.get("is_approved"))]

    # 2. Date Range filter
    if date_range == "today":
        items = [u for u in items if str(u.get("created_at", ""))[:10] == today_str]
    elif date_range == "yesterday":
        items = [u for u in items if str(u.get("created_at", ""))[:10] == yesterday_str]
    elif date_range in ("7days", "last_7_days"):
        items = [u for u in items if str(u.get("created_at", ""))[:10] >= week_ago_str]
    elif date_range in ("month", "this_month"):
        items = [u for u in items if str(u.get("created_at", ""))[:10].startswith(month_prefix)]
    elif date_range == "custom":
        if date_from:
            items = [u for u in items if str(u.get("created_at", ""))[:10] >= date_from]
        if date_to:
            items = [u for u in items if str(u.get("created_at", ""))[:10] <= date_to]

    # 3. Payment / Plan filter
    if payment_status == "paid":
        items = [u for u in items if u.get("is_premium") or str(u.get("plan", "FREE")).upper() not in ("FREE", "", "NONE")]
    elif payment_status in ("unpaid", "free"):
        items = [u for u in items if not (u.get("is_premium") or str(u.get("plan", "FREE")).upper() not in ("FREE", "", "NONE"))]

    # 4. Verification filter
    if verification_status == "verified":
        items = [u for u in items if safety.has_verification_evidence(u)]
    elif verification_status == "unverified":
        items = [u for u in items if not safety.has_verification_evidence(u)]

    # 5. Photo filter
    if photo_filter == "with_photo":
        items = [u for u in items if _has_profile_photo(u)]
    elif photo_filter == "no_photo":
        items = [u for u in items if not _has_profile_photo(u)]

    # 6. Marital filter
    if marital_filter == "first_marriage":
        items = [u for u in items if str(u.get("marital_status", "")).lower().strip() in ("pelli kaledu", "never married", "unmarried", "single", "", "పెళ్లి కాలేదు")]
    elif marital_filter in ("second_marriage", "remarriage"):
        items = [u for u in items if str(u.get("marital_status", "")).lower().strip() not in ("pelli kaledu", "never married", "unmarried", "single", "", "పెళ్లి కాలేదు")]

    # 6b. Profession filter
    if profession_filter == "housewife":
        items = [u for u in items if any(k in str(u.get("job", "")).lower() or k in str(u.get("education_detail", "")).lower() for k in ("housewife", "homemaker", "గృహిణి", "not working", "none", "looking", "intlo", "no job"))]
    elif profession_filter == "it_software":
        items = [u for u in items if any(k in str(u.get("job", "")).lower() for k in ("software", "it", "developer", "engineer", "tech", "programmer", "data", "cloud", "tester", "qa"))]
    elif profession_filter == "govt":
        items = [u for u in items if any(k in str(u.get("job", "")).lower() for k in ("govt", "government", "teacher", "bank", "railway", "police", "officer", "public", "revenue", "clerk", "collector"))]
    elif profession_filter == "business":
        items = [u for u in items if any(k in str(u.get("job", "")).lower() for k in ("business", "self", "entrepreneur", "shop", "real estate", "contractor", "trader"))]

    # 7. Gender filter
    if gender:
        items = [u for u in items if str(u.get("gender", "")).lower() == gender.lower()]

    # 8. Caste filter — matched by cluster, not by substring; see caste_matches.
    if caste:
        c_low = [x.strip().lower() for x in caste.split(",") if x.strip()]
        if c_low:
            items = [u for u in items if caste_matches((u.get("caste", ""), u.get("sub_caste", "")), c_low)]

    # 9. District filter
    if district:
        d_low = [x.strip().lower() for x in district.split(",") if x.strip()]
        items = [u for u in items if any(d in str(u.get("district", "")).lower() or d in str(u.get("current_city", "")).lower() for d in d_low)]

    # 10. Keyword search
    if q.strip():
        ql = q.strip().lower()
        items = [
            u for u in items
            if ql in str(u.get("tsap_id", "")).lower()
            or ql in str(u.get("full_name", "")).lower()
            or ql in str(u.get("phone", ""))
            or ql in str(u.get("caste", "")).lower()
            or ql in str(u.get("sub_caste", "")).lower()
            or ql in str(u.get("district", "")).lower()
            or ql in str(u.get("gothram", "")).lower()
            or ql in str(u.get("job", "")).lower()
            or ql in str(u.get("education", "")).lower()
        ]

    items.sort(key=lambda u: str(u.get("created_at", "")), reverse=True)
    total = len(items)
    rows = []
    for u in items[offset:offset + limit]:
        rows.append({
            "tsap_id": u.get("tsap_id"),
            "full_name": u.get("full_name"),
            "gender": u.get("gender"),
            "age": u.get("age"),
            "dob": u.get("dob", ""),
            "caste": u.get("caste"),
            "sub_caste": u.get("sub_caste", ""),
            "gothram": u.get("gothram", ""),
            "star": u.get("star", ""),
            "rasi": u.get("rasi", ""),
            "marital_status": u.get("marital_status", "Pelli Kaledu"),
            "children": "" if is_never_married_status(u.get("marital_status")) else u.get("children", ""),
            "district": u.get("district"),
            "state": u.get("state"),
            "education": u.get("education"),
            "job": u.get("job"),
            "salary": u.get("salary", ""),
            # Contact values stay masked unless the owner deliberately enables
            # audited outreach disclosure for this directory load.
            "phone": u.get("phone", "") if include_contact else "",
            "phone_masked": mask_phone(u.get("phone", "")),
            "contact_revealed": bool(include_contact),
            "status": str(u.get("status", "pending")),
            # The directory deliberately shows every record, and showing them all
            # indistinguishably was the defect: a departed member, a banned member and a
            # member awaiting review read the same in the row. This is the word the badge
            # and the exported sheet read, so the row can be acted on without guessing.
            "member_state": member_state(u),
            "plan": str(u.get("plan", "FREE") or "FREE"),
            "plan_name": {"S_99": "స్వాగతం (Silver)", "S_199": "శుభారంభం (Gold)", "S_299": "కళ్యాణం (Platinum)", "S_499": "కళ్యాణ వైభోగం (Diamond)", "S_999": "మంగళసూత్రం (VIP)"}.get(str(u.get("plan", "FREE")), str(u.get("plan", "FREE"))),
            "is_premium": bool(u.get("is_premium") or str(u.get("plan", "FREE")).upper() not in ("FREE", "", "NONE")),
            "is_verified": safety.has_verification_evidence(u),
            "verification": safety.verification_badge(u)["level"],
            "photo_url": u.get("photo_url") or (u.get("photo_urls", [None])[0] if isinstance(u.get("photo_urls"), list) and u.get("photo_urls") else None),
            "created_at": u.get("created_at", ""),
            "credits": u.get("credits", 0),
        })

    return {
        "success": True,
        "total": total,
        "count": len(rows),
        "offset": offset,
        "limit": limit,
        "summary": summary,
        "profiles": rows,
    }


@app.get("/api/control/astro-check")
def control_astro_check(boy_id: str, girl_id: str, request: Request):
    """Admin-only astrology evidence status; never a star-only calculation."""
    item = CONTROL_AUTH.require(request, roles=_CONTROL_OWNER_ROLES)
    u_boy = _find_user(boy_id.strip().upper())
    u_girl = _find_user(girl_id.strip().upper())
    if not u_boy:
        raise HTTPException(404, f"Boy profile '{boy_id}' not found")
    if not u_girl:
        raise HTTPException(404, f"Girl profile '{girl_id}' not found")

    # Do not turn member-entered star/rasi values into an astrology result.
    # The control screen can record the evidence state, but never manufactures a
    # chart, score, or Porutham verdict.
    por_res = _jathakam_result_unavailable(u_girl.get("tsap_id", ""), u_boy.get("tsap_id", ""))

    # Same Gothram Check
    boy_gothram = str(u_boy.get("gothram") or "").strip()
    girl_gothram = str(u_girl.get("gothram") or "").strip()
    same_gothram = (boy_gothram.casefold() == girl_gothram.casefold()) if boy_gothram and girl_gothram else None
    porutham_text = "🎯 *Porutham లెక్కించలేదు:* నిజమైన జాతక పత్రం మరియు తగిన professional రివ్యూ అవసరం."
    verdict_text = "ℹ️ Profile star/rasi fields నుంచి score, chart లేదా marriage verdict సృష్టించలేదు."

    # Format a shareable reference report without filling missing data with guessed results.
    wa_lines = [
        "🪔 *మన వివాహ — Astrology evidence status*",
        "═══════════════════════════",
        f"• *వరుడు:* {u_boy.get('full_name') or u_boy.get('tsap_id') or '—'} ({u_boy.get('tsap_id') or '—'}) • నక్షత్రం: {u_boy.get('star') or '—'} • రాశి: {u_boy.get('rasi') or '—'} • గోత్రం: {boy_gothram or '—'}",
        f"• *వధువు:* {u_girl.get('full_name') or u_girl.get('tsap_id') or '—'} ({u_girl.get('tsap_id') or '—'}) • నక్షత్రం: {u_girl.get('star') or '—'} • రాశి: {u_girl.get('rasi') or '—'} • గోత్రం: {girl_gothram or '—'}",
        "───────────────────────────",
        porutham_text,
        verdict_text,
    ]

    if same_gothram is True:
        wa_lines.append(f"⚠️ *గోత్ర గమనిక:* ఇద్దరూ ఇచ్చిన గోత్ర వివరాలు ఒకేలా ఉన్నాయి ({boy_gothram}); సంప్రదాయం గురించి మీ కుటుంబ పెద్దలు/పురోహితులతో చర్చించండి.")
    elif same_gothram is False:
        wa_lines.append("ℹ️ అందించిన గోత్ర వివరాలు వేర్వేరు. ఇతర జాతక వివరాలు మరియు సంప్రదాయాలను విడిగా పరిశీలించండి.")
    else:
        wa_lines.append("ℹ️ గోత్ర వివరాలు సరిపోల్చడానికి అందుబాటులో లేవు.")

    wa_lines.extend([
        "───────────────────────────",
        f"🌐 *ప్రొఫైల్ లింకులు:* https://manavivaha.in/search/{u_boy.get('tsap_id')} & https://manavivaha.in/search/{u_girl.get('tsap_id')}",
    ])
    configured_support = os.getenv("SUPPORT_WHATSAPP", "").strip()
    if configured_support:
        wa_lines.append(f"📞 Configured support contact: {configured_support}")
    wa_lines.append("_ఈ నివేదిక సాంప్రదాయ సూచిక మాత్రమే; వివరాలు మరియు నిర్ణయాలను స్వతంత్రంగా నిర్ధారించండి. మన వివాహ_")

    return {
        "success": True,
        "boy": safe_user(u_boy),
        "girl": safe_user(u_girl),
        "porutham": por_res,
        "same_gothram": same_gothram,
        "wa_report_text": "\n".join(wa_lines)
    }


@app.get("/api/control/demand-matrix")
def control_demand_matrix(request: Request):
    """Control Portal: Caste Demand & Gender Supply Balance Matrix."""
    item = CONTROL_AUTH.require(request)
    caste_map = defaultdict(lambda: {"brides": 0, "grooms": 0, "recorded_checks": 0})
    for u in DB_USERS:
        if not is_marketplace_demand(u):
            # A departed member and a member who has just married are both live records and
            # neither is demand. Counting them makes a community look better supplied - or
            # more short of grooms - than it is, which is a decision made on a wrong number.
            continue
        c = str(u.get("caste", "Other")).strip() or "Other"
        g = str(u.get("gender", "Bride")).capitalize()
        if g in ("Groom", "Male"):
            caste_map[c]["grooms"] += 1
        else:
            caste_map[c]["brides"] += 1
        if safety.has_verification_evidence(u):
            caste_map[c]["recorded_checks"] += 1

    results = []
    for c, data in sorted(caste_map.items(), key=lambda x: x[1]["brides"] + x[1]["grooms"], reverse=True):
        tot = data["brides"] + data["grooms"]
        b = data["brides"]
        g = data["grooms"]
        ratio = round(b / max(1, g), 2)
        health = "balanced" if 0.8 <= ratio <= 1.25 else ("high_groom_demand" if ratio > 1.25 else "high_bride_demand")
        results.append({
            "caste": c,
            "total": tot,
            "brides": b,
            "grooms": g,
            "ratio": ratio,
            "recorded_checks": data["recorded_checks"],
            "health": health,
            "health_telugu": {
                "balanced": "⚖️ సమతుల్యం (Balanced)",
                "high_groom_demand": "🤵 వరుల కొరత (High Groom Demand)",
                "high_bride_demand": "👰 వధువుల కొరత (High Bride Demand)"
            }.get(health, "సమతుల్యం")
        })

    return {
        "success": True,
        "total_castes": len(results),
        "matrix": results
    }


@app.get("/api/control/high-intent-leads")
def control_high_intent_leads(request: Request, limit: int = 50):
    """Owner-only access to unpaid-member contact details; does not imply purchase intent."""
    item = CONTROL_AUTH.require(request, roles=_CONTROL_OWNER_ROLES)
    # A call sheet is work on a person, and every row carries their phone number. A member
    # who has left, one the team removed, and one who has just married are all not work for
    # a caller: the record is out of this list entirely rather than shown with a label,
    # because a label on a phone number still hands the number to whoever opens the sheet.
    unpaid = [u for u in DB_USERS if is_call_sheet_member(u)
              and not (u.get("is_premium") or str(u.get("plan", "FREE")).upper() not in ("FREE", "", "NONE"))]
    unpaid.sort(key=lambda u: str(u.get("created_at", "")), reverse=True)

    rows = []
    for u in unpaid[:limit]:
        phone = u.get("phone", "")
        full_name = u.get("full_name", "")
        tsap_id = u.get("tsap_id", "")
        wa_msg = f"💐 నమస్కారం {full_name} గారు!\n\nమన వివాహ లో మీ ప్రొఫైల్ ({tsap_id}) కి మ్యాచ్‌లు పెరుగుతున్నాయి. నమోదు ఉచితం — మొదటి 3 ఆసక్తి రిక్వెస్ట్‌లు ఉచితం. ప్లాన్ ధరలు ఇక్కడ చూడవచ్చు: https://manavivaha.in/pricing (చెల్లింపు ఇంకా తెరవలేదు). సంప్రదింపు వివరాలు ప్రొఫైల్ యజమాని అంగీకరించిన తర్వాతే కనిపిస్తాయి."
        rows.append({
            "tsap_id": tsap_id,
            "full_name": full_name,
            "gender": u.get("gender"),
            "age": u.get("age"),
            "caste": u.get("caste"),
            "district": u.get("district"),
            "phone": phone,
            "created_at": u.get("created_at", ""),
            "wa_discount_msg": wa_msg
        })

    return {
        "success": True,
        "total_high_intent": len(rows),
        "leads": rows
    }


@app.post("/api/control/profiles/add")
def control_add_profile(payload: dict, request: Request):
    """Owner-only assisted profile creation, with member consent recorded server-side."""
    item = _control_write_guard(request, roles=_CONTROL_OWNER_ROLES)
    d = payload or {}
    full_name = str(d.get("full_name", "")).strip()
    if not full_name:
        raise HTTPException(400, "Full name required")
    raw_gender = str(d.get("gender", "")).strip().capitalize()
    if raw_gender not in {"Bride", "Groom"}:
        raise HTTPException(400, "Choose a valid gender")
    gender = raw_gender

    full_name = clean(full_name, 60, "control_add_profile:full_name")
    raw_age = str(d.get("age") or "").strip()
    try:
        age = int(raw_age) if raw_age else None
    except ValueError:
        raise HTTPException(400, "Age must be a whole number")
    if age is not None and not (21 if gender == "Groom" else 18) <= age <= 100:
        raise HTTPException(400, f"Age must be at least {21 if gender == 'Groom' else 18} for this profile")
    height = clean(d.get("height", ""), 12, "control_add_profile:height")
    religion = req_choice(d.get("religion"), "religion", MP.RELIGIONS)
    community_options = MP.castes_for(religion)["castes"]
    if str(d.get("caste", "")).strip() in MP.legacy_communities(religion):
        # A label retired from the offered list stays valid for a profile that holds it.
        caste = str(d.get("caste", "")).strip()
    elif str(d.get("caste", "")).strip() == "Other / self-described":
        caste = clean(d.get("caste_custom", ""), 100, "control_add_profile:caste_custom")
        if len(caste) < 2:
            raise HTTPException(400, "Enter the member-provided community name")
    else:
        caste = req_choice(d.get("caste"), "caste", community_options)
    if str(d.get("sub_caste", "")).strip() == "Other / self-described":
        sub_caste = clean(d.get("sub_caste_custom", ""), 100, "control_add_profile:sub_caste_custom")
        if len(sub_caste) < 2:
            raise HTTPException(400, "Enter the member-provided subgroup name")
    else:
        raw_subcaste = str(d.get("sub_caste", "")).strip()
        known_subcastes = community_subcastes_for(religion, caste)
        if known_subcastes and raw_subcaste:
            sub_caste = req_choice(raw_subcaste, "sub_caste", known_subcastes, required=False, default="")
        else:
            sub_caste = clean(raw_subcaste, 100, "control_add_profile:sub_caste")
    gothram = clean(d.get("gothram", ""), 100, "control_add_profile:gothram")
    star = clean(d.get("star", ""), 50, "control_add_profile:star")
    rasi = clean(d.get("rasi", ""), 50, "control_add_profile:rasi")
    education = clean(d.get("education", ""), 60, "control_add_profile:education")
    job = clean(d.get("job", ""), 100, "control_add_profile:job")
    salary = clean(d.get("salary", ""), 40, "control_add_profile:salary")
    state = str(d.get("state", "")).strip().upper()
    district = clean(d.get("district", ""), 80, "control_add_profile:district")
    district = canonicalize_district(state, district)
    if state not in {"TS", "AP", "Other"}:
        raise HTTPException(400, "Choose a valid state or region")
    if state == "TS" and district and district not in TS_DISTRICTS_LIST:
        raise HTTPException(400, "District does not match the selected state")
    if state == "AP" and district and district not in AP_DISTRICTS_LIST:
        raise HTTPException(400, "District does not match the selected state")
    if not district:
        raise HTTPException(400, "Choose the member-provided district or location")
    about_myself = clean(d.get("about_myself", ""), 600, "control_add_profile:about_myself")
    photo_url = clean(d.get("photo_url", ""), 300, "control_add_profile:photo_url")
    phone = req_phone(d.get("phone", ""), "phone")
    if not req_bool(d.get("consent_confirmed")):
        raise HTTPException(400, "Confirm that the member consented to this profile entry")
    marital_status = clean(d.get("marital_status", ""), 40, "control_add_profile:marital_status")
    children = clean(d.get("children", ""), 20, "control_add_profile:children")
    
    with _REGISTER_LOCK:
        if any(u.get("phone") == phone and not u.get("seed_source") for u in DB_USERS):
            raise HTTPException(409, "A profile already exists with this phone number")
        # One minter for every new member: the admin path used to build its own sequential ID, which
        # would have kept the walkable range growing from this route alone.
        tsap_id = unique_tsap_id(caste)
        
        user = {
            "tsap_id": tsap_id,
            "full_name": full_name,
            "gender": gender,
            "age": age,
            "height": height,
            "marital_status": marital_status,
            "children": children,
            "religion": religion,
            "caste": caste,
            "sub_caste": sub_caste,
            "gothram": gothram,
            "star": star,
            "rasi": rasi,
            "education": education,
            "job": job,
            "salary": salary,
            "state": state,
            "district": district,
            "phone": phone,
            "phone_last4": phone[-4:],
            "phone_masked": mask_phone(phone),
            "phone_verified": False,
            "about_myself": about_myself,
            "photo_url": photo_url,
            "is_approved": False,
            "is_verified": False,
            "status": "pending",
            "plan": "FREE",
            "credits": 3,
            "created_at": datetime.utcnow().isoformat(),
            "consent_confirmed": True,
            "consent_confirmed_at": datetime.utcnow().isoformat(),
            "consent_version": "staff-profile-entry-v1",
        }

        code = f"{caste[:3].upper()}{random.randint(1000, 9999)}"
        user["my_referral_code"] = code

        # 🛡️ P3 hardening (defense-in-depth, consistency w/ the Phase 13
        # /api/profile/update fix): this admin-only Control Portal creator built
        # every field with a bare .strip(), unlike the public /api/register path
        # which always runs free-text fields through clean() (HTML-tag +
        # javascript:/onerror= stripping). Requires an elevated admin/staff
        # credential to reach (_control_write_guard above), so the practical
        # risk is low, but sanitize anyway for consistency across every write path.
        for _k, _n in (("full_name", 60), ("caste", 100), ("sub_caste", 100), ("gothram", 100),
                       ("star", 50), ("rasi", 50), ("education", 60), ("job", 100), ("salary", 40),
                       ("district", 80), ("about_myself", 600), ("photo_url", 300)):
            if _k in user:
                user[_k] = clean(user.get(_k), _n, "control_add_profile:" + _k)

        try:
            route = route_profile(user)
            user["routing_targets"] = route.get("usernames", [])
            user["posted_channels"] = []
            user["post_hashtags"] = route.get("hashtags", [])
        except Exception:
            user["routing_targets"] = []
            user["posted_channels"] = []
            user["post_hashtags"] = []
        
        DB_USERS.append(user)
        _reindex_users()
        if not DBSTORE.save(DBSTORE.snapshot(DB_USERS, DB_INTERESTS, DB_PAYMENTS, DB_OTPS,
                                             VERIFIED_PHONES, DB_VIEWS, DB_SAVES, DB_DIGEST, DB_REPORTS, DB_BLOCKS), force=True):
            DB_USERS.remove(user)
            _reindex_users()
            raise HTTPException(503, "Profile could not be saved safely; no profile was accepted. Please retry.")

    CONTROL_AUTH.audit("control_add_profile", item["username"], request, tsap_id=tsap_id, caste=caste, name=full_name)
    return {"success": True, "tsap_id": tsap_id, "status": "pending", "is_approved": False,
            "is_verified": False, "phone_verified": False,
            "profile": {"tsap_id": tsap_id, "status": "pending"},
            "message": f"Profile {tsap_id} created for review. No channel post was sent."}


@app.get("/api/control/vendors")
def control_vendors_list(request: Request, status: str = "pending"):
    """Owner-only vendor review queue; records come from storage, never demo fixtures."""
    item = _control_owner_session_guard(request)
    status = str(status or "pending").strip().lower()
    if status not in {"pending", "active", "kit_ready", "rejected", "expired", "all"}:
        raise HTTPException(400, "Invalid vendor status")
    result = vendor_queue(status)
    CONTROL_AUTH.audit("control_vendor_queue", item["username"], request,
                       status=status, count=result.get("count", 0))
    return {"success": True, **result, "status": status}


@app.get("/api/control/vendors/revenue")
def control_vendors_revenue(request: Request):
    """Owner-only aggregate vendor figures; no vendor records are fabricated."""
    item = _control_owner_session_guard(request)
    result = vendor_revenue()
    CONTROL_AUTH.audit("control_vendor_revenue_view", item["username"], request)
    return {"success": True, **result}


@app.post("/api/control/vendors/{vendor_id}/action")
def control_vendor_action(vendor_id: str, payload: dict, request: Request):
    """Owner-session + CSRF protected manual review of vendor payment/listing status."""
    item = _control_owner_session_guard(request, mutating=True)
    import vendors as VND
    vendor = next((v for v in VND.VENDORS if str(v.get("id", "")) == vendor_id), None)
    if not vendor:
        raise HTTPException(404, "Vendor not found")
    data = payload or {}
    action = str(data.get("action", "")).strip().lower()
    if action in {"approve", "reject"} and vendor.get("status") != "pending":
        raise HTTPException(409, "Only pending vendor applications can be approved or rejected")
    if action == "approve":
        utr = str(data.get("utr", "")).strip()
        if not re.fullmatch(r"[A-Za-z0-9/-]{6,64}", utr):
            raise HTTPException(400, "Enter the actual payment reference from the reviewed receipt")
        result = activate_vendor(vendor_id, package=str(data.get("package", "")), utr=utr)
    elif action == "reject":
        reason = str(data.get("reason", "")).strip()
        if len(reason) < 5:
            raise HTTPException(400, "A clear rejection reason is required")
        result = reject_vendor(vendor_id, reason)
    elif action == "expire":
        previous = copy.deepcopy(vendor)
        vendor["status"] = "expired"
        if not vendors_save_state().get("ok"):
            vendor.clear()
            vendor.update(previous)
            result = {"ok": False, "reason": "persistence_failed",
                      "message_telugu": "⚠️ Vendor expiry could not be saved safely. Please try again."}
        else:
            result = {"ok": True, "vendor": vendor,
                      "message_telugu": "⏳ %s listing expire చేశాం" % vendor.get("business_name", "Vendor")}
    else:
        raise HTTPException(400, "Action must be approve, reject, or expire")
    if not result.get("ok"):
        status_code = 404 if result.get("reason") == "not_found" else 503 if result.get("reason") == "persistence_failed" else 400
        raise HTTPException(status_code, str(result.get("reason") or "Vendor action failed"))
    CONTROL_AUTH.audit("control_vendor_action", item["username"], request,
                       vendor_id=vendor_id, decision=action,
                       package=(result.get("vendor") or {}).get("package", ""))
    return {"success": True, **result}


@app.get("/api/control/ads")
def control_ads_list(request: Request, status: str = "all"):
    """Owner-only ad campaign management."""
    item = CONTROL_AUTH.require(request, roles=_CONTROL_OWNER_ROLES)
    cands = list(reversed(ADS.CAMPAIGNS))
    if status and status != "all":
        cands = [c for c in cands if c.get("status") == status]
    stats = ADS.ads_stats()
    return {"success": True, "campaigns": cands, "stats": stats, "count": len(cands)}


@app.post("/api/control/ads/create")
def control_ads_create(payload: dict, request: Request):
    """Create a pending campaign for a real, active vendor; never invent payment data."""
    item = _control_write_guard(request, roles=_CONTROL_OWNER_ROLES)
    d = payload or {}
    vendor_id = str(d.get("vendor_id", "")).strip()
    if not vendor_id:
        raise HTTPException(400, "An existing vendor ID is required")
    import vendors as VND
    vendor = next((v for v in VND.VENDORS if str(v.get("id", "")) == vendor_id), None)
    if not vendor_is_active_listing(vendor):
        raise HTTPException(404, "An active registered vendor was not found")

    try:
        days = req_int(d.get("days"), "days", ADS.RATES["min_days"], ADS.RATES["max_days"])
    except HTTPException:
        raise
    districts = d.get("districts") or []
    if isinstance(districts, str):
        districts = [part.strip() for part in districts.split(",") if part.strip()]
    if not isinstance(districts, list):
        raise HTTPException(400, "districts must be a list or comma-separated string")
    slots = d.get("slots") or ["matches_sidebar"]
    if not isinstance(slots, list):
        raise HTTPException(400, "slots must be a list")
    result = ADS.create_campaign(
        vendor_id=vendor_id,
        title=str(d.get("title", "")).strip(),
        level=str(d.get("level", "")).strip().lower(),
        days=days,
        districts=[str(value).strip() for value in districts if str(value).strip()],
        state=str(d.get("state", "")).strip(),
        slots=[str(value).strip() for value in slots],
        image_url=str(d.get("image_url", "")).strip(),
        banner_url=str(d.get("banner_url", "")).strip(),
        video_url=str(d.get("video_url", "")).strip(),
        offer=str(d.get("offer", "")).strip(),
        link=str(d.get("link", "")).strip(),
    )
    if not result.get("success"):
        raise HTTPException(400, result.get("message_telugu") or "Campaign could not be created")
    campaign = result["campaign"]
    CONTROL_AUTH.audit("control_create_ad", item["username"], request,
                       cid=campaign.get("id"), vendor_id=vendor_id, amount=campaign.get("amount"))
    return result


@app.post("/api/control/ads/{cid}/action")
def control_ads_action(cid: str, payload: dict, request: Request):
    """Owner-only ad campaign moderation and updates."""
    item = _control_write_guard(request, roles=_CONTROL_OWNER_ROLES)
    d = payload or {}
    action = str(d.get("action", "")).strip().lower()
    if action == "approve":
        campaign = ADS.get_campaign(cid)
        if not campaign:
            raise HTTPException(404, "Campaign not found")
        if campaign.get("status") != "pending":
            raise HTTPException(409, "Only pending campaigns can be approved")
        utr = str(d.get("utr", "")).strip()
        if not re.fullmatch(r"[A-Za-z0-9/-]{6,64}", utr):
            raise HTTPException(400, "Enter the actual payment reference (6–64 letters/numbers)")
        res = ADS.approve_campaign(cid, utr, int(d.get("days", 0) or 0))
    elif action in ["pause", "resume", "expire", "reject"]:
        res = ADS.campaign_action(cid, action, str(d.get("reason", "")))
    elif action == "update":
        res = ADS.update_campaign(cid, d.get("patch") or d)
    else:
        raise HTTPException(400, "Invalid action")
    if not res.get("success"):
        raise HTTPException(400, res.get("message_telugu") or "Failed")
    CONTROL_AUTH.audit("control_ad_action", item["username"], request, cid=cid, ad_action=action)
    return res


@app.get("/api/ads/list")
def api_ads_list(slot: str = "matches_sidebar", district: str = "", state: str = "", limit: int = 3):
    """Targeted multiple ads for district/state/slot."""
    return ADS.serve_list(slot, district, state, limit)




# 🌊 WAVE 26 — GLOBAL SAFETY NET: ekkada crash aina Telugu JSON (raw 500 never).
#    User ki easy message + ref code (support ki chepthe admin log lo chusthadu).
@app.exception_handler(Exception)
async def _telugu_500_handler(request: Request, exc: Exception):
    try:
        import traceback as _tb
        ref = "ERR-%s" % datetime.utcnow().strftime("%d%H%M%S")
        try:
            abuse_log("unhandled_500", safe_request_path(request), {"ref": ref, "err": redact_review_tokens(str(exc))[:160]})
        except Exception:
            pass
        print(redact_review_tokens(f"[500 {ref}] {safe_request_path(request)}: {exc!r}"))
        print(redact_review_tokens(_tb.format_exc())[-1500:])
    except Exception:
        ref = "ERR-?"
    return JSONResponse(status_code=500, content={
        "success": False, "error": "server_error", "ref": ref,
        "message_telugu": "⚠️ కొంచెం technical problem (ref: %s) — మళ్లీ try చెయ్యండి, కాకపోతే support కి ref code పంపండి 🙏" % ref})

# Generated cards, uploaded photos, and voice intros contain member data. Do not
# mount their storage directories as public StaticFiles: every filename would
# bypass profile, privacy, owner, and moderator checks. Voice intros are served
# through the guarded /voice/{filename} route below, like photos and cards.
try:
    os.makedirs(CARD_MEDIA_DIR, exist_ok=True)
    os.makedirs(PHOTO_MEDIA_DIR, exist_ok=True)
    os.makedirs(VOICE_MEDIA_DIR, exist_ok=True)                                      # 🎙️ WAVE 11
except Exception as _e:
    print("[STATIC] media dir setup skip:", _e)


def _has_profile_photo(profile: object) -> bool:
    """Truthful "this profile really has a photo" check 🖼️

    `photo_urls` is a list, and a profile registered without an upload used to be stored
    as `[""]` — a non-empty list, so `u.get("photo_urls")` was truthy and photo-less
    profiles were counted and filtered as if they had a photo (admin `photo_count`,
    `with_photo` / `no_photo` filters, public search `photo_only`). An empty string is
    not a photo, so only values with real content count.
    """
    if not isinstance(profile, dict):
        return False
    values = [profile.get("photo_url")]
    raw = profile.get("photo_urls")
    if isinstance(raw, list):
        values.extend(raw)
    elif raw:
        values.append(raw)
    return any(isinstance(value, str) and value.strip() for value in values)


def _media_filename(value: object, prefix: str) -> str:
    """Accept only a bare same-site media path; reject external URLs and traversal."""
    raw = str(value or "").strip()
    if not raw or len(raw) > 240 or "\\" in raw:
        return ""
    try:
        parsed = urllib.parse.urlsplit(raw)
    except ValueError:
        return ""
    if parsed.scheme or parsed.netloc or parsed.query or parsed.fragment:
        return ""
    match = re.fullmatch(re.escape(prefix) + r"([A-Za-z0-9._-]{1,180})", parsed.path)
    if not match:
        return ""
    filename = match.group(1)
    if filename in {".", ".."} or ".." in filename:
        return ""
    return filename


def _media_file(directory: str, filename: str) -> str:
    """Resolve a one-component media filename without allowing path escape."""
    root = os.path.realpath(directory)
    path = os.path.realpath(os.path.join(root, filename))
    if os.path.dirname(path) != root or not os.path.isfile(path):
        raise HTTPException(404, "Media not found")
    return path


_CARD_LOCK = threading.RLock()


# Approving a profile approves its photo in the same act.
#
# Every pending member has photo_status "pending", and the approval route used to set
# only is_approved and status. The card is rebuilt during approval, so a member was
# published with a monogram where their face belongs - a faceless profile in front of
# their own community. A second confirmation step is the thing a reviewer clicks past,
# which is how that happens; so the photo decision travels with the profile decision,
# and the route refuses rather than publishing a card with no photograph.
_PHOTO_STATUSES_THAT_BLOCK_APPROVAL = {"rejected", "quarantined", "blocked", "removed"}


def _photo_approval_gate(user: Dict[str, Any]) -> Dict[str, Any]:
    """Whether this member's photo may be approved in the same act, and why not."""
    status = str(user.get("photo_status") or "").strip().lower()
    if status in _PHOTO_STATUSES_THAT_BLOCK_APPROVAL:
        return {"ok": False, "reason": "PHOTO_NOT_APPROVABLE", "photo_status": status}
    if not str(user.get("photo_url") or "").strip():
        return {"ok": False, "reason": "PHOTO_REQUIRED", "photo_status": status or "none"}
    return {"ok": True, "reason": "", "photo_status": status}


def _approve_photo_in_the_same_act(user: Dict[str, Any]) -> None:
    """Set the photo approved BEFORE anything rebuilds the card.

    Order is the whole point: the card is built from the profile's current moderation
    state, so approving the photo after the rebuild produces a monogram card that is
    then stored as if it carried the face. The same fields the photo review route sets
    are set here, so the two paths cannot disagree about what "approved" means.
    """
    user["photo_status"] = "approved"
    user["has_photo"] = True
    user["photo_urls"] = [user.get("photo_url")] if user.get("photo_url") else []
    user["photo_reason"] = ""
    user["photo_reason_te"] = ""


def _regenerate_profile_card(profile: Dict[str, Any]) -> bool:
    """Serialize card replacement so concurrent upload/moderation cannot race the target file."""
    with _CARD_LOCK:
        return _regenerate_profile_card_locked(profile)


def _regenerate_profile_card_locked(profile: Dict[str, Any]) -> bool:
    """Build the card from the current moderation/privacy state.

    Durable profiles contain only ``/photos/...`` web references.  Pillow gets
    an internal path on a short-lived copy, never on the profile that is saved
    or returned by an API.  Pending/private/rejected media therefore produces a
    truthful monogram card, while approval can safely replace it with the
    reviewed photo.
    """
    tsap_id = str(profile.get("tsap_id") or "").strip().upper()
    if not tsap_id or not create_pro_card:
        return False
    try:
        os.makedirs(CARD_MEDIA_DIR, exist_ok=True)
    except Exception:
        profile["card_generated"] = False
        profile["card_url"] = ""
        profile["card_error"] = "card_storage_unavailable"
        return False
    target = os.path.join(CARD_MEDIA_DIR, f"{tsap_id}.png")
    temporary = f"{target}.tmp-{secrets.token_hex(8)}.png"
    card_input = copy.deepcopy(profile)
    card_input["photo_path"] = ""
    card_input["photo_url"] = ""

    is_public_photo = (
        bool(profile.get("is_approved"))
        and str(profile.get("photo_status") or "").lower() == "approved"
        and not bool(profile.get("photo_private") or profile.get("privacy_mode") == "private")
    )
    if is_public_photo:
        filename = _media_filename(profile.get("photo_url"), "/photos/")
        if not filename:
            profile["card_generated"] = False
            profile["card_url"] = ""
            profile["card_error"] = "approved_photo_missing"
            try:
                os.remove(target)
            except OSError:
                pass
            return False
        try:
            card_input["photo_path"] = _media_file(PHOTO_MEDIA_DIR, filename)
        except HTTPException:
            # Never silently replace an approved photo with a monogram and then
            # claim that the reviewed-photo card is live.
            profile["card_generated"] = False
            profile["card_url"] = ""
            profile["card_error"] = "approved_photo_missing"
            try:
                os.remove(target)
            except OSError:
                pass
            return False
        else:
            card_input["photo_url"] = ""  # internal path is the only image source

    # P1-9: the same card without the photo, for a viewer who may see the birth facts
    # but not the photo. Restricting privacy must not make a member disappear from the
    # lists that render a card, so a per-viewer-photo member still has something to show.
    variant_target = os.path.join(CARD_MEDIA_DIR, f"{tsap_id}-nophoto.png")
    variant_temporary = f"{variant_target}.tmp-{secrets.token_hex(8)}.png"
    try:
        variant_input = copy.deepcopy(profile)
        variant_input["photo_path"] = ""
        variant_input["photo_url"] = ""
        create_pro_card(variant_input, variant_temporary)
        os.replace(variant_temporary, variant_target)
    except Exception:
        try:
            os.remove(variant_temporary)
        except OSError:
            pass
        try:
            os.remove(variant_target)
        except OSError:
            pass

    try:
        create_pro_card(card_input, temporary)
        os.replace(temporary, target)
        profile["card_generated"] = True
        profile["card_url"] = f"/cards/{tsap_id}.png"
        profile["card_generated_at"] = datetime.utcnow().isoformat()
        profile.pop("card_error", None)
        return True
    except Exception:
        try:
            os.remove(temporary)
        except OSError:
            pass
        # Never leave an old photo-bearing card reachable after a privacy or
        # moderation transition failed to rebuild.
        try:
            os.remove(target)
        except OSError:
            pass
        profile["card_generated"] = False
        profile["card_url"] = ""
        # Keep storage topology out of durable/member-visible metadata.
        profile["card_error"] = "card_generation_failed"
        return False


PUBLIC_PHOTO_CACHE_CONTROL = "public, max-age=300"


def _refuse_erased_media(filename: str, message: str) -> None:
    """Refuse a media file whose owner was erased, whoever is asking.

    Erasure unlinks the bytes, but an unlink can fail, and once the row is blanked it no
    longer points at the file, so nothing on the row would stop the file being served. What
    still names the owner is the profile id every upload is prefixed with, the basenames a
    failed unlink left queued, and the ledger for an id whose row is gone. Staff are refused
    too: a moderation path is not a reason to hand back a photograph of somebody who asked
    to be erased. The answer is the route's own not-found, so a refusal does not confirm
    that the file ever existed.
    """
    try:
        owner = ERASURE.erased_media_owner(filename, DB_USERS, ERASURE_LEDGER.erased_ids())
    except Exception as exc:  # pragma: no cover - the check must not take the route down
        print("[ERASURE] media ownership check failed for %s: %s" % (filename, str(exc)[:120]),
              file=sys.stderr)
        owner = ""
    if owner:
        raise HTTPException(404, message)


@app.get("/photos/{filename}")
def guarded_profile_photo(filename: str, request: Request):
    """Serve approved public profile photos; keep private, pending, and selfie media gated."""
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,180}", filename) or ".." in filename:
        raise HTTPException(404, "Photo not found")
    _refuse_erased_media(filename, "Photo not found")
    photo_owners, selfie_owners = [], []
    for profile in DB_USERS:
        if not isinstance(profile, dict):
            continue
        raw_values = profile.get("photo_urls", []) if isinstance(profile.get("photo_urls"), list) else []
        values = [profile.get("photo_url"), *raw_values]
        if any(_media_filename(value, "/photos/") == filename for value in values):
            photo_owners.append(profile)
        if _media_filename(profile.get("selfie_url"), "/photos/") == filename:
            selfie_owners.append(profile)
    owners = photo_owners + [u for u in selfie_owners if u not in photo_owners]
    cms_public_reference = False
    try:
        for page in CMS.list_pages(True):
            cms_public_reference |= any(_media_filename(value, "/photos/") == filename
                                        for value in (page.get("photos") or []))
        for story in CMS.list_stories("", True, 100):
            cms_public_reference |= _media_filename(story.get("photo"), "/photos/") == filename
    except Exception:
        cms_public_reference = False

    is_private = any(bool(u.get("photo_private") or u.get("privacy_mode") == "private") for u in owners)
    # CMS can publish standalone media, but cannot promote member-owned photos
    # past privacy, approval, activity or selfie restrictions.
    member_photo_public = (
        bool(photo_owners) and not selfie_owners and not is_private
        and all(_is_approved_profile(u) and u.get("photo_status") == "approved"
                for u in photo_owners)
    )
    has_public_photo_reference = member_photo_public or (cms_public_reference and not owners)
    identity = token_from_request(request)
    owner_ids = {str(u.get("tsap_id", "")).strip().upper() for u in owners}
    viewer_id = str(identity.get("tsap_id", "")).strip().upper() if identity else ""
    is_owner = bool(viewer_id and viewer_id in owner_ids)
    # Enforce block relation even if a photo URL was previously cached or shared (MV-009).
    if viewer_id and not is_owner and any(
            safety.is_blocked(viewer_id, oid, DB_BLOCKS) for oid in owner_ids if oid):
        raise HTTPException(404, "Photo not found")

    # Allow expiring signed photo-access token or approved private-photo grant when viewer is not blocked.
    has_signed_or_granted_access = False
    signed_link_claims = None
    if (not selfie_owners and not has_public_photo_reference and not is_owner
            and owners and all(_is_approved_profile(owner) and owner.get("photo_status") == "approved"
                               for owner in owners)):
        access_token = (request.query_params.get("access_token") or "").strip()
        try:
            import ecosystem3 as ECOSYSTEM3
            claims = (ECOSYSTEM3.signed_photo_token_access(access_token, filename, viewer_id, owner_ids)
                      if access_token else None)
            if claims:
                has_signed_or_granted_access = True
                # Kept so the read can be recorded against the viewer the link was
                # minted for: a bearer read carries no session to attribute it to.
                signed_link_claims = claims
            elif viewer_id and any(ECOSYSTEM3.has_photo_access(viewer_id, oid) for oid in owner_ids if oid):
                has_signed_or_granted_access = True
            elif viewer_id and PROFILE_GRANTS.photo_access_granted(owner_ids, viewer_id):
                # P1-9: the member's own per-viewer grant counts exactly like an
                # approved photo-access request; nothing else about this route changes.
                has_signed_or_granted_access = True
            elif viewer_id and any(
                    PROFILE_GRANTS.active_grant(oid, viewer_id, PROFILE_GRANTS.FIELD_PHOTO) is not None
                    for oid in owner_ids if oid):
                # A live per-viewer grant is her approval of this viewer, whatever her
                # photo_private switch says. That switch is the older "private until I
                # approve a request" setting; a member who granted a viewer from the
                # grants page has approved that viewer more specifically, and the page
                # has to be able to render what the route will serve.
                has_signed_or_granted_access = True
        except Exception:
            has_signed_or_granted_access = False

    # A member's photograph is not a public asset. The profile JSON and the card PNG both
    # require a session, and the site tells visitors that a photo comes after free
    # registration, so a file a member owns is refused to a caller with no identity. The
    # exceptions are proofs of authorisation rather than absences of it: a valid signed
    # photo token, an approved photo-access grant, and a staff caller reading through the
    # moderation path below, which authenticates with a staff key rather than a member
    # token. A file no member owns that a CMS page publishes stays public: editorial media,
    # not a member's photo.
    if owners and not viewer_id and not has_signed_or_granted_access:
        try:
            staff_caller = admin_role(request) in ("owner", "staff")
        except Exception:
            staff_caller = False
        if not staff_caller:
            raise HTTPException(404, "Photo not found")

    # P1-9 - a member who set photo sharing to per-viewer lets in only the
    # viewers they granted. This runs before the public-reference allowance on
    # purpose: the member's per-viewer choice is narrower than "my photo is
    # public", so it wins, and staff keep their existing moderation path below.
    # The gate is consulted whether or not an owner resolved. An empty owner list
    # means no member's setting can allow the file, so skipping the gate there would
    # leave the decision to the public-reference allowance further down. The one case
    # the gate does not cover is a file that is public only because a CMS page
    # references it and no member owns it: that is standalone editorial media with no
    # member setting to consult, and it is not a member's photo.
    if not is_owner and (owners or not has_public_photo_reference):
        try:
            staff_view = admin_role(request) in ("owner", "staff")
        except Exception:
            staff_view = False
        if not staff_view and not PROFILE_GRANTS.photo_view_allowed(owner_ids, viewer_id, surface="photo"):
            # Same uniform 404 as the other refusals: never confirm a private upload exists.
            raise HTTPException(404, "Photo not found")

    if not has_public_photo_reference and not is_owner and not has_signed_or_granted_access:
        try:
            require_admin(request, staff_ok=True)
        except HTTPException:
            # A uniform 404 avoids confirming whether a private/pending upload exists.
            raise HTTPException(404, "Photo not found")

    path = _media_file(PHOTO_MEDIA_DIR, filename)
    if not is_owner:
        # The file is about to be served to someone who is not the member. Record it
        # before the bytes leave, so a read that happens is a read she can see.
        _record_photo_read(owner_ids, viewer_id, signed_link_claims, private_photo=is_private)
    # A member photograph is never publicly cacheable, whatever its approval state: the
    # member's own browser may keep it and nothing between the member and the server may.
    # Only standalone CMS media, which no member owns, keeps the public cache.
    cache = "private, no-store" if owners else PUBLIC_PHOTO_CACHE_CONTROL
    headers = {"Cache-Control": cache, "X-Content-Type-Options": "nosniff"}
    if owners:
        # A signed link is meant for the person it was minted for, not for a crawler
        # that finds it in a forwarded message or a referrer log. no-store already
        # keeps it out of caches; this keeps the URL out of an index.
        headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    return FileResponse(path, headers=headers)


def _record_photo_read(owner_ids, viewer_id: str, signed_link_claims=None,
                       private_photo: bool = False) -> None:
    """Record one photo read, naming who read it and how they got in.

    A member's photo reaches someone who is not her in three ways, and until now only
    one of them wrote a row:

      * she keeps it to chosen viewers: photo_view_allowed writes the row on the way
        in, so this adds nothing there. One read, one row.
      * she approved one viewer's request and that viewer opened the link: there is no
        session, so nothing else would ever record it. Surface "signed_link".
      * she keeps it public: any signed-in member can open the file, and that wrote no
        row at all. It is the read most likely to happen, so its absence made the log
        least honest exactly where the member has the most viewers. Surface
        "photo_public", a different surface from the two above so the sentence she
        reads can say which one it was.

    One row per read. Two opens in the same minute by the same viewer are two rows:
    the member's question is "when did they look", and a count cannot answer it.

    What this is not: it does not stop the disclosure, and it must not be read as a
    control. The member chose public mode; this makes the read visible to her.
    """
    owners = [str(owner or "").strip().upper() for owner in (owner_ids or [])]
    owners = [owner for owner in owners if owner]
    if not owners:
        return
    if signed_link_claims:
        owner = str(signed_link_claims.get("owner_id") or "").strip().upper()
        viewer = str(signed_link_claims.get("viewer_id") or "").strip().upper()
        surface = "signed_link"
        owners = [owner] if owner else []
    else:
        viewer = str(viewer_id or "").strip().upper()
        # The surface says how the viewer got in, because the sentence the member reads
        # is built from it: "every signed-in member can see it" is true of a public
        # photo and false of one she granted to this viewer alone.
        granted = bool(private_photo) and bool(viewer) and any(
            PROFILE_GRANTS.active_grant(owner, viewer, PROFILE_GRANTS.FIELD_PHOTO) is not None
            for owner in owners)
        surface = "photo" if granted else "photo_public"
    if not viewer or viewer in owners:
        return
    for owner in owners:
        # A member in per-viewer mode already had this read recorded by
        # photo_view_allowed; a second row here would record one read twice.
        if PROFILE_GRANTS.setting(owner, PROFILE_GRANTS.FIELD_PHOTO) == PROFILE_GRANTS.MODE_PER_VIEWER:
            continue
        PROFILE_GRANTS.record_read(owner, viewer, [PROFILE_GRANTS.FIELD_PHOTO], surface=surface)


def _record_voice_read(owner_ids, viewer_id: str) -> None:
    """Record one listen to a member's voice note, the way a photo read is recorded.

    "Who heard my voice note" is the same question as "who saw my photo", and until now
    the log could not answer it at all: a voice read wrote no row on any surface. The row
    keeps the same seven keys and the same rule that no field value enters it; the field
    is "voice" so it cannot be read as a photo row.

    A member in per-viewer mode is skipped: voice_view_allowed already wrote that read's
    row on the way in, and a second row here would record one read twice. What this adds
    is the public-mode listen, which wrote no row at all.

    What this is not: it does not stop the disclosure. The member opted in to her voice
    note being heard; this makes the listen visible to her.
    """
    owners = [str(owner or "").strip().upper() for owner in (owner_ids or [])]
    owners = [owner for owner in owners if owner]
    viewer = str(viewer_id or "").strip().upper()
    if not owners or not viewer or viewer in owners:
        return
    for owner in owners:
        if PROFILE_GRANTS.setting(owner, PROFILE_GRANTS.FIELD_PHOTO) == PROFILE_GRANTS.MODE_PER_VIEWER:
            continue
        PROFILE_GRANTS.record_read(owner, viewer, [PROFILE_GRANTS.FIELD_VOICE], surface="voice")


def _record_card_read(owner_id: str, viewer_id: str) -> None:
    """Record a card read that public mode allowed, the way the profile surface does.

    birth_public_visible only writes a row for a decision it had to make, so a member in
    the default public mode had their star, gothram and rasi rendered on a card with no
    row at all, while the profile surface wrote an astro row for the same disclosure. A
    member asking "who saw my star and rasi" was answered with the profile reads and
    nothing about the card. This is the missing half: the card writes the same row.

    Only the public case needs it. A per-viewer member's card read already goes through
    birth_public_visible, which writes the allowed or denied row itself, so calling this
    there would record the same read twice.

    What this does NOT do: it does not stop the disclosure. Public mode means a signed-in
    member can fetch the card as a PNG and save it. This makes that visible to the member,
    which is what the log is for; it is not a control, and it must not be read as one.
    """
    if not viewer_id:
        return
    if PROFILE_GRANTS.setting(owner_id, PROFILE_GRANTS.FIELD_BIRTH) == PROFILE_GRANTS.MODE_PER_VIEWER:
        return
    PROFILE_GRANTS.record_read(owner_id, viewer_id, [PROFILE_GRANTS.FIELD_ASTRO], surface="card")


@app.get("/cards/{filename}")
def guarded_profile_card(filename: str, request: Request):
    """Serve a card only for an active public profile, its owner, or authorized staff."""
    if not re.fullmatch(r"[A-Za-z0-9-]{3,32}\.png", filename):
        raise HTTPException(404, "Card not found")
    tsap_id = filename[:-4].upper()
    profile = _find_user(tsap_id)
    if not profile or _is_synthetic_profile(profile):
        raise HTTPException(404, "Card not found")
    is_private = bool(profile.get("photo_private") or profile.get("privacy_mode") == "private")
    # A biodata card renders the member's name, community, education and salary, so it is
    # never an anonymous asset: a TSAP ID is guessable, and photo_private is a photo choice,
    # not consent to publish a biodata card. Owner, any signed-in member, and staff only.
    has_public_card = False
    identity = token_from_request(request)
    viewer_id = str(identity.get("tsap_id", "")).strip().upper() if identity else ""
    is_owner = bool(viewer_id and viewer_id == tsap_id)
    if not is_owner and not _is_approved_profile(profile):
        # Same predicate the profile page uses (main.py:324), called rather than copied, so
        # a hidden, deleted or unapproved member's card cannot outlive their profile. The
        # owner keeps their own card, which is the site's existing rule and not an exposure.
        # The refusal is the same 404 as a nonexistent id: a deleted member must not be
        # distinguishable from one that never existed.
        raise HTTPException(404, "Card not found")
    if viewer_id and not is_owner and safety.is_blocked(viewer_id, tsap_id, DB_BLOCKS):
        raise HTTPException(404, "Card not found")
    # Read the role without the abuse counter that require_admin bumps on every
    # refusal: a member opening a card is not an abuse event.
    try:
        staff_view = admin_role(request) in ("owner", "staff")
    except Exception:
        staff_view = False
    if not staff_view:
        if _member_viewer(request) is None:
            # Same uniform 404 as a private card: do not confirm the record exists.
            raise HTTPException(404, "Card not found")
        # P1-9: this card renders star, gothram and rasi and embeds the photo when the
        # photo is approved and not private, so it obeys the same per-viewer decision as the
        # profile and the photo route. The approval check for a non-owner is already made
        # above, once, and is deliberately not repeated here. A member who restricts photos
        # to named viewers withholds the card from everyone else as well. A viewer who is
        # allowed the birth details but not the photo gets the monogram card rendered below
        # instead of nothing, so the card still works without showing the photo.
        if not is_owner:
            if not PROFILE_GRANTS.birth_public_visible(tsap_id, viewer_id, surface="card"):
                raise HTTPException(404, "Card not found")
            if not PROFILE_GRANTS.photo_view_allowed([tsap_id], viewer_id, surface="card"):
                # The member shares birth details but keeps the photo to chosen viewers:
                # serve the monogram variant rather than nothing, so the card still works.
                variant = os.path.join(CARD_MEDIA_DIR, f"{tsap_id}-nophoto.png")
                if not os.path.exists(variant):
                    raise HTTPException(404, "Card not found")
                return FileResponse(variant, media_type="image/png",
                                    headers={"Cache-Control": "private, no-store",
                                             "X-Content-Type-Options": "nosniff"})
    path = _media_file(CARD_MEDIA_DIR, filename)
    cache = "private, no-store"
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": cache,
                                                                 "X-Content-Type-Options": "nosniff"})


def _iso_to_naive_utc(raw):
    """Parse an ISO timestamp to naive UTC. Offsets are converted (not dropped); naive values
    are taken as UTC, which is how created_at is written (datetime.utcnow)."""
    try:
        dt = datetime.fromisoformat(str(raw or "").strip().replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    except (ValueError, OverflowError):
        return None
    return dt


def _env_iso(name: str):
    raw = os.getenv(name, "").strip()
    return _iso_to_naive_utc(raw) if raw else None


def _email_gate_applies(u: dict) -> bool:
    """Verified-email gate for interests and paid actions. SHIPS DARK.

    Off unless REQUIRE_VERIFIED_EMAIL is true AND email delivery works (EMAIL_MODE resend or
    mock); with delivery off nobody could verify, so the gate must not lock members out.
    Operator-mediated grants are deliberately OUTSIDE the gate: admin-assisted orders and the
    staff/control and admin manual plan-activation routes (an operator confirms the payment and
    the buyer). So are /api/pay/claim, /api/pay/verify and the payment webhook (the member may
    already have paid). Only member-initiated interest sends, new orders and contact reveals gate.
    Members with no email on file are never gated (they cannot verify and can do these
    actions today). Members created before EMAIL_GATE_LEGACY_BEFORE (ISO) are legacy and are
    gated only from EMAIL_GATE_LEGACY_FROM (ISO); if LEGACY_BEFORE is unset there is no
    legacy class and every member with an unverified email is gated.
    """
    if os.getenv("REQUIRE_VERIFIED_EMAIL", "false").strip().lower() not in {"1", "true", "yes", "on"}:
        return False
    if email_channel.EMAIL_MODE not in {"resend", "mock"}:
        return False
    if u.get("email_verified") is True or not str(u.get("email") or "").strip():
        return False
    legacy_before = _env_iso("EMAIL_GATE_LEGACY_BEFORE")
    if legacy_before is not None:
        created = _iso_to_naive_utc(u.get("created_at")) or datetime.min  # unknown age counts as legacy
        if created < legacy_before:
            legacy_from = _env_iso("EMAIL_GATE_LEGACY_FROM")
            if legacy_from is None or datetime.utcnow() < legacy_from:
                return False
    return True


def _require_verified_email(u: dict) -> None:
    if _email_gate_applies(u):
        raise HTTPException(403, {"reason": "email_verification_required",
                                  "en": "Verify your email first (we sent a code, or request a new one) to send interests or pay.",
                                  "te": "ముందు మీ email verify చేయండి (code పంపాం, లేదా కొత్తది అడగండి) - interests పంపడానికి లేదా pay చేయడానికి."})


def _voice_is_private(u: dict) -> bool:
    """Voice intros are private-by-default: missing flag counts as private."""
    return bool(u.get("voice_private", True))


@app.get("/voice/{filename}")
def guarded_voice_intro(filename: str, request: Request):
    """Serve a voice intro only for an active approved public profile, its owner, or staff.

    Replaces the old public StaticFiles mount: a bare filename used to bypass
    approval, privacy, deactivation and moderation state entirely.
    """
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,180}", filename) or ".." in filename:
        raise HTTPException(404, "Voice intro not found")
    _refuse_erased_media(filename, "Voice intro not found")
    owners = [u for u in DB_USERS
              if isinstance(u, dict) and _media_filename(u.get("voice_url"), "/voice/") == filename]
    # Voice intros are private-by-default (Cherry decision 2026-12-02): the member
    # opts in to letting matches hear them via the voice_private flag. When private,
    # only the owner and staff can fetch the clip, same as a hidden profile.
    has_public_voice = any(_is_approved_profile(u) and not _voice_is_private(u) for u in owners)
    identity = token_from_request(request)
    owner_ids = {str(u.get("tsap_id", "")).strip().upper() for u in owners}
    viewer_id = str(identity.get("tsap_id", "")).strip().upper() if identity else ""
    is_owner = bool(viewer_id and viewer_id in owner_ids)
    # A MEMBER'S VOICE NOTE IS SERVED TO SIGNED-IN MEMBERS, AND TO NOBODY ELSE.
    # This reverses the rule this route carried until now, which served an opted-in clip to
    # an anonymous caller on the argument that the opt-in is the member's consent to publish.
    # The opt-in decides WHETHER there is something to hear; it does not decide that the
    # whole public web may hear it. A media URL that answers an anonymous caller is a URL
    # that can be harvested at scale, and on a matrimony site the member's voice is exactly
    # the asset a scraper wants. Cherry's standing decision is that member data must not
    # leak, and a published recording is member data.
    # What still holds: a clip the member has NOT opted in to is refused with the same 404 a
    # missing one gets, and a block refuses even when the URL is already known.
    staff_view = admin_role(request) in ("owner", "staff")
    if not viewer_id and not staff_view:
        # The same 404 as a private or missing clip: an anonymous caller cannot tell a member
        # with a recording from one without, and cannot fetch the bytes either way.
        raise HTTPException(404, "Voice intro not found")
    if viewer_id and not is_owner and any(
            safety.is_blocked(viewer_id, oid, DB_BLOCKS) for oid in owner_ids if oid):
        raise HTTPException(404, "Voice intro not found")
    if not has_public_voice and not is_owner and not staff_view:
        # A uniform 404 avoids confirming whether a hidden/deactivated recording exists.
        raise HTTPException(404, "Voice intro not found")
    # P1-9: the member makes ONE decision about her media. A member who keeps her photo
    # to chosen viewers keeps her voice note to the same viewers, so the same gate runs
    # here and writes its row against the voice field. The gate consults the photo
    # setting on purpose: a second knob would be a knob some members never touch, and
    # its default would be the widest one on the site.
    if not is_owner and not staff_view:
        if not PROFILE_GRANTS.voice_view_allowed(owner_ids, viewer_id, surface="voice"):
            raise HTTPException(404, "Voice intro not found")
    path = _media_file(VOICE_MEDIA_DIR, filename)
    if not is_owner and not staff_view:
        _record_voice_read(owner_ids, viewer_id)
    # Never cacheable by shared caches: a member can flip the clip to private at any time.
    # No member's recording is indexable either: a URL that leaks into a referrer log
    # should not become a search result.
    return FileResponse(path, headers={"Cache-Control": "private, no-store",
                                       "X-Content-Type-Options": "nosniff",
                                       "X-Robots-Tag": "noindex, nofollow, noarchive"})


async def _startup_publisher():
    # Say what this box is before doing anything else, and refuse to guess. The
    # production checks below used to be the only gate, and they lived inside the
    # production branch: a box with APP_ENV missing skipped all of them, came up
    # as a non-production instance, and looked healthy.
    environment = PRODUCTION_GATES.classify_environment(os.environ)
    # hardening derived credentials at import under its own answer to "is this
    # production". If that answer and this one disagree, the process would run
    # with production credentials under non-production validation, or the other
    # way round. Nothing changes APP_ENV in between today; that is a coincidence,
    # not a property, so the two answers are checked against each other here.
    if (environment == "production") != bool(PRODUCTION):
        raise RuntimeError(
            "APP_ENV changed between import and startup: hardening derived its "
            "credentials as %s, this process classifies itself as %s. Refusing to "
            "start with one answer for secrets and another for validation."
            % ("production" if PRODUCTION else "non-production", environment))
    # A production box must not accept credentialed requests from a localhost
    # origin, and must be told when its passkeys cannot work. The first refuses
    # the boot; the second only warns, because it opens nothing.
    for _warning in PRODUCTION_GATES.validate_public_surface(
            os.environ, _CORS_ORIGINS, passkey_rp_id=PASSKEY_RP_ID,
            passkey_origins=PASSKEY_ALLOWED_ORIGINS, environment=environment):
        print("[CONFIG] WARNING: " + _warning, file=sys.stderr)
    # Never bring an unconfigured operations plane online in production.
    if environment == "production":
        _validate_production_storage()
        db_state = _validate_production_core_database()
        print("[DB] production persistence validated: users=%d records=%s file=%s" % (
            db_state["users"], "present" if db_state["has_records"] else "explicitly initialized empty",
            db_state["file"]))
        PRODUCTION_GATES.validate_operator_config(os.environ, auth_enforced(),
                                                   CONTROL_AUTH._accounts(), environment=environment)

    # Restore private saved searches before serving member requests.
    load_saved_searches()

    ok = start_worker()
    st = publish_status()
    start_wa_worker()
    wa = st["whatsapp_queue"]["antiban"]
    print(f"[PUBLISHER] worker={ok} | telegram={'ready' if st['telegram']['configured'] else 'dry-run'} "
          f"| whatsapp={st['whatsapp']['mode']} | routing_eligible={st['telegram']['routing_eligible_count']} (external status unchecked)")
    if not os.getenv("TSAP_API_KEY", "").strip():
        print("[AUTH] ⚠️ TSAP_API_KEY ledu — Telegram bot automation private API ki 401 (API+bot env lo same key pettandi)")
    print(f"[WHATSAPP-ANTIBAN] telegram mundu → whatsapp tarvata | gap={wa['random_gap']} | "
          f"cap={wa['daily_cap']}/day (today {wa['warmup_cap_today']}) | hour {wa['active_hours_ist'][0]}–{wa['active_hours_ist'][1]} IST")
    # 🌊 WAVE 22 — restart aina data povatledu: disk nunchi users/interests/payments restore
    try:
        _snap = DBSTORE.load()
        if not isinstance(_snap, dict) or (_is_production_environment() and not _snap):
            raise RuntimeError("core database did not load as a valid snapshot")
        if _snap:
            _u = _snap.get("users", [])
            # Restore only genuine member records. Prior demo/launch seed rows are
            # excluded before any operations or public endpoint can serialize them.
            _by_id, _seen_ph, _clean = {}, set(), []
            _removed_user_ids, _removed_phones = set(), set()
            _removed_profiles: List[Dict] = []
            for _x in _u:
                if not isinstance(_x, dict):
                    continue
                _tid = str(_x.get("tsap_id") or "").strip()
                _ph = str(_x.get("phone") or "").strip()
                if _is_synthetic_profile(_x):
                    if _tid:
                        _removed_user_ids.add(_tid)
                    if _ph:
                        _removed_phones.add(_ph)
                    _removed_profiles.append(_x)
                    continue
                if not _tid or _tid in _by_id:
                    continue
                if _ph:
                    if _ph in _seen_ph:
                        continue
                    _seen_ph.add(_ph)
                _by_id[_tid] = _x
                _clean.append(_x)
            _dropped = len(_u) - len(_clean)
            if _dropped and _is_production_environment():
                raise RuntimeError(
                    "production restore would discard %d profile rows; no database write was attempted" % _dropped
                )

            _cascade_dropped: Dict[str, List[Dict]] = {}
            _hygiene_deferred = False

            def _kept_records(key):
                rows = _snap.get(key, [])
                kept, dropped_rows = [], []
                for row in rows:
                    if isinstance(row, dict) and not any(
                        str(row.get(field, "")) in _removed_user_ids
                        for field in ("tsap_id", "user_id", "from_id", "to_id", "target_id", "owner_id")
                    ):
                        kept.append(row)
                    else:
                        dropped_rows.append(row)
                if dropped_rows:
                    _cascade_dropped[key] = dropped_rows
                return kept

            _kept = {key: _kept_records(key)
                     for key in ("interests", "payments", "views", "saves", "digest")}
            # Fail closed: never drop rows without verified durable preservation.
            # If the quarantine write fails, load ALL rows as-is and skip the
            # persistence entirely - hygiene is retried on the next boot instead
            # of silently deleting member-referenced records (2026-11-10 incident).
            if _dropped:
                _qpath = _startup_quarantine("restore-hygiene", {
                    "profiles": _removed_profiles,
                    "cascade": _cascade_dropped,
                    "otps_removed": sorted(_removed_phones),
                })
                if not _qpath:
                    _hygiene_deferred = True
                    print("[DB] restore hygiene DEFERRED: quarantine unavailable; "
                          "keeping all %d rows in memory, no cleanup, no save" % len(_u))
                else:
                    print("[DB] restore hygiene: removed %d duplicate or synthetic profile rows (quarantined -> %s)" % (
                        _dropped, _qpath))
            if _hygiene_deferred:
                DB_USERS.extend(row for row in _u if isinstance(row, dict))
                DB_INTERESTS.extend(_snap.get("interests", []))
                DB_PAYMENTS.extend(_snap.get("payments", []))
                DB_OTPS.update(_snap.get("otps", {}) or {})
                for _ph in _snap.get("verified_phones", []):
                    VERIFIED_PHONES.add(_ph)
                DB_VIEWS.extend(_snap.get("views", []))
                DB_SAVES.extend(_snap.get("saves", []))
                DB_DIGEST.extend(_snap.get("digest", []))
            else:
                DB_USERS.extend(_clean)
                DB_INTERESTS.extend(_kept["interests"])
                DB_PAYMENTS.extend(_kept["payments"])
                DB_OTPS.update({k: v for k, v in (_snap.get("otps", {}) or {}).items() if str(k) not in _removed_phones})
                for _ph in _snap.get("verified_phones", []):
                    if str(_ph) not in _removed_phones:
                        VERIFIED_PHONES.add(_ph)
                DB_VIEWS.extend(_kept["views"])
                DB_SAVES.extend(_kept["saves"])
                DB_DIGEST.extend(_kept["digest"])
                if _dropped:
                    DBSTORE.save(DBSTORE.snapshot(DB_USERS, DB_INTERESTS, DB_PAYMENTS, DB_OTPS,
                                                  VERIFIED_PHONES, DB_VIEWS, DB_SAVES, DB_DIGEST, DB_REPORTS, DB_BLOCKS), force=True)
            # P1 fix: restore moderation queue + block list too (drop rows tied to
            # removed synthetic profiles only, mirroring the hygiene above).
            _rep_rows = [r for r in (_snap.get("reports", []) or [])
                         if not isinstance(r, dict) or (str(r.get("reporter_id", "")) not in _removed_user_ids
                                                        and str(r.get("target_id", "")) not in _removed_user_ids)]
            _blk_rows = [b for b in (_snap.get("blocks", []) or [])
                         if not isinstance(b, dict) or (str(b.get("owner", "")) not in _removed_user_ids
                                                        and str(b.get("blocked", "")) not in _removed_user_ids)]
            DB_REPORTS.extend(_rep_rows)
            DB_BLOCKS.extend(_blk_rows)
            print("[DB] restored %d users, %d interests, %d payments from disk" % (
                len(DB_USERS), len(DB_INTERESTS), len(DB_PAYMENTS)))
    except Exception as e:
        print("[DB] restore failed:", str(e)[:120])
        if _is_production_environment():
            raise RuntimeError(
                "Production core database restore failed; startup is blocked and the source file was not intentionally replaced"
            ) from e
    # A review interrupted between its ecosystem and core checkpoints must not
    # advertise readiness with split decision/history/badge state.
    with DBSTORE._SAVE_LOCK:
        if not ECOSYSTEM3.recover_verification_review(DB_USERS, _persist_core_state):
            raise RuntimeError("Verification review recovery failed; startup remains unavailable")
        if not ECOSYSTEM3.recover_appeal_resolution(DB_USERS, _persist_core_state):
            raise RuntimeError("Appeal resolution recovery failed; startup remains unavailable")

    # 🗑️ WAVE 40 — 3-year retention: restore tarvata ventane okasari + roju oosari
    # (money-safe: wallet/plan/boost active unna profiles skip; archive mundu — data poyedam ledu)
    try:
        _ret = _retention_cycle()
        if _ret.get("deleted"):
            print(f"[RETENTION] {_ret['deleted']} profiles (3+ years) archived+deleted → {_ret.get('archive','')}")
        RETENTION.start_daily(lambda: _retention_cycle())
    except Exception as e:
        print("[RETENTION] startup skip:", str(e)[:80])

    # 🧾 DPDP erasure: a member who asked for deletion was told an exact date, so
    # the sweep runs at startup and then hourly rather than once a day; a daily
    # sweep could run a day late and make that stated date untrue.
    try:
        _ers = _erasure_cycle()
        if _ers.get("due"):
            print(f"[ERASURE] {_ers['due']} due account(s) processed")
        ERASURE.start_hourly(lambda: _erasure_cycle())
    except Exception as e:
        print("[ERASURE] startup skip:", str(e)[:80])
    # Profiles are loaded only from the configured database or real registration flows.

    # Vendor persistence/expiry maintenance; never seed fictional vendors or leads.
    try:
        _vl = vendors_load_state()
        print("[VENDORS] state load: %s (vendors=%s, leads=%s)"
              % ("ok" if _vl.get("ok") else "new", _vl.get("vendors", 0), _vl.get("leads", 0)))
        _ex = expire_due_vendors()
        if _ex.get("expired"):
            print("[VENDORS] %d listings expired" % _ex["expired"])
    except Exception as e:
        print("[VENDORS] state load fail:", str(e)[:90])

    # 🤝 REFERRAL 2.0 startup: state file load (payouts/clicks restart lo kooda undali)
    try:
        _rl = referral_load_state()
        print("[REFERRAL] state load: %s (payouts=%s, clicks=%s)"
              % ("ok" if _rl.get("ok") else "new", _rl.get("payouts", 0), _rl.get("clicks", 0)))
    except Exception as e:
        print("[REFERRAL] state load fail:", str(e)[:90])
    # 🔑 Pranam prathi user ki UNIQUE referral code (seed data lo duplicates unnayi — 1042 shared by 2 users)
    try:
        for _u in DB_USERS:
            try:
                ensure_referrer_profile(_u, DB_USERS)
            except Exception:
                pass
        _codes = [u.get("referral_code") for u in DB_USERS if u.get("referral_code")]
        _dup = len(_codes) - len(set(_codes))
        print("[REFERRAL] %d users ki unique codes ready (duplicates: %d)" % (len(_codes), _dup))
        if _dup:
            seen, fixed = set(), 0
            for _u in DB_USERS:
                _c = str(_u.get("referral_code", "")).upper()
                if not _c:
                    continue
                if _c in seen:
                    _u["referral_code"] = ""
                    _new = ensure_referrer_profile(_u, DB_USERS)["code"]
                    print("[REFERRAL] duplicate fix: %s → %s" % (_c, _new))
                    _c = _new
                    fixed += 1
                seen.add(_c)
            print("[REFERRAL] duplicates fixed: %d" % fixed)
    except Exception as e:
        print("[REFERRAL] code assign fail:", str(e)[:90])

# ---------------------------------------------------------------------------
# VISIT TRACKING MIDDLEWARE — "site ki vachina vallu antha DB lo save avvali"
#    (page + API calls anni anonymous ga log: path, referrer, device, channel)
# ---------------------------------------------------------------------------
_SKIP_TRACK = (
    "/_next", "/static", "/favicon", "/cards/", "/photos/", "/api/review-links/",
    "/api/health", "/api/ready", "/metrics", "/health", "/robots", "/sitemap",
)
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{8,80}$")
_BODY_LIMITS = {
    "/api/register": 8 * 1024 * 1024,
    "/api/photo/upload": 8 * 1024 * 1024,
    "/api/verify/selfie": 8 * 1024 * 1024,
    # Voice intro payloads are validated at 2 MB by A11.voice_validate; allow
    # multipart framing headroom so the advertised 2 MB limit is reachable
    # (the 1 MB default used to reject valid uploads before validation).
    "/api/voice/upload": 4 * 1024 * 1024,
}
_CSRF_MEMBER_PREFIXES = (
    "/api/interest", "/api/credits", "/api/views", "/api/saved", "/api/blocks",
    "/api/consent", "/api/verification", "/api/profile", "/api/user", "/api/photo",
    "/api/voice", "/api/astro", "/api/notifications", "/api/save", "/api/referral",
    "/api/spotlight/apply", "/api/auth/logout-everywhere",
    "/api/verify/", "/api/welcome-pack/", "/api/streak/", "/api/push/",
    "/api/boost/", "/api/contact/", "/api/pay/", "/api/auth/passkey/register/",
    "/api/safety/appeal", "/api/family/", "/api/support/tickets", "/api/me/",
    "/api/appointments/book", "/api/media/", "/api/bundles/enquire",
    "/api/refunds/request", "/api/ambassadors/apply",
)
_CSRF_MEMBER_EXACT = {
    "/api/view", "/api/report", "/api/block", "/api/unblock", "/api/unlock",
    "/api/stories/submit",
}
# These two member-owned actions must not inherit the public vendor exemption.
_CSRF_MEMBER_PATTERNS = (
    re.compile(r"^/api/vendors/[^/]+/(?:quote|reviews)$"),
    re.compile(r"^/api/events/[^/]+/rsvp$"),
)
_CSRF_PUBLIC_EXACT = {
    "/api/referral/partner/register",
    "/api/pay/webhook",
    "/api/family/accept-invite",
}
_CSRF_PUBLIC_PREFIXES = (
    "/api/referral/click/", "/api/spotlight/track/", "/api/vendors/", "/api/ads/",
)


def _member_mutation_requires_csrf(path: str) -> bool:
    if path in _CSRF_MEMBER_EXACT or any(pattern.fullmatch(path) for pattern in _CSRF_MEMBER_PATTERNS):
        return True
    if path in _CSRF_PUBLIC_EXACT or path.startswith(_CSRF_PUBLIC_PREFIXES):
        return False
    return path.startswith(_CSRF_MEMBER_PREFIXES)


def _request_id(request: Request) -> str:
    """Use a bounded caller id for correlation, otherwise generate one safely."""
    candidate = str(request.headers.get("x-request-id", "") or "").strip()
    if _REQUEST_ID_RE.fullmatch(candidate):
        return candidate
    return "req_" + secrets.token_urlsafe(12).replace("-", "_").replace("~", "_")


# ---------------------------------------------------------------------------------------------
# THE STORE-RELOAD ROUTE AND THE ONE PIECE OF STATE IT NEEDS.
#
# A deploy has to make the new colour re-read the member store after the old colour's shutdown
# flush, without restarting it. mv-flip.sh has called POST /api/admin/store/reload since
# 2026-12-22 and nothing has ever served it, so every flip paid a full cold restart instead -
# 13,091 ms on 2026-12-24, against Caddy's 15 s lb_try_duration, a 1.9 s margin.
#
# This flag is that route's guard, not analytics. A reload throws away in-memory state, so it is
# only safe for a process that has not yet answered a member. It is set on the first request that
# carries a member credential, and never cleared.
_MEMBER_TRAFFIC = {"served": False}
_FLIP_PROBE_HEADER = "x-mv-flip-probe"


@app.middleware("http")
async def _track_visits_middleware(request: Request, call_next):
    try:
        # Guard state for POST /api/admin/store/reload (see _MEMBER_TRAFFIC above). A request
        # carrying a member credential counts as a member having been answered, valid or not. A
        # probe-tagged request never counts: the flip's preflight deliberately exercises routes
        # that read the store, and it must not disqualify the reload it is about to ask for.
        if not _MEMBER_TRAFFIC["served"] and not request.headers.get(_FLIP_PROBE_HEADER):
            if member_credential_presented(request):
                _MEMBER_TRAFFIC["served"] = True
        path = request.url.path
        is_trackable = (request.method == "GET" and path not in ("", "/")
                        and not any(path.startswith(x) for x in _SKIP_TRACK))
        if is_trackable:
            # Use the same trusted-proxy policy as abuse limits.  Tracking an
            # attacker-supplied X-Forwarded-For value would poison analytics and
            # make the registration abuse trail unreliable.
            ip = client_ip(request)
            ua = request.headers.get("user-agent", "")
            ref = request.headers.get("referer", "")
            utm = request.url.query if "utm_" in str(request.url.query) else ""
            track_visit(ip, ua, redact_review_tokens(path), ref, utm)
    except Exception:
        pass  # tracking eppudu main request ni aapakudadu
    return await call_next(request)


@app.middleware("http")
async def _security_middleware(request: Request, call_next):
    """
    🛡️ rate limit (abuse) + security headers + docs lock + no-store (PII cache leak fix).

    🐞 FIX (S06): /docs + /openapi.json production lo open ga unnayi (anni endpoints + models
    bayata kanipisthunnayi). Ippudu: dev/test lo matrame open, prod lo admin key tho matrame —
    lekapote 404 (info disclosure closed).
    🐞 FIX (S07): private API responses ki Cache-Control: no-store (proxy/browser lo PII cache avvakunda).
    """
    request_id = _request_id(request)
    request.state.request_id = request_id
    # Cookie/bearer-authenticated member responses carry PII too: mark them
    # private no-store even when the path prefix list does not match.
    _priv = (request.url.path.startswith(("/api/interest", "/api/credits", "/api/views", "/api/saved",
                                          "/api/blocks", "/api/referral", "/api/leads", "/api/admin",
                                          "/api/verification", "/api/consent", "/api/auth",
                                          "/api/profile", "/api/user"))
             or bool(request.headers.get("x-tsap-token")) or bool(request.headers.get("x-admin-key"))
             or bool(request.headers.get("authorization"))
             or member_cookie_is_used(request))
    try:
        content_length = int(request.headers.get("content-length", "0") or 0)
    except (TypeError, ValueError):
        content_length = 0
    body_limit = _BODY_LIMITS.get(request.url.path, 1 * 1024 * 1024)
    if request.method in {"POST", "PUT", "PATCH"} and content_length > body_limit:
        resp = JSONResponse(status_code=413, content={
            "success": False,
            "error": "request_too_large",
            "request_id": request_id,
            "message_telugu": "ఈ రిక్వెస్ట్ చాలా పెద్దది — ఫోటో/వివరాలను పరిమితిలో ఉంచి మళ్లీ ప్రయత్నించండి.",
            "message_en": "The request is too large. Reduce the upload or form data and try again.",
        })
        apply_security_headers(resp.headers)
        resp.headers["X-Request-ID"] = request_id
        return resp
    if (request.method in {"POST", "PUT", "PATCH", "DELETE"}
            and _member_mutation_requires_csrf(request.url.path)
            and member_cookie_is_used(request) and not member_csrf_valid(request)):
        resp = JSONResponse(status_code=403, content={
            "success": False,
            "error": "csrf_required",
            "request_id": request_id,
            "message_en": "A CSRF token is required for this browser session.",
            "message_telugu": "ఈ browser session కోసం CSRF భద్రతా token అవసరం.",
        })
        apply_security_headers(resp.headers)
        resp.headers["X-Request-ID"] = request_id
        return resp
    try:
        should_rate_limit = request.method in {"POST", "PUT", "PATCH", "DELETE"} or (
            request.method == "GET" and (
                request.url.path in {"/api/search", "/api/facets", "/api/promo/apply"}
                or request.url.path.startswith("/api/referral/")
                or request.url.path.startswith("/api/og/profile/")
            )
        )
        if should_rate_limit:
            limited = rate_limit_hit(request)
            if limited:
                resp = too_many(limited)
                apply_security_headers(resp.headers)
                resp.headers["X-Request-ID"] = request_id
                return resp
    except Exception:
        pass
    if request.url.path in ("/docs", "/redoc", "/openapi.json") and not dev_mode() and not is_admin(request):
        resp = JSONResponse(status_code=404, content={
            "success": False, "error": "docs_disabled",
            "message_telugu": "🔒 API docs public గా లేదు — admin key (X-Admin-Key) తో మాత్రమే చూడొచ్చు"})
        apply_security_headers(resp.headers)
        resp.headers["X-Request-ID"] = request_id
        return resp
    _t0 = None
    try:
        import time as _time
        _t0 = _time.time()
    except Exception:
        pass
    response = await call_next(request)
    try:
        if _t0 is not None:
            import time as _time
            elapsed = _time.time() - _t0
            response.headers["X-Process-Time"] = "%.3f" % elapsed
            OBS.observe(request, response.status_code, elapsed)
            if request.url.path.startswith("/api/"):
                EOPS.record_request_slo(response.status_code, elapsed * 1000.0)
    except Exception:
        pass
    try:
        # 🌊 WAVE 22 — mutation autosave (debounced 5s, 2xx only)
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and 200 <= response.status_code < 300:
            DBSTORE.save(DBSTORE.snapshot(DB_USERS, DB_INTERESTS, DB_PAYMENTS, DB_OTPS,
                                           VERIFIED_PHONES, DB_VIEWS, DB_SAVES, DB_DIGEST, DB_REPORTS, DB_BLOCKS))
    except Exception:
        pass
    try:
        apply_security_headers(response.headers)
        response.headers.setdefault("X-Request-ID", request_id)
        if _priv and request.method == "GET":
            response.headers.setdefault("X-Robots-Tag", "noindex, nofollow, noarchive")
            response.headers.setdefault("Cache-Control", "no-store, no-cache, must-revalidate, private")
        if (request.headers.get("x-forwarded-proto") or "").lower() == "https":
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    except Exception:
        pass
    return response


@app.middleware("http")
async def _viewer_scope_middleware(request: Request, call_next):
    """P1-9 - bind the signed-in member for the whole request.

    The per-viewer grant check runs inside ``interest.safe_user``, the one
    serializer every public profile surface goes through, and that function is
    reached from routes that never pass a Request along (home strips, similar
    profiles, match lists, alerts). Binding the identity once here is what makes
    the check run on every read surface rather than only on the routes that
    happen to carry a viewer id. It fails closed: no identity, no granted field.
    """
    viewer_id = ""
    try:
        identity = token_from_request(request)
        candidate = str((identity or {}).get("tsap_id") or "").strip().upper()
        if candidate and not candidate.startswith("VENDOR:"):
            viewer_id = candidate
    except Exception:
        viewer_id = ""
    token = PROFILE_GRANTS.bind_viewer(viewer_id)
    try:
        return await call_next(request)
    finally:
        PROFILE_GRANTS.clear_viewer(token)

# 🛡️ CORS FIX (P0, re-verified): mundu "*" + credentials (browser security hole).
# Ippudu strict env allowlist ONLY — the previous `allow_origin_regex=r".*"` here
# was a bug that silently re-opened the exact hole this comment claims to have
# fixed: Starlette's CORSMiddleware allows an origin if it matches EITHER
# `allow_origins` OR `allow_origin_regex`, so `r".*"` matched every possible
# Origin header, reflected it back, and paired it with
# `allow_credentials=True` — i.e. any website on the internet could make
# credentialed cross-origin requests to this API. Verified exploitable via
# `curl -H "Origin: https://evil-attacker-site.com"` before this fix (got
# `access-control-allow-origin: https://evil-attacker-site.com` +
# `access-control-allow-credentials: true` back). The real website never
# needed this: `frontend/next.config.mjs` proxies all `/api/*` calls
# server-side (Next.js rewrites), so the browser never makes a cross-origin
# call to this backend in production — CORS here only matters for direct
# API consumers (admin subdomain, mobile app, API testing), which the
# explicit `CORS_ORIGINS` env allowlist already covers.
_CORS_ORIGINS = [o.strip() for o in (os.getenv("CORS_ORIGINS") or
                "https://manavivaha.in,https://www.manavivaha.in,http://localhost:3000,"
                "http://127.0.0.1:3000,http://localhost:8000").split(",") if o.strip()]
from timestamp_boundary import TimestampBoundaryMiddleware

# Every timestamp that leaves this process carries a timezone (timestamp_boundary.py).
# Added outside the JSON-touching layers so nothing downstream can emit a naive
# instant to a browser. Internal values stay naive exactly as stored, which keeps
# every in-process comparison comparing like with like - OTP expiry, locked_until,
# the 30-day security notice and the recovery expiry all keep working untouched.
app.add_middleware(TimestampBoundaryMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "*"],
    allow_headers=["*"],
)

# In-memory DB (real lo Postgres)
DB_USERS = []
DB_INTERESTS = []
DB_VIEWS = []          # {"tsap_id": who got viewed, "viewer_id": who viewed, "at": iso}
DB_SAVES = []          # shortlist: {"tsap_id": owner, "saved_id": saved profile, "at": iso}
DB_DIGEST = []         # daily digest log
DB_OTPS = {}           # {"phone": {"code_hash": HMAC, "expires": iso, "tries": n}}
_OTP_VERIFY_LOCK = threading.Lock()  # one login verification per OTP, even under concurrent retries
_OTP_SEND_LOCK = threading.Lock()  # one resend decision per phone, even under concurrent requests
VERIFIED_PHONES = set()  # OTP-verified numbers (legacy checks)
VERIFIED_PHONE_AT = {}  # recent verification timestamps for short-lived partner sessions
DB_REPORTS = safety.DB_REPORTS      # safety reports (moderation queue)
DB_BLOCKS = safety.DB_BLOCKS        # block list (search/interest lo respect avutundi)
DB_PAYMENTS = []


def _persist_core_state():
    """Persist user, payment, referral, and consent state after money mutations."""
    try:
        saved = DBSTORE.save(DBSTORE.snapshot(DB_USERS, DB_INTERESTS, DB_PAYMENTS, DB_OTPS,
                                              VERIFIED_PHONES, DB_VIEWS, DB_SAVES, DB_DIGEST, DB_REPORTS, DB_BLOCKS), force=True)
        if saved:
            try:
                IDENTITY_REPO.sync_from_users(DB_USERS, token_version_fn=token_version)
                ESQL.sync_interests_and_blocks(DB_INTERESTS, DB_BLOCKS)
                ESQL.sync_payment_orders(DB_PAYMENTS)
                ESQL.rebuild_search_projection(DB_USERS, ECOSYSTEM3.parse_salary_bounds_inr)
                # The public status page reads a snapshot; a rebuild is the moment its
                # figures can change, so refresh it here rather than on a visitor's view.
                EOPS.refresh_public_status(indexed_profiles=ESQL.count_search_projection())
            except Exception:
                pass
        return saved
    except Exception as exc:
        print("[DB] payment-state save failed:", str(exc)[:100])
        return False


def _restore_user_snapshot(before_values: List[Dict], before_refs: Optional[List[Dict]] = None) -> None:
    """Restore DB_USERS in place so cross-module references cannot retain a failed mutation."""
    refs = before_refs or []
    if refs and len(refs) == len(before_values):
        for ref, previous in zip(refs, before_values):
            ref.clear()
            ref.update(previous)
        DB_USERS[:] = refs
    else:
        DB_USERS[:] = before_values
    _reindex_users()


def _retention_save() -> bool:
    """🗑️ WAVE 40 — persist a retention change before reporting success."""
    try:
        saved = DBSTORE.save(DBSTORE.snapshot(DB_USERS, DB_INTERESTS, DB_PAYMENTS, DB_OTPS,
                                             VERIFIED_PHONES, DB_VIEWS, DB_SAVES, DB_DIGEST, DB_REPORTS, DB_BLOCKS), force=True)
        if not saved:
            print("[RETENTION] save returned false")
        return bool(saved)
    except Exception as e:
        print("[RETENTION] save fail:", str(e)[:80])
        return False


def _retention_cycle(years: Optional[int] = None) -> dict:
    """Archive, delete, and durably commit retention as one reversible operation.

    The retention module mutates the live lists after creating its archive. If the
    core snapshot cannot be committed, restore those list contents immediately so
    a failed admin request or scheduled run cannot silently delete active records.
    """
    before = (list(DB_USERS), list(DB_INTERESTS), list(DB_VIEWS), list(DB_SAVES))
    result = RETENTION.run(DB_USERS, DB_INTERESTS, DB_VIEWS, DB_SAVES, years=years)
    if result.get("deleted"):
        if not _retention_save():
            DB_USERS[:] = before[0]
            DB_INTERESTS[:] = before[1]
            DB_VIEWS[:] = before[2]
            DB_SAVES[:] = before[3]
            _reindex_users()
            raise RuntimeError("retention archive was created but the active database could not be saved")
        _reindex_users()
    return result
# ── DPDP erasure sweep ───────────────────────────────────────────────────────
def _retry_erasure_media_cleanup() -> list:
    """Retry media unlinks queued by a completed profile blanking pass.

    The durable user row contains only the TSAP ID and failed basenames, never the
    removed profile pointers. Missing files count as complete, so an interrupted
    retry is idempotent.
    """
    media = {"photos": PHOTO_MEDIA_DIR, "cards": CARD_MEDIA_DIR,
             "voice": VOICE_MEDIA_DIR, "jathakam": JATHAKAM_MEDIA_DIR}
    results = []
    for user in DB_USERS:
        if not isinstance(user, dict):
            continue
        names = user.get("erasure_media_cleanup")
        if not isinstance(names, list) or not names:
            continue
        tid = str(user.get("tsap_id") or "").strip().upper()
        if not tid:
            continue
        old_names = list(names)
        retry_names = {os.path.basename(str(name)) for name in names if str(name).strip()}
        files = ERASURE.media_files_for(tid, media)
        for name in retry_names:
            for directory in media.values():
                candidate = os.path.join(directory, name)
                if os.path.isfile(candidate) and candidate not in files:
                    files.append(candidate)
        remaining = set()
        removed = 0
        for path in files:
            if not os.path.isfile(path):
                continue
            try:
                os.remove(path)
                removed += 1
            except OSError:
                remaining.add(os.path.basename(path))
        if remaining:
            user["erasure_media_cleanup"] = sorted(remaining)
        else:
            user.pop("erasure_media_cleanup", None)
        if not _persist_core_state():
            user["erasure_media_cleanup"] = old_names
            results.append({"tsap_id": tid, "state": "queue_save_failed", "removed": removed})
            continue
        results.append({"tsap_id": tid,
                        "state": "cleanup_pending" if remaining else "cleanup_complete",
                        "removed": removed, "remaining": len(remaining)})
    return results


_ERASURE_CORE_SAVE_PENDING = False


def _erase_account_now(tsap_id: str, source: str = "sweep") -> dict:
    """Erase one member across every store, in a fixed order, and report each one.

    The profile row is saved without the person BEFORE any file is unlinked, so a
    failure can never leave a row that still points at bytes already gone. Every
    later step is cleanup that the audit line records, and the sweep retries it.
    """
    tid = str(tsap_id or "").strip().upper()
    # Resolve from the live list rather than the lookup index: after a restore the
    # index can still point at the pre-restore object, and erasing that object
    # would report success while the restored row kept the person.
    user = next((u for u in DB_USERS
                 if isinstance(u, dict) and str(u.get("tsap_id") or "").strip().upper() == tid), None)
    if not user:
        user = _find_user(tid)
    if not user:
        return {"tsap_id": tid, "state": "missing"}
    phone = str(user.get("phone") or "")
    stores: Dict[str, Any] = {}

    # 1. Interest rows keep their record and lose the person.
    stores["interests"] = ERASURE.blank_interests(DB_INTERESTS, tid)

    # 1b. Other members' referral records snapshot this member's name when they
    #     joined through a referral. The rows are the referrer's money record and
    #     reconcile by id and amount, so the name goes and the record stays true.
    stores["referral_records"] = ERASURE.blank_referrer_names(
        DB_USERS, tid, str(user.get("full_name") or ""))

    # 2. The profile row loses the person, and that lands on disk first.
    retry_names = user.get("erasure_media_cleanup")
    retry_names = retry_names if isinstance(retry_names, list) else []
    row_before = copy.deepcopy(user)
    plan = ERASURE.blank_profile(user)
    stores["profile_row"] = {"fields_removed": len(plan["removed_fields"])}

    # Persist the complete candidate queue before removing any bytes. If a later
    # unlink fails or the post-cleanup snapshot fails, this already-durable queue
    # lets the next sweep retry safely. Missing files are idempotent successes.
    media = {"photos": PHOTO_MEDIA_DIR, "cards": CARD_MEDIA_DIR,
             "voice": VOICE_MEDIA_DIR, "jathakam": JATHAKAM_MEDIA_DIR}
    files = ERASURE.media_files_for(tid, media)
    for name in set((plan["captured"].get("photo_names") or []) + retry_names):
        for directory in media.values():
            candidate = os.path.join(directory, os.path.basename(str(name)))
            if os.path.isfile(candidate) and candidate not in files:
                files.append(candidate)
    queued_names = {os.path.basename(str(name)) for name in retry_names if str(name).strip()}
    queued_names.update(os.path.basename(path) for path in files)
    if queued_names:
        user["erasure_media_cleanup"] = sorted(queued_names)
    else:
        user.pop("erasure_media_cleanup", None)
    # The ledger line is written BEFORE the row is saved without the person. Written last,
    # as it used to be, a crash anywhere in the unlink and cross-store section left the
    # account erased on disk and absent from the ledger, so restoring a pre-erasure snapshot
    # brought the member back and nothing replayed: the longest part of the routine was the
    # part not yet recorded. Intent first, and a clean failure withdraws it.
    erased_at = datetime.utcnow().replace(microsecond=0).isoformat()
    ledger_recorded = ERASURE_LEDGER.record(tid, erased_at, user.get("erasure_requested_at", ""),
                                            source=source)
    stores["ledger"] = {"recorded_before_the_row_changed": bool(ledger_recorded)}
    if not _persist_core_state():
        # Nothing destructive has happened: put the member back, and withdraw the intent so
        # a later restore does not erase an account that is still whole.
        user.clear()
        user.update(row_before)
        if ledger_recorded:
            ERASURE_LEDGER.abort(tid, "core save failed before the profile row was blanked")
            stores["ledger"]["aborted"] = True
        return {"tsap_id": tid, "state": "persist_failed", "stores": stores}

    # 3. Photographs, voice intro, horoscope document and profile card. Their
    #    basenames remain durably queued until the post-cleanup save succeeds.
    removed, failed = 0, []
    for path in files:
        try:
            os.remove(path)
            removed += 1
        except OSError as exc:
            failed.append(os.path.basename(path))
            print("[ERASURE] file %s: %s" % (path, str(exc)[:80]))
    if failed:
        user["erasure_media_cleanup"] = sorted({os.path.basename(name) for name in failed})
    else:
        user.pop("erasure_media_cleanup", None)
    stores["media_files"] = {"found": len(files), "removed": removed, "failed": failed,
                              "retry_queued": bool(failed),
                              "queue_was_durable_before_unlink": bool(queued_names)}


    # 4. Verification documents, family rows, names printed on tickets/appeals.
    try:
        stores["ecosystem"] = ECOSYSTEM3.erase_member_records(tid)
    except Exception as exc:
        stores["ecosystem"] = {"error": str(exc)[:120]}

    # 5. Registration draft payload, media quarantine rows, outbox, contact grants.
    try:
        stores["enterprise_sql"] = ESQL.erase_member_artifacts(tid, phone)
    except Exception as exc:
        stores["enterprise_sql"] = {"error": str(exc)[:120]}

    # 6. Identity mirror, sessions and phone-keyed OTP challenges.
    try:
        stores["identity_sql"] = IDENTITY_REPO.erase_member_rows(tid, phone)
    except Exception as exc:
        stores["identity_sql"] = {"error": str(exc)[:120]}

    # 6b. Copies of the profile kept for publication or money: a paid spotlight
    #     placement, a referral payout request, a published success story. None of
    #     them is the profile store, so erasing the row alone would leave the
    #     person readable from these files.
    try:
        stores["spotlight"] = spotlight.erase_member(tid)
    except Exception as exc:
        stores["spotlight"] = {"error": str(exc)[:120]}
    try:
        stores["referral_payouts"] = REFERRAL.erase_member(tid)
    except Exception as exc:
        stores["referral_payouts"] = {"error": str(exc)[:120]}
    try:
        stores["stories"] = A11.erase_member_stories(tid)
    except Exception as exc:
        stores["stories"] = {"error": str(exc)[:120]}

    # 7. The phone-keyed in-memory login state.
    stores["login_state"] = {
        "otp_removed": 1 if DB_OTPS.pop(phone, None) is not None else 0,
        "verified_phone_removed": 1 if phone in VERIFIED_PHONES else 0,
    }
    VERIFIED_PHONES.discard(phone)
    VERIFIED_PHONE_AT.pop(phone, None)

    # 8. Outstanding single-use contact tokens.
    try:
        contact_reveal.invalidate_member(tid)
        stores["contact_reveal"] = {"invalidated": True}
    except Exception as exc:
        stores["contact_reveal"] = {"error": str(exc)[:120]}

    # 9. The phone-keyed login state and the interest notes are part of the same
    #    core snapshot, so they only leave the file on a save. Persist again after
    #    the cleanup above; without this the row is erased but the file still
    #    holds the phone in the OTP and verified-phone tables.
    core_saved = bool(_persist_core_state())
    if not core_saved:
        # The phone-keyed tables are in this same snapshot, so a save that did not land
        # leaves the phone in the OTP and verified-phone tables. One immediate retry, and
        # the hourly cycle tries again, instead of waiting for a process restart.
        core_saved = bool(_persist_core_state())
    global _ERASURE_CORE_SAVE_PENDING
    _ERASURE_CORE_SAVE_PENDING = not core_saved
    if not core_saved and queued_names:
        # The earlier snapshot still contains the entire candidate queue. Keep it
        # in memory too so this process can retry without waiting for a restart.
        user["erasure_media_cleanup"] = sorted(queued_names)
    stores["core_save_after_cleanup"] = {
        "saved": core_saved, "media_queue_previously_durable": bool(queued_names),
    }

    cleanup_state = "core_save_failed" if not core_saved else (
        "media_cleanup_pending" if failed else "erased"
    )
    record = {"event": "account_erasure_cleanup_pending" if cleanup_state != "erased" else "account_erased", "tsap_id": tid,
              "at": datetime.utcnow().replace(microsecond=0).isoformat(),
              "created_at": user.get("created_at", ""), "source": source, "stores": stores}
    # A payout still pending when the account is erased has no owner to pay and no
    # name to pay; the audit line says so rather than leaving it to be discovered.
    try:
        _pending_payouts = int((stores.get("referral_payouts") or {}).get("pending_anonymised") or 0)
    except (TypeError, ValueError):
        _pending_payouts = 0
    if _pending_payouts:
        record["outstanding_payouts_owner_erased"] = _pending_payouts
    ERASURE.write_audit(record)
    # One lifecycle row for the destruction itself. The erasure log above is the
    # ledger the restore replay reads; this row is what the per-member trail can
    # answer, so "what happened to this account" does not need two files.
    MEMBER_AUDIT.record(
        "erase", tid, "system", "system:erasure_scheduler",
        "erasure:%s" % source,
        from_status="deleted", to_status=cleanup_state,
        details={"source": source, "media_cleanup_pending": len(failed),
                 "core_save_failed": not core_saved},
    )
    # The durable half was written before the row changed. If that write failed, try once
    # more now: an erasure with no ledger line is the gap a restore walks through.
    if not ledger_recorded:
        ledger_recorded = ERASURE_LEDGER.record(tid, record["at"], user.get("erasure_requested_at", ""),
                                                source=source)
        stores["ledger"]["recorded_after_the_work"] = bool(ledger_recorded)
    return {"tsap_id": tid, "state": cleanup_state, "stores": stores,
            "ledger_recorded": bool(ledger_recorded)}


def _erasure_cycle(now=None) -> dict:
    """Run every erasure whose stated date has arrived."""
    media_retries = _retry_erasure_media_cleanup()
    # A snapshot that failed after an erasure still holds the phone in the OTP and
    # verified-phone tables. Any later save would persist the removal, so the cycle asks once
    # per run rather than leaving it to a restart that may not come.
    global _ERASURE_CORE_SAVE_PENDING
    if _ERASURE_CORE_SAVE_PENDING and _persist_core_state():
        _ERASURE_CORE_SAVE_PENDING = False
    due = ERASURE.due_ids(DB_USERS, now)
    results = []
    for tid in due:
        try:
            results.append(_erase_account_now(tid))
        except Exception as exc:
            print("[ERASURE] %s failed: %s" % (tid, str(exc)[:160]))
            results.append({"tsap_id": tid, "state": "error", "error": str(exc)[:160]})
    return {"due": len(due), "results": results, "media_cleanup_retries": media_retries}


DB_POSTS = []
DB_REFERRALS = []

# Helper — unique Profile ID (random MV######; the old sequential MV1001, MV1002... was walkable)
_MINTED_IDS = set()  # IDs this process has already handed out; see unique_tsap_id
_MINT_LOCK = threading.Lock()  # one mint at a time, so a check-and-reserve cannot interleave


def unique_tsap_id(caste: str = "") -> str:
    """Mint a profile ID that no member already holds: MV plus six random digits.

    This used to return the next number in sequence (MV1001, MV1002, ...), which made the whole member
    table enumerable: /api/search/{id} answers a teaser for an approved ID and 404 otherwise, so walking
    1001 upward revealed which IDs are real members. Random IDs cost one collision check and nothing else;
    every existing ID stays valid, so tokens, printed cards and shared links are unaffected.

    The collision set is every ID already stored, whatever its old format (MV####, TSAP-####, the
    three-letter caste codes), so a new random ID cannot collide with a legacy one either, plus every ID
    this process has already handed out but not yet stored: two registrations handled in the same second
    can both mint before either is written, and the table cannot see the other one yet.
    """
    with _MINT_LOCK:
        existing = {str(u.get("tsap_id") or "").upper() for u in DB_USERS}
        for _ in range(200):
            candidate = generate_profile_id(caste, 0)
            key = candidate.upper()
            if key not in existing and key not in _MINTED_IDS:
                _MINTED_IDS.add(key)
                return candidate
        # 200 collisions in a 900,000-value space means the table is far past what this format can hold.
        raise HTTPException(503, "Could not allocate a profile ID, please try again")


def verify_webhook_signature(header_sig: str, secret: str, payload: str = "") -> bool:
    """
    🐞 FIX (B02): Razorpay webhook HMAC-SHA256 — **raw body** pai verify (timing-safe).
    Mundu `payload or header_sig` hash cheyyadam valla verification always fail/wrong ayye
    (+ main.py lo `request` param lekapote NameError silent ga swallow avvadam valla check dead code).
    """
    import hmac as _hmac, hashlib as _hashlib
    if not secret or not header_sig or payload in (None, "", b""):
        return False
    try:
        raw = payload.encode("utf-8") if isinstance(payload, str) else bytes(payload)
        if not raw:
            return False
        expected = _hmac.new(secret.encode("utf-8"), raw, _hashlib.sha256).hexdigest()
        return _hmac.compare_digest(str(header_sig).strip().lower(), expected.lower())
    except Exception:
        return False


def _mask_queue_result(res: Dict[str, Any], phone: str = "") -> Dict[str, Any]:
    """
    🔒 Queue result lo raw phone numbers vaddhu (owner endpoint/register response lo kooda mask).
    numbers policy: personal contact data is masked before public responses
    """
    out = dict(res or {})
    if phone:
        out.pop("manual_text_phone", None)
    for key in ("targets",):
        if isinstance(out.get(key), list):
            out[key] = [mask_phone(str(x)) for x in out[key]]
    if out.get("target"):
        out["target"] = mask_phone(str(out["target"]))
    inner = out.get("wa_result")
    if isinstance(inner, dict):
        out["wa_result"] = _mask_queue_result(inner, phone)
    return out


def mask_pii(obj):
    """Public responses లో 10-digit numbers ని mask (values + dict KEYS + strings) — PII fix."""
    if isinstance(obj, dict):
        import re as _re
        out = {}
        for k, v in obj.items():
            _k = str(k)
            if _re.fullmatch(r"(?:\+?91)?[6-9]\d{9}", _k):
                _k = mask_phone(_k[-10:])
            out[_k] = mask_pii(v)
        return out
    if isinstance(obj, list):
        return [mask_pii(v) for v in obj]
    if isinstance(obj, str):
        import re as _re
        return _re.sub(r"(?<!\d)(?:\+?91[-\s]?)?([6-9]\d{9})(?!\d)", lambda m: mask_phone(m.group(1)), obj)
    return obj


@app.get("/")
def root():
    return {"message": "TSAP Matrimony API — Ultra Advanced, Deep, Never Before 🔥", "status": "LIVE", "version": "2.0", "chatting": False, "model": "Interest request + WhatsApp profile share",
            "endpoints": ["/api/register","/api/search/{id}","/api/matches/{id}","/api/plans","/api/credits/{id}",
                          "/api/credits/buy","/api/interest/send","/api/interest/inbox/{id}","/api/interest/sent/{id}",
                          "/api/interest/respond","/api/interest/status/{id}","/api/wa/status","/api/wa/pause","/api/wa/resume",
                          "/api/payment/webhook","/api/channels","/api/publish/status","/api/publish/log"]}

_REGISTER_LOCK = threading.Lock()  # WAVE 27: concurrent register same-ID ban
_INTEREST_LOCKS = defaultdict(threading.Lock)  # WAVE 27: per-sender lock (double-send ban)


def _registration_request_hash(value: str) -> str:
    """Hash a client retry key before it enters the durable profile record.

    The raw key is a browser recovery capability, not member data.  Keeping only
    a digest lets a lost registration response be safely replayed without making
    the key (or a reusable bearer token) visible through profile endpoints.
    """
    return hashlib.sha256(str(value or "").encode("utf-8")).hexdigest() if value else ""


def _next_steps_review_line(user: Dict[str, Any]) -> List[str]:
    """The next-steps list opens with review only when review is what happens next.

    A draft profile has not been sent anywhere, so "Profile review (timing may vary)"
    would be the same false claim as the message sentence, in list form.
    """
    if review_gate.review_state(user) == review_gate.SUBMITTED:
        return ["Profile review (timing may vary)"]
    return []


def _registration_message_te(tsap_id: str, match_count: int, referral_suffix: str, user: Dict[str, Any]) -> str:
    """What the registration response tells the member about their review state.

    Registration starts every profile as a draft (review_gate.DRAFT), so the message
    must not claim the profile was sent for review - that was the sentence twenty
    members read while nothing had been submitted. It says "sent" only when the gate
    itself says sent.
    """
    if review_gate.review_state(user) == review_gate.SUBMITTED:
        return ("🎉 మీ ID: %s. మీ ప్రొఫైల్ రివ్యూ కోసం పంపబడింది; ఆమోదం వచ్చే వరకు ప్రచురించబడదు. "
                "%d సంభావ్య matches అందుబాటులో ఉన్నాయి.%s" % (tsap_id, match_count, referral_suffix))
    return ("మీ ID: %s. మీ ప్రొఫైల్ ఇంకా రివ్యూకి పంపలేదు. మిగిలిన వివరాలు నింపి పంపండి. "
            "అనుమతి వచ్చే వరకు మీ ప్రొఫైల్ ఇతరులకు కనిపించదు. %d సంభావ్య matches అందుబాటులో ఉన్నాయి.%s"
            % (tsap_id, match_count, referral_suffix))


def _registration_recovery_response(user: Dict[str, Any]) -> RegisterResponse:
    """Return a safe success response for a same-key registration retry.

    A mobile network can drop the original 2xx after the durable checkpoint. A
    retry must not create a second account or force the member into a misleading
    duplicate error. This deliberately does not rerun referral, card, or
    notification side effects; those were part of the original request.
    """
    tsap_id = str(user.get("tsap_id") or "").strip().upper()
    channels = user.get("auto_post_channels") if isinstance(user.get("auto_post_channels"), list) else []
    return RegisterResponse(
        tsap_id=tsap_id,
        auth_token=_browser_auth_token(sign_token(tsap_id)),
        phone_masked=mask_phone(str(user.get("phone") or "")),
        phone_verified=bool(user.get("phone_verified")),
        is_approved=bool(user.get("is_approved")),
        duplicate_phone=False,
        quality=profile_completeness(user),
        review=review_gate.state_block(user),
        card_url=str(user.get("card_url") or ""),
        credits=int(user.get("credits", 3) or 0),
        message_telugu="✅ మీ నమోదు ఇప్పటికే భద్రంగా ఉంది. కనెక్షన్ తిరిగి ప్రయత్నించినందుకు అదే ప్రొఫైల్‌ను తెరిచాం; కొత్త అకౌంట్ సృష్టించలేదు.",
        message_plan_telugu="Contact details are private and become available only through the accepted-request account flow.",
        next_steps=[*_next_steps_review_line(user), "Complete remaining details in My Profile", "Use your profile ID to sign in or recover this session"],
        auto_post_queue=[str(value) for value in channels],
        top_3_matches=[],
        publish_queued=bool(user.get("publish_queued")),
        publish_targets=list(user.get("publish_targets") or []),
        publish_reason=str(user.get("publish_reason") or "awaiting_profile_approval"),
        namaste_queued=bool((user.get("welcome_status") or {}).get("queued")),
        welcome_status=user.get("welcome_status") if isinstance(user.get("welcome_status"), dict) else None,
        share_kit=share_kit(user, tsap_id),
        share_text=build_share_text(user, tsap_id),
        referral={
            "my_code": user.get("referral_code", ""),
            "my_alias": user.get("referral_alias", ""),
            "my_link": user.get("referral_link", ""),
            "joined_with": {"ok": bool(user.get("referred_by")), "reason": "recovered_registration"},
            "dashboard": "/referral",
        },
        welcome_pack=None,
    )


def _early_registration_recovery(phone_value: str, password_value: str, registration_key_value: str):
    """Recover a committed registration before requiring the upload again.

    A browser refresh may lose the in-memory File object. The same key is still
    safe to recover without re-uploading because it must match the normalized
    phone and the stored password hash; it never authorizes a new profile.
    """
    key = clean(registration_key_value, 128, "registration_key")
    if not key:
        return None
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", key):
        raise HTTPException(400, "Registration retry key is invalid; please reload the form and try again")
    try:
        retry_phone = req_phone(phone_value, "phone")
    except HTTPException:
        return None
    password = str(password_value or "").strip()
    if not 6 <= len(password) <= 72:
        return None
    key_hash = _registration_request_hash(key)
    with _REGISTER_LOCK:
        key_user = next((u for u in DB_USERS
                         if key_hash and hmac.compare_digest(str(u.get("registration_key_hash") or ""), key_hash)), None)
        if key_user is None:
            return None
        if str(key_user.get("phone") or "") != retry_phone:
            raise HTTPException(409, "This registration retry key is already bound to another profile. Start a new registration.")
        if key_user.get("status") in {"deleted", "banned"} or not _check_password_blocking(password, str(key_user.get("password_hash") or "")):
            raise HTTPException(409, "This registration retry key cannot recover the profile with those credentials. Please sign in or start a new registration.")
        return _registration_recovery_response(key_user)


@app.post("/api/register", response_model=RegisterResponse)
async def register(
    gender: str = Form(...),
    height: str = Form(""),
    marital_status: str = Form(""),
    children: str = Form(""),
    caste: str = Form(...),
    caste_custom: str = Form(""),
    sub_caste: str = Form(""),
    sub_caste_custom: str = Form(""),
    gothram: str = Form(""),
    star: str = Form(""),
    education: str = Form(""),
    job: str = Form(""),
    salary: str = Form(""),
    state: str = Form(""),
    district: str = Form(""),
    mandal: str = Form(""),
    phone: str = Form(...),
    password: str = Form(""),
    referral_code: str = Form(""),
    referral_campaign: str = Form(""),
    referral_invite: str = Form(""),   # 💎 per-person invite token from /r/<code>?inv=TOKEN
    photo_private: bool = Form(True),
    voice_private: bool = Form(True),
    expectations: str = Form(""),
    # Advanced fields - optional for backward compat
    full_name: str = Form(""),
    dob: str = Form(""),
    dob_correct: bool = Form(False),
    birth_time: str = Form(""),
    father_name: str = Form(""),
    mother_name: str = Form(""),
    father_occupation: str = Form(""),
    mother_occupation: str = Form(""),
    native_place: str = Form(""),
    education_detail: str = Form(""),
    work_location: str = Form(""),
    about_myself: str = Form(""),
    current_city: str = Form(""),
    email: str = Form(""),
    rasi: str = Form(""),
    dosham: str = Form(""),
    family_type: str = Form(""),
    company: str = Form(""),
    # Expectations builder
    exp_age_min: str = Form(""),
    exp_age_max: str = Form(""),
    exp_job: str = Form(""),
    exp_location: str = Form(""),
    exp_caste: str = Form(""),
    # Advanced optional — form anni fields API ki vellali (lekapothe card lo blank vasthundi)
    weight: str = Form(""),
    blood_group: str = Form(""),
    mother_tongue: str = Form(""),
    physical_status: str = Form(""),
    # Optional self-declared facts; empty stays unknown (never inferred or backfilled).
    profile_for: str = Form(""),
    # Who filled the form in. Stored so a record can always explain how its
    # gender was arrived at; until now this answer was thrown away.
    registrant: str = Form(""),
    diet: str = Form(""),
    body_type: str = Form(""),
    complexion: str = Form(""),
    family_values: str = Form(""),
    family_status: str = Form(""),
    brothers: str = Form(""),
    brothers_married: str = Form(""),
    sisters: str = Form(""),
    sisters_married: str = Form(""),
    moola_nakshatram: str = Form(""),
    religion: str = Form(""),
    country: str = Form(""),
    college: str = Form(""),
    experience: str = Form(""),
    work_type: str = Form(""),
    pincode: str = Form(""),
    photo_url: str = Form(""),        # ignored: profile photos must be uploaded as a validated file
    photo_file: UploadFile | None = File(None),
    upload_token: str = Form(""),
    registration_key: str = Form(""),  # opaque client retry key; never trusted as identity
    phone_verified: bool = Form(False),  # ignored: client cannot attest server-side OTP verification
    consent_confirmed: bool = Form(False),
    photo_consent_confirmed: bool = Form(False),
    request: Request = None,
    response: Response = None,
):
    """
    Pin-to-Pin Register Flow:
    1. Validate OTP (mock)
    2. Generate ID: TSAP-M-2025-XXXX
    3. Store registration data; public serializers remove contact fields
    4. Generate card (Pillow)
    5. Referral code generate for this user
    6. Auto-post queue: Main 4 + Caste + Special
    7. Return up to three recent profile comparisons using member-entered facts
    8. Return ID + card + profile summaries
    """
    if not registration_key and request is not None:
        _hdr_idem = (
            request.headers.get("idempotency-key")
            or request.headers.get("x-idempotency-key")
            or ""
        ).strip()
        if re.fullmatch(r"[A-Za-z0-9_-]{16,128}", _hdr_idem):
            registration_key = _hdr_idem

    recovered = await run_in_threadpool(_early_registration_recovery, phone, password, registration_key)
    if recovered is not None:
        _set_member_session_cookie(response, sign_token(str(getattr(recovered, "tsap_id", "") or "")))
        return recovered

    _quota_reservation = None
    if request is not None:
        _sq = reserve_success_slot(request, "register")
        if _sq and not _sq.get("reserved"):
            raise HTTPException(429, detail={"reason": "REGISTER_QUOTA", "message_en": "Too many registrations from this network this hour. Try again later.",
                                             "message_telugu": _sq["message_telugu"], "retry_after": _sq["retry_after"]},
                                headers={"Retry-After": str(_sq["retry_after"])})
        _quota_reservation = _sq
    try:

        # 1. Validate & Smart Normalization
        if not req_bool(consent_confirmed):
            raise HTTPException(400, "Please confirm the profile-submission consent before registering")
        if not req_bool(photo_consent_confirmed):
            raise HTTPException(400, {
                "reason": "PHOTO_CONSENT_REQUIRED",
                "message_en": "Confirm that you have permission to upload this photo.",
                "message_telugu": "ఈ ఫోటోను అప్‌లోడ్ చేయడానికి మీకు అనుమతి ఉందని నిర్ధారించండి.",
                "en": "Confirm that you have permission to upload this photo.",
                "te": "ఈ ఫోటోను అప్‌లోడ్ చేయడానికి మీకు అనుమతి ఉందని నిర్ధారించండి.",
            })
        # \U0001f9fe A closed account still holds its number for the stated window, so a
        # fresh profile cannot take it. Refused before the photo and the consent are
        # asked for, because walking a member through a registration that cannot
        # complete is a worse answer than telling them the way back now. The same
        # check runs again inside the registration lock, where it is the
        # authoritative one and closes the race with a simultaneous close.
        _held_phone_number = "".join(ch for ch in str(phone or "") if ch.isdigit())
        _held_phone = _closed_account_window(next(
            (u for u in DB_USERS
             if str(u.get("phone") or "") == _held_phone_number and not u.get("seed_source")), None))
        if _held_phone:
            abuse_log("register_phone_held_closed", _held_phone_number[:3] + "****")
            raise HTTPException(409, {
                "error": "phone_held_by_closed_account",
                "due_at": _held_phone["due_at"],
                "message_en": _held_phone["register_refused_en"],
                "message_telugu": _held_phone["register_refused_te"],
            })
        if photo_file is None:
            raise HTTPException(400, {
                "reason": "PHOTO_REQUIRED",
                "message_en": "A clear profile photo is required before registration.",
                "message_telugu": "నమోదుకు ముందు స్పష్టమైన ప్రొఫైల్ ఫోటోను జోడించండి.",
                "en": "A clear profile photo is required before registration.",
                "te": "నమోదుకు ముందు స్పష్టమైన ప్రొఫైల్ ఫోటోను జోడించండి.",
            })
        _staff_hints: dict = {}
        photo_data = await photo_file.read(5 * 1024 * 1024 + 1)
        photo_verdict = validate_photo(photo_data, photo_file.filename or "")
        if not photo_verdict["ok"]:
            raise HTTPException(422, {
                "reason": photo_verdict["reason"],
                "message_en": photo_verdict["en"],
                "message_telugu": photo_verdict["te"],
                "en": photo_verdict["en"],
                "te": photo_verdict["te"],
                "checks": photo_verdict["checks"],
            })
        text_verdict = await run_in_threadpool(check_photo_text, photo_data)
        if not text_verdict["ok"]:
            raise HTTPException(422, {
                "reason": text_verdict["reason"],
                "message_en": text_verdict["en"],
                "message_telugu": text_verdict["te"],
                "en": text_verdict["en"],
                "te": text_verdict["te"],
                "checks": {**photo_verdict["checks"], **text_verdict["checks"]},
            })
        photo_verdict["checks"].update(text_verdict["checks"])
        face_verdict = await run_in_threadpool(check_photo_face, photo_data)
        if not face_verdict["ok"]:
            raise HTTPException(503 if face_verdict["reason"] == "FACE_CHECK_UNAVAILABLE" else 422, {
                "reason": face_verdict["reason"], "message_en": face_verdict["en"],
                "message_telugu": face_verdict["te"], "en": face_verdict["en"], "te": face_verdict["te"],
            })
        photo_verdict["checks"].update(face_verdict["checks"])
        await _photo_quality_gate(photo_data, photo_verdict["checks"], _staff_hints)
        _photo_dup_check(photo_data, photo_verdict["checks"],
                         face_box=(face_verdict.get("checks") or {}).get("face_box"))
        _photo_source_check(photo_data, _staff_hints, photo_file.filename or "")
        # A duplicate match is staff evidence: keep it with the other staff-only
        # photo hints instead of the checks the member can read back.
        _dup = photo_verdict["checks"].pop("photo_dup_match", None)
        if _dup:
            _staff_hints["photo_duplicate"] = _dup
        try:
            photo_data = sanitize_photo(photo_data, photo_verdict["checks"]["format"])
            photo_verdict["checks"]["sanitized_bytes"] = len(photo_data)
        except ValueError:
            raise HTTPException(422, {
                "reason": "PHOTO_SANITIZE_FAILED",
                "message_en": "The photo could not be safely prepared. Please choose another image.",
                "message_telugu": "ఫోటోను సురక్షితంగా సిద్ధం చేయలేకపోయాం — మరో అసలు ఫోటోను ఎంచుకోండి.",
                "en": "The photo could not be safely prepared. Please choose another image.",
                "te": "ఫోటోను సురక్షితంగా సిద్ధం చేయలేకపోయాం — మరో అసలు ఫోటోను ఎంచుకోండి.",
                "checks": photo_verdict["checks"],
            })

        # The retry key is only an opaque client capability, not member data; it is
        # bound to the durable profile below and cannot attest phone verification or identity.
        registration_key = clean(registration_key, 128, "registration_key")
        if registration_key and not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", registration_key):
            raise HTTPException(400, "Registration retry key is invalid; please reload the form and try again")
        registration_key_hash = _registration_request_hash(registration_key)

        # Referral inputs are bounded and allow-listed before they reach the referral
        # ledger.  Invalid codes simply fail the optional referral attachment later;
        # they cannot become an unbounded stored/logged string.
        referral_campaign = str(referral_campaign or "").strip()
        if referral_campaign and not CREATOR.TOKEN.fullmatch(referral_campaign):
            raise HTTPException(400, "Campaign link is invalid")
        referral_code = clean(referral_code, 80, "referral_code").upper()
        referral_invite = clean(referral_invite, 64, "referral_invite").upper()
        if referral_code and not re.fullmatch(r"[A-Z0-9_-]{1,80}", referral_code):
            raise HTTPException(400, "Referral code format is invalid")
        # A phone is not a public referral identifier. Keep this marker local to
        # the request so a rejected phone probe is neither stored nor echoed.
        referral_phone_probe = referral_code.isdigit() and len(referral_code) >= 7
        if referral_invite and not re.fullmatch(r"[A-Z0-9_-]{1,64}", referral_invite):
            raise HTTPException(400, "Referral invite format is invalid")

        # Never trust a caller-supplied external photo URL or preapproved status.
        photo_url = ""
        religion = req_choice(religion, "religion", MP.RELIGIONS)
        _g_clean = str(gender or "").strip().lower()
        if _g_clean in ["bride", "female", "f", "అమ్మాయి", "వధువు", "woman", "girl"] or "bride" in _g_clean or "female" in _g_clean:
            gender = "Bride"
        elif _g_clean in ["groom", "male", "m", "అబ్బాయి", "వరుడు", "man", "boy"] or "groom" in _g_clean or "male" in _g_clean:
            gender = "Groom"
        else:
            raise HTTPException(400, "⚠️ Gender must be Groom or Bride (వరుడు లేదా వధువు)")

        _ms_clean = str(marital_status or "").strip().lower()
        if is_never_married_status(_ms_clean):
            marital_status = "Pelli Kaledu"
        elif any(k in _ms_clean for k in ["divorc", "vidak", "విడాకు"]):
            marital_status = "Divorced"
        elif any(k in _ms_clean for k in ["widow", "vidh", "వితంతు", "విధురు"]):
            marital_status = "Widow" if gender == "Bride" else "Widower"
        elif any(k in _ms_clean for k in ["await", "separat", "నిరీక్షణ"]):
            marital_status = "Awaiting Divorce"

        phone = req_phone(phone, "phone")
        # 📧 WAVE 22 — email normalize + validate. REG_EMAIL_REQUIRED=1 unte email
        #    must (password recovery kosam); default 0 = optional (backward compat).
        email = (email or "").strip().lower()
        if email and not re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", email):
            raise HTTPException(400, "📧 Email address సరిగా లేదు — మళ్లీ చూసుకోండి")
        if os.getenv("REG_EMAIL_REQUIRED", "").strip() == "1" and not email:
            raise HTTPException(400, "📧 Password recovery కోసం email అవసరం — మీ email ఇవ్వండి")
        if email:
            # Verified email already bound elsewhere → refuse pre-binding squatting.
            _email_clash = next((x for x in DB_USERS
                                 if str(x.get("email", "")).strip().lower() == email
                                 and x.get("email_verified")), None)
            if _email_clash:
                raise HTTPException(409, "ఈ email already మరో account తో verify అయ్యింది — మరో email వాడండి")
        password = str(password or "").strip()
        _pw_err = _password_policy_error(password, str(phone or "").strip())
        if _pw_err:
            raise HTTPException(400, _pw_err)
        full_name = req_text(full_name, "full_name", 2, 60, required=True,
                             pattern=NAME_RE, pattern_msg="⚠️ Name లో letters మాత్రమే (2-60 chars)")

        dob, age = _validated_profile_birth(dob, gender)

        marital_options = ["Pelli Kaledu", "Divorced", "Awaiting Divorce", "Separated", "Widow" if gender == "Bride" else "Widower"]
        marital_status = _required_registration_field(
            marital_status, "marital_status",
            "Select your marital status. The site asks for it and your profile needs it.",
            "మీ వైవాహిక స్థితి ఎంచుకోండి. మీ ప్రొఫైల్‌కు ఇది అవసరం.")
        marital_status = req_choice(marital_status, "marital_status", marital_options, required=True)
        # Ignore child counts sent by stale drafts/older clients for first-marriage profiles.
        children = "" if is_never_married_status(marital_status) else req_choice(
            children, "children", ["None", "1", "2", "3", "4+"], required=False, default="")

        community_options = MP.castes_for(religion)["castes"]
        if str(caste or "").strip() in MP.legacy_communities(religion):
            # A label retired from the offered list stays valid for a profile that holds it.
            caste = str(caste or "").strip()
        elif str(caste or "").strip() == "Other / self-described":
            caste = req_text(caste_custom, "caste_custom", 2, 100, required=True)
        else:
            caste = req_choice(caste, "caste", community_options)
        if str(sub_caste or "").strip() == "Other / self-described":
            sub_caste = req_text(sub_caste_custom, "sub_caste_custom", 2, 100, required=True)
        else:
            _known_subcastes = community_subcastes_for(religion, caste)
            if _known_subcastes and str(sub_caste or "").strip():
                sub_caste = req_choice(sub_caste, "sub_caste", _known_subcastes, required=False, default="")
            else:
                # Some communities have no reliable catalog entry; preserve member wording.
                sub_caste = req_text(sub_caste, "sub_caste", 0, 100, required=False)

        height = _required_registration_field(
            height, "height",
            "Choose your height. The site asks for it and your profile needs it.",
            "మీ ఎత్తు ఎంచుకోండి. మీ ప్రొఫైల్‌కు ఇది అవసరం.",
            max_len=12)
        education = req_text(education, "education", 0, 60, required=False)
        # Optional until the repository's own registration fixtures send it: 23+ tests post
        # a form without job, salary or family type, and a required field here reds them all
        # rather than testing the route. Height and marital status are required above because
        # every fixture already sends those, so that half lands without a fixture sweep.
        job = req_text(job, "job", 0, 100, required=False)
        _reject_groom_homemaker(gender, job, work_type)
        salary = req_text(salary, "salary", 0, 40, required=False)
        state, district = _validated_profile_location(state, district)

        family_status = req_choice(family_status, "family_status",
                                   ["Middle Class", "Upper Middle Class", "Rich / Affluent (Elite)",
                                    "Lower Middle", "Middle class", "Upper middle class", "Upper Middle",
                                    "Rich", "Affluent"], required=False, default="")
        _fam_map = {"Lower Middle": "Middle Class", "Middle class": "Middle Class",
                    "Upper middle class": "Upper Middle Class", "Upper Middle": "Upper Middle Class",
                    "Rich": "Rich / Affluent (Elite)", "Affluent": "Rich / Affluent (Elite)"}
        family_status = _fam_map.get(family_status, family_status)

        # Optional profile attributes are stored only when actually supplied.
        birth_time = req_text(birth_time, "birth_time", 0, 30, required=False)
        gothram = req_text(gothram, "gothram", 0, 100, required=False)
        star = req_text(star, "star", 0, 50, required=False)
        rasi = req_text(rasi, "rasi", 0, 50, required=False)
        dosham = req_text(dosham, "dosham", 0, 80, required=False)
        family_type = req_text(family_type, "family_type", 0, 60, required=False)
        education_detail = req_text(education_detail, "education_detail", 0, 100, required=False)
        work_location = req_text(work_location, "work_location", 0, 100, required=False)
        about_myself = req_text(about_myself, "about_myself", 0, 600, required=False, allow_newlines=True)
        father_name = req_text(father_name, "father_name", 0, 60, required=False)
        mother_name = req_text(mother_name, "mother_name", 0, 60, required=False)
        father_occupation = req_text(father_occupation, "father_occupation", 0, 80, required=False)
        mother_occupation = req_text(mother_occupation, "mother_occupation", 0, 80, required=False)
        native_place = req_text(native_place, "native_place", 0, 100, required=False)
        current_city = req_text(current_city, "current_city", 0, 100, required=False)
        mandal = req_text(mandal, "mandal", 0, 100, required=False)
        company = req_text(company, "company", 0, 100, required=False)
        mother_tongue = req_text(mother_tongue, "mother_tongue", 0, 60, required=False)
        physical_status = req_text(physical_status, "physical_status", 0, 60, required=False)
        # profile_for values preserve the original registration semantics: who the
        # profile is registered for (the member themselves, or by their parents).
        profile_for = req_choice(profile_for, "profile_for", ["Self", "Parents"], required=False, default="")
        registrant = req_choice(registrant, "registrant", ["self", "son", "daughter", "brother", "sister", "relative"], required=False, default="")
        # A relationship answer implies the profile's gender and the form hides the
        # Bride/Groom control while it does, so the stored value can be a fact the
        # member never chose. Keep the answer and label the value's provenance:
        #   derived  - the implied gender, as the relationship answer gives it
        #   chosen   - the member picked it themselves (Myself / Relative)
        #   mismatch - the answer implied one gender and a different one arrived, which
        #              is the stale-value leak; recorded so it can be counted, not lost
        #   unknown  - no answer, so the provenance cannot be stated
        _implied_gender = {"son": "Groom", "brother": "Groom", "daughter": "Bride", "sister": "Bride"}.get(registrant, "")
        if not _implied_gender:
            gender_source = "chosen" if registrant else "unknown"
        elif _implied_gender == gender:
            gender_source = "derived"
        else:
            gender_source = "mismatch"
        diet = req_choice(diet, "diet", ["Vegetarian", "Non-Vegetarian"], required=False, default="")
        body_type = req_text(body_type, "body_type", 0, 60, required=False)
        complexion = req_text(complexion, "complexion", 0, 60, required=False)
        family_values = req_text(family_values, "family_values", 0, 100, required=False)
        weight = req_text(weight, "weight", 0, 20, required=False)
        blood_group = req_text(blood_group, "blood_group", 0, 10, required=False)
        college = req_text(college, "college", 0, 100, required=False)
        experience = req_text(experience, "experience", 0, 40, required=False)
        work_type = req_text(work_type, "work_type", 0, 80, required=False)
        pincode = req_text(pincode, "pincode", 0, 10, required=False)
        exp_age_min = req_text(exp_age_min, "exp_age_min", 0, 3, required=False)
        exp_age_max = req_text(exp_age_max, "exp_age_max", 0, 3, required=False)
        exp_job = req_text(exp_job, "exp_job", 0, 80, required=False)
        exp_location = req_text(exp_location, "exp_location", 0, 100, required=False)
        exp_caste = req_text(exp_caste, "exp_caste", 0, 100, required=False)
        brothers = req_text(brothers, "brothers", 0, 20, required=False)
        brothers_married = req_text(brothers_married, "brothers_married", 0, 20, required=False)
        sisters = req_text(sisters, "sisters", 0, 20, required=False)
        sisters_married = req_text(sisters_married, "sisters_married", 0, 20, required=False)
        moola_nakshatram = req_text(moola_nakshatram, "moola_nakshatram", 0, 60, required=False)
        expectations = req_text(expectations, "expectations", 0, 600, required=False, allow_newlines=True)
        email = req_text(email, "email", 0, 80, required=False)
        if email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            raise HTTPException(400, "Enter a valid email address")
        country = req_text(country, "country", 0, 60, required=False)
        _about = about_myself
        if _about and len(_about) < 50:
            raise HTTPException(400, "⚠️ About yourself — minimum 50 characters")
        if trust_signals.contact_details_in_text(_about):
            raise HTTPException(400, _CONTACT_TEXT_MESSAGES["about_myself"])
        if trust_signals.contact_details_in_text(expectations):
            raise HTTPException(400, _CONTACT_TEXT_MESSAGES["expectations"])

        # The new password's hash is computed BEFORE the registration lock: a
        # threading.Lock must never span an await, because a second registration
        # waiting on that lock blocks the event loop, and the request holding it
        # could then never resume to release it. Hashing here is also what keeps
        # the 600,000-iteration PBKDF2 off the loop.
        _new_password_hash = (await _hash_password_async(password)) if password else ""

        # Same reason: verify a lost-response retry's password here, before the
        # lock. The locked block below re-checks that the same record still
        # answers and that its key and status still match, so the check cannot be
        # used to recover someone else's profile.
        _retry_candidate = next((u for u in DB_USERS
                                 if u.get("phone") == phone and not u.get("seed_source")), None)
        _retry_password_ok = bool(
            _retry_candidate is not None
            and _retry_candidate.get("status") not in {"deleted", "banned"}
            and registration_key_hash
            and hmac.compare_digest(str(_retry_candidate.get("registration_key_hash") or ""), registration_key_hash)
            and (await _check_password_async(password, str(_retry_candidate.get("password_hash") or "")))
        )

        # 2. ID Gen
        # WAVE 27 — ID-gen + append atomic (double-submit → rendu veru IDs, duplicate ID never)
        with _REGISTER_LOCK:
            # 🛡️ R9 — duplicate phone REJECT (same phone cannot create multiple accounts)
            _existing_phone_user = next((u for u in DB_USERS
                                         if u.get("phone") == phone and not u.get("seed_source")), None)
            _existing_key_user = next((u for u in DB_USERS
                                       if registration_key_hash
                                       and hmac.compare_digest(str(u.get("registration_key_hash") or ""), registration_key_hash)), None)
            if _existing_key_user is not None and _existing_key_user is not _existing_phone_user:
                # A session-storage key cannot be replayed to bind a second phone
                # or a second profile. This also closes the two-tab race where both
                # tabs share one key but submit different forms.
                raise HTTPException(409, "This registration retry key is already bound to another profile. Start a new registration.")
            _dup_phone = _existing_phone_user is not None
            # A closed account still holds its number for the stated window, so a
            # fresh profile cannot take it before the member was told it is free.
            # This runs before the duplicate-phone exemption below, which lets a
            # deleted row stop blocking the number - that exemption is what made
            # "register again this afternoon" possible while the old row still held
            # the same phone, the same name and the photographs.
            _closed_holder = _closed_account_window(_existing_phone_user) if _existing_phone_user else None
            if _closed_holder:
                abuse_log("register_phone_held_closed", phone[:3] + "****")
                raise HTTPException(409, {
                    "error": "phone_held_by_closed_account",
                    "due_at": _closed_holder["due_at"],
                    "message_en": _closed_holder["register_refused_en"],
                    "message_telugu": _closed_holder["register_refused_te"],
                })
            if _dup_phone:
                # A browser retry after a lost response carries the same opaque key.
                # Recover the already-created account instead of returning a false
                # invitation to create another one.  A key never authorizes a
                # different phone or profile.
                if (_existing_phone_user is _retry_candidate
                        and _retry_password_ok
                        and _existing_phone_user.get("status") not in {"deleted", "banned"}
                        and registration_key_hash
                        and hmac.compare_digest(str(_existing_phone_user.get("registration_key_hash") or ""), registration_key_hash)):
                    return _registration_recovery_response(_existing_phone_user)
                abuse_log("duplicate_phone_register", phone[:3] + "****")
                abuse_count("duplicate_phone_registers")
                raise HTTPException(409, "📱 ఈ ఫోన్ నంబర్‌తో ప్రొఫైల్ ఇప్పటికే నమోదై ఉంది (already account exists with this mobile number). ఒకే వ్యక్తి ఒకే ప్రొఫైల్ నమోదు చేయగలరు — దయచేసి లాగిన్ అవ్వండి.")

            # 🛡️ SMART COMPOSITE DUPLICATE DETECTION — Prevent same person from registering again with different phone
            def _clean_str(s: str) -> str:
                # NFC, case-fold, then keep every letter, mark and digit in any
                # script. The old rule kept only [a-z0-9], which turned a name
                # written in Telugu script into an empty string - so on a Telugu
                # site nobody who registered in Telugu was ever screened. Marks
                # matter: Telugu vowel signs are Mn/Mc, and str.isalnum() drops
                # them, which would compare two different names as equal.
                # Cross-script matching (Telugu script against Latin) is out of
                # scope on purpose: transliteration is lossy both ways and a wrong
                # name match is worse than a missed one.
                text = unicodedata.normalize("NFC", str(s or "")).casefold()
                return "".join(ch for ch in text if unicodedata.category(ch)[0] in ("L", "M", "N"))

            _norm_name = _clean_str(full_name)
            _norm_father = _clean_str(father_name)
            _norm_dob = str(dob or "").strip()[:10]

            # Duplicate-PERSON screening: exact normalized name + DOB plus another
            # matching field. This is a review signal, not proof of identity - Telugu
            # names repeat heavily, a caste is shared by millions and a date of birth
            # is not a secret, so two different people can collide on all three. It
            # therefore NEVER refuses a registration: both profiles are marked and a
            # human decides. The only hard refusals left are a duplicate phone and an
            # already-verified email bound to another account, both above.
            _person_dup = None
            if _norm_name and len(_norm_name) >= 3 and _norm_dob and len(_norm_dob) == 10:
                for u in DB_USERS:
                    if u.get("seed_source"):
                        continue
                    u_name = _clean_str(u.get("full_name"))
                    u_dob = str(u.get("dob") or "").strip()[:10]
                    u_father = _clean_str(u.get("father_name"))
                    u_district = str(u.get("district") or "").strip().lower()
                    u_caste = str(u.get("caste") or "").strip().lower()
                    req_district = str(district or "").strip().lower()
                    req_caste = str(caste or "").strip().lower()

                    if u_name == _norm_name and u_dob == _norm_dob:
                        same_father = bool(_norm_father and u_father and _norm_father == u_father)
                        same_district_caste = bool(req_district and u_district and req_district == u_district and req_caste and u_caste and req_caste == u_caste)
                        same_caste_only = bool(req_caste and u_caste and req_caste == u_caste and (not _norm_father or not u_father or _norm_father == u_father))

                        if same_father or same_district_caste or same_caste_only:
                            _matched = ["name", "dob"]
                            if same_father:
                                _matched.append("father_name")
                            if same_district_caste:
                                _matched.extend(["district", "caste"])
                            elif same_caste_only:
                                _matched.append("caste")
                            _person_dup = {
                                "tsap_id": str(u.get("tsap_id") or ""),
                                "matched": _matched,
                                "name": str(u.get("full_name") or ""),
                                "at": datetime.utcnow().isoformat(),
                            }
                            break

            if _person_dup:
                # A counter, not a refusal. Nothing downstream blocks on it.
                abuse_log("duplicate_identity_flag", _norm_name)

            tsap_id = unique_tsap_id(caste)
            photo_ext = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[photo_verdict["checks"]["format"]]
            safe_photo_id = re.sub(r"[^A-Z0-9-]", "", str(tsap_id).upper())[:32]
            photo_name = f"{safe_photo_id}-{secrets.token_hex(8)}.{photo_ext}"
            registration_photo_path = os.path.join(PHOTO_MEDIA_DIR, photo_name)
            try:
                os.makedirs(PHOTO_MEDIA_DIR, exist_ok=True)
                atomic_write_bytes(registration_photo_path, photo_data)
            except Exception as exc:
                raise HTTPException(500, "The photo could not be saved. Please try again.") from exc
            photo_url = f"/photos/{photo_name}"
            photo_uploaded_at = datetime.utcnow().isoformat()

            # referral code — TSAP ID nunchi derive (unique, deterministic) [FIX: mundu undefined `seq` tho crash avutundi]
            my_ref_code = ""   # ensure_referrer_profile() — name nunchi short code (CHA0001 style)

            # 3. Save DB - Advanced Full
            user = {
                "tsap_id": tsap_id,
                "full_name": full_name or f"{gender} User",
                "gender": gender,
                "dob": dob,
                "dob_correct": False,
                "consent_confirmed": True,
                "consent_confirmed_at": datetime.utcnow().isoformat(),
                "consent_version": "profile-data-v2",
                "photo_consent_confirmed": True,
                "photo_consent_confirmed_at": datetime.utcnow().isoformat(),
                "photo_consent_version": "profile-photo-v1",
                "birth_time": birth_time,
                "age": age,
                "height": height,
                "marital_status": marital_status,
                "children": children,
                "caste": caste,
                "sub_caste": sub_caste,
                "gothram": gothram,
                "star": star,
                "rasi": rasi,
                "dosham": dosham,
                "education": education,
                "education_detail": education_detail,
                "job": job,
                "company": company,
                "salary": salary,
                "work_location": work_location,
                "about_myself": about_myself,
                "father_name": father_name,
                "mother_name": mother_name,
                "father_occupation": father_occupation,
                "mother_occupation": mother_occupation,
                "family_type": family_type,
                "native_place": native_place,
                "weight": weight,
                "blood_group": blood_group,
                "mother_tongue": mother_tongue,
                "physical_status": physical_status,
                "profile_for": profile_for,
                "registrant": registrant,
                "gender_source": gender_source,
                "diet": diet,
                "body_type": body_type,
                "complexion": complexion,
                "family_values": family_values,
                "family_status": family_status,
                "brothers": brothers,
                "brothers_married": brothers_married,
                "sisters": sisters,
                "sisters_married": sisters_married,
                "moola_nakshatram": moola_nakshatram,
                "religion": religion,
                "country": country,
                "is_nri": _is_nri({"state": state, "country": country, "work_location": work_location, "current_city": current_city}),
                "college": college,
                "experience": experience,
                "work_type": work_type,
                "pincode": pincode,
                "state": state,
                "district": district,
                "mandal": mandal,
                "current_city": current_city,
                "email": email,
                "email_verified": False,   # 📧 WAVE 22 — verify-email code తోనే True అవుతుంది
                "phone_last4": phone[-4:],
                "phone": phone,
                "password_hash": _new_password_hash,
                "referral_code": my_ref_code,
                "referred_by": "",                    # attach_referral() validate chesi lock chestundi (kinda)
                # Do not persist an attempted phone-number directory probe. Valid
                # opaque referral inputs remain auditable without copying contact data.
                "referred_by_raw": "" if referral_phone_probe else referral_code,
                # Store only the digest; the raw browser retry capability never enters
                # the profile or any API response.
                "registration_key_hash": registration_key_hash,
                # v2.3 step 6b: pseudonymous device hash for the referral fraud gate.
                # Store-only; never in any API response (RegisterResponse filters).
                "device_hash": device_hash_from_headers(request.headers) if request else "",
                "photo_url": photo_url,
                "photo_urls": [photo_url] if photo_url else [],
                "photo_status": "pending",
                "photo_checks": photo_verdict["checks"],
                **({"photo_staff_hints": _staff_hints} if _staff_hints else {}),
                "photo_uploaded_at": photo_uploaded_at,
                "card_url": f"/cards/{tsap_id}.png",   # web URL (card files static mount lo undi)
                "is_verified": False,
                # 🌊 WAVE 23 — SECURITY: form nunchi phone_verified=true pampina nammamu!
                #    OTP verify ayithe matrame VERIFIED_PHONES lo untundi (bypass closed).
                "phone_verified": (phone in VERIFIED_PHONES),
                "is_approved": False,
                # Registration writes the state explicitly. It used to be implied
                # by "not approved", and the owner's own profile payload then
                # carried no status at all - so every consumer reading status saw
                # nothing and the pending badge #533 added was unreachable.
                "status": "pending",
                "review_state": review_gate.DRAFT,
                "photo_private": bool(photo_private),
                "privacy_mode": "private" if photo_private else "public",
                # Voice intros are private-by-default (owner + staff only) until the member opts in.
                "voice_private": bool(voice_private),
                "credits": 3,
                "plan": "FREE",
                "created_at": datetime.utcnow().isoformat(),
                "wallet": 0,
                "referral_stats": {"total":0, "paid_count":0},
                "expectations": expectations,
                "exp_filters": {"ageMin": exp_age_min, "ageMax": exp_age_max, "job": exp_job, "location": exp_location, "caste": exp_caste},
            }
            # A possible duplicate of an existing profile: mark this profile and the
            # one it resembles, staff-only, and let the registration through. Nothing
            # in any member-facing serializer reads person_staff_hints.
            if _person_dup:
                user["person_staff_hints"] = {"possible_duplicate": _person_dup}
                for _other in DB_USERS:
                    if not isinstance(_other, dict) or str(_other.get("tsap_id")) != _person_dup["tsap_id"]:
                        continue
                    _hints = _other.get("person_staff_hints")
                    if not isinstance(_hints, dict):
                        _hints = {}
                    _seen = [x for x in (_hints.get("possible_duplicates") or []) if isinstance(x, dict)]
                    if not any(str(x.get("tsap_id")) == str(tsap_id) for x in _seen):
                        _seen.append({"tsap_id": str(tsap_id), "matched": _person_dup["matched"],
                                      "at": _person_dup["at"]})
                    _hints["possible_duplicates"] = _seen[-20:]
                    _other["person_staff_hints"] = _hints
                    break

            # 🛡️ Trust signals: duplicate-account, contact-quality and scam-wording
            # evidence for staff review. TRUST_SIGNALS unset means off (no field
            # written, nothing changes); it never rejects or hides a profile.
            _trust = _trust_signals_for(user, request)
            if _trust is not None:
                user["trust"] = _trust
            # Generate the pending/monogram card before the first durable checkpoint
            # so a lost response cannot leave the profile committed without its
            # advertised card metadata.
            card_path = os.path.join(CARD_MEDIA_DIR, f"{tsap_id}.png")
            card_url = f"/cards/{tsap_id}.png"
            _regenerate_profile_card(user)
            DB_USERS.append(user)
            _reindex_users()
            # A successful registration must be on durable storage before the API can
            # return success. The generic request middleware is debounced for routine
            # writes; this explicit checkpoint closes that data-loss window.
            if not DBSTORE.save(DBSTORE.snapshot(DB_USERS, DB_INTERESTS, DB_PAYMENTS, DB_OTPS,
                                                 VERIFIED_PHONES, DB_VIEWS, DB_SAVES, DB_DIGEST, DB_REPORTS, DB_BLOCKS), force=True):
                DB_USERS.remove(user)
                _reindex_users()
                for artifact in (registration_photo_path, card_path):
                    try:
                        os.remove(artifact)
                    except OSError:
                        pass
                raise HTTPException(503, "Registration could not be saved safely. No registration was accepted; please retry.")
            # The baseline for this profile's change trail, written only once the
            # registration is durably stored: a row for a member who was not saved
            # would describe something that never happened.
            try:
                PROFILE_HISTORY.record_registration(user, actor=tsap_id)
            except Exception:
                logging.getLogger("tsap").warning("profile history baseline failed for %s", tsap_id)
            if request is not None:
                charge_success_quota(request, "register", _quota_reservation)
                _quota_reservation = None
            try:
                IDENTITY_REPO.sync_from_users(DB_USERS, token_version_fn=token_version)
                ESQL.inspect_and_quarantine_image(tsap_id, photo_name, photo_data)
                if registration_key:
                    ESQL.record_idempotency(registration_key, phone, tsap_id, {"tsap_id": tsap_id, "status": "registered"})
                ESQL.rebuild_search_projection(DB_USERS, ECOSYSTEM3.parse_salary_bounds_inr)
                # The public status page reads a snapshot; a rebuild is the moment its
                # figures can change, so refresh it here rather than on a visitor's view.
                EOPS.refresh_public_status(indexed_profiles=ESQL.count_search_projection())
            except Exception:
                pass
    finally:
        if _quota_reservation is not None and request is not None:
            release_success_slot(request, "register", _quota_reservation)

    # 4. The pending/monogram card was generated and checkpointed with the
    # profile above. Approval and photo moderation regenerate it from the
    # reviewed media path; the local card_path is used only by internal queues.

    # 5. 🤝 REFERRAL 2.0 — validate + lock + referee bonus credit (self-referral block kooda)
    referral_result = {"ok": False, "reason": "no_code"}
    if referral_code:
        try:
            # Registration is a public landing flow: only an approved opaque
            # code/alias (or a partner ID) may attach. Internal referral helpers
            # still support legacy phone inputs for controlled operations, but a
            # caller cannot use this endpoint as a phone-directory oracle.
            public_referral = _public_referral_validation(referral_code)
            if not public_referral.get("ok"):
                referral_result = {
                    "ok": False,
                    "reason": "not_found",
                    "message_telugu": "⚠️ ఈ referral code దొరకలేదు — code సరిగా చూసుకోండి",
                }
            else:
                # attach_referral() reads this to close the loop on a per-person invite.
                user["referral_invite_token"] = str(referral_invite or "").strip().upper()[:16]
                referral_result = attach_referral(user, referral_code, DB_USERS)
        except Exception as e:
            referral_result = {"ok": False, "reason": "error", "error": str(e)[:120]}
        finally:
            # Keep a token only when the referral actually locked; otherwise the
            # field would be a stray identifier with no meaning.
            if referral_result.get("ok"):
                user["referred_by_invite"] = user.get("referral_invite_token", "")
            user.pop("referral_invite_token", None)
    # Campaign attribution is optional and can never choose the referrer or
    # create an extra reward. Only the newly successful locked attachment counts.
    if referral_campaign and referral_result.get("ok"):
        try:
            campaign_code = str(user.get("referred_by") or "").upper()
            if _creator_store().resolve(campaign_code, referral_campaign):
                user["referral_campaign"] = referral_campaign
        except (OSError, ValueError):
            referral_result["campaign_tracking_unavailable"] = True
    # ee user ki sontha referral code (share cheyyadaniki)
    my_referral = ensure_referrer_profile(user, DB_USERS)
    user["referred_by_final"] = user.get("referred_by") or (referral_code if referral_result.get("ok") else "")

    # 5b. 🔔 Referrer ki instant WhatsApp update — "mee friend join ayyaru" (loop close)
    referral_notify = {"referrer_notified": False}
    if referral_result.get("ok"):
        try:
            _ref_user = next((u for u in DB_USERS
                              if str(u.get("referral_code", "")).upper() == str(referral_result.get("referrer_code", "")).upper()
                              or u.get("tsap_id") == referral_result.get("referrer_id")), None)
            if _ref_user:
                _ref_phone = str(_ref_user.get("phone") or "").strip()
                _txt = referrer_join_text(_ref_user, user)
                referral_notify["referrer_name"] = _ref_user.get("full_name", "")
                if _ref_phone and publish_config()["wa_mode"] != "off":
                    _q = enqueue_whatsapp([_ref_phone], _txt, priority=0, kind="referral_join")
                    referral_notify["referrer_notified"] = bool(_q.get("queued"))
                else:
                    referral_notify["manual_text"] = _txt
                    referral_notify["note"] = "WhatsApp bridge connect అయ్యాక automatic గా వెళ్తుంది"
            referral_result["notify"] = referral_notify
        except Exception as e:
            referral_result["notify_error"] = str(e)[:120]

    # 6. Auto-post queue — ADVANCED ROUTER (region + religion + caste + specials)
    route = route_profile({
        "gender": gender, "state": state, "caste": caste, "age": age,
        "marital_status": marital_status, "job": job, "education": education,
        "district": district, "photo_private": photo_private,
    })
    auto_queue = route["usernames"]
    user["auto_post_channels"] = auto_queue
    user["auto_post_reasons"] = route["reasons"]
    user["post_hashtags"] = route["hashtags"]

    # 6b. Publish only after moderation approval; a new registration is not approved yet.
    pub = {"queued": False, "targets": [], "reason": "awaiting_profile_approval"}
    if user.get("is_approved") and publish_config()["auto_post_on_approval"]:
        pub = enqueue(user, tsap_id,
                      photo_path=card_path if user.get("card_generated") and not photo_private else None)
        user["publish_targets"] = pub["targets"]
    user["publish_queued"] = bool(pub.get("queued"))

    # 6c. Optional WhatsApp welcome: queue only when the operator has explicitly
    # enabled a WhatsApp mode; otherwise return the prepared text without claiming delivery.
    welcome = {"queued": False, "admin_alert": False}
    try:
        cfg_wa = publish_config()
        _welcome_msg = namaste_text(user, tsap_id)
        if referral_result.get("ok"):
            # referral tho vachina user ki extra line (friend peru + mee sontha code)
            _ref_user2 = next((u for u in DB_USERS if u.get("tsap_id") == referral_result.get("referrer_id")), None)
            if _ref_user2:
                _welcome_msg = _welcome_msg + "\n\n" + referee_welcome_text(user, _ref_user2)
        welcome["manual_text"] = _welcome_msg

        if cfg_wa["wa_mode"] != "off" and phone:
            w1 = enqueue_whatsapp([phone], _welcome_msg, image_path=card_path,
                                  priority=0, kind="namaste_welcome")
            welcome["queued"] = bool(w1.get("queued"))
            welcome["wa_result"] = w1
            admin_no = os.getenv("ADMIN_WHATSAPP_NUMBER", "").strip()
            if admin_no:
                w2 = enqueue_whatsapp([admin_no], admin_new_profile_text(user, tsap_id, source="website"),
                                      image_path=card_path, priority=1, kind="admin_new_profile")
                welcome["admin_alert"] = bool(w2.get("queued"))
        elif phone:
            welcome["note"] = "WhatsApp mode is off; a welcome text is prepared but was not queued or sent."
        user["welcome_status"] = welcome
    except Exception as e:
        welcome["error"] = str(e)[:140]

    # 6d. VISITOR -> LEAD conversion (register chesinappudu lead ni close cheyyali)
    try:
        ok_lead, _kind, _lead = save_lead(user.get("full_name", ""), phone, gender=gender,
                                          district=district, caste=caste, age=str(age),
                                          source="register")
        if ok_lead and _lead:
            _lead["status"] = "converted"
            _lead["tsap_id"] = tsap_id
            user["lead_id"] = _lead["id"]
    except Exception:
        pass

    # 7. Candidate profiles for review. No synthetic compatibility score is generated.
    opposite = "Bride" if gender == "Groom" else "Groom"
    candidates = [
        u for u in DB_USERS
        if _is_approved_profile(u)
        and str((u or {}).get("gender", "")) == opposite
        and str((u or {}).get("tsap_id", "")) != tsap_id
    ]
    selected = topmatch.find_top_matches_v2(user, candidates, limit=3)
    top_matches = []
    for row in selected:
        cand = row.get("profile") or {}
        top_matches.append(MatchResult(
            matched_user_id=str(cand.get("tsap_id", "")),
            observations=(row.get("observations") or [])[:4],
        ))

    # 7b. 🎁 WELCOME PACK — "register avvagane mee WhatsApp ki 3 profiles + caste channel links"
    #     (numbers 🔒 — profile links + caste Telegram/WhatsApp channel links matrame)
    _cand_map = {str(c.get("tsap_id", "")): c for c in candidates}
    _pack_matches = [{"profile": _cand_map.get(m.matched_user_id, {})} for m in top_matches]
    welcome_pack = build_welcome_pack(user, tsap_id, _pack_matches, directory_links=_public_channel_links())
    pack_queue: Dict[str, Any] = {"queued": False, "kind": "welcome_pack_3profiles"}
    try:
        _cfg_wa3 = publish_config()
        if _cfg_wa3["wa_mode"] != "off" and phone:
            _wq = enqueue_whatsapp([phone], welcome_pack["message_text"], priority=0,
                                   kind="welcome_pack_3profiles")
            pack_queue["queued"] = bool(_wq.get("queued"))
            pack_queue["wa_result"] = _wq
            pack_queue["note_telugu"] = ("WhatsApp queueలో ఒక message పెట్టాం; delivery నిర్ధారణ లేదు.")
        else:
            pack_queue["note_telugu"] = ("WhatsApp mode off — message text responseలో ఉంది; queue లేదా delivery జరగలేదు.")
            pack_queue["manual_text"] = welcome_pack["message_text"]
    except Exception as _e:
        pack_queue["error"] = str(_e)[:140]
    pack_queue = _mask_queue_result(pack_queue, phone)   # 🔒 response lo raw phone vaddhu (mask matrame)
    welcome_pack["queue"] = pack_queue
    user["welcome_pack_queue"] = pack_queue

    # 🛡️ sanitize free-text (XSS / control chars / huge payload fix)
    for _k, _n in (("full_name", 60), ("about_myself", 600), ("about_family", 400), ("expectations", 400),
                   ("father_name", 60), ("mother_name", 60), ("father_occupation", 60), ("mother_occupation", 60),
                   ("native_place", 60), ("college", 80), ("company", 80), ("education_detail", 120),
                   ("work_location", 60), ("current_city", 40), ("pincode", 6), ("blood_group", 8),
                   ("weight", 20), ("experience", 12), ("exp_job", 60), ("exp_location", 60), ("exp_caste", 40),
                   ("mandal", 40), ("gothram", 40), ("sub_caste", 40), ("star", 30), ("rasi", 30)):
        if _k in user:
            user[_k] = clean(user.get(_k), _n, "register:" + _k)
    user["duplicate_phone"] = bool(_dup_phone)      # policy (v2.1): same phone multi-account OK — flag matrame
    # A bearer token is a response credential, never profile data. Keep it out
    # of the JSON snapshot even briefly so admin/export/recovery paths cannot
    # accidentally persist or expose a reusable session.
    # 📧 WAVE 22 — email verification: durable checkpoint తర్వాత verify code.
    #    Send fail ayina registration ఆగదు; member send-verify-email tho retry
    #    cheyyavachu. Response lo status matrame — code eppatiki client ki raadu.
    email_verify = {"required": bool(email), "sent": False}
    if email and email_channel.EMAIL_MODE != "off":
        try:
            _ev = _email_otp_issue(email, "email_verify")
            email_verify["sent"] = bool(_ev.get("ok"))
        except HTTPException as _e:
            # Server-crafted messages only (cooldown/429/503): safe to echo.
            email_verify["detail"] = str(_e.detail)[:100]
        except Exception as _e:
            # Never echo an unexpected exception to the client: it can carry
            # internals (paths, provider errors, config). Log server-side,
            # return a fixed bilingual retry hint instead.
            print("[REGISTER email_verify] unexpected send failure:", type(_e).__name__, str(_e)[:160])
            email_verify["detail"] = ("Verification email పంపడం సాధ్యం కాలేదు — "
                                      "send-verify-email తో మళ్లీ ప్రయత్నించండి.")
    auth_token = sign_token(tsap_id)
    user.pop("auth_token", None)
    user["quality"] = profile_completeness(user)
    _ref_bonus = int(referral_result.get("bonus_credits", 0)) if referral_result.get("ok") else 0
    _base_credits = 3 if user.get("credits", 3) == 3 else max(3, int(user.get("credits", 3)))
    _credits = _base_credits + (_ref_bonus if _ref_bonus and user.get("credits", 3) == 3 else 0)
    user["credits"] = max(int(user.get("credits", 3)), _credits)
    # Persist referral/card/status fields added after the durable profile checkpoint.
    # The original registration is already safely committed if this enrichment
    # write fails, so do not tell the user to retry and create a duplicate account.
    with _REGISTER_LOCK:
        if not DBSTORE.save(DBSTORE.snapshot(DB_USERS, DB_INTERESTS, DB_PAYMENTS, DB_OTPS,
                                             VERIFIED_PHONES, DB_VIEWS, DB_SAVES, DB_DIGEST, DB_REPORTS, DB_BLOCKS), force=True):
            # The base profile checkpoint is already durable, so a retry with the
            # same registration key will recover it rather than create a second
            # member.  Do not claim a fully completed registration while the
            # referral/card/status enrichment is only in memory.
            raise HTTPException(503, "Registration was saved, but final profile processing could not be confirmed. Please retry the same form safely.")
    _set_member_session_cookie(response, auth_token)
    return RegisterResponse(
        tsap_id=tsap_id,
        auth_token=_browser_auth_token(auth_token),
        phone_masked=mask_phone(phone),
        phone_verified=bool(user.get("phone_verified")),
        is_approved=bool(user.get("is_approved")),
        duplicate_phone=bool(user.get("duplicate_phone")),
        quality=profile_completeness(user),
        review=review_gate.state_block(user),
        message_plan_telugu=("మొదటి 3 ఆసక్తి రిక్వెస్ట్లు FREE · Public search లో contact details చూపించము; profile owner accept చేసిన తర్వాత accepted-request account flows లో అందుబాటులో ఉంటాయి · Paid plan ధరలు /pricing లో; చెల్లింపు ఇంకా తెరవలేదు"),
        card_url=user.get("card_url", card_url),
        credits=user.get("credits", 3),
        message_telugu=_registration_message_te(
            tsap_id, len(top_matches),
            (" మీ friend code తో +%d FREE credit వచ్చింది 🎁" % _ref_bonus) if _ref_bonus else "",
            user),
        next_steps=[*_next_steps_review_line(user), "Recent profiles with factual comparisons",
                    "మొదటి 3 ఆసక్తి రిక్వెస్ట్లు ఉచితం · పెయిడ్ ప్లాన్ ధరలు /pricing లో (చెల్లింపు ఇంకా తెరవలేదు)",
                    "🤝 Referral: ₹50 once may qualify only on the referee’s first eligible paid consumer-plan payment (minimum ₹99); exclusions and manual payout review apply. See /referral."],
        auto_post_queue=auto_queue,
        top_3_matches=top_matches,
        publish_queued=pub.get("queued", False),
        publish_targets=pub.get("targets", []),
        publish_reason=pub.get("reason", ""),
        namaste_queued=bool(welcome.get("queued")),
        welcome_status=welcome,
        email_verify=email_verify,
        welcome_pack=pack_public(welcome_pack),
        share_kit=share_kit(user, tsap_id),
        share_text=build_share_text(user, tsap_id),
        referral={
            "my_code": user.get("referral_code", ""),
            "my_alias": user.get("referral_alias", ""),
            "my_link": user.get("referral_link", ""),
            "joined_with": referral_result,
            "commission_offer": 50,
            "earn_telugu": "అర్హత ఉన్న first qualifying consumer-plan payment (కనీసం ₹99) పై మాత్రమే ఒక్కసారి ₹50 reward ఉండవచ్చు; మినహాయింపులు వర్తిస్తాయి.",
            "rule_telugu": ["Valid referral attachment అవసరం; signup credits cash కాదు.",
                            "Referee మొదటి qualifying consumer-plan payment కనీసం ₹99 కావాలి.",
                            "Add-ons, assisted services, boosts, gifts, renewals, complimentary grants మరియు B2B/non-consumer payments అర్హం కావు; payout request కు manual రివ్యూ ఉంటుంది."],
            "poster_url": "/api/referral/%s/poster.png" % tsap_id,
            "poster_status_url": "/api/referral/%s/poster.png?style=status" % tsap_id,
            "share_message": (
                "🙏 నమస్తే! నేను %s — మన వివాహ (TSAP) matrimony లో profile pettanu.\n"
                "మీ family/relatives/business circle లో పెళ్లి చూసుకునే వాళ్లకి ఈ link పంపండి 👇\n%s\n"
                "Free registration + 3 matches FREE. నా code: %s\n— మన వివాహ · manavivaha.in"
                % (user.get("full_name") or tsap_id, user.get("referral_link", ""), user.get("referral_code", ""))),
            "dashboard": "/referral",
        },
    )

@app.get("/api/free-plan")
def free_plan_clarity():
    """
    🆓 FREE vs PAID — crystal clear (Telugu).
    "3 profiles ఇస్తాం కానీ numbers ఇవ్వము — వాళ్లు pay chesaka numbers/contact"
    """
    decline_credit_note = "🔁 Owner decline చేస్తే ఒక request credit ఒకసారి తిరిగి account లో జమ అవుతుంది; ఇది cash refund కాదు."
    return {
        "success": True,
        "headline_telugu": "Register 100% FREE — 3 ఆసక్తి రిక్వెస్ట్లు పంపొచ్చు. Contact details public search లో చూపించము; profile owner accept చేసిన తర్వాత account flows లో అందుబాటులోకి వస్తాయి.",
        "rule_telugu": "Public profile/search లో contact details చూపించము. Interest పంపిన తర్వాత profile owner ACCEPT చేస్తే, accepted-request account flows లో contact details అందుబాటులోకి వస్తాయి. Configured WhatsApp notifications queue కావచ్చు; delivery హామీ లేదు. Paid plans అదనపు interest-request credits మాత్రమే ఇస్తాయి; acceptance ను bypass చేయవు.",
        "free": {
            "price": 0,
            "profiles": 3,
            "requests": 3,
            "numbers": "❌ ఇవ్వము (locked)",
            "photo": "blur (photo privacy ఎంపిక private గా ఉన్న profiles)",
            "chat": "లేదు (in-site chat లేదు — ఆసక్తి రిక్వెస్ట్లు మాత్రమే)",
            "validity": "365 days",
            "getting_started": ["Register (2 నిమిషాల form)", "Profile card free గా generate అవుతుంది",
                                "3 profiles చూడొచ్చు — 🔒 numbers locked",
                                "3 ఆసక్తి రిక్వెస్ట్లు పంపొచ్చు; notifications configured services పై ఆధారపడతాయి",
                                "Profile owner accept చేసిన తర్వాత accepted-request account flows లో contact details కనిపిస్తాయి; WhatsApp delivery హామీ లేదు"]
        },
        "paid": [
            {"code": "S_99", "price": 99, "profiles": 5, "validity_days": 30, "telugu": "5 ఆసక్తి రిక్వెస్ట్‌లు"},
            {"code": "S_199", "price": 199, "profiles": 12, "validity_days": 45, "telugu": "12 ఆసక్తి రిక్వెస్ట్‌లు"},
            {"code": "S_299", "price": 299, "profiles": 25, "validity_days": 60, "telugu": "25 ఆసక్తి రిక్వెస్ట్‌లు"},
            {"code": "S_499", "price": 499, "profiles": 50, "validity_days": 90, "telugu": "50 ఆసక్తి రిక్వెస్ట్‌లు"},
        ],
        "numbers_rule_telugu": [
            "🔒 Free లో numbers public search లో కనిపించవు — 'contact locked' అని మాత్రమే కనిపిస్తుంది (98••••••45 style)",
            "💌 Interest request recipient కి కనిపిస్తుంది; notification configured service ద్వారా queue కావచ్చు, delivery హామీ లేదు",
            "✅ Profile owner accept చేసిన తర్వాత accepted-request account flows లో ఇరువురి contact details అందుబాటులోకి వస్తాయి",
            "❌ In-site chat లేదు. Unwanted behavior కోసం report/block controls వాడండి; external calls/messages ను service నియంత్రించదు",
            decline_credit_note,
        ],
        "why_telugu": [
            "📵 Phone number public గా చూపించము; unsolicited contact ప్రమాదాన్ని తగ్గించడానికి mask చేస్తాము",
            "🛡️ Contact access profile owner acceptance తర్వాతే వస్తుంది; paid credits consent ను bypass చేయవు",
            "🔐 Public profile/search responses contact fields ను omit లేదా mask చేస్తాయి; ఇది at-rest encryption హామీ కాదు",
        ],
        "faq_telugu": [
            {"q": "3 profiles FREE అంటే ఏంటి?", "a": "Register అయ్యాక 3 ఆసక్తి రిక్వెస్ట్లు పంపొచ్చు — ఒక్క request కి ఒక profile. Public search లో numbers locked."},
            {"q": "Numbers ఎప్పుడు కనిపిస్తాయి?", "a": "మీరు interest పంపిన తర్వాత profile owner accept చేస్తే, accepted-request account flows లో contact details అందుబాటులోకి వస్తాయి. Paid plan acceptance ను bypass చేయదు."},
            {"q": "Paid plan ధరలు ఎక్కడ ఉన్నాయి?", "a": "మొదటి 3 ఆసక్తి రిక్వెస్ట్లు ఉచితం. పెయిడ్ ప్లాన్లు, వాటి ధరలు /pricing లో ఉన్నాయి; చెల్లింపు ఇంకా తెరవలేదు కాబట్టి ఆ ధరలు సూచన కోసం మాత్రమే. ఒక request కు ఒక credit; credit refund policy account లో చూపినట్లు వర్తిస్తుంది."},
            {"q": "మీ number ఎవరికీ తెలుస్తుంది?", "a": "Public profile/search లో కాదు. Accepted request లో profile owner మరియు requester account flows లో contact details కనిపించవచ్చు; configured notification delivery guaranteed కాదు."},
        ],
        "cta": {"register": "/register", "pricing": "/pricing", "requests": "/requests", "demo": "/matches"},
        "instructions_telugu": "Register FREE చేసి ఆసక్తి రిక్వెస్ట్ పంపండి. Profile owner accept చేసిన తర్వాత accepted-request account flows లో contact details కనిపిస్తాయి; WhatsApp notification delivery హామీ లేదు.",
    }


# ---------------------------------------------------------------------------
# PUBLIC SEARCH SURFACE - signed-out visitors get a teaser only.
# Name, caste, education, salary, family details and contact fields are member
# data; they are served only to a verified member session. Strangers get the
# minimum needed to see that profiles exist, plus a login call to action.
# ---------------------------------------------------------------------------
_SEARCH_TEASER_KEYS = ("gender", "age", "marital_status", "district", "state")

_SEARCH_RL_LOCK = threading.Lock()
_SEARCH_RL: Dict[str, list] = {}
# Hard ceiling on the bucket table. A bucket holds at most `cap` timestamps
# (120 floats at the member cap), so 2,000 entries is a few megabytes worst
# case on a box that also runs the app. Eviction is oldest-first; the
# distributed-abuse consequence of that is written down in SECURITY_AUDIT.md.
_SEARCH_RL_MAX_KEYS = 2000
_SEARCH_RL_SWEEP_EVERY = 256
_SEARCH_RL_CALLS = 0


def _member_viewer(request: Optional[Request]) -> Optional[Dict[str, Any]]:
    """Verified member identity for this request, or None for a stranger."""
    if request is None:
        return None
    try:
        ident = token_from_request(request)
    except Exception:
        return None
    if not ident:
        return None
    tsap = str(ident.get("tsap_id") or "")
    if not tsap or tsap.startswith("vendor:"):
        return None
    return ident


def _search_is_staff(request: Optional[Request]) -> bool:
    try:
        return bool(is_admin(request) or is_automation(request))
    except Exception:
        return False


# The envelope and the row a signed-out caller gets from /api/search/{id}. A public
# surface returns a named allowlist, not whatever the handler happens to build: both
# are assembled from these tuples, so a key added to the branch below cannot reach a
# stranger without someone writing it here first. The guard inventory carries the same
# keys in PUBLIC_FIELDS for this route, so the two cannot drift apart silently.
SEARCH_ANON_ENVELOPE = (
    "profile", "teaser", "can_view_profile", "can_view_number", "contact_locked",
    "signin_required", "signin_cta", "signin_cta_telugu",
)
SEARCH_TEASER_ROW = (
    "profile_for", "gender", "age", "marital_status", "district", "state",
    "has_photo", "photo_url", "has_voice", "boosted", "placement_label", "teaser",
)


def _public_teaser(record: Dict[str, Any]) -> Dict[str, Any]:
    """The complete field set a signed-out client may see for one profile.

    Name, community, education, occupation, salary, family and every contact field
    are member data. No recorded consent covers showing them to a visitor who has
    not signed in, so every anonymous surface (search, home teasers, featured and
    showcase strips, remarriage list, similar profiles, alerts) builds its rows
    through this one function. A new public endpoint must use it too.

    Photos are not published to signed-out visitors: the member's photo setting
    decides whether a signed-in member sees the photo, and showing it to a stranger
    would need a server-side blur decision first (SECURITY_AUDIT.md, 2026-12-10).
    Only whether an eligible photo exists is public.
    """
    private_photo = bool(record.get("photo_private") or record.get("privacy_mode") == "private")
    has_photo = (str(record.get("photo_status") or "").strip().lower() == "approved"
                 and not private_photo)
    # Paid placement is disclosed to every viewer; it is not member identity data.
    boosted = str(record.get("boost_until") or "") > datetime.utcnow().isoformat()
    return {
        "profile_for": record.get("profile_for") or record.get("gender") or "",
        "gender": record.get("gender") or "",
        # Age TODAY from the date of birth, like every other member-facing surface
        # (interest.member_age). This is the card a signed-out visitor sees, and it
        # used to publish the number written at registration: a member who joined at
        # 24 still read 24 here years later while the match card and the age filter
        # used the real one.
        "age": interest_rules.member_age(record),
        "marital_status": record.get("marital_status") or "",
        "district": record.get("district") or "",
        "state": record.get("state") or "",
        "has_photo": has_photo,
        "photo_url": "",
        "boosted": boosted,
        # The voice note's opt-in state, not its URL: an anonymous visitor is told whether
        # there is something to hear once they sign in, so the page can say so instead of
        # rendering a control whose request is refused. Same shape as has_photo.
        "has_voice": (bool(str(record.get("voice_url") or "").strip())
                      and not bool(record.get("voice_private", True))),
        "placement_label": "Sponsored placement" if boosted else "Featured profile",
        "teaser": True,
    }


def _search_teaser(record: Dict[str, Any]) -> Dict[str, Any]:
    """Backwards-compatible name for the public teaser."""
    return _public_teaser(record)


def _search_rate_limit(request: Optional[Request], signed_in: bool) -> Optional[Dict[str, Any]]:
    """Per-IP burst limit on the search surface. Signed-out callers get less.

    Returns the limit envelope (limit, window_seconds, retry_after and a Telugu
    line) so the caller can answer 429 through hardening.too_many, the same
    shape and the same language every other limiter in this app uses. None when
    the request is inside its budget.
    """
    if request is None:
        return None
    try:
        if dev_mode():
            return None
    except Exception:
        pass
    import time as _time
    global _SEARCH_RL_CALLS
    cap, window = SEARCH_READ_LIMITS["member" if signed_in else "anonymous"]
    window = float(window)
    ip = client_ip(request)
    now = _time.time()
    with _SEARCH_RL_LOCK:
        bucket = [t for t in _SEARCH_RL.get(ip, []) if now - t < window]
        if len(bucket) >= cap:
            retry = max(1, int(window - (now - bucket[0])))
            if bucket:
                _SEARCH_RL[ip] = bucket
            else:
                _SEARCH_RL.pop(ip, None)
            return {
                "limit": cap,
                "window_seconds": int(window),
                "retry_after": retry,
                **network_limit_messages(retry),
            }
        bucket.append(now)
        _SEARCH_RL[ip] = bucket
        # A caller that stops calling must not leave its key behind forever.
        # The periodic sweep is what catches an address that went quiet, which
        # per-call pruning alone never sees again.
        _SEARCH_RL_CALLS += 1
        if _SEARCH_RL_CALLS % _SEARCH_RL_SWEEP_EVERY == 0:
            for stale_ip in [k for k, v in _SEARCH_RL.items() if not v or now - v[-1] >= window]:
                _SEARCH_RL.pop(stale_ip, None)
        if len(_SEARCH_RL) > _SEARCH_RL_MAX_KEYS:
            overflow = len(_SEARCH_RL) - _SEARCH_RL_MAX_KEYS
            oldest = sorted(_SEARCH_RL, key=lambda k: _SEARCH_RL[k][-1] if _SEARCH_RL[k] else 0.0)
            for old_ip in oldest[:overflow]:
                _SEARCH_RL.pop(old_ip, None)
    return None


@app.get("/api/search/{tsap_id}")
def search_profile(tsap_id: str, viewer_id: Optional[str] = None, request: Request = None):
    """
    ID Search — Always Open (even if credits 0)
    Pin-to-Pin:
    - Search by TSAP-1042
    - Profile open; phone stays hidden until an interest is accepted
    - Factual, member-entered profile comparison only
    """
    _viewer_ident = _member_viewer(request)
    _search_limited = _search_rate_limit(request, _viewer_ident is not None)
    if _search_limited:
        return too_many(_search_limited)
    user = _find_user(tsap_id)
    if not user or _is_synthetic_profile(user):
        # Never expose a deleted/fictional record through an ID-guessable public route.
        # Anti-enumeration: identical 404 for missing/unapproved/blocked (was a
        # distinct "ID dorakaledu" message here = live ID-existence oracle).
        raise HTTPException(404, "Approved active profile not found")

    identity = token_from_request(request) if request else None
    authenticated_id = str((identity or {}).get("tsap_id", "")).strip().upper()
    viewer = _find_user(authenticated_id) if authenticated_id else None
    is_owner = bool(authenticated_id and authenticated_id == str(user.get("tsap_id", "")).strip().upper())
    if not is_owner and not _is_approved_profile(user):
        raise HTTPException(404, "Approved active profile not found")
    # A blocked viewer is served exactly what a stranger is served, byte for byte, so the
    # answer cannot be used to learn that a block exists. A 404 here was the disclosure:
    # the profile exists for everyone else, so "not found" told the blocked member what
    # the blocker decided. The block still fails closed on every route that can act -
    # interests, contact reveal, shortlist, matches - because those are where the block
    # has to hold, not in whether a public page renders.

    # Compare only facts supplied by an authenticated member; never calculate a compatibility score.
    observations, observations_te, differences, differences_te, preference_checks = [], [], [], [], []
    if viewer and str(viewer.get("tsap_id", "")) != str(user.get("tsap_id", "")):
        comparison = topmatch.score_match_v2(viewer, user)
        observations = comparison.get("observations", [])
        observations_te = comparison.get("observations_te", [])
        differences = comparison.get("differences", [])
        differences_te = comparison.get("differences_te", [])
        preference_checks = comparison.get("preferences", [])

    if _viewer_ident is None and not _search_is_staff(request):
        row = _search_teaser(user)
        envelope = {
            "profile": {key: row.get(key) for key in SEARCH_TEASER_ROW},
            "teaser": True,
            "can_view_profile": False,
            "can_view_number": False,
            "contact_locked": True,
            "signin_required": True,
            "signin_cta": "Sign in to see the full profile.",
            "signin_cta_telugu": "పూర్తి ప్రొఫైల్ చూడాలంటే లాగిన్ చేయండి — నమోదు ఉచితం.",
        }
        return {key: envelope[key] for key in SEARCH_ANON_ENVELOPE}
    # Public profile response uses the explicit safe_user serializer; raw contact fields stay out.
    pub = dict(safe_user(user))
    pub["is_nri"] = _is_nri(user)              # 🌊 WAVE 14 — NRI badge
    pub["country"] = sanitize_public_text(user.get("country", "India"))
    pub["profession_label"] = sanitize_public_text(_prof_label(user))
    pub["radius"] = sanitize_public_text(user.get("radius", ""))
    pub["about_myself"] = sanitize_public_text(user.get("about_myself", ""))
    pub["family_details"] = sanitize_public_text(user.get("family_details", ""))
    private_photo = bool(user.get("photo_private") or user.get("privacy_mode") == "private")
    # A member who granted THIS viewer her photo from her grants page has approved that
    # viewer, whatever her older "private until I approve a request" switch says. Without
    # this, a granted viewer was served the bytes by /photos and shown a blurred card by
    # the page: the grant worked and looked like it had not.
    _granted_photo_viewer = bool(authenticated_id) and (
        PROFILE_GRANTS.active_grant(user.get("tsap_id"), authenticated_id,
                                    PROFILE_GRANTS.FIELD_PHOTO) is not None)
    raw_photo_values = user.get("photo_urls", []) if isinstance(user.get("photo_urls"), list) else []
    approved_photos = [spotlight._profile_photo_url(value) for value in raw_photo_values]
    approved_photos = [value for value in approved_photos if value]
    primary_photo = spotlight._profile_photo_url(user.get("photo_url"))
    public_photos = (approved_photos or ([primary_photo] if primary_photo else [])) \
        if user.get("photo_status") == "approved" and (not private_photo or _granted_photo_viewer) else []
    visible_photos = public_photos if not is_owner else [
        value for value in [primary_photo, *approved_photos] if value
    ]
    # The payload must not advertise a photo the photo route will refuse. A member who
    # restricted their photo to named viewers used to be shown to everyone else as
    # having an openable photo: the route answered 404 while the payload carried the
    # URL, which is a broken image and a file name in the wrong person's network tab.
    visible_photos = PROFILE_GRANTS.photo_urls_for_viewer(
        user.get("tsap_id"), authenticated_id, visible_photos)
    pub["photo_url"] = visible_photos[0] if visible_photos else ""
    pub["photo_urls"] = list(dict.fromkeys(visible_photos))
    pub["has_photo"] = bool(visible_photos)
    # Review state and rejection reasons are available only through the owner-gated status route.
    if is_owner:
        pub["voice_private"] = _voice_is_private(user)
    # Privacy flag lives at both levels so any consumer reads the same value:
    # the search response root and the profile object itself.
    pub["is_photo_blur"] = bool(private_photo and not is_owner and not _granted_photo_viewer)
    pub["selfie_verified"] = bool(user.get("selfie_verified", False))
    pub["id_verified"] = bool(user.get("id_verified", False))
    pub["id_verification_method"] = user.get("id_verification_method", "") if pub["id_verified"] else ""
    _completeness = profile_completeness(user)
    # P1-9 server-side disclosure record. The moment star, rasi, gothram or the photo URL
    # leaves the server is the moment the member asked to be able to see, so the row is
    # written here rather than by the client's POST /api/view: a viewer whose client never
    # posts leaves no trace in that log, and a record that depends on the client is a
    # courtesy rather than a record. Fields the member restricted to named viewers are
    # already recorded by the gate that decided them, so only openly-served fields are
    # recorded here, once per read, and only when the payload actually carried them.
    if viewer and not is_owner:
        owner_ref = str(user.get("tsap_id") or "")
        disclosed = []
        if any(str(pub.get(key) or "").strip() for key in ("star", "rasi", "gothram")):
            if PROFILE_GRANTS.setting(owner_ref, PROFILE_GRANTS.FIELD_BIRTH) != PROFILE_GRANTS.MODE_PER_VIEWER:
                # The star, the rasi and the gothram, not the date, the time or the place.
                # Recording this as birth_details told a member their date of birth had
                # been opened when it had not.
                disclosed.append(PROFILE_GRANTS.FIELD_ASTRO)
        if pub.get("photo_urls") or pub.get("photo_url"):
            if PROFILE_GRANTS.setting(owner_ref, PROFILE_GRANTS.FIELD_PHOTO) != PROFILE_GRANTS.MODE_PER_VIEWER:
                disclosed.append(PROFILE_GRANTS.FIELD_PHOTO)
        if disclosed:
            PROFILE_GRANTS.record_read(owner_ref, authenticated_id, disclosed, surface="profile")
    return {
        "profile": pub,
        "can_view_profile": True,
        "can_view_number": False,          # 🔒 number eppudu direct ga ivvamu
        "can_view_number_reason": "🔒 Contact details కోసం interest పంపండి; profile owner accept చేసిన తర్వాత మాత్రమే share అవుతాయి. Paid plans అదనపు ఆసక్తి రిక్వెస్ట్లు ఇస్తాయి; consent bypass చేయవు.",
        "contact_locked": True,
        "unlock_telugu": ["1️⃣ Interest పంపండి (మొదటి 3 requests FREE)",
                          "2️⃣ Paid plans అదనపు ఆసక్తి రిక్వెస్ట్లు ఇస్తాయి — ధరలు /pricing లో; చెల్లింపు ఇంకా తెరవలేదు",
                          "3️⃣ Profile owner accept చేసిన తర్వాత contact details accepted-request account views లో అందుబాటులోకి వస్తాయి"],
        # Completeness as a percentage is a member-facing feature: it tells a viewer how
        # much there is to read before they spend an interest request. The breakdown - which
        # fields are blank, the missing list, the tips - is the owner's business only, the
        # same rule as GET /api/profile/{id}/quality (found 2026-12-15 riding on the public
        # ID-search payload). A viewer therefore gets the percent and nothing else; the chip
        # on the profile page reads it, and it must never be absent or the chip shows 0%.
        **({"quality": _completeness} if is_owner else {"quality": {"percent": _completeness.get("percent", 0)}}),
        "consent_note_telugu": "🔒 Contact details are not public. They become available in accepted-request account views after profile-owner acceptance; notification delivery is not guaranteed. Independently verify member-provided details.",
        "is_photo_blur": bool(private_photo and not is_owner),
        "observations": observations,
        "observations_te": observations_te,
        "differences": differences,
        "differences_te": differences_te,
        "preference_checks": preference_checks,
        "credits_needed": 1,
        "viewer_credits": viewer.get("credits") if viewer else None
    }


def _clean_str(s: str) -> str:
    import re
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def _has_overlap(candidate_val: str, pref_list: list) -> bool:
    import re
    if not pref_list:
        return True
    c_clean = _clean_str(candidate_val)
    if not c_clean:
        return True
    for p in pref_list:
        p_clean = _clean_str(p)
        if not p_clean or p_clean in ["any", "all", "anni", "castenobar"]:
            return True
        if c_clean in p_clean or p_clean in c_clean:
            return True
        for sub in re.split(r"[/,|+&()]", str(p)):
            sub_c = _clean_str(sub)
            if sub_c and (c_clean in sub_c or sub_c in c_clean):
                return True
    return False


def _age_on(dob: object, when: Optional[datetime] = None) -> int:
    """Age in whole years on a date (today by default), 0 when the date is unusable."""
    text = str(dob or "").strip()[:10]
    if len(text) != 10:
        return 0
    try:
        born = datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return 0
    today = (when or datetime.now()).date()
    years = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    return years if 0 < years < 120 else 0


def _default_age_band(age: int, gender: object) -> tuple:
    """The band the registration defaults would write for this age and gender.

    Kept next to the generator so the two cannot drift: this is the shape the
    stale-band check compares against.
    """
    g = str(gender or "").strip().lower()
    age = int(age or 0)
    if age <= 0:
        return (0, 0)
    if g in ("groom", "male", "అబ్బాయి"):
        return (max(18, age - 6), max(21, age - 1))
    return (max(21, age + 1), age + 6)


def _current_age(user: dict) -> int:
    """The member's age TODAY, from their date of birth.

    The stored ``age`` is written at registration and never recomputed, so a
    member who registered at 24 still reads 24 years later. Anything that filters
    on age must use this, not the stored number.
    """
    user = user if isinstance(user, dict) else {}
    return _age_on(user.get("dob")) or int(user.get("age") or 0)


def _member_age_num(user: dict) -> int:
    """A member's age TODAY as a filter number, or 0 when it is unknown.

    The stored ``age`` is written at registration and on an explicit DOB edit and is
    never recomputed, so a member who registered at 24 still filters as 24 years
    later while ``dob`` says otherwise. Filters read this instead. A record with no
    usable dob returns its stored value, and 0 means unknown rather than young.
    """
    try:
        return int(interest_rules.member_age(user) or 0)
    except (TypeError, ValueError):
        return 0


def _matching_preferences(user: dict) -> dict:
    """The member's saved preferences with the age band brought up to date.

    The band is written once by the defaults and then never moves, so a member
    who registered at 24 still filters 18-23 when they are 30 - they are shown
    teenagers and not their own cohort. The band is recomputed here when the
    stored one is exactly what the defaults wrote for the member's age at
    registration; a band the member set themselves is never touched.
    """
    user = user if isinstance(user, dict) else {}
    prefs = user.get("partner_preferences")
    prefs = dict(prefs) if isinstance(prefs, dict) else {}
    if not prefs:
        return prefs
    today_age = _current_age(user)
    if not today_age:
        return prefs
    registered_age = _age_on(user.get("dob"), _parse_iso(user.get("created_at"))) or today_age
    stored = (int(prefs.get("age_min") or 0), int(prefs.get("age_max") or 0))
    if stored != _default_age_band(registered_age, user.get("gender")):
        return prefs
    lo, hi = _default_age_band(today_age, user.get("gender"))
    prefs["age_min"], prefs["age_max"] = lo, hi
    return prefs


def _parse_iso(value: object) -> Optional[datetime]:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def _generate_default_preferences(user: dict) -> dict:
    """Generates smart partner preferences based on user gender, age, caste, and profession."""
    g = str(user.get("gender", "")).lower()
    u_age = int(user.get("age", 0) or 26)
    u_caste = user.get("caste") or ""
    u_subcaste = user.get("sub_caste") or ""
    u_dist = user.get("district") or "Hyderabad"
    u_marital = str(user.get("marital_status", "")).lower()

    is_remarriage = ("divorce" in u_marital) or ("widow" in u_marital) or ("విడాకులు" in u_marital) or ("రెండవ" in u_marital)
    marital_list = ["Divorced", "Widowed", "Separated"] if is_remarriage else ["Never Married"]

    if g in ["groom", "male", "అబ్బాయి"]:
        age_min = max(18, u_age - 6)
        age_max = max(21, u_age - 1)
        h_min = "5'0\""
        h_max = user.get("height") or "5'7\""
        edus = ["B.Tech / B.E.", "Degree / Post Graduate", "MBA / MCA", "M.Tech / M.E.", "MBBS / Medical"]
        jobs = ["Software / IT Professional", "Govt Employee / PSU", "Doctor / Medical", "Banking / Finance", "Private Firm", "Any Working"]
        min_sal = "Any"
    else:
        age_min = max(21, u_age + 1)
        age_max = u_age + 6
        h_min = user.get("height") or "5'4\""
        h_max = "6'2\""
        edus = ["B.Tech / B.E.", "M.Tech / M.E.", "MBA / PGDM", "MS (USA / Abroad)", "MBBS / MD / MS", "CA / CS"]
        jobs = ["Software / IT Professional", "Govt Employee / PSU", "Doctor / Medical", "Business / Self-Employed", "Banking / Finance"]
        min_sal = "₹5 - 7 Lakhs / year"

    dists = [u_dist, "Hyderabad", "Ranga Reddy", "Medchal-Malkajgiri"] if u_dist else ["Hyderabad", "Ranga Reddy"]
    castes = [u_caste] if u_caste else []
    subcastes = [u_subcaste] if u_subcaste else []

    return {
        "age_min": age_min,
        "age_max": age_max,
        "height_min": h_min,
        "height_max": h_max,
        "castes": castes,
        "sub_castes": subcastes,
        "caste_no_bar": False if castes else True,
        "educations": edus,
        "jobs": jobs,
        "min_salary": min_sal,
        "districts": list(dict.fromkeys(dists)),
        "states": ["TS", "AP"],
        "marital_statuses": marital_list,
        "diet": "Any",
        "notes": "",
    }


def _match_fit_enabled() -> bool:
    """Matching v3 Best fit ordering. Off unless the operator sets it."""
    return str(os.getenv("MANA_VIVAHA_MATCH_FIT_ENABLED", "0")).strip().lower() in ("1", "true", "yes", "on")


# Which stored field a must-have choice reads.
_MUST_HAVE_FIELD = {"age": "age", "castes": "caste", "marital_statuses": "marital_status"}


def _candidate_pool_for(user: dict) -> List[dict]:
    """The profiles a member could ever be shown: opposite gender, same religion,
    not banned, blocked or unapproved. Deliberately ignores the member's age band
    and districts, because the question this answers is "can anyone satisfy this
    at all", not "who satisfies it today"."""
    user = user if isinstance(user, dict) else {}
    gender = str(user.get("gender", "")).strip().lower()
    opposite = {"groom", "male", "man"} if gender in {"bride", "female", "woman"} else {"bride", "female", "woman"}
    religion = str(user.get("religion") or "").strip().casefold()
    me = str(user.get("tsap_id", "")).strip().upper()
    pool = []
    for candidate in DB_USERS:
        if not isinstance(candidate, dict):
            continue
        if str(candidate.get("tsap_id", "")).strip().upper() == me:
            continue
        if str(candidate.get("gender", "")).strip().lower() not in opposite:
            continue
        if religion and str(candidate.get("religion") or "").strip().casefold() != religion:
            continue
        if candidate.get("is_banned") or candidate.get("is_approved") is False:
            continue
        try:
            if safety.is_blocked(me, str(candidate.get("tsap_id", "")), DB_BLOCKS):
                continue
        except Exception:
            pass
        pool.append(candidate)
    return pool


def _candidates_with_field(user: dict, field: str) -> int:
    """How many profiles in the member's pool have actually listed one field."""
    return sum(1 for candidate in _candidate_pool_for(user) if str(candidate.get(field) or "").strip())


def _must_have_that_matches_nobody(user: dict, must_have) -> str:
    """The first must-have choice that would empty the member's page, or "".

    A must-have field that no candidate has listed hides every profile, and the
    member cannot see that until after they save and reload. Refusing the save is
    the only honest answer; one rule covers all three keys.
    """
    for key in must_have or []:
        field = _MUST_HAVE_FIELD.get(str(key))
        if not field:
            continue
        if _candidates_with_field(user, field) == 0:
            return str(key)
    return ""


def _evaluate_partner_preferences_match(user: dict, prefs: dict, candidate: dict) -> tuple:
    """Apply explicit hard filters and return factual preference checks, never a score."""
    user = user if isinstance(user, dict) else {}
    prefs = prefs if isinstance(prefs, dict) else {}
    candidate = candidate if isinstance(candidate, dict) else {}
    gender = str(user.get("gender", "")).strip().lower()
    opposite = {"groom", "male", "man"} if gender in {"bride", "female", "woman"} else {"bride", "female", "woman"}
    if str(candidate.get("gender", "")).strip().lower() not in opposite:
        return False, []
    if str(candidate.get("tsap_id", "")).strip().upper() == str(user.get("tsap_id", "")).strip().upper():
        return False, []
    if candidate.get("is_banned") or candidate.get("is_approved") is False:
        return False, []
    if safety.is_blocked(str(user.get("tsap_id", "")), str(candidate.get("tsap_id", "")), DB_BLOCKS):
        return False, []

    # Matching engine v4: one decision path. With the flag on, the engine's gate
    # decides eligibility for every route that asks this function, so the older
    # filter below cannot disagree with Best fit about who is eligible. That is
    # what puts the religion-first rule (same religion only, both sides stated)
    # on the live matches list, which this function never applied on its own.
    # The flag-off behaviour is untouched: the checks below still build the
    # member-facing reasons for every profile that passes.
    if _match_fit_enabled():
        import match_fit as _MF
        if not _MF.verdict(user, prefs, candidate)["eligible"]:
            return False, []

    checks: List[Dict[str, str]] = []

    def values(key: str) -> List[str]:
        raw = prefs.get(key, [])
        if not isinstance(raw, (list, tuple, set)):
            raw = [raw] if raw else []
        return [str(value).strip() for value in raw if str(value).strip()]

    def add_check(key: str, label: str, matches, note: str, note_te: str = "") -> None:
        status = matches if isinstance(matches, str) else ("met" if matches else "not_met")
        checks.append({"key": key, "label": label, "status": status, "note": note, "note_te": note_te or note})

    # Explicit age and community selections are hard filters; missing candidate data stays unknown.
    try:
        age_min = int(prefs.get("age_min") or 18)
        age_max = int(prefs.get("age_max") or 70)
        cand_age = int(candidate.get("age") or 0)
    except (TypeError, ValueError, OverflowError):
        age_min, age_max, cand_age = 18, 70, 0
    if cand_age:
        age_ok = age_min <= cand_age <= age_max
        if not age_ok:
            return False, []
        add_check("age", "Age range", True, f"Member-entered age {cand_age} is within the selected range ({age_min}–{age_max}).",
                  f"సభ్యుడు నమోదు చేసిన వయస్సు {cand_age} ఎంచుకున్న పరిధిలో ({age_min}–{age_max}) ఉంది.")

    pref_castes = values("castes")
    cand_caste = str(candidate.get("caste") or "").strip()
    if pref_castes and not bool(prefs.get("caste_no_bar")) and cand_caste:
        if not _has_overlap(cand_caste, pref_castes):
            return False, []
        add_check("caste", "Community", True, f"Candidate lists {cand_caste}, which is in the selected community options.",
                  f"అభ్యర్థి వివరం {cand_caste}, ఎంచుకున్న కులం ఎంపికల్లో ఉంది.")

    pref_subcastes = values("sub_castes")
    cand_subcaste = str(candidate.get("sub_caste") or "").strip()
    if pref_subcastes and cand_subcaste:
        add_check("sub_caste", "Sub-community", _has_overlap(cand_subcaste, pref_subcastes),
                  f"Candidate lists {cand_subcaste}; compare it with the selected sub-community options.",
                  f"అభ్యర్థి వివరం {cand_subcaste}; దానిని ఎంచుకున్న ఉపకులం ఎంపికలతో పోల్చండి.")

    pref_marital = values("marital_statuses")
    cand_marital = str(candidate.get("marital_status") or "").strip()
    if pref_marital and cand_marital:
        any_status = any(value.casefold() in {"any", "all", "అన్నీ"} for value in pref_marital)
        # Compare the state the labels mean, not the letters: registration writes
        # "Pelli Kaledu" where the preference form writes "Never Married".
        if not any_status and not marital_status_matches(cand_marital, pref_marital):
            return False, []
        add_check("marital_status", "Marital status", True,
                  f"Candidate lists {cand_marital}, within the selected marital-status options.",
                  f"అభ్యర్థి వివరం {cand_marital}, ఎంచుకున్న వైవాహిక స్థితి ఎంపికల్లో ఉంది.")

    # Diet is a factual check against the candidate's own self-declared diet;
    # an unset candidate diet stays unknown (never inferred) and earns no check.
    pref_diet = str(prefs.get("diet") or "").strip()
    cand_diet = str(candidate.get("diet") or "").strip()
    if pref_diet and pref_diet.casefold() not in {"any", "all", "ఏదైనా"} and cand_diet:
        # Legacy records may store a comma-separated combination. A combination
        # containing the requested value is a factual met (the member lists it
        # among their own values); a single known catalog value different from
        # the request is a factual differs; anything else ("Vegan", an
        # unrecognized combination) stays unknown - never a definite claim.
        diet_met = QUALITY.diet_preference_match(pref_diet, cand_diet)
        if diet_met == "unknown":
            add_check("diet", "Diet", "unknown",
                      f"Candidate lists {cand_diet}; it cannot be compared definitely with the selected diet preference ({pref_diet}).",
                      f"అభ్యర్థి ఆహారపు అలవాటు {cand_diet}; దానిని ఎంచుకున్న ప్రాధాన్యతతో ({pref_diet}) ఖచ్చితంగా పోల్చలేము.")
        else:
            add_check("diet", "Diet", diet_met == "met",
                      f"Candidate lists {cand_diet}; compare it with the selected diet preference ({pref_diet}).",
                      f"అభ్యర్థి ఆహారపు అలవాటు {cand_diet}; దానిని ఎంచుకున్న ఆహారపు అలవాటు ప్రాధాన్యతతో ({pref_diet}) పోల్చండి.")

    # Height range: informational check against the candidate's own listed
    # height; an unset candidate height stays unknown and earns no check.
    pref_hmin = str(prefs.get("height_min") or "").strip()
    pref_hmax = str(prefs.get("height_max") or "").strip()
    cand_height_cm = QUALITY._height_cm(candidate.get("height"))
    if (pref_hmin or pref_hmax) and cand_height_cm:
        lo_cm = QUALITY._height_cm(pref_hmin) if pref_hmin else 0
        hi_cm = QUALITY._height_cm(pref_hmax) if pref_hmax else 0
        height_met = (not lo_cm or cand_height_cm >= lo_cm) and (not hi_cm or cand_height_cm <= hi_cm)
        bound = f"{pref_hmin or 'any'}–{pref_hmax or 'any'}"
        add_check("height", "Height range", height_met,
                  f"Candidate lists height {candidate.get('height')}; it is {'within' if height_met else 'outside'} the selected range ({bound}).",
                  f"అభ్యర్థి ఎత్తు {candidate.get('height')}; ఎంచుకున్న పరిధి ({bound}) {'లోపల' if height_met else 'వెలుపల'} ఉంది.")

    # Minimum income: intervals compared conservatively — definitely meets only
    # when the entire listed range meets the minimum, definitely below only when
    # the entire range is below it; a crossing range cannot be determined from
    # the listed range. Unknown/Any/not-disclosed earns no check.
    pref_salary = str(prefs.get("min_salary") or "").strip()
    cand_salary = str(candidate.get("salary") or "").strip()
    income_verdict = QUALITY.income_range_comparison(cand_salary, pref_salary)
    if income_verdict == "met":
        add_check("min_salary", "Minimum income", True,
                  f"Candidate lists {cand_salary}; the listed range meets the selected minimum income ({pref_salary}).",
                  f"అభ్యర్థి ఆదాయ వివరం {cand_salary}; జాబితా పరిధి ఎంచుకున్న కనిష్ఠ ఆదాయానికి ({pref_salary}) సరిపోతుంది.")
    elif income_verdict == "below":
        add_check("min_salary", "Minimum income", False,
                  f"Candidate lists {cand_salary}; the entire listed range is below the selected minimum income ({pref_salary}).",
                  f"అభ్యర్థి ఆదాయ వివరం {cand_salary}; జాబితా పరిధి మొత్తం ఎంచుకున్న కనిష్ఠ ఆదాయం ({pref_salary}) కంటే తక్కువ.")
    elif income_verdict == "unclear":
        add_check("min_salary", "Minimum income", "unknown",
                  f"Candidate lists {cand_salary}; the listed range crosses the selected minimum income ({pref_salary}), so it cannot be determined from the listed range.",
                  f"అభ్యర్థి ఆదాయ వివరం {cand_salary}; జాబితా పరిధి ఎంచుకున్న కనిష్ఠ ఆదాయం ({pref_salary}) వద్ద దాటుతుంది, కాబట్టి జాబితా పరిధి నుండి నిర్ణయించలేము.")

    # States evaluate only when the member explicitly selected them; the stored
    # default (TS/AP) is not a member choice and earns no check.
    pref_states = values("states")
    cand_state = str(candidate.get("state") or "").strip()
    if prefs.get("states_explicit") and pref_states and cand_state:
        state_met = any(cand_state.casefold() == str(s).casefold() for s in pref_states)
        add_check("states", "State", state_met,
                  f"Candidate lists {cand_state}; compare it with the selected state options ({', '.join(pref_states)}).",
                  f"అభ్యర్థి రాష్ట్రం {cand_state}; దానిని ఎంచుకున్న రాష్ట్ర ఎంపికలతో ({', '.join(pref_states)}) పోల్చండి.")

    # These are informational checks, not weighted or hidden ranking points.
    for key, label, profile_key, label_te in (
        ("educations", "Education", "education", "విద్య"),
        ("jobs", "Profession", "job", "వృత్తి"),
        ("districts", "District", "district", "జిల్లా"),
    ):
        requested, listed = values(key), str(candidate.get(profile_key) or "").strip()
        if requested and listed:
            matched = _has_overlap(listed, requested)
            add_check(key, label, matched,
                      f"Candidate lists {listed}; {'it is included in' if matched else 'it is not included in'} the selected {label.lower()} options.",
                      f"అభ్యర్థి వివరం {listed}; ఇది ఎంచుకున్న {label_te} ఎంపికల్లో {'ఉంది' if matched else 'లేదు'}.")

    return True, checks


@app.get("/api/profile/preferences")
def get_partner_preferences(tsap_id: str, request: Request):
    """Fetches user's saved partner preferences, default smart suggestions, and live match count."""
    _require_session_before_lookup(request)
    clean_id = str(tsap_id or "").strip().upper()
    user = _find_user(clean_id)
    if not user:
        raise HTTPException(404, f"Profile {clean_id} not found")

    # 🛡️ P0 IDOR fix: own partner-preferences matrame — zero-auth read/write
    # of someone else's preferences (and the match preview list built from
    # them) ledu ippudu.
    require_owner(request, clean_id)

    prefs = user.get("partner_preferences")
    if not prefs or not isinstance(prefs, dict):
        prefs = _generate_default_preferences(user)
        user["partner_preferences"] = prefs
    # The age band is a snapshot from registration; correct it at the boundary so
    # every caller of this route filters on the member's age today.
    prefs = _matching_preferences(user) or prefs

    # Apply explicit hard filters, show factual preference checks, and use recency only.
    matching_candidates = []
    for c in DB_USERS:
        is_match, checks = _evaluate_partner_preferences_match(user, prefs, c)
        if is_match:
            c_safe = safe_user(c)
            c_safe["preference_checks"] = checks
            matching_candidates.append((str(c.get("created_at") or ""), c_safe))
    matching_candidates.sort(key=lambda item: item[0], reverse=True)
    preview_matches = [row for _, row in matching_candidates[:6]]

    return {
        "success": True,
        "tsap_id": clean_id,
        "preferences": prefs,
        "matching_count": len(matching_candidates),
        "preview_matches": preview_matches,
        "ranking_basis": "creation_time_after_explicit_hard_filters",
        "compatibility_score_calculated": False,
    }


@app.post("/api/profile/preferences")
def save_partner_preferences(payload: dict, request: Request):
    """Saves user's custom multi-select partner preferences (Castes, Subcastes, Age, Height, Education, Jobs, Districts, Salary)."""
    _require_session_before_lookup(request)
    clean_id = str(payload.get("tsap_id") or payload.get("id") or "").strip().upper()
    user = _find_user(clean_id)
    if not user:
        raise HTTPException(404, f"Profile {clean_id} not found")

    # 🛡️ P0 IDOR fix: own preferences matrame overwrite cheyyagalaru.
    require_owner(request, clean_id)

    # Validate before touching member state or attempting a checkpoint. Never
    # silently swap/clamp a member's requested bounds.
    import re
    from quality import _height_cm

    # The stored object, read before anything is written: a key the payload does
    # not carry is a key this save must leave alone (see _field below).
    _prev_prefs = user.get("partner_preferences") if isinstance(user.get("partner_preferences"), dict) else {}

    def preference_age(field: str, default: int) -> int:
        value = payload.get(field)
        if field not in payload:
            # Merge, not replace. A card that asks one question must not reset a
            # band the member set earlier, so an absent bound keeps the stored
            # one when it is a usable age and falls back to the default when it
            # is not. Stored values are not re-validated here: a legacy record
            # must not make an unrelated save fail.
            stored = _prev_prefs.get(field)
            try:
                stored_age = int(stored) if stored is not None and not isinstance(stored, bool) else None
            except (TypeError, ValueError):
                stored_age = None
            return stored_age if stored_age is not None and stored_age >= 18 else default
        if value is None or value == "":
            return default
        if isinstance(value, bool) or not re.fullmatch(r"[0-9]+", str(value).strip()):
            raise HTTPException(400, f"{field} must be a whole age of at least 18.")
        number = int(value)
        if number < 18:
            raise HTTPException(400, f"{field} must be a whole age of at least 18.")
        return number

    age_min, age_max = preference_age("age_min", 18), preference_age("age_max", 60)
    if age_min > age_max:
        raise HTTPException(400, "Minimum age must not exceed maximum age.")
    heights = {}
    for field in ("height_min", "height_max"):
        if field in payload:
            heights[field] = str(payload.get(field) or "").strip()
        else:
            kept = _prev_prefs.get(field)
            heights[field] = kept.strip() if isinstance(kept, str) else ""
    for field in ("height_min", "height_max"):
        value = heights[field]
        if field in payload and value and not re.fullmatch(r"(?:[1-9][.']\s*(?:[0-9]|1[01])\"?|[1-9][0-9]{1,2}\s*cm)", value, re.IGNORECASE):
            raise HTTPException(400, f"{field} must be feet/inches or centimeters.")
    if ("height_min" in payload or "height_max" in payload) and all(heights.values()) and _height_cm(heights["height_min"]) > _height_cm(heights["height_max"]):
        raise HTTPException(400, "Minimum height must not exceed maximum height.")

    # Matching v3 (spec section 4): which choices the member has CONFIRMED and
    # which of age/community/marital status are must-have. Stored only; no
    # route reads them yet. Absent in the payload = keep what is stored (an
    # old client that re-posts the whole form must not wipe or auto-confirm).
    import match_fit as _MF
    _is_hindu = str(user.get("religion") or "").strip().casefold() == "hindu"

    def _choice_list(field: str, allowed) -> list:
        present = field in payload       # explicit null is a wrong type, not an omission
        raw = payload.get(field)
        if not present:
            kept = _prev_prefs.get(field)
            raw = kept if isinstance(kept, list) else []
        elif not isinstance(raw, list) or len(raw) > 32 or any(
                not isinstance(x, str) for x in raw):
            raise HTTPException(400, f"{field} must be a list of choice names.")
        out = []
        for x in raw:
            if x not in allowed:
                raise HTTPException(400, f"{field} has an unknown choice: {str(x)[:40]}")
            if x in _MF.HINDU_ONLY_KEYS and not _is_hindu:
                # A client that re-sends what we stored (the confirm panel does)
                # must not fail because religion changed since: drop it quietly.
                # A key that was never stored is still a 400.
                if present and x not in (_prev_prefs.get(field) if isinstance(_prev_prefs.get(field), list) else []):
                    raise HTTPException(400, f"{x} is not available for this profile.")
                continue      # stored earlier, religion since changed: drop it
            if x not in out:
                out.append(x)
        return out

    def _pref_list(field):
        # Absent key = keep what is stored (a client that does not know these
        # fields must not wipe them). Present key (even empty) replaces.
        if field not in payload:
            kept = _prev_prefs.get(field)
            return list(kept) if isinstance(kept, list) else []
        raw = payload.get(field) or []
        if not isinstance(raw, list):
            raise HTTPException(400, f"{field} must be a list.")
        return [str(x).strip()[:60] for x in raw[:10] if str(x).strip()]

    confirmed_choices = _choice_list("confirmed", _MF.NICE_KEYS)
    must_have_choices = _choice_list("must_have", _MF.MUST_HAVE_ALLOWED)
    # A must-have that no candidate can satisfy would hide every match, and the
    # member would only find out after saving and reloading. Refuse the save and
    # say which field it was, so the panel can keep the switch off.
    blocked_must_have = _must_have_that_matches_nobody(user, must_have_choices)
    if blocked_must_have:
        raise HTTPException(409, detail={
            "code": f"must_have_{blocked_must_have}_matches_nobody",
            "field": blocked_must_have,
            "profiles_with_field": 0,
        })

    def _field(key, default):
        """A key the payload does not carry keeps what is stored.

        Merge, not replace. The registration success page asks one question - the
        age band - and posts only that, so a replace would wipe every other choice
        the member had already made (and write defaults over the rest). A key the
        payload DOES carry, including an empty list, is the member's new answer.
        """
        if key in payload:
            return payload[key]
        return _prev_prefs.get(key, default)

    def _field_list(key, default):
        value = _field(key, default)
        return list(value) if isinstance(value, list) else list(default)

    prefs = {
        "age_min": age_min,
        "age_max": age_max,
        **heights,
        "confirmed": confirmed_choices,
        "must_have": must_have_choices,
        "castes": _field_list("castes", []),
        "sub_castes": _field_list("sub_castes", []),
        "caste_no_bar": bool(_field("caste_no_bar", False)),
        "educations": _field_list("educations", []),
        "jobs": _field_list("jobs", []),
        "min_salary": str(_field("min_salary", "Any") or "Any").strip(),
        # PR5 new nice-to-have choices (never gates; counted only when confirmed)
        "mother_tongues": _pref_list("mother_tongues"),
        "family_types": _pref_list("family_types"),
        "districts": _field_list("districts", []),
        # states is only evaluated when the member explicitly selected it; the
        # stored default is not a member choice.
        "states": _field_list("states", ["TS", "AP"]) or ["TS", "AP"],
        # Explicit means the member answered the state question. A save that carries
        # "states" answers it either way - a non-empty list is a choice, an empty list
        # clears one - which is the rule that was here before the merge
        # (bool(payload.get("states"))), widened so a clear can undo a stored choice.
        # A save that carries neither keeps what was stored, like every other key.
        "states_explicit": (bool(payload.get("states")) if "states" in payload
                            else bool(_field("states_explicit", False))),
        "marital_statuses": _field_list("marital_statuses", ["Never Married"]) or ["Never Married"],
        "diet": str(_field("diet", "Any") or "Any").strip(),
        "notes": str(_field("notes", "") or "").strip(),
        # Matching engine v4: the faith-scoped choices are stored like the rest.
        # They stay inert for a member whose faith does not have them (the engine
        # never reads another faith's field), so a client that does not send them
        # yet changes nothing. sects is Muslim-only; stars/rasis/dosham/
        # gothram_exclude are Hindu-only.
        "sects": _pref_list("sects"),
        "stars": _pref_list("stars"),
        "rasis": _pref_list("rasis"),
        "dosham": str(_field("dosham", "") or "").strip()[:60],
        "gothram_exclude": bool(_field("gothram_exclude", False)),
        # Matching engine v4: the member's own religion rule. Absent means the
        # engine's default, which is their own faith only. Stored here so the
        # switch the UI adds has a place to land, and so an explicit "show me
        # everyone" is a member decision rather than an operator flag.
        "show_other_religions": bool(_field("show_other_religions", False)),
        # Whether the age band is the member's own answer. The registration card
        # asks one question and posts the band, so a save that carries a bound
        # confirms it; a save that does not leaves the flag as it was. The card
        # reads this to tell a member when it is showing a band the site set for
        # them rather than one they chose.
        "age_confirmed": True if ("age_min" in payload or "age_max" in payload) else bool(_field("age_confirmed", False)),
        "saved_at": datetime.now().isoformat(),
    }
    if _match_fit_enabled():
        # A community choice from another faith's list can never match anyone of
        # this member's faith. Drop it rather than let it empty the page, and
        # never refuse the save: the member may be re-saving a form that predates
        # a religion change.
        _foreign = _MF.foreign_community_choices(prefs, user.get("religion"))
        if _foreign:
            prefs["castes"] = [c for c in prefs["castes"] if c not in _foreign]
            prefs["dropped_community_choices"] = _foreign[:10]

    missing = object()
    previous = {key: user.get(key, missing) for key in ("partner_preferences", "exp_filters")}
    user["partner_preferences"] = prefs
    user["exp_filters"] = {
        "ageMin": prefs["age_min"],
        "ageMax": prefs["age_max"],
        # Display summary only. Matching v2 reads partner_preferences directly;
        # this copy used to truncate to the first two values, which made a member
        # who chose three communities read as a member who chose none of them.
        "job": ", ".join(prefs["jobs"]),
        "location": ", ".join(prefs["districts"]),
        "caste": "no bar" if prefs["caste_no_bar"] else ", ".join(prefs["castes"]),
        "diet": prefs["diet"],
        "heightMin": prefs["height_min"],
        "heightMax": prefs["height_max"],
        "minSalary": prefs["min_salary"],
        "states": prefs["states"] if prefs["states_explicit"] else [],
    }

    # Save to disk — P0 FIX (full-audit pass): this used to do a raw
    # open("data_db.json","w") + json.dump(DB_USERS, ...) which (a) is NOT
    # atomic (a crash mid-write corrupts/truncates the file) and (b) writes
    # a bare LIST to disk instead of the {"users":[...], "interests":[...],
    # ...} snapshot shape DBSTORE.load() expects — db_store.load() silently
    # treats a non-dict payload as empty ({}), which on the next restart
    # would wipe DB_INTERESTS/DB_PAYMENTS/DB_OTPS and fall back to demo
    # seed data. Now uses the same atomic tmp+rename DBSTORE.save() path
    # used everywhere else in this file.
    try:
        persisted = DBSTORE.save(DBSTORE.snapshot(DB_USERS, DB_INTERESTS, DB_PAYMENTS, DB_OTPS,
                                                VERIFIED_PHONES, DB_VIEWS, DB_SAVES, DB_DIGEST, DB_REPORTS, DB_BLOCKS), force=True)
    except Exception:
        persisted = False
    if not persisted:
        for key, value in previous.items():
            if value is missing:
                user.pop(key, None)
            else:
                user[key] = value
        raise HTTPException(503, "Partner preferences could not be saved safely. Please try again.")

    # Count candidates passing explicit hard filters; never assign preference points.
    matching_candidates = []
    for c in DB_USERS:
        is_match, checks = _evaluate_partner_preferences_match(user, prefs, c)
        if is_match:
            c_safe = safe_user(c)
            c_safe["preference_checks"] = checks
            matching_candidates.append((str(c.get("created_at") or ""), c_safe))
    matching_candidates.sort(key=lambda item: item[0], reverse=True)

    return {
        "success": True,
        "message_telugu": "✅ మీ పార్టనర్ ప్రిఫరెన్సెస్ భద్రపరచబడ్డాయి. అభ్యర్థులను మీరే పరిశీలించి నిర్ణయించండి.",
        "tsap_id": clean_id,
        "preferences": prefs,
        "matching_count": len(matching_candidates),
        "preview_matches": [row for _, row in matching_candidates[:6]],
        "ranking_basis": "creation_time_after_explicit_hard_filters",
        "compatibility_score_calculated": False,
    }


@app.get("/api/matches/partner-preferred")
def get_partner_preferred_matches(tsap_id: str, request: Request, limit: int = 50, sort: str = "", include_hidden: bool = False):
    """Owner-only list passing explicit preference filters; no synthetic ranking score.

    The order is a total order a caller can reproduce: how many of the member's
    own confirmed choices each profile met, descending; then created_at
    descending; then profile id descending. Nothing else decides a position -
    not a percentage, not how much of the profile was filled in, and not the
    order the store happens to hold rows in."""
    _require_session_before_lookup(request)
    clean_id = str(tsap_id or "").strip().upper()
    user = _find_user(clean_id)
    if not user:
        raise HTTPException(404, f"Profile {clean_id} not found")
    require_owner(request, clean_id)
    limit = clamp_int(limit, "limit", 1, 100, 50)

    prefs = _matching_preferences(user) or _generate_default_preferences(user)
    user = dict(user, partner_preferences=prefs)
    matches = []
    passed = []
    for c in DB_USERS:
        is_match, checks = _evaluate_partner_preferences_match(user, prefs, c)
        if is_match:
            c_safe = safe_user(c)
            c_safe["preference_checks"] = checks
            matches.append((str(c.get("created_at") or ""), c_safe))
            passed.append((c, c_safe))

    # Matching v3 "Best fit" (spec section 5): opt-in, behind
    # MANA_VIVAHA_MATCH_FIT_ENABLED (default off). With the flag off, or no
    # sort=best_fit, the response below is exactly what it always was.
    if str(sort or "").strip().lower() == "best_fit" and _match_fit_enabled():
        import match_fit as _MF
        import quality as _Q
        # The pool is every profile the member may be shown at all: audience
        # rules (gender, self, ban, block) plus the engine's hard gates, with
        # must-have left out because a must-have miss is "hidden, and countable"
        # rather than "not in the pool". Building it here, from the engine,
        # rather than from the older filter's passing rows is what makes the
        # religion-first rule real on this route.
        audience_prefs = dict(prefs)
        audience_prefs["must_have"] = []
        pool = []
        for c in DB_USERS:
            shown, _audience_checks = _evaluate_partner_preferences_match(user, audience_prefs, c)
            if not shown:
                continue
            # completeness is no longer attached for ranking: the order does
            # not read it (see match_fit.rank_key), so computing it here was a
            # per-request cost with no reader.
            pool.append((dict(c), safe_user(c)))
        by_id = {id(r): cs for r, cs in pool}
        conf = prefs.get("confirmed") if isinstance(prefs.get("confirmed"), list) else []
        must = prefs.get("must_have") if isinstance(prefs.get("must_have"), list) else []
        ordered = _MF.order_candidates(prefs, [r for r, _ in pool],
                                       viewer_religion=user.get("religion"),
                                       confirmed=conf, must_have=must, best_fit=True,
                                       include_hidden=bool(include_hidden))
        rows = []
        for it in ordered["items"]:
            fit = it["fit"]
            c_safe = dict(by_id[id(it["candidate"])])
            c_safe["fit"] = {"matched": fit["matched"], "checked": fit["checked"],
                             "unknown": fit["unknown"], "show_count": fit["show_count"],
                             "percent": fit["pct"], "checks": fit["checks"],
                             "other_religion": bool(fit.get("other_religion"))}
            if it.get("unlisted"):
                c_safe["fit"]["unlisted"] = list(fit["hidden_not_listed"])
            rows.append(c_safe)
        counted = bool(rows and rows[0]["fit"]["show_count"])
        return {
            "success": True,
            "tsap_id": clean_id,
            "total_matches": len(rows),
            "matches": rows[:limit],
            "hidden_not_listed": ordered["hidden_not_listed"],
            "stale_community_choices": ordered.get("stale_community_choices") or [],
            "ranking_basis": ("fit_count_then_percent_then_completeness_then_recency"
                              if counted else "creation_time_after_explicit_hard_filters"),
            "compatibility_score_calculated": False,
        }

    matches.sort(key=lambda item: item[0], reverse=True)
    return {
        "success": True,
        "tsap_id": clean_id,
        "total_matches": len(matches),
        "matches": [row for _, row in matches[:limit]],
        "ranking_basis": "creation_time_after_explicit_hard_filters",
        "compatibility_score_calculated": False,
    }


@app.get("/api/profile/{tsap_id}")
def get_user_profile_for_edit(tsap_id: str, request: Request):
    """Fetch full profile data for self-editing and view completeness meter."""
    _require_session_before_lookup(request)
    clean_id = tsap_id.strip().upper()
    user = _find_user(clean_id)
    if not user:
        raise HTTPException(404, f"Profile ID {tsap_id} not found")

    # 🛡️ P0 IDOR FIX: idi mundu ANY caller ki (zero auth) full raw user dict
    # ichedi — phone, password_hash, AND a live reusable auth_token (full
    # account takeover) anni leak ayyedi, just tsap_id telisthe chalu (IDs
    # sequential ga guess cheyyochu: MV1001, MV1002...). Ippudu owner token
    # తప్పనిసరి — ee page "self-editing" కోసమే, వేరే వాళ్ల profile fetch
    # cheyakudadu.
    require_owner(request, clean_id)

    core_keys = [
        "full_name", "gender", "dob", "height", "marital_status", "caste", "sub_caste",
        "gothram", "star", "rasi", "education", "education_detail", "job", "company", "salary",
        "work_type", "work_location", "father_name", "father_occupation", "mother_name",
        "native_place", "state", "district", "phone", "about_myself", "photo_url"
    ]
    filled = [k for k in core_keys if bool(str(user.get(k) or "").strip())]
    missing = [k for k in core_keys if not bool(str(user.get(k) or "").strip())]
    score = min(100, int((len(filled) / len(core_keys)) * 100))

    # 🛡️ Defense-in-depth: even for the verified owner, never echo the
    # password hash or a live bearer token back out of a GET response body.
    safe_profile = {k: v for k, v in user.items()
                    if k not in ("password_hash", "auth_token", "registration_key_hash", "device_hash", "photo_staff_hints",
                                 "person_staff_hints", "trust", "text_checks", "message_checks")}
    safe_profile["is_verified"] = safety.has_verification_evidence(user)
    safe_profile["verified"] = safety.has_verification_evidence(user)
    # Same privacy field the search route returns; this route is owner-only, so
    # the photo is never blurred for the person looking at their own record.
    safe_profile["is_photo_blur"] = False
    safe_profile["phone_verified"] = bool(user.get("phone_verified"))
    safe_profile["photo_verified"] = bool(user.get("selfie_verified") or user.get("photo_status") == "approved")
    safe_profile["id_verified"] = bool(user.get("id_verified"))

    return {
        "success": True,
        "profile": safe_profile,
        "completeness_score": score,
        "filled_count": len(filled),
        "total_fields": len(core_keys),
        "missing_fields": missing,
        "referral_code": user.get("my_code") or user.get("referral_code") or clean_id,
        "credits": user.get("credits", 3),
        "is_verified": safety.has_verification_evidence(user),
        "verification": safety.verification_badge(user)["level"],
    }


def _validated_profile_birth(value: Any, gender: str):
    """One strict legal-age/date rule for registration and later edits, in IST."""
    # req_text trims/truncates for ordinary text fields; a date must never
    # accept a valid prefix of an invalid longer value.
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise HTTPException(400, "Enter a valid date of birth in YYYY-MM-DD format")
    dob = value
    try:
        birth = datetime.strptime(dob, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        raise HTTPException(400, "Enter a valid date of birth in YYYY-MM-DD format")
    if birth.isoformat() != dob:
        raise HTTPException(400, "Enter a valid date of birth in YYYY-MM-DD format")
    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    if birth > today:
        raise HTTPException(400, "🎂 Date of birth cannot be in the future")
    age = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
    minimum_age = 21 if gender == "Groom" else 18
    if age < minimum_age:
        raise HTTPException(400, f"⚠️ Minimum age is {minimum_age} for this profile")
    if age > 100:
        raise HTTPException(400, "Enter a valid date of birth")
    return dob, age


def _required_registration_field(value: Any, field: str, en: str, te: str,
                                *, min_len: int = 1, max_len: int = 60,
                                allow_newlines: bool = False) -> str:
    """A field the website form requires must be required here too.

    Until this existed, only gender, caste, phone and full name were enforced, so a client
    that is not the registration form could create a member with no height, marital status,
    family type, job or salary - a record the review queue can never approve. The error is
    field-specific and bilingual, because the member-facing copy on this site is both.
    """
    if not str(value or "").strip():
        raise HTTPException(400, {"field": field, "message_en": en, "message_te": te,
                                  "message_telugu": te, "message_en_field": field})
    return req_text(value, field, min_len, max_len, required=True, allow_newlines=allow_newlines)


def _validated_profile_location(state_value: Any, district_value: Any):
    state = req_choice(state_value, "state", ["TS", "AP", "Other"])
    district = req_text(district_value, "district", 2, 80, required=True)
    district = canonicalize_district(state, district)
    if ((state == "TS" and district not in TS_DISTRICTS_LIST)
            or (state == "AP" and district not in AP_DISTRICTS_LIST)):
        raise HTTPException(400, "District does not match the selected state")
    return state, district


def _profile_update_error(detail: Any, status: int) -> dict:
    """Add display-only locale fields without echoing submitted values or changing rules."""
    en, te = "Profile changes could not be saved. Please try again.", "ప్రొఫైల్ మార్పులను సేవ్ చేయలేకపోయాం. మళ్లీ ప్రయత్నించండి."
    known = {
        "Profile text was empty after cleaning": ("Enter readable text, or leave the field blank to clear it.", "Chadavagalige vivaralu rayandi. Aa vivaram teeseyalante khaali ga vadileyandi."),
        "Enter a valid date of birth in YYYY-MM-DD format": ("Enter a valid date of birth in YYYY-MM-DD format.", "పుట్టిన తేదీని సంవత్సరం-నెల-రోజు రూపంలో సరిగ్గా నమోదు చేయండి."),
        "🎂 Date of birth cannot be in the future": ("Date of birth cannot be in the future.", "పుట్టిన తేదీ భవిష్యత్తులో ఉండకూడదు."),
        "Enter a valid date of birth": ("Enter a valid date of birth.", "సరైన పుట్టిన తేదీని నమోదు చేయండి."),
        "District does not match the selected state": ("District does not match the selected state.", "మీరు ఎంచుకున్న జిల్లాకు రాష్ట్రం సరిపోలడం లేదు. రాష్ట్రం, జిల్లాను సరిచూడండి."),
        "Privacy change could not be applied safely. Please try again.": ("Privacy change could not be applied safely. Please try again.", "ఫోటో గోప్యత మార్పును అమలు చేయలేకపోయాం. మళ్లీ ప్రయత్నించండి."),
        "🔒 Do not add a phone number or email to About — keep contact details private": ("Do not add a phone number or email to About — keep contact details private.", "About లో ఫోన్ నంబర్ లేదా email పెట్టవద్దు — సంప్రదింపు వివరాలు private గా ఉంచండి."),
        "🔒 Do not add a phone number or email to Expectations — keep contact details private": ("Do not add a phone number or email to Expectations — keep contact details private.", "Expectations లో ఫోన్ నంబర్ లేదా email పెట్టవద్దు — సంప్రదింపు వివరాలు private గా ఉంచండి."),
        "Profile changes could not be saved safely. Please try again.": ("Profile changes could not be saved safely. Please try again.", "ప్రొఫైల్ మార్పులను భద్రపరచలేకపోయాం. మళ్లీ ప్రయత్నించండి."),
    }
    if status == 401:
        en, te = "Log in to your own account to edit this profile.", "ఈ ప్రొఫైల్ మార్చడానికి మీ సొంత ఖాతాలోకి ప్రవేశించండి."
    elif status == 404:
        en, te = "Profile not found.", "ప్రొఫైల్ కనిపించలేదు."
    elif isinstance(detail, str):
        if detail == _GROOM_HOMEMAKER_DETAIL:
            en, te = "Housewife / Homemaker does not apply to a Groom profile. Choose the work that describes this member.", "వరుడి ప్రొఫైల్‌కు గృహిణి ఎంపిక వర్తించదు. ఈ వ్యక్తికి సరైన ఉద్యోగం ఎంచుకోండి."
        elif detail in known:
            en, te = known[detail]
        elif detail in ("⚠️ Minimum age is 18 for this profile", "⚠️ Minimum age is 21 for this profile"):
            age = 21 if "21" in detail else 18
            en, te = f"Minimum age is {age} for this profile.", f"ఈ ప్రొఫైల్‌కు కనీస వయస్సు {age} సంవత్సరాలు."
        else:
            # Validators prefix these messages with a server-owned field name.
            # Never translate/reflect the submitted choice embedded in the rest.
            for field, label_en, label_te in [
                ("state", "state", "రాష్ట్రం"), ("district", "district", "జిల్లా"),
                ("children", "number of children", "పిల్లల సంఖ్య"),
                ("profile_for", "who this profile is for", "ప్రొఫైల్ ఎవరి కోసం"),
                ("diet", "diet", "ఆహారపు అలవాటు"),
                ("photo_private", "photo privacy", "ఫోటో గోప్యత"),
                ("is_nri", "overseas status", "విదేశీ నివాస స్థితి"),
            ]:
                if detail.startswith((f"⚠️ {field} ", f"{field} must be a boolean")):
                    en, te = f"Choose a valid value for {label_en}.", f"{label_te}: సరైన ఎంపికను ఎంచుకోండి."
                    break
    # Only exact server-owned literals may keep their legacy detail. Dynamic
    # validator messages can contain submitted values, even when display is safe.
    safe_detail = detail if isinstance(detail, str) and (detail in known or detail == _GROOM_HOMEMAKER_DETAIL) else en
    return {"success": False, "detail": safe_detail, "detail_en": en, "detail_te": te}


@app.post("/api/profile/update")
def update_user_profile(payload: dict, request: Request):
    try:
        return _update_user_profile(payload, request)
    except HTTPException as exc:
        return JSONResponse(status_code=exc.status_code,
                            content=_profile_update_error(exc.detail, exc.status_code),
                            headers=exc.headers)


def _update_user_profile(payload: dict, request: Request):
    """Allows user to update profile anytime, increasing completeness to 100%."""
    tsap_id = str(payload.get("tsap_id") or payload.get("id") or "").strip().upper()
    user = _find_user(tsap_id)
    if not user:
        raise HTTPException(404, f"Profile {tsap_id} not found")

    # 🛡️ P0 IDOR FIX: idi mundu ANY caller ki — just tsap_id tho (body lo
    # attacker-controlled) — ANY other user's profile field-by-field
    # overwrite cheyyagaligedi, zero auth. Ippudu owner token తప్పనిసరి.
    require_owner(request, tsap_id)
    user_before = copy.deepcopy(user)
    # Validate the combined proposed values before touching the shared record.
    birth_update = _validated_profile_birth(payload["dob"], user.get("gender", "")) if "dob" in payload else None
    location_update = None
    if "state" in payload or "district" in payload:
        location_update = _validated_profile_location(
            payload.get("state", user.get("state")),
            payload.get("district", user.get("district")),
        )
    _reject_groom_homemaker(user.get("gender"), payload.get("job"), payload.get("work_type"))

    updatable_fields = [
        "full_name", "dob", "birth_time", "height", "weight", "marital_status", "children", "caste",
        "sub_caste", "gothram", "star", "rasi", "dosham", "education", "education_detail",
        "job", "company", "salary", "work_type", "work_location", "father_name",
        "father_occupation", "mother_name", "mother_occupation", "brothers", "sisters",
        "native_place", "state", "district", "mandal", "current_city", "about_myself", "expectations",
        "exp_age_min", "exp_age_max", "exp_caste", "exp_education", "exp_job", "exp_location", "exp_salary",
        "family_type", "family_status", "family_values", "mother_tongue", "physical_status",
        "profile_for", "diet",
        "country", "citizenship", "visa_status", "is_nri",
        # Photo bytes and media paths are changed only through the authenticated
        # /api/photo/upload flow.  Accepting photo_url/photo_urls here would let
        # an owner point their profile at another member's approved media.
        "photo_private", "voice_private", "blood_group", "complexion", "body_type"
    ]
    # Normalize before mutating the profile so an invalid string cannot leave a
    # partially changed in-memory record behind a 400 response.
    photo_private_value = None
    if "photo_private" in payload and payload["photo_private"] is not None:
        photo_private_value = req_bool_strict(payload["photo_private"], "photo_private")
    voice_private_value = None
    if "voice_private" in payload:
        # Privacy flag: only a real JSON boolean is accepted (no null, "false", 0/1 coercion).
        if not isinstance(payload["voice_private"], bool):
            validation_error("voice_private", "voice_private must be true or false")
        voice_private_value = payload["voice_private"]
    is_nri_value = None
    if "is_nri" in payload and payload["is_nri"] is not None:
        is_nri_value = req_bool_strict(payload["is_nri"], "is_nri")
    children_update = None
    if "children" in payload and payload["children"] is not None:
        children_update = req_choice(payload["children"], "children", ["None", "1", "2", "3", "4+"], required=False, default="")
    profile_for_update = None
    if "profile_for" in payload and payload["profile_for"] is not None:
        profile_for_update = req_choice(payload["profile_for"], "profile_for", ["Self", "Parents"], required=False, default="")
    diet_update = None
    if "diet" in payload and payload["diet"] is not None:
        diet_update = req_choice(payload["diet"], "diet", ["Vegetarian", "Non-Vegetarian"], required=False, default="")
    # Clean into a local proposal before any shared-record assignment. A deliberate
    # blank clears optional text; nonblank text erased by cleaning is a mistake.
    _free_text_max = {
        "birth_time": 30, "weight": 20, "brothers": 20, "sisters": 20,
        "exp_age_min": 3, "exp_age_max": 3,
        "full_name": 60, "height": 12, "marital_status": 30, "caste": 40, "sub_caste": 40,
        "gothram": 40, "star": 30, "rasi": 30, "dosham": 30, "education": 60, "education_detail": 120,
        "job": 60, "company": 80, "salary": 24, "work_type": 40, "work_location": 60,
        "father_name": 60, "father_occupation": 60, "mother_name": 60, "mother_occupation": 60,
        "native_place": 60, "district": 40, "mandal": 40, "current_city": 40,
        "about_myself": 600, "expectations": 400, "exp_caste": 40, "exp_education": 60,
        "exp_job": 60, "exp_location": 60, "exp_salary": 24, "family_type": 30, "family_status": 40,
        "family_values": 40, "mother_tongue": 30, "physical_status": 40, "profile_for": 20, "diet": 20,
        "country": 60,
        "citizenship": 40, "visa_status": 40, "blood_group": 8, "complexion": 30, "body_type": 30,
    }
    cleaned_text = {}
    for key, limit in _free_text_max.items():
        if key not in payload or payload[key] is None:
            continue
        cleaned = clean(payload[key], limit, "profile_update:" + key)
        if str(payload[key]).strip() and not cleaned:
            raise HTTPException(400, "Profile text was empty after cleaning")
        cleaned_text[key] = cleaned
    for _field, _message in _CONTACT_TEXT_MESSAGES.items():
        if _field in cleaned_text and trust_signals.contact_details_in_text(cleaned_text[_field]):
            raise HTTPException(400, _message)
    for k in updatable_fields:
        if k in payload and payload[k] is not None and k not in {"photo_private", "is_nri"}:
            user[k] = cleaned_text[k] if k in cleaned_text else payload[k]
    _marital_after = payload.get("marital_status") if payload.get("marital_status") is not None else user.get("marital_status")
    if is_never_married_status(_marital_after):
        user["children"] = ""   # children is only meaningful after a previous marriage
    elif children_update is not None:
        user["children"] = children_update

    # Keep the privacy boolean and its legacy mode in sync.  Do not let a JSON
    # string such as "false" become truthy and silently make a photo private.
    if photo_private_value is not None:
        user["photo_private"] = photo_private_value
        user["privacy_mode"] = "private" if photo_private_value else "public"
    if voice_private_value is not None:
        user["voice_private"] = voice_private_value

    if is_nri_value is not None:
        user["is_nri"] = is_nri_value

    # 🏡 A Groom can never be *set* to the "Housewife / గృహిణి" occupation,
    # whichever client sends the update. Existing stored values are left alone so
    # a member with older data can always come back and correct it.
    _reject_groom_homemaker(user.get("gender"), payload.get("job"), payload.get("work_type"))

    if profile_for_update is not None:
        user["profile_for"] = profile_for_update
    if diet_update is not None:
        user["diet"] = diet_update
    if birth_update is not None:
        user["dob"], user["age"] = birth_update
    if location_update is not None:
        user["state"], user["district"] = location_update

    core_keys = [
        "full_name", "gender", "dob", "height", "marital_status", "caste", "sub_caste",
        "gothram", "star", "rasi", "education", "education_detail", "job", "company", "salary",
        "work_type", "work_location", "father_name", "father_occupation", "mother_name",
        "native_place", "state", "district", "phone", "about_myself", "photo_url"
    ]
    filled = [k for k in core_keys if bool(str(user.get(k) or "").strip())]
    missing = [k for k in core_keys if not bool(str(user.get(k) or "").strip())]
    user["completeness_score"] = min(100, int((len(filled) / len(core_keys)) * 100))
    
    if "photo_private" in payload and payload["photo_private"] is not None:
        # Privacy transitions must also rebuild the owner-visible card so a
        # previously public photo is not retained in a stale artifact.
        if not _regenerate_profile_card(user):
            user.clear()
            user.update(user_before)
            _regenerate_profile_card(user)
            raise HTTPException(503, "Privacy change could not be applied safely. Please try again.")

    # Scam wording is re-scored on every edit; a bio that was clean at
    # registration can be edited into a money request later.
    _record_text_signals(user)

    # Profile edits are durable state transitions.  Do not report success after
    # an in-memory-only mutation that would disappear on restart.
    _persist_ok = _persist_core_state()
    if _persist_ok:
        # Recorded after the save, so the trail never describes an edit that was
        # rolled back. Enumeration fields are quoted; contact and free-text fields
        # are only marked as changed.
        try:
            PROFILE_HISTORY.record_update(tsap_id, user_before, user, actor=tsap_id,
                                          source="member", event="update")
        except Exception:
            logging.getLogger("tsap").warning("profile history row failed for %s", tsap_id)
    if not _persist_ok:
        user.clear()
        user.update(user_before)
        _regenerate_profile_card(user)
        raise HTTPException(503, "Profile changes could not be saved safely. Please try again.")

    return {
        "success": True,
        "message_telugu": "✅ మీ ప్రొఫైల్ వివరాలు విజయవంతంగా అప్‌డేట్ అయ్యాయి!",
        "completeness_score": user["completeness_score"],
        "missing_fields": missing,
        "profile": safe_user(user)
    }


# ── DPDP self-service erasure ────────────────────────────────────────────────
# What DELETE MY ACCOUNT erases and what it keeps, in both languages, served
# before the member confirms and returned again with the confirmation. One list,
# so the screen and the record cannot drift apart.
ERASURE_NOTICE = {
    "erased": [
        {"en": "Your name, phone number and email address", "te": "మీ పేరు, ఫోన్ నంబర్, ఇమెయిల్"},
        {"en": "Your password, so the account cannot be signed into again", "te": "మీ పాస్‌వర్డ్ — ఖాతాలోకి మళ్లీ sign in చేయలేరు"},
        {"en": "Every profile detail: age, caste, education, job, family, horoscope, about you", "te": "ప్రొఫైల్ వివరాలన్నీ: వయస్సు, కులం, చదువు, ఉద్యోగం, కుటుంబం, జాతకం, మీ గురించి"},
        {"en": "Every photograph and voice intro you uploaded, and the files themselves", "te": "మీరు అప్‌లోడ్ చేసిన ప్రతి ఫోటో, voice intro, మరియు ఆ ఫైళ్లు"},
        {"en": "The registration draft and the verification documents you submitted", "te": "registration draft మరియు మీరు సమర్పించిన verification పత్రాలు"},
        {"en": "The note text on interest requests in both directions", "te": "మీరు పంపిన, అందుకున్న interest requests లోని note పాఠ్యం"},
    ],
    "kept": [
        {"en": "An account id that holds no personal data", "te": "వ్యక్తిగత వివరాలు ఏమీ లేని ఖాతా id"},
        {"en": "The interest requests themselves, with the note blanked and you shown as \"Removed member\", so the other member's record and the credit audit stay true",
         "te": "interest requests రికార్డులు అలాగే ఉంటాయి — note తొలగించి, మీరు \"Removed member\" గా కనిపిస్తారు; ఎదుటి సభ్యుడి రికార్డ్, credit లెక్క నిజంగా ఉండాలి"},
        # The financial record keeps the payment, not the person: erasure.py blanks
        # name and phone from the profile row, and the order rows in paypro.py and
        # enterprise_sql.py hold order id, tsap id, amount, purpose, plan, provider
        # reference, status, method and timestamps - no name, no phone. The old
        # sentence said both were kept, which told the member more was retained than
        # is. Whether tax law requires the name and phone on that row is a legal
        # question, not a copy decision: until someone answers it, the sentence
        # describes the code.
        {"en": "The financial record of your payments, kept for the period tax law requires: the payment, its amount, its status and its provider reference, against an account id that carries no personal data. Your name and phone number are not kept on it",
         "te": "పన్ను చట్టం కోసం ఉంచే మీ payment రికార్డులు: ఆ payment, దాని మొత్తం, దాని స్థితి, మరియు provider reference — వ్యక్తిగత వివరాలు ఏమీ లేని ఖాతా id తో. మీ పేరు, ఫోన్ నంబర్ ఆ రికార్డులో ఉంచబడవు"},
        {"en": "One audit line that an account existed and was erased, and when", "te": "ఒక ఖాతా ఉండింది, ఎప్పుడు తొలగించబడింది అనే ఒక audit లైన్"},
    ],
}


def _closed_account_window(user: Optional[dict]) -> Optional[dict]:
    """What a closed account still is, and what it may do, during the stated window.

    A member who confirms deletion is told an exact date, and told that until then
    the account can be taken back. That sentence is only true if the account still
    exists, so the row keeps its phone and its record until the erasure runs, and
    holding the phone is what stops a second profile from taking the number first.

    Returns None unless this row is closed and not yet erased.
    """
    if not isinstance(user, dict):
        return None
    if str(user.get("status") or "").strip().lower() != "deleted":
        return None
    if ERASURE.is_erased(user):
        return None
    due = str(user.get("erasure_due_at") or "").strip()
    if not due:
        return None
    return {
        "due_at": due,
        "requested_at": user.get("erasure_requested_at"),
        "grace_days": ERASURE.grace_days(),
        "phone_held": True,
        "message_en": (
            "Your account is closed. Your data is erased on the date below (your local time) "
            "unless you restore the account before then. Until that date this phone number stays "
            "with the closed account, so it cannot start a new profile; after the erasure runs, "
            "the number is free and you can register again."
        ),
        "message_te": (
            "\u0c2e\u0c40 \u0c16\u0c3e\u0c24\u0c3e \u0c2e\u0c42\u0c38\u0c3f\u0c35\u0c47\u0c2f\u0c2c\u0c21\u0c3f\u0c02\u0c26\u0c3f. "
            "\u0c2e\u0c40\u0c30\u0c41 \u0c05\u0c2a\u0c4d\u0c2a\u0c1f\u0c3f \u0c32\u0c4b\u0c2a\u0c41 \u0c24\u0c3f\u0c30\u0c3f\u0c17\u0c3f \u0c2a\u0c4a\u0c02\u0c26\u0c15\u0c2a\u0c4b\u0c24\u0c47 "
            "\u0c15\u0c3f\u0c02\u0c26 \u0c09\u0c28\u0c4d\u0c28 \u0c24\u0c47\u0c26\u0c3f \u0c28\u0c3e\u0c21\u0c41 (\u0c2e\u0c40 \u0c38\u0c2e\u0c2f\u0c02 \u0c2a\u0c4d\u0c30\u0c15\u0c3e\u0c30\u0c02) "
            "\u0c2e\u0c40 \u0c21\u0c47\u0c1f\u0c3e \u0c24\u0c4a\u0c32\u0c17\u0c3f\u0c02\u0c1a\u0c2c\u0c21\u0c41\u0c24\u0c41\u0c02\u0c26\u0c3f. "
            "\u0c06 \u0c24\u0c47\u0c26\u0c3f \u0c35\u0c30\u0c15\u0c41 \u0c08 \u0c2b\u0c4b\u0c28\u0c4d \u0c28\u0c02\u0c2c\u0c30\u0c4d \u0c2e\u0c42\u0c38\u0c3f\u0c28 \u0c16\u0c3e\u0c24\u0c3e\u0c24\u0c4b\u0c28\u0c47 "
            "\u0c09\u0c02\u0c1f\u0c41\u0c02\u0c26\u0c3f, \u0c15\u0c3e\u0c2c\u0c1f\u0c4d\u0c1f\u0c3f \u0c26\u0c3e\u0c28\u0c3f\u0c24\u0c4b \u0c15\u0c4a\u0c24\u0c4d\u0c24 "
            "\u0c2a\u0c4d\u0c30\u0c4a\u0c2b\u0c48\u0c32\u0c4d \u0c2e\u0c4a\u0c26\u0c32\u0c41\u0c2a\u0c46\u0c1f\u0c4d\u0c1f\u0c32\u0c47\u0c30\u0c41. "
            "\u0c24\u0c4a\u0c32\u0c17\u0c3f\u0c02\u0c2a\u0c41 \u0c1c\u0c30\u0c3f\u0c17\u0c3e\u0c15 \u0c28\u0c02\u0c2c\u0c30\u0c4d \u0c35\u0c3f\u0c21\u0c41\u0c26\u0c32 "
            "\u0c05\u0c35\u0c41\u0c24\u0c41\u0c02\u0c26\u0c3f, \u0c2e\u0c33\u0c4d\u0c32\u0c40 register \u0c1a\u0c47\u0c38\u0c41\u0c15\u0c4b\u0c35\u0c1a\u0c4d\u0c1a\u0c41."
        ),
        "register_refused_en": (
            "This number belongs to an account you closed. It is erased on the date you were told "
            "then. Until that date, sign in with your password and press Restore account; after it, "
            "the number is free and you can register a new profile."
        ),
        "register_refused_te": (
            "\u0c08 \u0c28\u0c02\u0c2c\u0c30\u0c4d \u0c2e\u0c40\u0c30\u0c41 \u0c2e\u0c42\u0c38\u0c3f\u0c28 \u0c16\u0c3e\u0c24\u0c3e\u0c15\u0c41 \u0c1a\u0c46\u0c02\u0c26\u0c41\u0c24\u0c41\u0c02\u0c26\u0c3f. "
            "\u0c05\u0c2a\u0c4d\u0c2a\u0c41\u0c21\u0c41 \u0c2e\u0c40\u0c15\u0c41 \u0c1a\u0c46\u0c2a\u0c4d\u0c2a\u0c3f\u0c28 \u0c24\u0c47\u0c26\u0c3f \u0c28\u0c3e\u0c21\u0c41 \u0c05\u0c26\u0c3f "
            "\u0c24\u0c4a\u0c32\u0c17\u0c3f\u0c02\u0c1a\u0c2c\u0c21\u0c41\u0c24\u0c41\u0c02\u0c26\u0c3f. \u0c06 \u0c24\u0c47\u0c26\u0c3f \u0c35\u0c30\u0c15\u0c41 "
            "\u0c2a\u0c3e\u0c38\u0c4d\u200c\u0c35\u0c30\u0c4d\u0c21\u0c4d\u200c\u0c24\u0c4b sign in \u0c05\u0c2f\u0c4d\u0c2f\u0c3f Restore account "
            "\u0c28\u0c4a\u0c15\u0c4d\u0c15\u0c02\u0c21\u0c3f; \u0c06 \u0c24\u0c30\u0c4d\u0c35\u0c3e\u0c24 \u0c28\u0c02\u0c2c\u0c30\u0c4d \u0c35\u0c3f\u0c21\u0c41\u0c26\u0c32 "
            "\u0c05\u0c35\u0c41\u0c24\u0c41\u0c02\u0c26\u0c3f, \u0c15\u0c4a\u0c24\u0c4d\u0c24 \u0c2a\u0c4d\u0c30\u0c4a\u0c2b\u0c48\u0c32\u0c4d register \u0c1a\u0c47\u0c38\u0c41\u0c15\u0c4b\u0c35\u0c1a\u0c4d\u0c1a\u0c41."
        ),
    }


@app.get("/api/user/closed-state")
def closed_account_state(request: Request):
    """The closed screen's only data source: the date, and the way back.

    Reads the closed credential and nothing else, so an ordinary session cannot
    reach it and a closed credential cannot reach anything but this and restore.
    """
    ident = closed_identity(request)
    if not ident:
        raise HTTPException(401, "This screen is only for an account that was closed.")
    tid = str(ident.get("tsap_id") or "").strip().upper()
    window = _closed_account_window(_find_user(tid))
    if not window:
        raise HTTPException(409, {
            "error": "not_closed",
            "message_en": "This account is not in a closed window. Sign in again to continue.",
            "message_telugu": "\u0c08 \u0c16\u0c3e\u0c24\u0c3e \u0c2e\u0c42\u0c38\u0c3f\u0c28 \u0c38\u0c4d\u0c25\u0c3f\u0c24\u0c3f\u0c32\u0c4b \u0c32\u0c47\u0c26\u0c41. \u0c15\u0c4a\u0c28\u0c38\u0c3e\u0c17\u0c21\u0c3e\u0c28\u0c3f\u0c15\u0c3f \u0c2e\u0c33\u0c4d\u0c32\u0c40 sign in \u0c05\u0c35\u0c4d\u0c35\u0c02\u0c21\u0c3f.",
        })
    return {"closed": True, "tsap_id": tid, **window}


@app.get("/api/user/erasure-preview")
def erasure_preview(request: Request, tsap_id: Optional[str] = None):
    """The words and the exact date a DELETE MY ACCOUNT will use, before it is confirmed."""
    _require_session_before_lookup(request)
    tid = str(tsap_id or "").strip().upper()
    user = _find_user(tid)
    if not user:
        raise HTTPException(404, f"Profile ID '{tid}' not found")
    require_owner(request, tid)
    if ERASURE.is_erased(user):
        raise HTTPException(409, "This account has already been erased.")
    if EOPS.has_active_legal_hold(tid):
        raise HTTPException(423, "This profile has an active legal/dispute hold; erasure is paused until the investigation concludes.")
    return {
        "success": True,
        "tsap_id": tid,
        "grace_days": ERASURE.grace_days(),
        "due_at": ERASURE.deadline_from(),
        "erased": ERASURE_NOTICE["erased"],
        "kept": ERASURE_NOTICE["kept"],
        "credits": int(user.get("credits") or 0),
        "note_en": ("If you confirm now, the account is closed and hidden immediately and your data is erased on this date. "
                    "Until then you can sign in and restore the account."),
        "note_te": ("ఇప్పుడు ఒప్పుకుంటే ఖాతా వెంటనే మూసుకుపోయి, వెతుకుడు నుంచి తీసేయబడుతుంది; ఈ తేది నాడు మీ డేటా తొలగించబడుతుంది. "
                    "అప్పటి వరకు sign in చేసి ఖాతాను తిరిగి పొందవచ్చు."),
    }


@app.post("/api/user/delete-account")
@app.post("/api/profile/{tsap_id}/delete")
def delete_user_account(payload: dict, request: Request, tsap_id: Optional[str] = None):
    """Two named actions that must never be confused.

    ``intent="hide"`` closes the listing and keeps the record, and says so.
    ``intent="delete"`` closes it and schedules an erasure: on the stated date the
    sweep removes the person from the profile row and from every other store, keeps
    the interest rows with the notes blanked, keeps the payment rows tax law
    requires, and leaves one audit line. Nothing is erased before that date.
    """
    _require_session_before_lookup(request)
    clean_id = str(tsap_id or payload.get("tsap_id") or payload.get("id") or payload.get("user_id") or "").strip().upper()
    user = _find_user(clean_id)
    if not user:
        raise HTTPException(404, f"Profile ID '{clean_id}' not found")

    # 🛡️ P0 IDOR FIX: owner token required, or a control session for the team acting
    # on the member. The actor is recorded either way: "the member removed
    # themselves" and "the team removed them" are different events.
    require_owner(request, clean_id)
    _ident = token_from_request(request)
    if _ident and str(_ident.get("tsap_id") or "") == str(clean_id):
        actor_kind, actor_id = "member", clean_id
    else:
        actor_kind, actor_id = "staff", _staff_actor_id(request)
    if EOPS.has_active_legal_hold(clean_id):
        raise HTTPException(
            423,
            "This profile has an active legal/dispute hold; destructive deletion is paused until investigation concludes.",
        )

    # Deletion is a cross-store consent transition. Keep rollback snapshots so
    # a failed core checkpoint cannot leave the account hidden while contact
    # grants/interests are only half-revoked.
    user_before = copy.deepcopy(user)
    interests_before = copy.deepcopy(DB_INTERESTS)
    unlock_state = None

    # Hide and delete-for-good are different acts and must not be inferred from the
    # free-text reason: the reason values are member-facing copy and will change.
    # "hide" pauses a search - the member undoes it from the control they are looking
    # at, so their session survives. "delete" is the destructive path and ends every
    # session. The default is hide, because that is the only action the account page
    # offers today.
    intent = str((payload or {}).get("intent") or "hide").strip().lower()
    if intent not in {"hide", "delete"}:
        raise HTTPException(400, "intent must be hide or delete")
    if intent == "delete" and not _destructive_delete_enabled():
        # Refuse rather than quietly downgrade to hide: a caller who asked for
        # deletion must not be told "hidden" and believe the account is gone.
        print("[DELETE] destructive intent refused: MANA_VIVAHA_ACCOUNT_ERASURE is off")
        raise HTTPException(403, {
            "error": "erasure_not_enabled",
            "message_en": "Deleting an account is not available yet. Your account was not changed.",
            "message_telugu": "\u0c16\u0c3e\u0c24\u0c3e \u0c24\u0c4a\u0c32\u0c17\u0c3f\u0c02\u0c2a\u0c41 \u0c07\u0c02\u0c15\u0c3e \u0c05\u0c02\u0c26\u0c41\u0c2c\u0c3e\u0c1f\u0c41\u0c32\u0c4b \u0c32\u0c47\u0c26\u0c41. \u0c2e\u0c40 \u0c16\u0c3e\u0c24\u0c3e\u0c32\u0c4b \u0c0f\u0c2e\u0c40 \u0c2e\u0c3e\u0c30\u0c32\u0c47\u0c26\u0c41.",
        })
    ends_session = intent == "delete"

    # A close with no reason used to fall back to "married_via_manavivaha", which
    # recorded status married_fixed and returned wedding congratulations to a
    # member who was leaving after a bad experience. Refuse rather than guess:
    # no reason, no close.
    _raw_reason = str((payload or {}).get("reason") or "").strip()
    if not _raw_reason:
        raise HTTPException(400, {
            "error": "reason_required",
            "message_en": "Choose a reason before closing the account. Nothing was changed.",
            "message_telugu": "\u0c16\u0c3e\u0c24\u0c3e \u0c2e\u0c42\u0c38\u0c47 \u0c2e\u0c41\u0c02\u0c26\u0c41 \u0c15\u0c3e\u0c30\u0c23\u0c02 \u0c0e\u0c02\u0c1a\u0c41\u0c15\u0c4b\u0c02\u0c21\u0c3f. \u0c0f\u0c2e\u0c40 \u0c2e\u0c3e\u0c30\u0c4d\u0c1a\u0c32\u0c47\u0c26\u0c41.",
        })

    reason = clean(payload.get("reason", "married_via_manavivaha"), 80, "deletion_reason")
    partner_name = clean(payload.get("partner_name", ""), 120, "partner_name")
    feedback = clean(payload.get("feedback", ""), 1000, "deletion_feedback")
    
    is_married_here = intent == "hide" and reason in ("married_via_manavivaha", "found_match_here", "pelli_kudhirindi")
    is_married_offline = intent == "hide" and reason in ("married_elsewhere", "offline_match", "other_portal")
    
    # Record the state this profile had before the member hid it, so "show my
    # profile again" can restore exactly that instead of guessing.
    user["hidden_from_status"] = user.get("status")
    user["hidden_from_is_approved"] = user.get("is_approved")
    user["hidden_from_approved"] = user.get("approved")

    # Update status to deleted / married_fixed
    user["status"] = "deleted"
    user["is_approved"] = False
    user["is_active"] = False
    user["deleted_at"] = datetime.utcnow().isoformat()
    user["deletion_reason"] = reason
    # Free-text feedback and another person's name are the member's own words
    # about people; an erasing account does not keep them, not even during the
    # grace window.
    if intent == "hide":
        user["deletion_feedback"] = feedback
        user["partner_name"] = partner_name
    else:
        user.pop("deletion_feedback", None)
        user.pop("partner_name", None)
        user.pop("partner_id", None)
        # The stated grace window: closed and hidden now, data still there, one
        # action restores it, and the erasure runs on its own at this exact date.
        erasure_plan = ERASURE.begin(user)
    contact_reveal.invalidate_member(clean_id)   # deletion kills outstanding contact QR tokens

    # Voice intro access ends with deactivation: the guarded /voice route fails
    # closed for inactive profiles, and /api/voice metadata 404s. The recording
    # and pointer are preserved like other account records; erasure stays a
    # separate explicit request.

    # Whether this deletion is closing a contact the member had accepted. The
    # member copy below only mentions a lost contact when one is actually lost.
    contact_was_revoked = any(
        isinstance(i, dict) and str(i.get("status") or "").lower() == "accepted"
        and clean_id in {str(i.get("from_id", "")).upper(), str(i.get("to_id", "")).upper()}
        for i in interests_before)

    # Contact consent and outstanding requests both end when either account is
    # deactivated. Accepted interests keep their record as revoked for audit.
    # PENDING interests have to be closed too: leaving one open let the other
    # member accept it after the deletion and receive the deleted member's
    # contact, which is exactly the promise "delete my account" makes. A pending
    # request closes as withdrawn, a status the requests page already renders.
    for interest in DB_INTERESTS:
        if not isinstance(interest, dict):
            continue
        status = str(interest.get("status", "")).lower()
        if status not in {"accepted", "pending"}:
            continue
        parties = {str(interest.get("from_id", "")).upper(), str(interest.get("to_id", "")).upper()}
        if clean_id in parties:
            interest["status"] = "revoked" if status == "accepted" else "withdrawn"
            # Consent is withdrawn with the account: a revoked row must not keep
            # contact_shared, because inbox_for/sent_for mask on that flag and a
            # deleted member's number would still be handed to the other member.
            interest["contact_shared"] = False
            # Remembered so a restore can reopen exactly the requests this
            # deletion closed, and nothing else.
            interest["status_before_deactivation"] = status
            interest["revoked_at"] = datetime.utcnow().isoformat()
            interest["revoked_reason"] = "profile_deactivated"

    def _rollback_deletion(unlock_snapshot):
        """One rollback path for every failure before the deletion is durable.

        Restores the member row, the interest rows AND the contact-access grants the
        revoke already took away. The grants are the part that is easy to forget: a
        failed deletion that leaves an intact member with their accepted contact
        silently revoked is the same half-state this ordering exists to prevent.
        """
        user.clear()
        user.update(user_before)
        DB_INTERESTS[:] = interests_before
        if not unlock_snapshot:
            return True
        try:
            import smart12 as _SMART12
            return bool(_SMART12.restore_contact_access(unlock_snapshot))
        except Exception:
            return False

    if intent == "delete":
        # Two actions, two truths. The member is told what is erased, what stays,
        # and the exact date the erasure runs, before they can confirm.
        _due = str(user.get("erasure_due_at") or "")
        _due_day = _due[:10]
        msg = (f"✅ {user.get('full_name')} గారు, మీ ఖాతా ఇప్పుడు మూసివేయబడింది మరియు వెతుకుడు నుంచి తీసేయబడింది. "
               f"{_due_day} (UTC) నాడు మీ డేటా శాశ్వతంగా తొలగించబడుతుంది — పేరు, ఫోన్, ఇమెయిల్, పాస్‌వర్డ్, ప్రొఫైల్ వివరాలు, ఫోటోలు, "
               "registration draft, verification పత్రాలు, మరియు మీరు పంపిన/అందుకున్న interest requests లోని note పాఠ్యం. "
               "ఆ తేది తర్వాత మిగిలేది: ఎటువంటి వ్యక్తిగత వివరాలు లేని ఖాతా id; note తొలగించి, మీరు \"Removed member\" గా కనిపించే interest requests "
               "(ఎదుటి సభ్యుడి రికార్డ్, credit లెక్క నిజంగా ఉండాలి); మరియు పన్ను చట్టం కోసం ఉంచే payment రికార్డులు (మొత్తం, స్థితి, provider reference — మీ పేరు, ఫోన్ వాటిలో ఉండవు). "
               "Credits డబ్బుగా ఇవ్వబడవు; ఖాతా తొలగించాక వాటిని వాడలేరు. "
               f"{_due_day} వరకు sign in చేసి ఖాతాను తిరిగి పొందవచ్చు; ఆ తర్వాత ఆ డేటాను తిరిగి పొందడం సాధ్యం కాదు.")
    elif is_married_here:
        user["status"] = "married_fixed"
        user["marriage_fixed_at"] = datetime.utcnow().isoformat()
        msg = f"🎉 హృదయపూర్వక శుభాకాంక్షలు {user.get('full_name')} గారు! మన వివాహ ద్వారా మీకు వివాహం నిశ్చయమైనందుకు ఎంతో సంతోషిస్తున్నాము. మీ వైవాహిక జీవితం సుఖసంతోషాలతో వర్ధిల్లాలని మనస్ఫూర్తిగా కోరుకుంటున్నాం! 💐"
    elif is_married_offline:
        msg = f"💐 శుభాకాంక్షలు {user.get('full_name')} గారు! మీ వివాహం నిశ్చయమైనందుకు సంతోషం. మీ ప్రొఫైల్ active public search నుంచి దాచబడింది."
    else:
        msg = f"✅ {user.get('full_name')} గారు, మీ ప్రొఫైల్ active public search నుంచి దాచబడింది. Stored records erase request కోసం /privacy లోని contact ను సంప్రదించండి."
    # The lost-contact sentence is conditional on there being one, in both
    # languages: a member who never accepted a contact must not be told they lost
    # one. The restore message already works this way.
    if contact_was_revoked:
        msg += (" మీరు ఆమోదించిన సంప్రదింపు అనుమతి ఇకపై ఉండదు — తరువాత ప్రొఫైల్ మళ్లీ చూపించినా "
                "ఆ సంబంధం తిరిగి రాదు.")
    msg += " బయట save చేసిన copies ను తిరిగి తీసుకోలేము."
    msg_en = ((f"Your account is closed and hidden from search now. On {_due_day} (UTC) your data is erased permanently: "
               "your name, phone, email, password, profile details, photographs, the registration draft, verification "
               "documents, and the note text on the interest requests you sent or received. "
               "What stays after that date: an account id that holds no personal data; your interest requests, with the "
               "note blanked and you shown as \"Removed member\", so the other member's record and the credit audit stay "
               "true; and the financial record of your payments that tax law requires us to keep - the amount, the status and the provider reference against an account id that carries no personal data, with no name and no phone on it. "
               "Credits are not paid out in cash and cannot be used once the account is erased. "
               f"Until {_due_day} you can sign in and restore the account; after that date the data cannot be brought back."
               if intent == "delete" else
               ("Congratulations. Your profile is hidden from active public search. For a separate data-erasure request, use the privacy contact on /privacy."
               if is_married_here or is_married_offline else
               "Your profile is hidden from active public search. This action does not erase all stored records; use the privacy contact on /privacy for an erasure request."))
              + (" Contact you had already accepted ends here for good: showing your profile again will not bring that connection back."
                 if contact_was_revoked else "")
              + " Copies already saved or shared outside the service cannot be recalled.")

    # Revoke consent, end every session, then persist - in that order, inside one
    # try, so any failure before the deletion is durable rolls back to the member
    # they were, including their contact grants. Only the token bump is one-way: if
    # the persist fails after it, the member is merely logged out, which signing in
    # again fixes. Logging someone out by mistake is benign; leaving a deleted
    # member a live session is not.
    unlock_state = None
    session_ended = False
    try:
        import smart12 as _SMART12
        revoke_result = _SMART12.revoke_contact_access(clean_id)
        if not revoke_result.get("success"):
            raise RuntimeError("contact access could not be revoked")
        unlock_state = revoke_result.get("snapshot")
        if ends_session:
            revoke_all_tokens(clean_id)
            session_ended = True
        if not _persist_core_state():
            raise RuntimeError("deletion could not be saved")
    except HTTPException:
        raise
    except Exception as exc:
        print("[DELETE] %s failed for %s: %s" % ("post-session" if session_ended else "pre-session", clean_id, str(exc)[:160]))
        if not _rollback_deletion(unlock_state):
            raise HTTPException(503, "Deletion could not be rolled back safely; support intervention is required.")
        if session_ended:
            # The token bump is the one step that cannot be undone. Say exactly that
            # instead of claiming nothing changed.
            raise HTTPException(503, "Your session was ended and nothing else was changed. Please sign in again and retry.")
        raise HTTPException(503, "Nothing was changed. Please try again.")

    # The change is durable, so the row can be written: never claim an action the
    # rollback undid.
    MEMBER_AUDIT.record(
        "delete" if ends_session else "hide", clean_id, actor_kind, actor_id,
        "%s %s" % (request.method, request.url.path),
        from_status=str(user_before.get("status") or ""),
        to_status=str(user.get("status") or ""),
        # deleted_at is carried here explicitly. The restore route pops it from the
        # member row, so after a member comes back this row is the only surviving
        # copy of when they left.
        details={"intent": intent, "reason": reason,
                 "deleted_at": str(user.get("deleted_at") or ""),
                 "contact_access_revoked": contact_was_revoked},
    )

    return {
        "success": True,
        "tsap_id": clean_id,
        "message_telugu": msg,
        "message_en": msg_en,
        "profile_visibility": "hidden",
        "intent": intent,
        "session_ended": session_ended,
        "contact_access_revoked": contact_was_revoked,
        "is_married": is_married_here or is_married_offline,
        "congratulations": is_married_here,
        # A delete is an erasure with a stated grace window. The member is told
        # the exact date here, and the same date is what the sweep reads.
        "erasure": ({"state": ERASURE.STATE_PENDING,
                     "requested_at": user.get("erasure_requested_at"),
                     "due_at": user.get("erasure_due_at"),
                     "grace_days": ERASURE.grace_days(),
                     "restorable_until": user.get("erasure_due_at"),
                     "erased": ERASURE_NOTICE["erased"],
                     "kept": ERASURE_NOTICE["kept"]}
                    if intent == "delete" else None),
    }


@app.post("/api/profile/{tsap_id}/restore")
@app.post("/api/user/restore-visibility")
def restore_profile_visibility(payload: dict, request: Request, tsap_id: Optional[str] = None,
                              response: Response = None):
    """Member-initiated undo of "Hide profile".

    Owner token required, so one member can never re-publish another member's
    profile. The profile returns to the status and approval it had when it was
    hidden. A hide made before the prior state was recorded has no trustworthy
    restore target, so that profile goes to the staff review queue instead of
    silently returning to public search.
    """
    # The one guarded route a closed-account credential must reach: this handler is how a
    # member who closed their account gets it back. Every other guarded route refuses the
    # credential, and the guard test enumerates them.
    _require_session_before_lookup(request, closed_door=True)
    d = payload or {}
    clean_id = str(tsap_id or d.get("tsap_id") or d.get("id") or "").strip().upper()
    user = _find_user(clean_id)
    if not user:
        raise HTTPException(404, f"Profile ID '{clean_id}' not found")
    # A closed account's credential opens exactly this route, for exactly its own
    # record. The promise made when the account was closed was "sign in and take
    # the account back", and this is the taking back; every other route still
    # treats that credential as nobody, because token_from_request refuses it.
    _closed_ident = closed_identity(request)
    _closed_self = bool(
        _closed_ident
        and str(_closed_ident.get("tsap_id") or "").strip().upper() == clean_id
        and _closed_account_window(user)
    )
    if _closed_self:
        actor_kind, actor_id = "member", clean_id
    else:
        actor_kind, actor_id = _lifecycle_actor(request, clean_id)
    if EOPS.has_active_legal_hold(clean_id):
        raise HTTPException(423, "This profile has an active legal/dispute hold; changes are paused until the investigation concludes.")
    if ERASURE.is_erased(user):
        _erased_on = str(user.get("erased_at") or "")[:10]
        raise HTTPException(409, {
            "error": "account_erased",
            "message_en": ("This account was erased on %s and nothing is left to restore. "
                           "You can register again with a new profile." % (_erased_on or "the date recorded")),
            "message_telugu": ("ఈ ఖాతా %s నాడు తొలగించబడింది; తిరిగి పొందడానికి ఏమీ లేదు. "
                               "కొత్త ప్రొఫైల్‌తో మళ్లీ register చేసుకోవచ్చు." % (_erased_on or "నమోదైన తేది")),
        })

    if ERASURE.is_pending(user) and clean_id in ERASURE_LEDGER.erased_ids():
        # The sweep has begun: the intent is already in the ledger and this route cannot take
        # it back. Refusing is the only honest answer. Accepting the cancel and letting the
        # restore put the person back would be undone by the next sweep or by a replay after a
        # restore, and the member would have been told their cancel worked.
        #
        # The date is on the row at this moment, so it is stated rather than referred to: a
        # member tapping cancel is not reading carefully, and "the date you were given" sends
        # them looking for a date they cannot see from here. Same rendering as the
        # erased-account refusal above, so the two screens name the day the same way.
        _due = str(user.get("erasure_due_at") or "").strip()[:10]
        _en = ("Your erasure has started and can no longer be cancelled. "
               + ("The account will be erased on %s. " % _due if _due else "")
               + "If this is a mistake, contact support now.")
        _te = ("మీ ఖాతా తొలగింపు మొదలైంది; ఇక రద్దు చేయలేరు. "
               + ("%s నాడు ఖాతా తొలగించబడుతుంది. " % _due if _due else "")
               + "ఇది పొరపాటు అయితే ఇప్పుడే సపోర్ట్‌ను సంప్రదించండి.")
        raise HTTPException(409, {"reason": "erasure_started", "message_en": _en, "message_te": _te})

    status = str(user.get("status") or "").strip().lower()
    if user.get("is_banned") or status == "banned":
        raise HTTPException(403, "A profile removed by the site team cannot be re-listed from here. Please contact support.")
    if status not in {"deleted", "married_fixed", "hidden"}:
        raise HTTPException(409, "This profile is not hidden, so there is nothing to restore.")

    # A member undoing a staff decision about themselves is not a restore, it is a
    # member overruling the team. The trail is what makes this checkable: the most
    # recent removal says who caused it, and only the team can undo their own.
    last_removal = MEMBER_AUDIT.last_removal(clean_id)
    if last_removal and str(last_removal.get("actor_kind") or "") == "staff" and actor_kind != "staff":
        raise HTTPException(403, {
            "reason": "removed_by_staff",
            "message_en": "This profile was removed by the site team, so it cannot be re-listed from here. Contact support and they can restore it.",
            "message_te": "ఈ ప్రొఫైల్‌ను సైట్ టీమ్ తీసేసింది, అందుకే ఇక్కడ నుంచి మళ్లీ చూపించలేరు. Support ను సంప్రదించండి — వాళ్లు తిరిగి పెట్టగలరు.",
        })

    user_before = copy.deepcopy(user)
    interests_before = copy.deepcopy(DB_INTERESTS)
    prior_status = str(user.get("hidden_from_status") or "").strip().lower()
    prior_approved = user.get("hidden_from_is_approved")
    prior_approved_flag = user.get("hidden_from_approved")
    restores_to_listing = (
        prior_status in {"active", "approved"}
        and prior_approved is not False
        and prior_approved_flag is not False
    )

    # Undo a scheduled erasure, not just the hiding: the member came back inside
    # the window they were told about, so the erasure must not run.
    erasure_cancelled = ERASURE.cancel(user)
    user["is_active"] = True
    user["restored_at"] = datetime.utcnow().isoformat()
    if restores_to_listing:
        user["status"] = prior_status if prior_status in {"active", "approved"} else "active"
        user["is_approved"] = True
        user["approved"] = True
        user.pop("deleted_at", None)
    else:
        # No recorded prior state: the safe landing place is staff review.
        user["status"] = "pending"
        user["is_approved"] = False
        user["approved"] = False
    for key in ("hidden_from_status", "hidden_from_is_approved", "hidden_from_approved"):
        user.pop(key, None)

    # Reopen the requests this deletion closed. A member who comes back should not
    # leave the other side holding a dead request and a spent credit for a decision
    # they never made. Only rows this deletion closed (revoked_reason
    # profile_deactivated) whose prior status was pending reopen, in both
    # directions, and only while the other party is still active: reopening a
    # request to a deactivated profile would hand back a dead row. No credit is
    # returned because closing a pending request never consumed one.
    reopened = 0
    not_reopened = 0
    # Accepted contact closed by the deletion that is being undone. The row is
    # already revoked at this point, so read the remembered prior status.
    had_accepted_contacts = any(
        isinstance(i, dict)
        and str(i.get("revoked_reason") or "") == "profile_deactivated"
        and str(i.get("status_before_deactivation") or "") == "accepted"
        for i in interests_before)
    for interest in DB_INTERESTS:
        if not isinstance(interest, dict):
            continue
        if str(interest.get("revoked_reason") or "") != "profile_deactivated":
            continue
        if str(interest.get("status_before_deactivation") or "") != "pending":
            continue
        parties = {str(interest.get("from_id", "")).upper(), str(interest.get("to_id", "")).upper()}
        if clean_id not in parties:
            continue
        other_id = next((p for p in parties if p != clean_id), "")
        other = _find_user(other_id)
        if (not other or str(other.get("status") or "").strip().lower() in {"deleted", "married_fixed"}
                or other.get("is_active") is False):
            not_reopened += 1
            continue
        interest["status"] = "pending"
        interest.pop("revoked_at", None)
        interest.pop("revoked_reason", None)
        interest.pop("status_before_deactivation", None)
        reopened += 1

    if not _persist_core_state():
        user.clear()
        user.update(user_before)
        DB_INTERESTS[:] = interests_before
        raise HTTPException(503, "The profile could not be restored safely. Please try again.")

    MEMBER_AUDIT.record(
        "restore", clean_id, actor_kind, actor_id,
        "%s %s" % (request.method, request.url.path),
        from_status=str(user_before.get("status") or ""),
        to_status=str(user.get("status") or ""),
        details={"restored_to_listing": bool(restores_to_listing),
                 "reopened_requests": reopened,
                 "not_reopened_requests": not_reopened},
    )

    if restores_to_listing:
        message_en = "Your profile is visible to members again."
        message_te = "మీ ప్రొఫైల్ మళ్లీ సభ్యులకు కనిపిస్తుంది."
    else:
        message_en = "Your profile is back in the review queue. It becomes visible after the team reviews it."
        message_te = "మీ ప్రొఫైల్ మళ్లీ రివ్యూ క్యూలో ఉంది. టీమ్ రివ్యూ చేసిన తర్వాత కనిపిస్తుంది."
    # The counts and the permanent loss are stated in both languages, or the Telugu
    # reader is told less about their own account than the English reader.
    if reopened:
        message_en += f" {reopened} request(s) closed when you hid your profile are open again."
        message_te += f" మీ ప్రొఫైల్ దాచినప్పుడు మూసిన {reopened} రిక్వెస్ట్‌లు మళ్లీ తెరిచాయి."
    if not_reopened:
        message_en += f" {not_reopened} could not be reopened because the other profile is no longer active."
        message_te += f" {not_reopened} రిక్వెస్ట్‌లు తిరిగి తెరవలేకపోయాం — ఎదుటి ప్రొఫైల్ ఇప్పుడు యాక్టివ్‌గా లేదు."
    if had_accepted_contacts:
        message_en += " Contact you had already accepted is not restored; those connections stay closed."
        message_te += " మీరు ఇప్పటికే ఆమోదించిన సంప్రదింపు అనుమతులు తిరిగి రావు — ఆ సంబంధాలు మూసుకుపోయినట్టే ఉంటాయి."
    if erasure_cancelled:
        message_en += " The scheduled erasure of this account is cancelled; your data stays with the account."
        message_te += " ఖాతా తొలగింపు షెడ్యూల్ రద్దు అయింది; మీ డేటా ఖాతాతోనే ఉంటుంది."
    _restored = {
        "success": True,
        "tsap_id": clean_id,
        "profile_visibility": "visible" if restores_to_listing else "pending_review",
        "needs_review": not restores_to_listing,
        "reopened_requests": reopened,
        "not_reopened_requests": not_reopened,
        "accepted_contacts_not_restored": had_accepted_contacts,
        "erasure_cancelled": erasure_cancelled,
        "message_en": message_en,
        "message_telugu": message_te,
    }
    if _closed_self:
        # Came back through the closed screen: hand over a live session in the same
        # response, so taking the account back finishes in one action instead of
        # asking the member to sign in twice.
        _live_token = sign_token(clean_id)
        _set_member_session_cookie(response, _live_token)
        _restored["auth_token"] = _browser_auth_token(_live_token)
        _restored["session_restored"] = True
    return _restored


@app.get("/api/matches/smart-alerts")
@app.get("/api/smart-alerts")
def smart_matches_alerts(tsap_id: Optional[str] = None, caste: Optional[str] = None,
                        gender: Optional[str] = None, request: Request = None):
    """Share available approved profile listings; never predict compatibility."""
    _require_session_before_lookup(request)
    user = _find_user(str(tsap_id or "").strip().upper()) if tsap_id else None
    if tsap_id and not user:
        raise HTTPException(404, "Profile not found")
    if user:
        require_owner(request, str(user.get("tsap_id", "")))

    target_gender = "Groom" if user and user.get("gender") == "Bride" else (
        "Bride" if user and user.get("gender") == "Groom" else gender)
    target_caste = user.get("caste") if user else caste
    all_candidates = [
        profile for profile in DB_USERS
        if _is_approved_profile(profile)
        and (not target_gender or profile.get("gender") == target_gender)
        and (not user or (profile.get("tsap_id") != user.get("tsap_id")
                          and not safety.is_blocked(user.get("tsap_id", ""), profile.get("tsap_id", ""), DB_BLOCKS)))
    ]
    candidates = [profile for profile in all_candidates
                  if not target_caste or profile.get("caste") == target_caste]
    candidates.sort(key=lambda profile: (str(profile.get("created_at") or ""),
                                         str(profile.get("tsap_id") or "")), reverse=True)
    recent_cutoff = datetime.now(timezone.utc) - timedelta(days=14)
    recent_count = 0
    for profile in candidates:
        try:
            created = profile.get("created_at")
            created = created if isinstance(created, datetime) else datetime.fromisoformat(str(created).replace("Z", "+00:00"))
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            recent_count += created >= recent_cutoff
        except (TypeError, ValueError, OverflowError):
            continue

    # Anonymous callers (no tsap_id) get teaser rows; a signed-in member gets full rows.
    _row_builder = _daily_row if _member_viewer(request) else _public_teaser
    top_picks = [_row_builder(profile) for profile in candidates[:4]]
    caste_label = target_caste or "All communities"
    digest_msg_te = f"🔔 మన వివాహ: పరిశీలించడానికి {len(top_picks)} ప్రొఫైళ్లు ఉన్నాయి. వివరాలు సభ్యులు అందించినవి; వాటిని స్వతంత్రంగా నిర్ధారించండి."
    digest_msg_en = f"🔔 Mana Vivaha: {len(top_picks)} profiles are available to review. Details are member-provided; please verify them independently."
    wa_text = f"💍 మన వివాహ — అందుబాటులో ఉన్న profiles\n{digest_msg_te}\n\n👉 వివరాలు చూడండి: https://manavivaha.in/matches"

    return {
        "success": True,
        "user_id": user.get("tsap_id") if user else None,
        "candidate_count": len(candidates),
        "recent_profiles_count": recent_count,
        "target_caste": caste_label,
        "target_gender": target_gender or "All",
        "top_picks": top_picks,
        "ranking_basis": "creation_time_descending",
        "compatibility_score_calculated": False,
        "digest_message_telugu": digest_msg_te,
        "digest_message_en": digest_msg_en,
        "whatsapp_share_url": f"https://wa.me/?text={urllib.parse.quote(wa_text)}",
    }


def _approved_profile_404() -> HTTPException:
    """🌐 Telugu-first 404 for approved-member routes (English gloss kept for operators)."""
    return HTTPException(404, "⚠️ Approved member profile not found — ఆమోదించబడిన ప్రొఫైల్ దొరకలేదు. TSAP ID check చెయ్యండి.")


# 🏡 "Housewife / Homemaker (గృహిణి)" describes a woman's work. A Groom profile
# must never carry it — the UI hides the option per gender, and this guard keeps
# stale clients, cached pages and direct API calls from storing it anyway.
_HOMEMAKER_TERMS = ("housewife", "homemaker", "\u0c17\u0c43\u0c39\u0c3f\u0c23\u0c3f")


def _is_homemaker_occupation(value: object) -> bool:
    text = str(value or "").strip().lower()
    return any(term in text for term in _HOMEMAKER_TERMS)


_GROOM_HOMEMAKER_DETAIL = (
    "\u26a0\ufe0f Housewife / Homemaker (\u0c17\u0c43\u0c39\u0c3f\u0c23\u0c3f) does not apply to a Groom profile — "
            "\u0c35\u0c30\u0c41\u0c21\u0c3f \u0c2a\u0c4d\u0c30\u0c4a\u0c2b\u0c48\u0c32\u0c4d\u0c15\u0c41 \u2018\u0c17\u0c43\u0c39\u0c3f\u0c23\u0c3f / Housewife\u2019 "
            "\u0c0e\u0c02\u0c2a\u0c3f\u0c15 \u0c35\u0c30\u0c4d\u0c24\u0c3f\u0c02\u0c1a\u0c26\u0c41. "
            "Choose the work that describes this member — "
            "\u0c0e \u0c35\u0c4d\u0c2f\u0c15\u0c4d\u0c24\u0c3f\u0c15\u0c3f \u0c38\u0c30\u0c2f\u0c47 \u0c09\u0c26\u0c4d\u0c2f\u0c4b\u0c17\u0c02 \u0c0e\u0c02\u0c1a\u0c41\u0c15\u0c4b\u0c02\u0c21\u0c3f."
)


def _reject_groom_homemaker(gender: object, job: object = "", work_type: object = "") -> None:
    """Block the one occupation that can only ever belong to a bride."""
    if str(gender or "").strip().lower() != "groom":
        return
    if _is_homemaker_occupation(job) or _is_homemaker_occupation(work_type):
        raise HTTPException(400, _GROOM_HOMEMAKER_DETAIL)


@app.get("/api/matches/{tsap_id}")
def get_matches(tsap_id: str, min_score: int = 70, limit: int = 20, caste_filter: Optional[str] = None,
                education: Optional[str] = None, district: Optional[str] = None, salary_min: int = 0,
                salary_max: int = 0, verified_only: bool = False, photo_only: bool = False,
                marital_status: Optional[str] = None, dosham: Optional[str] = None, offset: int = 0,
                sort: str = "", request: Request = None):
    """Owner-only candidate list.

    Two orders exist and the response names the one it used. Default is
    newest-first. With MANA_VIVAHA_MATCH_SCORE_ENABLED=1 the default becomes the
    explainable compatibility score (score-v1) and ``sort=newest`` keeps the old
    order; the score never hides a profile, and every row carries the parts that
    produced its position.
    """
    clean_id = str(tsap_id or "").strip().upper()
    user = _find_user(clean_id)
    if not _is_approved_profile(user):
        raise _approved_profile_404()
    require_owner(request, clean_id)

    # Keep old query parameters bounded for clients, but deliberately do not use a score threshold.
    clamp_int(min_score, "min_score", 0, 100, 70)
    limit = clamp_int(limit, "limit", 1, 50, 20)
    offset = clamp_int(offset, "offset", 0, 10000, 0)

    # Compatibility score (score-v1). Off unless the operator sets the flag: the
    # flag-off path below is untouched, so no member sees a different list until
    # it is turned on deliberately. Decided here because it also decides whether
    # the route may pre-filter the pool at all (see preferences_applied).
    import match_score as _MS
    score_sort = _MS.score_enabled() and req_choice(
        sort or "score", "sort", ("score", "newest"), required=False, default="score") == "score"

    all_profiles = [p for p in DB_USERS if _is_approved_profile(p)
                    and not safety.is_blocked(clean_id, p.get("tsap_id", ""), DB_BLOCKS)
                    and p.get("tsap_id") != clean_id]
    if caste_filter:
        all_profiles = [p for p in all_profiles if p.get("caste") == caste_filter]
    filters = {"education": education, "district": district, "marital_status": marital_status, "dosham": dosham,
               "salary_min": salary_min or None, "salary_max": salary_max or None,
               "verified_only": bool(verified_only), "photo_only": bool(photo_only)}
    if any(value for value in filters.values()):
        all_profiles = [p for p in all_profiles if matches_filters(p, filters)]

    # The member's own saved choices. This route used to skip them entirely and
    # return the pool by recency, so a member who asked for an age band was shown
    # a profile outside it and had no way to tell the filter had not been applied.
    #
    # This filter runs with the engine flag OFF, which is production today. With
    # the score ON it must not run either: the score is the ranker, and a hard
    # filter here would hide exactly the profiles the score is supposed to rank
    # down instead of removing - two rankers disagreeing about the pool is how a
    # member sees an empty page and is told nobody matches.
    # With the fit flag ON it deliberately does not run, because the intent is
    # that the engine applies the same choices inside the ranker. That intent is
    # NOT true on this tree: the ranker this route calls,
    # topmatch.find_top_matches_v2, has no engine hook here, so with the flag on
    # the route still ignores saved choices. The hook lands in its own patch;
    # until it does, "the flag covers it" would be a comment that is false about
    # the tree it sits in.
    saved_prefs = user.get("partner_preferences")
    saved_prefs = saved_prefs if isinstance(saved_prefs, dict) else {}
    preferences_applied = bool(saved_prefs) and not _match_fit_enabled() and not score_sort
    if preferences_applied:
        all_profiles = [p for p in all_profiles
                        if _evaluate_partner_preferences_match(user, saved_prefs, p)[0]]

    # Compatibility score (score-v1) ordering: one pass over the pool this route
    # already filtered.
    match_scores: Dict[str, dict] = {}
    if score_sort:
        # One pass over the pool this route already filtered. The decay clock is a
        # day bucket, so two page requests on the same day cannot disagree about
        # the order (which is what would duplicate or skip rows across pages).
        score_as_of = _MS.as_of_bucket()
        signal_index = _MS.build_signal_index(clean_id, DB_INTERESTS, DB_VIEWS)
        scored = []
        for candidate in topmatch.audience_profiles(user, all_profiles):
            candidate_id = str(candidate.get("tsap_id") or "").upper()
            # A birth field this viewer may not see is not read at all: the
            # jathakam part then reports the same generic absence it reports for a
            # member who never filled one in.
            birth_visible = PROFILE_GRANTS.birth_public_visible(candidate_id, clean_id)
            scored.append((_MS.score_pair(user, candidate, as_of=score_as_of,
                                          signals=signal_index.get(candidate_id, ()),
                                          birth_visible=birth_visible), candidate))
        scored.sort(key=lambda item: _MS.sort_key(item[0], item[1]))
        rows = []
        for pair_score, candidate in scored[offset:offset + limit]:
            comparison = topmatch.score_match_v2(user, candidate)
            match_scores[str(candidate.get("tsap_id") or "").upper()] = _MS.public_block(pair_score)
            rows.append({"profile": candidate,
                         "observations": comparison["observations"],
                         "observations_te": comparison["observations_te"],
                         "differences": comparison["differences"],
                         "differences_te": comparison["differences_te"],
                         "preferences": comparison["preferences"]})
    else:
        rows = topmatch.find_top_matches_v2(user, all_profiles, limit=limit + offset)[offset:]
    safe_rows = []
    for match in rows:
        profile = match.get("profile") or {}
        row = dict(safe_user(profile))
        private_photo = bool(profile.get("photo_private") or profile.get("privacy_mode") == "private")
        raw_photo_values = profile.get("photo_urls", []) if isinstance(profile.get("photo_urls"), list) else []
        approved_photo_values = [spotlight._profile_photo_url(value) for value in [
            *raw_photo_values, profile.get("photo_url")
        ]]
        public_photo_values = list(dict.fromkeys(value for value in approved_photo_values if value)) \
            if profile.get("photo_status") == "approved" and not private_photo else []
        # Same rule as the photo route: a member who restricted their photo to named
        # viewers is not advertised as having an openable photo in someone else's
        # matches list.
        public_photo_values = PROFILE_GRANTS.photo_urls_for_viewer(
            profile.get("tsap_id"), clean_id, public_photo_values)
        # The comparison text is built from the raw record, so a member who
        # restricted their birth details was still quoted in another member's
        # observations ("Both profiles list Rohini for birth star") while the
        # profile payload withheld the same value. Rebuild the comparison from
        # the record this viewer may see, so the row cannot carry what the
        # profile withholds. Found by the score's rank-leak test; fixed here for
        # both orders, because the row is the same serializer either way.
        birth_hidden = not PROFILE_GRANTS.birth_public_visible(
            str(profile.get("tsap_id") or "").upper(), clean_id)
        if birth_hidden:
            visible_profile = {key: value for key, value in profile.items()
                               if key not in ("star", "rasi", "gothram", "dosham")}
            comparison = topmatch.score_match_v2(user, visible_profile)
            match = dict(match,
                         observations=comparison.get("observations", []),
                         observations_te=comparison.get("observations_te", []),
                         differences=comparison.get("differences", []),
                         differences_te=comparison.get("differences_te", []),
                         preferences=comparison.get("preferences", []))
        row.update({
            "observations": match.get("observations", []),
            "observations_te": match.get("observations_te", []),
            "differences": match.get("differences", []),
            "differences_te": match.get("differences_te", []),
            "preference_checks": match.get("preferences", []),
            "has_photo": bool(public_photo_values),
            "photo_urls": public_photo_values,
            "photo_url": public_photo_values[0] if public_photo_values else "",
            "is_verified": safety.has_verification_evidence(profile),
            "verification": safety.verification_badge(profile)["level"],
            "quality_percent": profile_completeness(profile).get("percent", 0),
            "is_photo_blur": private_photo,
        })
        # Why this profile sits where it sits: the score's parts, with the facts
        # each one was read from. Absent - not null - when the score is off, so the
        # flag-off response is byte-identical to the one this route shipped before.
        if score_sort:
            row["match_score"] = match_scores.get(str(profile.get("tsap_id") or "").upper())
        safe_rows.append(row)

    # Which rule produced this list, said in the response rather than left to the
    # reader. A member with no saved choices and a member whose saved choices
    # excluded everyone must never look the same to a caller. The flag-on basis is
    # not claimed here: without the hook in the ranker the list is recency there
    # too, and naming a rule the order did not use is the defect this whole route
    # fix exists to remove.
    # An empty list says nothing about which choice emptied it: naming the cause
    # needs match_fit.empty_state, which lives in the engine series and is not on
    # this tree. Saying "nothing found" without a reason is honest; guessing the
    # reason is not, so the naming lands with the engine rather than here.
    ranking_basis = ("compatibility_score_v1" if score_sort else
                     ("saved_preferences_then_recency" if preferences_applied
                      else "creation_time_descending"))

    return {"user_id": clean_id, "total_found": len(safe_rows), "matches": safe_rows,
            "filter": caste_filter or "All", "ranking_basis": ranking_basis,
            "preferences_applied": bool(preferences_applied),
            "compatibility_score_calculated": bool(score_sort),
            "compatibility_score_version": "score-v1" if score_sort else None,
            "min_score_ignored": True,
            "contact_locked": True,
            "contact_note_telugu": "🔒 Public profile లో contact details చూపించము. Profile owner accept చేసిన తర్వాత accepted-request account views లో అందుబాటులోకి వస్తాయి; paid plan consent‌ను bypass చేయదు."}

@app.get("/api/matches/{viewer_id}/score/{candidate_id}")
def get_pair_score(viewer_id: str, candidate_id: str, request: Request = None):
    """Why this pair is where it is: the whole score for one member and one candidate.

    Owner-only, and only while the score is on: with the flag off this route does
    not exist, so nothing new is reachable on a tree that has not turned it on.
    The payload is the same block the list row carries, so the sheet and the list
    cannot disagree about a number.
    """
    import match_score as _MS
    if not _MS.score_enabled():
        raise _approved_profile_404()
    viewer_key = str(viewer_id or "").strip().upper()
    other_key = str(candidate_id or "").strip().upper()
    # Auth first: a caller who is not this member learns nothing about whether the
    # id exists.
    require_owner(request, viewer_key)
    viewer = _find_user(viewer_key)
    if not _is_approved_profile(viewer):
        raise _approved_profile_404()
    candidate = _find_user(other_key)
    if not _is_approved_profile(candidate) or other_key == viewer_key:
        raise _approved_profile_404()
    if safety.is_blocked(viewer_key, other_key, DB_BLOCKS):
        raise _approved_profile_404()
    signal_index = _MS.build_signal_index(viewer_key, DB_INTERESTS, DB_VIEWS)
    birth_visible = PROFILE_GRANTS.birth_public_visible(other_key, viewer_key, surface="match_score_pair")
    pair_score = _MS.score_pair(viewer, candidate, as_of=_MS.as_of_bucket(),
                                signals=signal_index.get(other_key, ()),
                                birth_visible=birth_visible)
    return {"viewer_id": viewer_key, "candidate_id": other_key,
            "match_score": _MS.public_block(pair_score),
            "notice": "This score orders the list. It is not a verdict on either member.",
            "notice_telugu": "ఈ score list order కోసం మాత్రమే. ఇది ఎవరి గురించి తీర్పు కాదు."}


@app.post("/api/credits/deduct/{tsap_id}")
def deduct_credit_api(tsap_id: str, target_id: str = "", request: Request = None):
    """
    🐞 FIX (policy "numbers ivvavu"): mundu ee endpoint credit teesukuni **fake number "98480xxxxx"** ichedi.
    Ippudu numbers credit tho ammamu — credit kooda deduct avvadu.
    """
    require_owner(request, tsap_id)   # 🛡️ IDOR fix
    return JSONResponse(status_code=410, content={
        "success": False, "deprecated": True,
        "message_telugu": ("🔒 Contact details కు paid credits నేరుగా access ఇవ్వవు. Interest పంపండి; profile owner accept చేసిన తర్వాత accepted-request account flows లో వివరాలు అందుబాటులోకి వస్తాయి."),
        "how_to_unlock": ["1️⃣ Interest పంపండి (మొదటి 3 requests FREE)", "2️⃣ Profile owner స్వయంగా accept చేయాలి (consent)",
                          "3️⃣ Accept అయిన request లో contact details చూడండి; WhatsApp notification delivery హామీ లేదు"],
        "pay_url": "/pricing"})

@app.post("/api/payment/webhook", include_in_schema=False)
async def payment_webhook(request: Request = None):
    """Retired legacy payment callback.

    Credits must only be fulfilled through the PayPro order state machine at
    ``/api/pay/webhook``.  Keeping the old parameter-driven route alive, even
    for an unconfigured/manual environment, creates an unsigned money-mutation
    primitive.  Return a deterministic 410 instead of parsing caller-supplied
    identity, amount, plan, or payment IDs.
    """
    abuse_log("legacy_webhook_retired", "/api/payment/webhook")
    abuse_count("webhook_rejected")
    return JSONResponse(status_code=410, content={
        "success": False,
        "error": "legacy_webhook_retired",
        "message_en": "This payment callback is retired. Create an order and use the signed provider webhook.",
        "message_telugu": "ఈ పాత payment callback నిలిపివేయబడింది. ముందుగా order create చేసి signed provider webhook మాత్రమే ఉపయోగించండి.",
        "replacement": "/api/pay/webhook",
    })

@app.get("/api/referral/leaderboard")
def leaderboard(period: str = "all", limit: int = 10):
    """🏆 Top referrers — period: all | week | month | today (telugu labels తో).
    🔒 R2.3 privacy lock (REFERRAL_RULES.md §13/§15): public board is OPT-IN,
    masked names + paid counts only — no tsap_id, no referral codes, no rupee
    amounts, no member-count leak, and the any-member ?me= probe is retired."""
    # 🐞 FIX (B08): period='JUNK' accept ayye (empty board) + limit=-5/1e9 unvalidated
    period = req_choice(period or "all", "period", ("all", "today", "week", "month"), required=False, default="all")
    limit = clamp_int(limit, "limit", 1, 50, 10)
    active_referrers = [u for u in DB_USERS if _is_approved_profile(u)]
    board = get_leaderboard(active_referrers, limit=limit, period=period)
    return {"success": True, "period": period, "leaderboard": board,
            "reward_note": "Leaderboard is for recognition; no additional cash prize is promised.",
            # 🏆 Telugu lo kuda ade honest line — leaderboard recognition eh, cash prize kaadu.
            "prize_telugu": "ఈ leaderboard గుర్తింపు కోసం మాత్రమే. దీని వల్ల అదనపు నగదు బహుమతి లేదా హామీ ఏదీ లేదు."}


@app.post("/api/me/{tsap_id}/referral-leaderboard-opt-in")
def referral_leaderboard_opt_in(tsap_id: str, payload: dict = Body(default={}), request: Request = None):
    """🔒 R2.3 (REFERRAL_RULES.md §13): leaderboard visibility is OPT-IN.
    Owner matrame తమ referral leaderboard visibility ni on/off cheyagalaru."""
    clean_id = str(tsap_id or "").strip().upper()
    require_owner(request, clean_id)  # auth first: anon/non-owner get 401 regardless of existence (no oracle)
    user = _find_user(clean_id)
    if not user:
        raise HTTPException(404, f"Profile {clean_id} not found")
    opt_in = req_bool_strict((payload or {}).get("opt_in") if isinstance(payload, dict) else None, "opt_in")
    stats = user.setdefault("referral_stats", {})
    previous_opt_in = bool(stats.get("leaderboard_opt_in"))
    stats["leaderboard_opt_in"] = opt_in
    if not _persist_core_state():
        stats["leaderboard_opt_in"] = previous_opt_in
        raise HTTPException(503, "Leaderboard preference could not be saved safely. Please try again.")
    return {"success": True, "tsap_id": clean_id, "leaderboard_opt_in": opt_in,
            "message_en": ("You are now visible on the referral leaderboard with a masked name."
                           if opt_in else "You have been removed from the referral leaderboard."),
            "message_telugu": ("మీరు ఇప్పుడు referral leaderboard లో masked పేరుతో కనిపిస్తారు."
                               if opt_in else "మిమ్మల్ని referral leaderboard నుండి తొలగించాం.")}


# ═══════════════════ 🤝 REFERRAL 2.0 — DASHBOARD / SHARE / PAYOUT ═══════════════════

@app.get("/api/referral/lookup")
def referral_lookup(q: str = "", request: Request = None):
    """Resolve a public referral code, or an owner-authenticated private lookup.

    Phone fragments were previously a public directory. They are now exact
    owner-authenticated lookups only; public callers may use an opaque referral
    code/alias and only an approved, referral-enabled profile is returned.
    """
    query = clean(q, 80, "referral_lookup")
    if not query:
        raise HTTPException(400, "Referral code required")
    raw_upper = query.upper()
    digits_only = re.sub(r"[^0-9]", "", query)
    is_phone_query = bool(digits_only) and len(digits_only) >= 7 and not re.search(r"[A-Za-z]", query)
    identity = token_from_request(request)
    target = None
    private_owner_lookup = False

    if is_phone_query:
        # Never reveal whether a phone exists to an unauthenticated caller.
        if auth_enforced() and not identity:
            raise HTTPException(401, "🔒 Referral lookup కోసం మీ account లోకి login చెయ్యండి")
        if digits_only.startswith("91") and len(digits_only) == 12:
            digits_only = digits_only[2:]
        if digits_only.startswith("0") and len(digits_only) == 11:
            digits_only = digits_only[1:]
        if len(digits_only) != 10 or not PHONE_RE.match(digits_only):
            raise HTTPException(404, "Referral profile not found")
        target = next((u for u in DB_USERS
                       if re.sub(r"[^0-9]", "", str(u.get("phone", ""))) == digits_only), None)
        if not target:
            raise HTTPException(404, "Referral profile not found")
        require_owner(request, str(target.get("tsap_id", "")))
        private_owner_lookup = True
    else:
        # Public resolution accepts only the referral code or its explicit
        # legacy alias. TSAP IDs remain usable by the share image routes but do
        # not become a public name-search directory.
        target = next((u for u in DB_USERS
                       if str(u.get("referral_code", "")).upper() == raw_upper
                       or str(u.get("referral_alias", "")).upper() == raw_upper), None)
        if not target or not _is_public_referral_profile(target):
            raise HTTPException(404, "Referral profile not found")

    ensure_referrer_profile(target, DB_USERS)
    if not private_owner_lookup and not _is_public_referral_profile(target):
        raise HTTPException(404, "Referral profile not found")
    return {
        "success": True,
        "tsap_id": target.get("tsap_id"),
        "full_name": target.get("full_name") or target.get("name", ""),
        "referral_code": target.get("referral_code"),
        "referral_link": target.get("referral_link") or f"https://manavivaha.in/r/{target.get('referral_code')}",
        "private_owner_lookup": private_owner_lookup,
    }


def _user_or_404(tsap_id: str) -> Dict:
    raw = (tsap_id or "").strip()
    u = next((x for x in DB_USERS if x.get("tsap_id", "").upper() == raw.upper()), None)
    if u:
        return u
    # Check by referral code
    u = next((x for x in DB_USERS if str(x.get("referral_code", "")).upper() == raw.upper()), None)
    if u:
        return u
    # Check by phone
    clean_p = re.sub(r"\D", "", raw)
    if len(clean_p) >= 10:
        u = next((x for x in DB_USERS if str(x.get("phone", "")).endswith(clean_p[-10:])), None)
        if u:
            return u
    # Check via referral module finder
    try:
        u = referral_find_referrer(raw, DB_USERS)
        if u:
            return u
    except Exception:
        pass
    raise HTTPException(404, "User not found — ID లేదా రిఫరల్ కోడ్ సరిచూసుకోండి")


def _public_referral_target(value: str) -> Dict:
    """Resolve a referral asset target without allowing phone-number lookup."""
    raw = clean(value, 80, "referral_asset_target").strip()
    if not raw or re.fullmatch(r"\+?[0-9][0-9 .-]{6,}", raw):
        raise HTTPException(404, "Referral profile not found")
    compact = re.sub(r"[^A-Za-z0-9_-]", "", raw).upper()
    target = next((u for u in DB_USERS if str(u.get("tsap_id", "")).upper() == raw.upper()
                   or str(u.get("referral_code", "")).upper() == raw.upper()
                   or str(u.get("referral_alias", "")).upper() == raw.upper()
                   or re.sub(r"[^A-Za-z0-9_-]", "", str(u.get("tsap_id", ""))).upper() == compact), None)
    if not target or not _is_public_referral_profile(target):
        raise HTTPException(404, "Referral profile not found")
    return target


def _public_referral_validation(value: str) -> Dict:
    """Validate only an approved opaque code/alias on public landing routes.

    ``referral.validate_referral`` also supports legacy TSAP/phone inputs for
    internal registration attachment. It must not be reused directly by public
    validation/click endpoints because that would recreate the old phone
    directory and disclose pending-profile names.
    """
    raw = clean(value, 80, "public_referral_code").strip().upper()
    invalid = {"ok": False, "valid_code": False, "reason": "not_found", "code": raw,
               "message_telugu": "⚠️ ఈ referral code దొరకలేదు — code సరిగా చూసుకోండి"}
    if not raw or re.fullmatch(r"\+?[0-9][0-9 .-]{6,}", raw):
        return invalid
    target = next((u for u in DB_USERS
                   if str(u.get("referral_code", "")).upper() == raw
                   or str(u.get("referral_alias", "")).upper() == raw), None)
    if target:
        if not _is_public_referral_profile(target):
            return invalid
        return validate_referral(str(target.get("referral_code") or raw), DB_USERS)
    # Partner IDs are opaque referral identifiers too. Preserve that public
    # landing flow, while intentionally not accepting partner phone numbers.
    try:
        if RP19.get_partner(raw):
            return validate_referral(raw, DB_USERS)
    except Exception:
        pass
    return invalid


@app.get("/api/referral/earnings-card")
def referral_earnings_card_public(
    code: str = "",
    name: str = "",
    amount: int = 0,
    paid_count: int = 0,
    tier: str = "",
    format: str = "story",
):
    """Legacy URL now returns a real referral QR poster; caller display fields are ignored."""
    # Do not let query parameters manufacture earnings, payout proof, tiers, or names.
    # Use the same public eligibility boundary as the share/poster routes; the
    # old _user_or_404 path also accepted a member phone number.
    owner = _public_referral_target(code)
    # A referral code is the member's own share token, so this route stays public;
    # it renders through the shared helper instead of the owner-only route.
    return _referral_poster_response(owner, "status" if format.lower() in ("story", "status") else "square")

@app.get("/api/referral/terms")
def referral_terms():
    """📜 Referral rules — one-time qualifying-plan reward, exclusions, and payout review."""
    return {"success": True, **referral_terms_telugu()}


def _creator_store():
    return CREATOR.CampaignStore(REFERRAL.STATE_FILE + ".campaigns.json")


def _creator_owner(identity: str, request: Request):
    # Partner lookup historically permits phone aliases. Never use those for
    # new private routes: canonical ID plus OTP-derived token is mandatory.
    partner = next((p for p in RP19.PARTNERS if str(p.get("partner_id", "")).upper() == identity.upper()), None)
    if partner:
        _require_partner_token(request, partner["partner_id"])
        return partner
    user = _user_or_404(identity)
    require_owner(request, identity)
    return user


def _creator_code(owner):
    code = str(owner.get("referral_code") or owner.get("partner_id") or "").upper()
    if not re.fullmatch(r"[A-Z0-9_-]{1,80}", code):
        raise HTTPException(409, "Your referral code is not ready")
    return code


@app.get("/api/referral/{identity}/campaigns")
def creator_campaign_list(identity: str, request: Request):
    owner = _creator_owner(identity, request)
    try:
        code = _creator_code(owner)
        ledger = REFERRAL.qualifying_commission_entries(owner.get("referral_stats", {}))
        rows = _creator_store().report(code, DB_USERS, ledger, REFERRAL.SITE_URL)
        return {"success": True, "campaigns": rows, "updated_at": datetime.utcnow().isoformat(),
                "notes": "Registration is not a cash reward. Counts are recorded events, not unique people or guaranteed income."}
    except (OSError, ValueError):
        raise HTTPException(503, "Campaign records could not be read safely")


@app.post("/api/referral/{identity}/campaigns")
def creator_campaign_create(identity: str, payload: dict, request: Request):
    owner = _creator_owner(identity, request)
    try:
        row = _creator_store().create(_creator_code(owner), payload or {}, datetime.utcnow().isoformat())
        return {"success": True, "campaign": CREATOR.campaign_view(row, REFERRAL.SITE_URL)}
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except OSError:
        raise HTTPException(503, "Campaign could not be saved safely")


@app.post("/api/referral/{identity}/campaigns/{campaign_id}/status")
def creator_campaign_status(identity: str, campaign_id: str, payload: dict, request: Request):
    owner = _creator_owner(identity, request)
    try:
        row = _creator_store().set_status(_creator_code(owner), campaign_id,
                str((payload or {}).get("status", "")), datetime.utcnow().isoformat())
        return {"success": True, "campaign": CREATOR.campaign_view(row, REFERRAL.SITE_URL)}
    except LookupError:
        raise HTTPException(404, "Campaign not found")
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except OSError:
        raise HTTPException(503, "Campaign could not be saved safely")


@app.get("/api/referral/{tsap_id}")
def referral_home(tsap_id: str, request: Request = None):
    """
    📊 Mee referral dashboard — code, link, clicks, registrations, payments, wallet,
    tier, next milestone, ledger, payouts. (Tenant-safe: mee ID matrame chudochu.)
    """
    _require_session_before_lookup(request)
    user = _user_or_404(tsap_id)
    require_owner(request, tsap_id)
    d = referral_dashboard(user, DB_USERS)
    d["share_kit"] = referral_share_kit(user)
    return d


@app.get("/api/referral/{tsap_id}/wallet")
def referral_wallet(tsap_id: str, request: Request = None, types: str = "", limit: int = 100):
    """💎 Wallet statement — every entry with a running balance and an identity check."""
    _require_session_before_lookup(request)
    user = _user_or_404(tsap_id)
    require_owner(request, tsap_id)
    parts = [t for t in re.split(r"[^a-z_]+", (types or "").lower()) if t]
    return REFERRAL.wallet_statement(user, types=parts or None,
                                     limit=clamp_int(limit, "limit", 1, 500, 100))


@app.get("/api/referral/{tsap_id}/rewards-wallet")
def referral_rewards_wallet(tsap_id: str, request: Request = None, limit: int = 50):
    """Step 11b-1: read-only wallet + progress view for the member UI.

    404 while MANA_VIVAHA_REFERRAL_WALLET_UI_ENABLED is off (the default).
    Owner only. Integer paise, whitelisted fields, never writes the ledger."""
    import referral_state as RState
    if not RState.wallet_ui_enabled():
        raise HTTPException(404, "Not found")
    require_owner(request, tsap_id)  # auth first: no user-existence oracle
    user = _user_or_404(tsap_id)
    conn = _referral_conn()
    try:
        view = RState.member_wallet_view(
            conn, str(user["tsap_id"]), limit=clamp_int(limit, "limit", 1, 200, 50))
    finally:
        conn.close()
    return {"success": True, "rewards_open": REFERRAL.rewards_enabled(), **view}


@app.get("/api/referral/{tsap_id}/wallet.csv")
def referral_wallet_csv(tsap_id: str, request: Request = None):
    """💎 The same statement as a CSV a member can keep or hand to their CA.

    Identical numbers to the JSON statement — including the reconciliation —
    so an exported file can never tell a different story from the screen.
    """
    _require_session_before_lookup(request)
    import csv
    import io

    user = _user_or_404(tsap_id)
    require_owner(request, tsap_id)
    data = REFERRAL.wallet_statement(user, types=None, limit=500)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["date", "type", "description", "amount_inr", "balance_after_inr",
                     "from_profile", "plan", "reference"])
    for row in data.get("entries", []):
        writer.writerow([
            row.get("at", ""), row.get("type", ""), row.get("label_en", ""),
            row.get("amount", 0), row.get("balance_after", 0),
            row.get("from_name", "") or row.get("from", ""),
            ("%s %s" % (row.get("plan_code", ""), row.get("plan_amount", ""))).strip(),
            row.get("utr", "") or row.get("id", ""),
        ])
    identity = data.get("identity", {})
    writer.writerow([])
    writer.writerow(["reconciles", "yes" if identity.get("reconciles") else "no"])
    writer.writerow(["identity", identity.get("formula_en", "")])
    writer.writerow(["note", data.get("note_en", "")])
    body = buf.getvalue()
    return Response(
        content=body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition":
                 f'attachment; filename="manavivaha-referral-wallet-{str(tsap_id).upper()}.csv"'},
    )


@app.get("/api/referral/{tsap_id}/earnings")
def referral_earnings(tsap_id: str, request: Request = None):
    """💎 Per-friend earnings explainer — stage, why, and what would have to happen next."""
    _require_session_before_lookup(request)
    user = _user_or_404(tsap_id)
    require_owner(request, tsap_id)
    return REFERRAL.earnings_explainer(user, DB_USERS)


@app.get("/api/referral/{tsap_id}/insights")
def referral_insights_api(tsap_id: str, request: Request = None):
    """💎 What actually worked for this referrer — own data only, small samples labelled."""
    _require_session_before_lookup(request)
    user = _user_or_404(tsap_id)
    require_owner(request, tsap_id)
    return REFERRAL.referral_insights(user, DB_USERS)


@app.get("/api/referral/{tsap_id}/invites")
def referral_invites(tsap_id: str, request: Request = None, limit: int = 100):
    """💎 Per-person invites with their stage (sent → opened → joined → rewarded)."""
    _require_session_before_lookup(request)
    user = _user_or_404(tsap_id)
    require_owner(request, tsap_id)
    return REFERRAL.invite_list(user, limit=clamp_int(limit, "limit", 1, 300, 100))


@app.post("/api/referral/{tsap_id}/invite")
def referral_invite_create(tsap_id: str, payload: dict, request: Request = None):
    """💎 Create one tracked invite for one person.

    Nothing is delivered server-side: the response carries a wa.me / telegram /
    sms link with a personalised, policy-accurate message, and the member taps
    send in their own app.
    """
    _require_session_before_lookup(request)
    user = _user_or_404(tsap_id)
    require_owner(request, tsap_id)
    d = payload or {}
    res = REFERRAL.invite_create(
        user,
        name=str(d.get("name", "")),
        phone=str(d.get("phone", "")),
        channel=str(d.get("channel", "whatsapp")),
        variant=d.get("variant", 0),
        all_users=DB_USERS,
    )
    if not res.get("ok"):
        return JSONResponse(status_code=400,
                            content={"success": False, "reason": res.get("reason"),
                                     "message_en": res.get("message_en", ""),
                                     "message_telugu": res.get("message_telugu", "")})
    return {"success": True, **res}


@app.get("/api/referral/{tsap_id}/share-kit")
def referral_share(tsap_id: str, request: Request = None):
    """📲 The member's own share copy for an approved, referral-enabled profile.

    The kit carries the member's name, so it is owner-only: a TSAP ID is not a
    share token and must not hand a stranger the member's name.
    """
    require_owner(request, tsap_id)
    user = _public_referral_target(tsap_id)
    kit = referral_share_kit(user)
    return {"success": True, **kit, "public_referral": True}


def _referral_poster_response(user: dict, style: str):
    """Render the referral poster for an already-authorized caller."""
    ensure_referrer_profile(user, DB_USERS)
    try:
        import referral_kit
        path = referral_kit.poster_card(user, style=("status" if style == "status" else "square"))
        return FileResponse(path, media_type="image/png",
                            filename="manavivaha-referral-%s-%s.png" % (user.get("referral_code", "mv"), style),
                            headers={"Cache-Control": "private, no-store"})
    except Exception as e:
        raise HTTPException(500, "Poster generate avvaledu: %s" % str(e)[:120])


@app.get("/api/referral/{tsap_id}/poster.png")
def referral_poster(tsap_id: str, style: str = "square", request: Request = None):
    """🖼️ Referral poster (QR తో) for the profile owner."""
    require_owner(request, tsap_id)
    user = _public_referral_target(tsap_id)
    return _referral_poster_response(user, style)


@app.post("/api/referral/click/{code}")
def referral_click(code: str, source: str = "link", inv: str = "", campaign: str = "", request: Request = None):
    """/r/<code> link click — funnel tracking (clicks → registrations → payments).

    `inv` is a per-person invite token: when present, that one invite is marked
    opened so the referrer can see which of their people actually looked.
    """
    code = clean(code, 80, "referral_click:code").upper()
    source = clean(source, 40, "referral_click:source").lower() or "link"
    allowed_sources = {"link", "telegram", "whatsapp", "channel", "share", "register_direct", "invite", "website", "test"}
    if source not in allowed_sources:
        source = "other"
    inv = clean(inv, 64, "referral_click:invite").upper()
    if not code or not re.fullmatch(r"[A-Z0-9_-]{1,80}", code):
        raise HTTPException(404, "Referral link not found")
    if inv and not re.fullmatch(r"[A-Z0-9_-]{1,64}", inv):
        raise HTTPException(400, "Invite link is invalid")

    known = _public_referral_validation(code)
    kind = "user"
    partner = None
    try:
        partner = RP19.get_partner(code)
    except Exception:
        partner = None
    if not known.get("ok") and not partner:
        # Do not let arbitrary codes inflate click analytics or consume an
        # invite-click write before the optional code is even known.  Preserve
        # the landing-page response shape so old clients can show an invalid
        # referral without treating it as a server failure.
        return {"success": True, "code": code, "valid_code": False,
                "referrer_name": "", "bonus_credits": 0, "kind": "unknown",
                "clicks_total": 0}

    request_id = ""
    if request is not None:
        request_id = re.sub(r"[^A-Za-z0-9._:-]", "", request.headers.get("x-request-id", ""))[:96]
    # Browser refreshes have no request ID, so use a short identity window. A
    # caller-provided request ID is still bound to the code/token and cannot be
    # replayed for another referral.
    identity = client_ip(request) if request is not None else "unknown"
    user_agent = str(request.headers.get("user-agent", ""))[:160] if request is not None else ""
    dedupe_key = "|".join((request_id or f"window:{int(time.time() // 600)}", identity, user_agent, code, inv))
    campaign_recorded = False
    if campaign:
        try:
            target = referral_find_referrer(code, DB_USERS)
            canonical_code = referral_code_of(target) if target else ""
            campaign_recorded = _creator_store().record_click(canonical_code, campaign, dedupe_key, datetime.utcnow().isoformat())
        except (OSError, ValueError):
            raise HTTPException(503, "Campaign click could not be recorded safely")
    st = track_click(code, source, dedupe_key=dedupe_key)
    if not st.get("ok"):
        raise HTTPException(503, "Referral click could not be recorded safely. Please try again.")
    if inv and not st.get("duplicate") and not REFERRAL.invite_record_click(code, inv, DB_USERS):
        raise HTTPException(503, "Invite click could not be recorded safely. Please try again.")
    if partner and not st.get("duplicate"):
        if not RP19.record_click(code):
            raise HTTPException(503, "Partner click could not be recorded safely. Please try again.")
        kind = "partner"
    return {"success": True, **st, "campaign_recorded": campaign_recorded, "valid_code": known.get("ok", False),
            "referrer_name": known.get("referrer_name", ""),
            "bonus_credits": known.get("bonus_credits", 0), "kind": kind}


@app.get("/api/referral/validate/{code}")
def referral_validate(code: str):
    """Register form / landing page — validate an approved opaque code only."""
    return {"success": True, **_public_referral_validation(code)}


@app.post("/api/referral/payout")
def referral_payout(tsap_id: str, amount: int, method: str = "upi", upi_id: str = "",
                    account_no: str = "", ifsc: str = "", holder: str = "", request: Request = None):
    """
    Create a referral-wallet payout request (minimum configured in referral terms).
    Requests enter manual admin review; no fixed processing time is promised.
    """
    user = _user_or_404(tsap_id)
    require_owner(request, tsap_id)   # 🛡️ IDOR: mee payout matrame
    bank = {"account_no": account_no, "ifsc": ifsc, "holder": holder} if method == "bank" else None
    res = payout_request(user, amount, method=method, upi_id=upi_id, bank=bank)
    if not res.get("ok"):
        status_code = 503 if res.get("reason") == "persistence_failed" else 400
        return JSONResponse(status_code=status_code, content={"success": False, **res})
    return {"success": True, **res}


@app.post("/api/referral/partner/register")
def referral_partner_register(payload: dict):
    """🤝🌊 WAVE 19 — Partner profile create (name/phone/phonepe/address/state/district) → ID + link + sheet."""
    d = payload or {}
    res = RP19.register_partner(str(d.get("name", "")), str(d.get("phone", "")),
                                str(d.get("phonepe", "")), str(d.get("address", "")),
                                str(d.get("state", "")), str(d.get("district", "")))
    if not res.get("success"):
        raise HTTPException(400, res.get("message_telugu"))
    RP19.record_click(res["partner_id"])  # self-view counts as first touch (funnel start)
    return res


@app.get("/api/referral/partner/{pid}")
def referral_partner_public(pid: str):
    """Public-safe partner metrics only; no names, identities, wallet, or payout totals."""
    res = RP19.partner_public(pid, DB_USERS)
    if not res.get("success"):
        raise HTTPException(404, res.get("message_telugu"))
    return res


def _require_partner_token(request: Request, partner_id: str) -> None:
    raw = (request.headers.get("x-partner-token") or "").strip()
    ident = verify_token(raw) if raw else None
    if (not ident or ident.get("scope") != "partner"
            or ident.get("tsap_id") != f"partner:{partner_id}"):
        raise HTTPException(401, "🔒 Verify the partner's registered mobile to view wallet or request a payout")


@app.post("/api/referral/partner/{pid}/auth")
def referral_partner_auth(pid: str, payload: dict):
    """Issue a short-lived partner dashboard token after fresh OTP verification."""
    partner = RP19.get_partner(pid)
    if not partner:
        raise HTTPException(404, "⚠️ Partner ID దొరకలేదు")
    phone = req_phone((payload or {}).get("phone", ""))
    verified_at = int(VERIFIED_PHONE_AT.get(phone, 0) or 0)
    if (phone != partner.get("phone") or phone not in VERIFIED_PHONES
            or not verified_at or int(time.time()) - verified_at > 600):
        raise HTTPException(401, "🔒 Partner phone verification expired or does not match; request and verify a fresh OTP")
    token = sign_token(f"partner:{partner['partner_id']}", ttl_seconds=3600, scope="partner")
    return {"success": True, "partner_token": token, "expires_in_seconds": 3600}


@app.get("/api/referral/partner/{pid}/private")
def referral_partner_private(pid: str, request: Request):
    """Financial partner dashboard protected by the short-lived OTP-derived token."""
    partner = RP19.get_partner(pid)
    if not partner:
        raise HTTPException(404, "⚠️ Partner ID దొరకలేదు")
    _require_partner_token(request, partner["partner_id"])
    return RP19.partner_private(partner["partner_id"], DB_USERS)


@app.post("/api/referral/partner/click/{pid}")
def referral_partner_click(pid: str):
    """🤝 Partner link click tracking."""
    RP19.record_click(pid)
    track_click(pid, "partner_link")
    return {"success": True, "partner_id": pid}


@app.post("/api/referral/partner/payout")
def referral_partner_payout(payload: dict, request: Request):
    """Create a reviewed payout request using the OTP-derived partner session."""
    d = payload or {}
    p = RP19.get_partner(str(d.get("partner_id", "")))
    if not p:
        raise HTTPException(404, "⚠️ Partner ID దొరకలేదు")
    _require_partner_token(request, p["partner_id"])
    amount = req_int(d.get("amount"), "amount", 1, 1_000_000)
    res = payout_request(p, amount, method=str(d.get("method", "upi")),
                         upi_id=str(d.get("upi_id", "")), bank=d.get("bank"),
                         note="partner:" + p["partner_id"])
    if not res.get("ok"):
        status_code = 503 if res.get("reason") == "persistence_failed" else 400
        raise HTTPException(status_code, res.get("message_telugu"))
    return {"success": True, **res}


@app.get("/api/admin/referrals/report")
def admin_referrals_report(request: Request):
    """🤝🌊 WAVE 19 ADMIN — ఎవరికీ entha + evari referral లో ఎవరు (partners + users, earning sort)."""
    require_admin(request)
    return RP19.admin_report(DB_USERS)



@app.get("/api/admin/referrals/ledger")
def admin_referrals_ledger(code: str = "", request: Request = None):
    """🤝🌊 WAVE 20 — ADMIN per-join commission drilldown: evaru join, eppudu,
    pay chesara, commission entha, wallet/paid status. Manual payout ki mundhu chuse ledger."""
    require_admin(request)
    probe = (code or "").strip()
    if not probe:
        raise HTTPException(400, "code ఇవ్వండి (?code=CHARAN519)")
    ref = referral_find_referrer(probe, DB_USERS)
    if not ref:
        raise HTTPException(404, "⚠️ Referrer dorakaledu")
    is_partner = bool(ref.get("partner_id"))
    rcode = ref.get("partner_id") if is_partner else referral_code_of(ref)
    st = referral_stats_of(ref)
    eligible_commissions = referral_qualifying_commissions(st)
    # Joins under this referrer; only active, auditable qualifying entries count as rewards.
    joins = []
    for u in DB_USERS:
        rb = str(u.get("referred_by", "") or "")
        if rb.lower() != str(rcode).lower():
            continue
        comm = next((l for l in eligible_commissions if str(l.get("from")) == str(u.get("tsap_id"))), None)
        earned = FIRST_PAY_COMMISSION if comm else 0
        joins.append({"tsap_id": u.get("tsap_id", ""), "name": u.get("full_name") or u.get("name", ""),
                      "phone_masked": ("••••••" + str(u.get("phone", ""))[-2:]) if u.get("phone") else "",
                      "joined": u.get("referred_at", ""), "paid": bool(comm),
                      "commission": earned,
                      "status": ("Recorded qualifying reward: ₹%s" % earned) if comm else "No qualifying reward recorded; eligibility depends on the first eligible consumer-plan payment."})
    joins.sort(key=lambda j: j["joined"] or "", reverse=True)
    return {"success": True, "kind": "partner" if is_partner else "user",
            "id": rcode, "name": ref.get("full_name") or ref.get("name", ""),
            "wallet": st.get("wallet", 0), "lifetime_earned": st.get("lifetime_earned", 0),
            "pending_payout": st.get("pending_payout", 0), "paid_out": st.get("paid_out", 0),
            "registrations": len(joins), "paid_count": sum(1 for j in joins if j["paid"]),
            "joins": joins,
            "message_telugu": "📒 %s joins — చూసి payout queue లో manual approve చెయ్యండి" % len(joins)}

@app.get("/api/admin/referrals/partners.csv")
def admin_referrals_csv(request: Request):
    """🤝 ADMIN — partners SHEET download (Excel/Sheets-ready CSV)."""
    require_admin(request)
    from fastapi.responses import FileResponse
    if not os.path.exists(RP19.CSV_FILE):
        raise HTTPException(404, "Partners ఇంకా leru — sheet khali")
    return FileResponse(RP19.CSV_FILE, media_type="text/csv", filename="referral_partners.csv")


# ============================================================================
# 🗓️ WAVE 40 — MATCHES OF THE DAY + RETENTION + EXCEL EXPORTS (admin power)
# ============================================================================
DAILY_FILE = os.environ.get("MANA_VIVAHA_DAILY_MATCHES_FILE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "daily_matches.json"))


def _load_daily() -> dict:
    try:
        with open(DAILY_FILE, encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _daily_row(u: dict) -> dict:
    """Public featured-profile summary; no contact details or compatibility score."""
    private_photo = bool(u.get("photo_private") or u.get("privacy_mode") == "private")
    approved_photo = u.get("photo_status") == "approved"
    raw_photo_values = u.get("photo_urls", []) if isinstance(u.get("photo_urls"), list) else []
    candidates = [u.get("photo_url"), *raw_photo_values]
    public_photo = ""
    if approved_photo and not private_photo:
        public_photo = next((spotlight._profile_photo_url(value) for value in candidates
                             if spotlight._profile_photo_url(value)), "")
    now_iso = datetime.utcnow().isoformat()
    return {"tsap_id": sanitize_public_text(u.get("tsap_id", "")),
            "full_name": sanitize_public_text(u.get("full_name", "")),
            "gender": sanitize_public_text(u.get("gender", "")), "age": interest_rules.member_age(u),
            "caste": sanitize_public_text(u.get("caste", "")),
            "district": sanitize_public_text(u.get("district", "")),
            "state": sanitize_public_text(u.get("state", "")),
            "education": sanitize_public_text(u.get("education", "")),
            "job": sanitize_public_text(u.get("job", "")),
            "salary": sanitize_public_text(u.get("salary", "")),
            "marital_status": sanitize_public_text(u.get("marital_status", "")),
            "star": sanitize_public_text(u.get("star", "")), "has_photo": bool(public_photo),
            "photo_url": public_photo,
            "card_url": "" if private_photo else u.get("card_url", ""),
            "boosted": str(u.get("boost_until") or "") > now_iso,
            "placement_label": "Sponsored placement" if str(u.get("boost_until") or "") > now_iso else "Featured profile"}


@app.get("/api/daily-matches")
def daily_matches_public():
    """Public, admin-curated featured profiles; not compatibility or identity matches."""
    today = datetime.utcnow().strftime("%Y-%m-%d")
    ids = _load_daily().get(today, [])
    rows = []
    for tid in ids:
        u = _find_user(tid)
        if _is_approved_profile(u):
            # Anonymous surface: teaser fields only (no name, community, education, salary).
            rows.append(_public_teaser(u))
    return {"success": True, "date": today, "count": len(rows), "featured_profiles": rows,
            "curation": "Admin-selected featured profiles; not a compatibility ranking.",
            "identity_verification": "not_performed",
            "note_telugu": "🗓️ ఇవి admin ఎంపిక చేసిన featured profiles మాత్రమే; compatibility ranking లేదా identity verification కాదు."}


@app.get("/api/admin/daily-matches/candidates")
def daily_matches_candidates(request: Request, limit: int = 60):
    """Owner/admin tool: approved non-synthetic profiles, with sponsored placement disclosed."""
    require_admin(request, staff_ok=True)
    limit = clamp_int(limit, "limit", 1, 200, 60)
    now_iso = datetime.utcnow().isoformat()
    candidates = [u for u in DB_USERS if _is_approved_profile(u)]
    boosted = [u for u in candidates if str(u.get("boost_until") or "") > now_iso]
    boosted_ids = {id(u) for u in boosted}
    others = [u for u in candidates if id(u) not in boosted_ids]
    others.sort(key=lambda u: str(u.get("created_at", "")), reverse=True)
    rows = []
    for u in (boosted + others)[:limit]:
        rows.append({**_daily_row(u), "boost_active": id(u) in boosted_ids})
    today = datetime.utcnow().strftime("%Y-%m-%d")
    return {"success": True, "today": _load_daily().get(today, []), "boosted_count": len(boosted),
            "count": len(rows), "candidates": rows,
            "ordering": "Active paid boost placement, then recency; not a compatibility ranking.",
            "note_telugu": "ఆమోదించిన profiles మాత్రమే. Active paid boost ఉంటే sponsored placement గా గుర్తించి, తర్వాత recency క్రమంలో చూపిస్తాం; ఇది compatibility ranking కాదు."}


@app.post("/api/admin/daily-matches")
async def daily_matches_set(payload: dict, request: Request):
    """Set today's admin-curated featured profiles; external publishing is explicit."""
    require_admin(request, staff_ok=True)
    raw_ids = (payload or {}).get("profile_ids", [])
    if not isinstance(raw_ids, list):
        raise HTTPException(400, "profile_ids must be a list")
    ids = list(dict.fromkeys(str(x).strip().upper() for x in raw_ids if str(x).strip()))[:30]
    if not ids:
        raise HTTPException(400, "profile_ids list is required")
    users = []
    for tid in ids:
        u = _find_user(tid)
        if not u or _is_synthetic_profile(u):
            raise HTTPException(404, "Profile not found")
        if not _is_approved_profile(u):
            raise HTTPException(409, "Only approved, active profiles can be featured")
        users.append(u)

    # Metadata-only selection is the safe default. Posting is a separate, explicit action.
    do_post = bool((payload or {}).get("post_to_channels", False))
    posted, would_post, queued, failed = [], [], [], []
    if do_post:
        for u in users:
            try:
                result = await publish_profile(u, u["tsap_id"])
                if not isinstance(result, dict):
                    raise RuntimeError("Publisher returned an invalid result")
                tg_results = result.get("telegram", [])
                wa_results = (result.get("whatsapp", {}).get("results", [])
                              if isinstance(result, dict) else [])
                wa_queued = any(row.get("queued") for row in wa_results if isinstance(row, dict))
                dry_run_targets = any(row.get("dry_run") for row in tg_results if isinstance(row, dict))
                if result.get("dry_run"):
                    if dry_run_targets or wa_queued:
                        would_post.append(u["tsap_id"])
                    else:
                        failed.append({"id": u["tsap_id"], "error": "No configured publishing route."})
                    continue
                accepted = [row for row in tg_results
                            if isinstance(row, dict) and row.get("ok") and not row.get("dry_run")
                            and not row.get("skipped")]
                if accepted:
                    posted.append({"id": u["tsap_id"], "accepted_by_api": len(accepted)})
                if wa_queued:
                    queued.append(u["tsap_id"])
                if not accepted and not wa_queued:
                    failed.append({"id": u["tsap_id"], "error": "No publishing API accepted or queued a post."})
            except Exception as e:
                failed.append({"id": u["tsap_id"], "error": str(e)[:80]})

    today = datetime.utcnow().strftime("%Y-%m-%d")
    data = _load_daily()
    data[today] = ids
    try:
        atomic_json_dump(DAILY_FILE, {k: v for k, v in sorted(data.items())[-60:]},
                         ensure_ascii=False, default=str)
    except Exception as e:
        print("[DAILY] save fail:", str(e)[:80])
    return {"success": True, "date": today, "selected": ids,
            "posting_attempted": do_post, "posted": posted, "would_post": would_post,
            "queued": queued, "failed": failed, "external_delivery_verified": False,
            "message_telugu": f"🗓️ {len(ids)} profiles featured జాబితాలో సేవ్ అయ్యాయి. API accepted: {len(posted)}; queue accepted: {len(queued)}; dry-run: {len(would_post)}; failed: {len(failed)}. Delivery/read confirmation లేదు."}


@app.get("/api/admin/whoami")
def admin_whoami(request: Request):
    """👤 WAVE 41 — current role: owner (full) | staff (limited tabs). Frontend tab gating."""
    role = require_admin(request, staff_ok=True)  # owner | staff (lekapote 403)
    return {"success": True, "role": role,
            "staff_key_configured": bool(os.getenv("STAFF_KEY", "").strip()),
            "message_telugu": "👤 Owner — అన్ని sections" if role == "owner" else "👤 Staff — limited sections (money/data లేదు)"}


# ============================================================================
# 🎊 WAVE 41 — WEEKLY CASTE SHOWCASE (వారానికి ఒక కులం — vivaha parichayam)
# ============================================================================
SHOWCASE_FILE = os.environ.get("MANA_VIVAHA_WEEKLY_SHOWCASE_FILE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "weekly_showcase.json"))
SHOWCASE_MAX = 12  # okka week ki max profiles


def _load_showcase() -> dict:
    try:
        with open(SHOWCASE_FILE, encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _week_key() -> str:
    return datetime.utcnow().strftime("%G-W%V")


def _caste_rotation(all_castes, last_caste):
    """Okko varam okko caste — list order lo rotation (next after last)."""
    if not all_castes:
        return ""
    if last_caste in all_castes:
        i = all_castes.index(last_caste)
        return all_castes[(i + 1) % len(all_castes)]
    return all_castes[0]


@app.get("/api/showcase")
def showcase_public():
    """Public weekly showcase; re-checks each selected profile's current active/approval state."""
    data = _load_showcase()
    wk = _week_key()
    cur = data.get(wk) or {}
    ids = cur.get("ids", [])
    rows = []
    for tid in ids:
        u = _find_user(tid)
        if _is_approved_profile(u):
            # Anonymous surface: teaser fields only.
            rows.append(_public_teaser(u))
    prev_wk = None
    return {"success": True, "week": wk, "caste": cur.get("caste", ""), "count": len(rows),
            "matches": rows, "next_rotation": cur.get("next_caste", ""),
            "note_telugu": "🎊 ఈ వారం %s caste showcase — వారానికి ఒక కులం, ఆ caste best profiles ఇక్కడ" % (cur.get("caste") or "—")}


@app.get("/api/admin/showcase/candidates")
def showcase_candidates(request: Request, caste: str = "", limit: int = 40):
    """Admin/Staff — one community's approved profiles, ordered by reviewed photo then recency."""
    require_admin(request, staff_ok=True)
    limit = clamp_int(limit, "limit", 1, 100, 40)
    caste = (caste or "").strip()
    if not caste:
        raise HTTPException(400, "caste param కావాలి (ex: ?caste=Reddy)")
    rows = [u for u in DB_USERS if str(u.get("caste", "")).lower() == caste.lower()
            and _is_approved_profile(u)]
    rows.sort(key=lambda u: (
        bool(u.get("photo_status") == "approved" and u.get("photo_url")
             and not (u.get("photo_private") or u.get("privacy_mode") == "private")),
        str(u.get("created_at") or ""),
    ), reverse=True)
    data = _load_showcase()
    wk = _week_key()
    last = None
    for k in sorted(data.keys(), reverse=True):
        if data[k].get("caste"):
            last = data[k]["caste"]
            break
    all_castes = sorted({str(u.get("caste", "")).strip() for u in DB_USERS if u.get("caste")})
    nxt = _caste_rotation(all_castes, caste)
    return {"success": True, "week": wk, "caste": caste, "count": len(rows),
            "current_week": data.get(wk, {}),
            "next_caste_suggestion": nxt, "last_caste": last or "",
            "candidates": [_daily_row(u) for u in rows[:limit]],
            "note_telugu": "🎊 వారానికి ఒక caste — ఈ వారం %s. Approved public photos appear first; ties use recent profile creation." % caste}


@app.post("/api/admin/showcase")
async def showcase_set(payload: dict, request: Request):
    """Admin/Staff — select active approved on-site showcase profiles; channel posting requires explicit opt-in."""
    require_admin(request, staff_ok=True)
    d = payload or {}
    caste = str(d.get("caste", "")).strip()
    if not caste:
        raise HTTPException(400, "caste ఇవ్వండి (ex: Reddy)")
    ids = [str(x).strip().upper() for x in d.get("profile_ids", []) if str(x).strip()]
    if not ids:
        raise HTTPException(400, "profile_ids list ఇవ్వండి")
    ids = ids[:SHOWCASE_MAX]
    users = []
    for tid in ids:
        u = _find_user(tid)
        if not u:
            raise HTTPException(404, f"ID {tid} దొరకలేదు")
        if not _is_approved_profile(u):
            raise HTTPException(409, f"ID {tid} is not an active, approved profile")
        if str(u.get("caste", "")).lower() != caste.lower():
            raise HTTPException(400, f"ID {tid} caste {u.get('caste')} — showcase caste {caste} కాదు")
        users.append(u)
    # Publishing externally is opt-in; omitting the flag only saves the on-site selection.
    do_post = d.get("post_to_channels") is True
    posted, failed = [], []
    if do_post:
        for u in users:
            try:
                await publish_profile(u, u["tsap_id"])
                posted.append(u["tsap_id"])
            except Exception as e:
                failed.append({"id": u["tsap_id"], "error": str(e)[:80]})
    all_castes = sorted({str(u.get("caste", "")).strip() for u in DB_USERS if u.get("caste")})
    data = _load_showcase()
    wk = _week_key()
    data[wk] = {"caste": caste, "ids": ids, "set_at": datetime.utcnow().isoformat(),
                "next_caste": _caste_rotation(all_castes, caste)}
    try:
        atomic_json_dump(SHOWCASE_FILE, dict(sorted(data.items())[-104:]),
                         ensure_ascii=False, default=str)
    except Exception as e:
        print("[SHOWCASE] save fail:", str(e)[:80])
    return {"success": True, "week": wk, "caste": caste, "selected": ids,
            "posted": posted, "failed": failed, "next_caste": data[wk]["next_caste"],
            "message_telugu": f"🎊 ఈ వారం {caste} showcase — {len(ids)} profiles ({len(posted)} caste channels lo post)"}


# ============================================================================
# 🌟 WAVE 42 — PROFILES OF THE DAY & PAID SPOTLIGHT PROMOTION API
# ============================================================================
@app.get("/api/spotlight/rates")
def spotlight_rates():
    """Public — paid sponsored profile-spotlight rates and disclosed on-site terms."""
    return {"success": True, "tiers": spotlight.SPOTLIGHT_TIERS,
            "headline_te": "🌟 చెల్లింపు స్పాన్సర్డ్ ప్రొఫైల్ ప్రమోషన్ కోసం దరఖాస్తు చేయండి",
            "headline_en": "Apply for a paid sponsored profile placement"}


def _current_public_spotlights(limit: int = 12) -> list:
    """Re-check the current profile state so deactivated/private records stop being promoted."""
    rows = spotlight.get_active_spotlights(limit=30)
    public = []
    for row in rows:
        user = _find_user(str(row.get("tsap_id") or ""))
        if not _is_approved_profile(user):
            continue
        status = str(user.get("status") or "").strip().lower()
        active_flag = str(user.get("is_active", "true")).strip().lower()
        if status in {"pending", "deleted", "married_fixed", "banned", "rejected"} or active_flag in {"0", "false", "no", "off"}:
            continue
        current_photo = ""
        if (user.get("photo_status") == "approved"
                and not (user.get("photo_private") or user.get("privacy_mode") == "private")):
            current_photo = spotlight._profile_photo_url(user.get("photo_url"))
        safe_row = dict(row)
        if not current_photo or current_photo != str(row.get("photo_url") or ""):
            safe_row["photo_url"] = ""
        public.append(safe_row)
        if len(public) >= limit:
            break
    return public


@app.get("/api/spotlight/active")
@app.get("/api/spotlight/today")
def spotlight_active(limit: int = 12):
    """Public — currently approved, paid, unexpired placements on active profiles; not identity-verified."""
    limit = max(1, min(int(limit), 30))
    active = _current_public_spotlights(limit=limit)
    return {"success": True, "count": len(active), "items": active,
            "message_telugu": f"🌟 ప్రస్తుతం ఆమోదించిన sponsored profiles: {len(active)} (గుర్తింపు స్వతంత్రంగా నిర్ధారించబడదు)"}


@app.post("/api/spotlight/apply")
def spotlight_apply(payload: dict, request: Request):
    """Registered owner submits a real UTR; listing remains hidden until payment and media are reviewed."""
    d = payload or {}
    tsap_id = str(d.get("tsap_id") or "").strip().upper()
    require_owner(request, tsap_id)
    user = _find_user(tsap_id)
    if not user:
        raise HTTPException(404, "Registered profile not found.")

    pay_cfg = PP.pay_config()
    if pay_cfg.get("mode") != "manual_upi" or not pay_cfg.get("upi_id"):
        raise HTTPException(503, "Spotlight manual payment is unavailable until a verified merchant UPI destination is configured.")

    try:
        entry = spotlight.create_spotlight_submission(
            user=user,
            plan_code=str(d.get("plan_code") or "SPOT_3").strip().upper(),
            headline=str(d.get("headline") or "").strip(),
            pitch_text=str(d.get("pitch_text") or "").strip(),
            photo_url=str(d.get("photo_url") or "").strip(),
            video_url=str(d.get("video_url") or "").strip(),
            payment_mode="manual_upi",
            payment_ref=str(d.get("payment_ref") or "").strip(),
            contact_opt=str(d.get("contact_opt") or "send_interest").strip(),
            consent_confirmed=req_bool(d.get("consent_confirmed")),
            auto_approve=False,
        )
        return {"success": True, "item": entry,
                "message_en": "Application received. It stays private until the UTR is matched to the bank statement and the submitted profile/media review is recorded.",
                "message_telugu": "మీ దరఖాస్తు అందింది. UTR ను బ్యాంక్ స్టేట్‌మెంట్‌తో సరిపోల్చి, ప్రొఫైల్/మీడియా రివ్యూ నమోదు చేసే వరకు ఇది public లో కనిపించదు."}
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/api/spotlight/track/{promo_id}")
def spotlight_track(promo_id: str, kind: str = "click"):
    """Track view/click/interest for analytics."""
    spotlight.record_spotlight_interaction(promo_id, kind=kind)
    return {"success": True}


@app.get("/api/admin/spotlight/queue")
def admin_spotlight_queue(request: Request, status: str = "all", limit: int = 50):
    """Owner-only review queue for paid spotlight submissions and UTR references."""
    require_admin(request)
    limit = clamp_int(limit, "limit", 1, 100, 50)
    all_promos = spotlight._load_spotlights()
    if status != "all":
        filtered = [p for p in all_promos if p.get("status") == status]
    else:
        filtered = all_promos
    filtered.sort(key=lambda x: str(x.get("submitted_at", "")), reverse=True)
    return {"success": True, "items": filtered[:limit], "total": len(filtered)}


@app.post("/api/admin/spotlight/{promo_id}/action")
def admin_spotlight_action(promo_id: str, payload: dict, request: Request):
    """Owner-only payment verification and approval actions for spotlight promotions."""
    moderator = require_admin(request)
    d = payload or {}
    action = str(d.get("action", "")).strip().lower()
    notes = str(d.get("notes", "")).strip()
    override_days = int(d.get("days", 0)) or None
    try:
        updated = spotlight.moderate_spotlight(
            promo_id=promo_id,
            action=action,
            moderator=f"admin ({moderator})",
            notes=notes,
            override_days=override_days
        )
        return {"success": True, "item": updated,
                "message_telugu": f"✅ ప్రమోషన్ {action} పూర్తయింది"}
    except Exception as e:
        raise HTTPException(400, str(e))


@app.get("/api/admin/retention/preview")
def admin_retention_preview(request: Request, years: int = 0):
    """🗑️ Admin — 3-year policy: ye profiles delete avtayi (dry preview)."""
    require_admin(request)
    p = RETENTION.preview(DB_USERS, years or None)
    return {"success": True, **p, "policy_years": RETENTION.RETENTION_YEARS,
            "note_telugu": "Money/plan active ఉన్న profiles skip — archive ముందే జరుగుతుంది, డేటా పోదు"}


@app.post("/api/admin/retention/run")
def admin_retention_run(payload: dict, request: Request):
    """🗑️ Admin — retention run NOW (archive → delete → save)."""
    require_admin(request)
    years = int((payload or {}).get("years", 0) or 0) or None
    try:
        res = _retention_cycle(years)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    return {"success": True, **res}


def _csv_response(header, rows, filename):
    import csv
    import io as _io
    def safe_cell(value):
        text = "" if value is None else str(value)
        # Excel/Sheets execute member-entered cells beginning with these
        # characters as formulas, even when csv.writer quotes them.
        if text.startswith(("=", "+", "-", "@")):
            text = "'" + text
        return text
    buf = _io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    for r in rows:
        w.writerow([safe_cell(v) for v in r])
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.get("/api/admin/export/users.csv")
def admin_export_users(request: Request):
    """📤 ADMIN — FULL profiles sheet (Excel-ready CSV, Telugu BOM tho)."""
    require_admin(request)
    hdr = ["profile_id", "name", "gender", "age", "phone", "caste", "religion", "district", "state",
           "education", "job", "salary", "marital_status", "height", "star", "raasi", "created_at",
           "credits", "plan", "wallet", "lifetime_earned", "phone_verified", "has_photo", "boost_until", "banned",
           "status", "member_state"]
    rows = []
    for u in DB_USERS:
        # A member who deleted their account is not an export row. The erased
        # record holds no name to leak, and this keeps that true even if a field
        # is ever added back: the row itself never leaves the system.
        if ERASURE.is_erased(u):
            continue
        # Inside the stated grace window the data is deliberately still there, but
        # the member has already asked to be removed: the export shows the record
        # without the person.
        # This export keeps every row, including a member who has left: history that is
        # dropped from a file cannot be recovered, and a support lookup or a client
        # handover is answered from this file. What it could not do was say which rows
        # those were - the banned boolean was the only state column - so a departed row
        # and a member awaiting review looked identical. `member_state` is that column.
        if ERASURE.is_pending(u):
            rows.append([u.get("tsap_id"), ERASURE.REMOVED_MEMBER, "", "", "",
                         "", "", "", "", "", "", "", "", "", "", "",
                         u.get("created_at"), u.get("credits"), u.get("plan"),
                         u.get("wallet", 0), u.get("lifetime_earned", 0), False, False,
                         "", bool(u.get("is_banned")), str(u.get("status") or ""), member_state(u)])
            continue
        rows.append([u.get("tsap_id"), u.get("full_name"), u.get("gender"), u.get("age"), u.get("phone"),
                     u.get("caste"), u.get("religion"), u.get("district"), u.get("state"),
                     u.get("education"), u.get("job"), u.get("salary"), u.get("marital_status"), u.get("height"),
                     u.get("star"), u.get("raasi"), u.get("created_at"), u.get("credits"), u.get("plan"),
                     u.get("wallet", 0), u.get("lifetime_earned", 0), bool(u.get("phone_verified")),
                     bool(u.get("photo_url") or u.get("photo_path")), u.get("boost_until", ""), bool(u.get("is_banned")),
                     str(u.get("status") or ""), member_state(u)])
    return _csv_response(hdr, rows, "manavivaha_profiles.csv")


@app.get("/api/admin/export/payments.csv")
def admin_export_payments(request: Request):
    """📤 ADMIN — payments sheet (orders + status + UTR)."""
    require_admin(request)
    hdr = ["order_id", "profile_id", "plan", "amount", "status", "utr", "at"]
    rows = [[p.get("order_id"), p.get("tsap_id"), p.get("plan") or p.get("kind"), p.get("amount"),
             p.get("status"), p.get("utr", ""), p.get("at")] for p in DB_PAYMENTS]
    return _csv_response(hdr, rows, "manavivaha_payments.csv")


@app.get("/api/admin/export/leads.csv")
def admin_export_leads(request: Request):
    """📤 ADMIN — leads sheet (name/phone/source/status)."""
    require_admin(request)
    hdr = ["name", "phone", "source", "status", "touches", "at", "note"]
    rows = [[l.get("name", ""), l.get("phone", ""), l.get("source", ""), l.get("status", ""),
             l.get("touches", 1), l.get("at", ""), l.get("note", "")] for l in growth.DB_LEADS]
    return _csv_response(hdr, rows, "manavivaha_leads.csv")


@app.get("/api/referral/{tsap_id}/payouts")
def referral_payouts(tsap_id: str, request: Request = None):
    """మీ payout history — request → paid/rejected + UTR."""
    require_owner(request, tsap_id)   # 🛡️ WAVE 9: IDOR fix — own data matrame
    user = _user_or_404(tsap_id)
    st = referral_stats_of(user)
    mine = [p for p in payout_queue("")["items"] if p.get("tsap_id") == tsap_id]
    return {"success": True, "wallet": st.get("wallet", 0), "pending": st.get("pending_payout", 0),
            "paid_out": st.get("paid_out", 0), "min_payout": MIN_PAYOUT, "count": len(mine),
            "payouts": [referral_mask_payout(p) for p in list(reversed(mine))[:20]],
            "message_telugu": f"💸 Min ₹{MIN_PAYOUT}. Request admin రివ్యూలో ఉంటుంది; fixed processing time హామీ లేదు."}




# ---------------------------------------------------------------------------
# 🔐 ADMIN GUARD — payout approve/reject lo MONEY move avutundi, kabatti token
#    ADMIN_TOKEN env set cheste aa token lekunda evaru kooda cheyyaledu.
#    (dev/preview lo env lekapote open — kaani response lo warning untundi)
# ---------------------------------------------------------------------------
def _payout_token_guard(token: str = ""):
    expected = os.getenv("ADMIN_TOKEN", "").strip()
    if expected and token.strip() != expected:
        return JSONResponse(status_code=401, content={
            "success": False, "reason": "unauthorized",
            "message_telugu": "🔐 Admin token అవసరం — ADMIN_TOKEN header/query పంపండి"})
    return None


@app.get("/api/admin/payouts")
def admin_payout_list(status: str = "requested", token: str = "", request: Request = None):
    """👮 Admin — payout queue (approve/reject). ADMIN_TOKEN set అయితే token కావాలి."""
    require_admin(request)   # 🛡️ WAVE 9: admin key lekunda 403 (PII/money/)
    _g = _payout_token_guard(token)
    if _g:
        return _g
    res = payout_queue(status)
    res["guard"] = "token_required" if os.getenv("ADMIN_TOKEN", "").strip() else "open_dev_mode"
    if not os.getenv("ADMIN_TOKEN", "").strip():
        res["warning_telugu"] = "⚠️ ADMIN_TOKEN env set చెయ్యండి — అప్పుడు admin endpoints lock అవుతాయి"
    return {"success": True, **res}


@app.post("/api/admin/payouts/{request_id}/action")
def admin_payout_action(request_id: str, action: str, utr: str = "", reason: str = "", token: str = "", request: Request = None):
    """✅ Approve (UTR required) లేదా ❌ Reject (wallet కి మళ్లీ credit)."""
    require_admin(request)   # 🛡️ WAVE 9: admin key lekunda 403 (PII/money/)
    _g = _payout_token_guard(token)
    if _g:
        return _g
    res = payout_action(request_id, action, DB_USERS, utr=utr, reason=reason)
    if not res.get("ok"):
        status_code = 503 if res.get("reason") == "persistence_failed" else 400
        return JSONResponse(status_code=status_code, content={"success": False, **res})
    _rq = res.get("request", {}) or {}
    MAUD.audit("payout_" + str(_rq.get("status", action)), "admin",
               {"request_id": request_id, "amount": _rq.get("amount"), "utr": _rq.get("utr", ""),
                "tsap_id": _rq.get("tsap_id", ""), "partner_id": _rq.get("partner_id", "")})
    return {"success": True, **res}


@app.post("/api/admin/referrals/pay-full")
def admin_pay_wallet_full(payload: dict, request: Request):
    """🌊 WAVE 21 — ADMIN manual pay: PhonePe/bank lo amount pampaka → wallet ₹0.
    Body: {code, utr, method?, note?}. User + partner iddariki."""
    require_admin(request)
    d = payload or {}
    res = pay_wallet_full(str(d.get("code", "")), DB_USERS, utr=str(d.get("utr", "")),
                          method=str(d.get("method", "upi")), note=str(d.get("note", "")))
    if not res.get("ok"):
        status_code = 503 if res.get("reason") == "persistence_failed" else 400
        raise HTTPException(status_code, res.get("message_telugu"))
    _rq = res.get("request", {}) or {}
    MAUD.audit("wallet_paid_full", "admin", {"code": str(d.get("code", "")), "amount": _rq.get("amount"),
                                             "utr": _rq.get("utr", "")})
    return {"success": True, **res}


@app.post("/api/admin/refund/{tsap_id}")
def admin_refund(tsap_id: str, amount: int = 0, reason: str = "refund", token: str = "", request: Request = None):
    """
    ↩️ Refund → referral commission clawback (referrer wallet nunchi theesestham).
    Customer refund adigithe idi kooda cheyyali — lekapote referrer double profit.
    """
    require_admin(request)   # 🛡️ WAVE 9: admin key lekunda 403 (PII/money/)
    _g = _payout_token_guard(token)
    if _g:
        return _g
    user = _user_or_404(tsap_id)
    if not user.get("referred_by"):
        return {"success": True, "reason": "no_referral", "message_telugu": "ఈ user కి referral లేదు"}
    if int(amount or 0) <= 0:
        raise HTTPException(400, "An explicit original paid amount is required for referral refund reversal")
    res = reverse_referral_payment(user, amount, DB_USERS, reason=reason)
    if res.get("reason") == "persistence_failed":
        raise HTTPException(503, res.get("message_telugu"))
    if res.get("success"):
        MAUD.audit("refunded", "admin", {"tsap_id": tsap_id, "amount": amount,
                                         "reversed": res.get("reversed"), "reason": reason})
    return {"success": bool(res.get("success")), **res}


@app.get("/api/referral/{tsap_id}/fraud-check")
def referral_fraud_check(tsap_id: str, request: Request = None):
    """🕵️ Self-check: మీ account లో emanna referral issue unda?"""
    require_owner(request, tsap_id)   # 🛡️ WAVE 9: IDOR fix — own data matrame
    user = _user_or_404(tsap_id)
    st = referral_stats_of(user)
    issues = list(st.get("flags", []))
    if user.get("referred_by") and str(user.get("referral_code", "")).upper() == str(user.get("referred_by", "")).upper():
        issues.append("self_referral_locked")
    return {"success": True, "tsap_id": tsap_id, "issues": issues,
            "clean": not issues, "paid_count": st.get("paid_count", 0),
            "wallet": st.get("wallet", 0),
            "message_telugu": "✅ Clean — మీ account లో ఏం problem లేదు" if not issues
            else "⚠️ Issues: %s" % ", ".join(issues)}




# A closed profile is a decision its owner already made: deleted, or married and off the
# market. Approving one brings the member, and their photographs, back without them asking.
# The control path guards this by refusing any non-pending record for moderation staff; the
# admin path had no guard at all, so the same click here resurrected a deleted member.
_CLOSED_MEMBER_STATUSES = frozenset({"deleted", "married_fixed"})


@app.post("/api/admin/approve/{tsap_id}")
def admin_approve(tsap_id: str, request: Request):
    """Admin approval; publication is queued separately and delivery is not implied."""
    require_admin(request, staff_ok=True)
    user = next((u for u in DB_USERS if u["tsap_id"] == tsap_id), None)
    if not user:
        raise HTTPException(404, "⚠️ Dorakaledu — ID check చెయ్యండి")
    if is_banned_member(user):
        raise HTTPException(403, "⛔ This profile was banned by the site team and cannot be approved. Unban it first.")
    if str(user.get("status") or "").strip().lower() in _CLOSED_MEMBER_STATUSES:
        # First, before the photo gate: a closed profile is refused whatever its photo
        # state is, and refused before anything is written. A guard that raised after
        # is_approved was set would leave the member approved and the response saying it
        # failed.
        raise HTTPException(409, {
            "reason": "PROFILE_CLOSED",
            "message_en": ("This profile was closed by its owner (deleted or married) and cannot be "
                           "approved. Showing it again is the member's own decision, from their own account."),
            "message_te": ("ఈ ప్రొఫైల్ మూసివేయబడింది (డిలీట్ లేదా వివాహం) — దీనిని ఆమోదించలేము. తిరిగి చూపించాలా అనేది సభ్యుడి నిర్ణయం."),
        })
    _require_gender_confirmed(user)
    _photo_gate = _photo_approval_gate(user)
    if not _photo_gate["ok"]:
        raise HTTPException(409, {
            "reason": _photo_gate["reason"],
            "photo_status": _photo_gate["photo_status"],
            "message_en": "This profile cannot be approved without its photo: approve the photo, or ask the member for one that passes.",
            "message_te": "ఫోటో లేకుండా ఈ ప్రొఫైల్‌ను ఆమోదించలేము. ఫోటో ఆమోదించండి లేదా సభ్యుడిని మంచి ఫోటో అడగండి.",
        })
    user_before = copy.deepcopy(user)
    # Before the card rebuild below, so the card is built from an approved photo.
    _approve_photo_in_the_same_act(user)
    user["is_approved"] = True
    user["status"] = "approved"
    if not _regenerate_profile_card(user):
        card_error = str(user.get("card_error") or "")
        user.clear()
        user.update(user_before)
        if card_error == "approved_photo_missing":
            # Permanent, and about this member's stored data rather than about the service
            # being unwell. A 503 here reads as "try again" to every client and monitor, and
            # the file is not coming back, so the retry never ends. Same refusal, honest code.
            raise HTTPException(409, {
                "reason": "PHOTO_FILE_MISSING",
                "message_en": "This profile's approved photo file is missing, so it cannot be approved. Restore the photo, or ask the member for one that passes.",
                "message_te": "ఈ ప్రొఫైల్‌కు ఆమోదించిన ఫోటో ఫైల్ దొరకలేదు, అందుకే ఆమోదించలేము. ఫోటోను పునరుద్ధరించండి లేదా సభ్యుడిని ఆమోదయోగ్యమైన ఫోటో అడగండి.",
            })
        raise HTTPException(503, "Profile card could not be regenerated safely. Please try again.")

    route = route_profile(user)
    user["post_hashtags"] = route["hashtags"]
    user["posted_channels"] = []
    if not _persist_core_state():
        user.clear()
        user.update(user_before)
        _regenerate_profile_card(user)
        raise HTTPException(503, "Profile approval could not be saved safely. Please try again.")
    publication = _queue_approved_profile_publication(user)
    caption = build_caption(user, tsap_id)
    targets = publication.get("targets", [])

    MAUD.audit("profile_approve", "admin", {
        "tsap_id": tsap_id, "queued": bool(publication.get("queued")), "targets": targets,
    })
    message = (f"Approved; queued for {len(targets)} configured destinations. Delivery is not confirmed."
               if publication.get("queued") else f"Approved; not queued ({publication.get('reason')}).")
    return {"success": True, "tsap_id": tsap_id, "posted_to": [], "publish_targets": targets,
            "publish_queued": bool(publication.get("queued")), "publish_reason": publication.get("reason"),
            "count": len(targets), "hashtags": route["hashtags"],
            "caption_preview": caption, "message": message}

@app.post("/api/admin/make_premium/{tsap_id}")
def admin_make_premium(tsap_id: str, gift_credits: int = 10, request: Request = None):
    """Legacy endpoint retained as a credit gift; it cannot fabricate a paid plan or verification."""
    require_admin(request)
    user = _find_user(tsap_id)
    if not user:
        raise HTTPException(404, "⚠️ Dorakaledu — ID check చెయ్యండి")
    gift_credits = req_int(gift_credits, "gift_credits", 1, 500)
    previous_credits = int(user.get("credits", 0) or 0)
    previous_history = list(user.get("credit_history") or [])
    user["credits"] = previous_credits + gift_credits
    user.setdefault("credit_history", []).append({
        "at": datetime.utcnow().isoformat(), "change": gift_credits,
        "reason": "admin_gift_interest_requests", "by": "admin",
    })
    if not _persist_core_state():
        user["credits"] = previous_credits
        user["credit_history"] = previous_history
        raise HTTPException(503, "Credit gift could not be saved safely. Please try again.")
    return {"success": True, "tsap_id": user.get("tsap_id"), "new_credits": user["credits"],
            "credits_added": gift_credits,
            "message_telugu": f"🎁 {gift_credits} interest-request credits జోడించబడ్డాయి. ఇది paid plan లేదా identity verification కాదు."}


@app.post("/api/admin/grant-plan")
@app.post("/api/admin/upgrade-user")
def api_admin_grant_plan(payload: dict, request: Request = None):
    """Admin grant for one of the current paid packs; complimentary grants are recorded separately."""
    role = require_admin(request, staff_ok=True)
    d = payload or {}
    ident = str(d.get("tsap_id") or d.get("id") or d.get("user_id") or d.get("phone") or "").strip()
    if not ident:
        raise HTTPException(400, "tsap_id / profile ID is required")
    user = _admin_find_user(ident)
    if not user:
        raise HTTPException(404, f"Profile ID / User '{ident}' not found")

    plan_code = str(d.get("plan", "S_99")).strip().upper()
    paid_codes = {"S_99", "S_199", "S_299", "S_499"}
    if plan_code not in paid_codes:
        raise HTTPException(400, "Only the current paid consumer plans can be activated here")
    plan = INTEREST_PLANS[plan_code]
    user_refs_before = list(DB_USERS)
    users_before = copy.deepcopy(DB_USERS)
    payments_before = copy.deepcopy(DB_PAYMENTS)
    pay_orders_before = copy.deepcopy(PP.PAY_ORDERS)
    credits_to_add = int(plan["profiles"])
    if d.get("credits") is not None:
        try:
            submitted_credits = int(d["credits"])
        except (TypeError, ValueError):
            raise HTTPException(400, "Plan credits must be a number")
        if submitted_credits != credits_to_add:
            raise HTTPException(400, f"{plan_code} includes exactly {credits_to_add} interest-request credits")
    payment_method = str(d.get("method") or d.get("payment_method") or "").strip().upper()
    allowed_payment_methods = {"UPI_QR", "PHONEPE", "GPAY", "BANK_TRANSFER", "CASH", "ADMIN_COMPLIMENTARY"}
    if payment_method not in allowed_payment_methods:
        raise HTTPException(400, "Choose a recognized payment source before activating a plan")
    is_comped = payment_method == "ADMIN_COMPLIMENTARY"
    amount = 0 if is_comped else int(plan["price"])
    try:
        submitted_amount = int(d["amount"]) if d.get("amount") is not None else amount
    except (TypeError, ValueError):
        raise HTTPException(400, "Payment amount must be a number")
    if not is_comped and submitted_amount != amount:
        raise HTTPException(400, f"{plan_code} price is ₹{amount}; amount mismatch")
    notes = str(d.get("notes") or d.get("note") or "").strip()
    proof = str(d.get("utr") or d.get("payment_proof") or "").strip()
    if is_comped:
        if len(notes) < 8:
            raise HTTPException(400, "A reason of at least 8 characters is required for a complimentary grant")
        proof = ""
    elif not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ./_:-]{5,63}", proof) or not any(ch.isdigit() for ch in proof):
        raise HTTPException(400, "A valid UTR, receipt, or payment-proof reference is required for paid activation")
    duplicate_proof = any(
        str(row.get("utr", "") or "").strip().upper() == proof.upper()
        and str(row.get("status", "")).lower() not in {"refunded", "reversed"}
        for row in DB_PAYMENTS if proof
    ) or any(
        str(row.get("utr", "") or "").strip().upper() == proof.upper()
        and str(row.get("status", "")).lower() not in {"refunded", "reversed"}
        for row in PP.PAY_ORDERS if proof
    )
    if duplicate_proof:
        raise HTTPException(409, "This payment proof reference was already recorded; reconcile it before retrying")

    user["plan"] = plan_code
    user["is_premium"] = True
    if not is_comped:
        user["has_paid"] = True
    user["credits"] = int(user.get("credits", 0) or 0) + credits_to_add
    user["plan_expiry"] = (datetime.utcnow() + timedelta(days=int(plan["validity_days"]))).isoformat()
    user.setdefault("credit_history", []).append({
        "at": datetime.utcnow().isoformat(), "change": credits_to_add,
        "reason": ("admin_complimentary_plan_" if is_comped else "admin_grant_") + plan_code,
        "by": role, "note": notes,
    })

    order_id = f"ADM-GRANT-{int(time.time())}-{random.randint(100, 999)}"
    payment_record = {
        "order_id": order_id, "user_id": user.get("tsap_id"), "tsap_id": user.get("tsap_id"),
        "amount": amount, "plan": plan_code, "purpose": "credits",
        "status": "comped" if is_comped else "paid",
        "method": payment_method, "utr": proof, "payment_proof": proof,
        "payment_proof_status": "operator_recorded" if not is_comped else "not_applicable_complimentary",
        "notes": notes, "created_at": datetime.utcnow().isoformat(),
        "paid_at": "" if is_comped else datetime.utcnow().isoformat(), "fulfilled": True,
    }
    DB_PAYMENTS.append(payment_record)
    PP.PAY_ORDERS.append({
        "id": order_id, "pay_order_id": order_id, "tsap_id": user.get("tsap_id"),
        "purpose": "credits", "ref": plan_code, "amount": amount,
        "final_amount": amount, "discount": 0, "offer_code": "",
        "status": "comped" if is_comped else "paid", "mode": payment_method,
        "paid_via": payment_method, "utr": proof, "payment_id": order_id,
        "created_at": payment_record["created_at"], "paid_at": payment_record["paid_at"],
        "receipt": None, "operator": role,
    })

    # v2.3 step 7b: operator-recorded grants no longer mint referral rewards.
    # Commissions mint ONLY from signature-verified gateway webhooks (plan 1.2).
    if not _persist_core_state() or not PP._persist():
        _restore_user_snapshot(users_before, user_refs_before)
        DB_PAYMENTS[:] = payments_before
        PP.PAY_ORDERS[:] = pay_orders_before
        _persist_core_state()
        PP._persist()
        raise HTTPException(503, "Plan grant could not be saved safely. Please try again.")
    MAUD.audit("admin_grant_plan", role, {"tsap_id": user.get("tsap_id"), "plan": plan_code,
                                           "credits": credits_to_add, "comped": is_comped})

    return {
        "success": True, "tsap_id": user.get("tsap_id"), "full_name": user.get("full_name"),
        "plan": plan_code, "credits": user.get("credits"), "credits_added": credits_to_add,
        "plan_expiry": user.get("plan_expiry"), "comped": is_comped,
        "is_verified": safety.has_verification_evidence(user),
        "verification": safety.verification_badge(user),
        "message_telugu": f"{user.get('tsap_id')} కి {plan['label']} (₹{plan['price']}) plan active అయ్యింది (+{credits_to_add} interest-request credits). Verification వేరుగా ఉంటుంది.",
        "message": f"Activated {plan_code} for {user.get('tsap_id')} (+{credits_to_add} interest-request credits)",
    }


def _public_channel_links() -> dict:
    """Owner-configured links for public listings only; private registry rows stay internal."""
    return {key: value for key, value in CHAN.public_links().items() if is_public_channel(key)}


def _channel_stats_public() -> dict:
    """Counts for the public directory, excluding operator-hidden listings."""
    return public_channel_stats()


def _channel_public(key: str, ch: dict) -> dict:
    """Registry entry using only explicit usernames/invite links; no inferred status."""
    username = str(ch.get("username") or "").strip().lstrip("@")
    configured_links = channel_links(key)
    mapped_links = _public_channel_links().get(key)
    if mapped_links is not None:
        public_link = str(mapped_links.get("telegram") or "")
        public_whatsapp = str(mapped_links.get("whatsapp") or "")
    elif key in getattr(CHAN, "OVERRIDES", {}):
        # An explicit admin override may intentionally disable a base link.
        public_link = ""
        public_whatsapp = ""
    else:
        public_link = str(configured_links.get("telegram") or "")
        public_whatsapp = str(configured_links.get("whatsapp") or "")
    route = ch.get("route") if isinstance(ch.get("route"), dict) else {}
    routing_eligible = _routing_is_explicit(ch)
    return {
        "key": key,
        "tier": ch.get("tier"),
        "name": ch.get("name"),
        "username": "@" + username if username else "",
        "link": public_link,
        "whatsapp_link": public_whatsapp,
        # No bot deep-link contract is configured for channel joins.
        "deep_link": "",
        "desc": ch.get("desc"),
        "hashtags": ch.get("hashtags", []),
        "wave": ch.get("wave"),
        "routing_eligible": routing_eligible,
        "destination_configured": bool(ch.get("routing_destination")),
        "external_status_checked": False,
        "status": ("Explicit destination configured; external availability and bot permissions unchecked"
                   if routing_eligible else "No posting destination configured"),
        "photo": f"/api/channels/photo/{key}.png",
        "caste": (route or {}).get("caste", ""),
        "gender": (route or {}).get("gender", ""),
    }

@app.get("/api/channels/photo/{key}.png")
def channel_photo(key: str):
    """Serve a maintained channel asset; a public GET never creates or replaces artwork."""
    import setup_channels as SC
    if not is_public_channel(key):
        raise HTTPException(404, "Channel listing not found")
    path = os.path.join(SC.ASSET_DIR, "%s.png" % key)
    if not os.path.isfile(path):
        raise HTTPException(404, "No maintained channel artwork is available for this listing")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/channels/{key}/kit")
def channel_kit(key: str):
    """ఒక్క channel కి full kit — description + 📌 pinned post + rules + share text (website నుంచి copy)."""
    import channel_content as CC
    ch = CHANNELS.get(key)
    if not ch or not is_public_channel(key):
        raise HTTPException(404, "Channel దొరకలేదు: %s" % key)
    public_channel = _channel_public(key, ch)
    return {"key": key, "name": CC.perfect_title(key, ch), "desc": CC.perfect_description(key, ch),
            "pinned_post": CC.pinned_welcome(key, ch), "rules_post": CC.rules_post(key),
            "share_text": CC.share_text(key, ch, telegram_link=public_channel["link"]), "dp_text": CC.dp_text(key),
            "hashtags": ch.get("hashtags", []), "username": public_channel["username"],
            "link": public_channel["link"], "photo": f"/api/channels/photo/{key}.png",
            "routing_eligible": public_channel["routing_eligible"],
            "destination_configured": public_channel["destination_configured"], "wave": ch.get("wave"),
            "external_status_checked": False, "deep_link": "",
            "status": public_channel["status"],
            "how_to_setup_telugu": [
                "1) Use only an owner-confirmed exact posting destination or public invite URL. Blank values are intentional; do not guess a replacement.",
                "2) Posting is disabled unless the exact destination is explicitly configured. A bot identity or admin permission is not assumed.",
                "3) If the operator separately enables posting, run the read-only --check for the exact destination and review results before any mutation.",
                "4) --apply may change metadata, upload artwork, create an invite, send and pin; use only with separate explicit operator approval.",
            ]}


@app.get("/api/channels/setup-plan")
def channels_setup_plan(wave: Optional[int] = None, request: Request = None):
    """Setup summary for directory-listed channels. Operator only: config problems are internal."""
    if not is_admin(request):
        return {"success": True, "restricted": True, "stats": _channel_stats_public()}
    plan = [row for row in channels_config_setup_plan(wave) if is_public_channel(row.get("key", ""))]
    problems = [row for row in channel_health_report() if is_public_channel(row.get("key", ""))]
    return {"plan": plan, "config_problems": problems, "stats": _channel_stats_public(),
            "message_telugu": "Public directory order లోని listings మాత్రమే చూపిస్తున్నాం. External availability లేదా delivery నిర్ధారించబడదు."}


def _build_channels_directory() -> dict:
    """Full public channel directory (all tiers). Pure function of the registry and admin overrides."""
    tiers = channels_by_tier()
    out_tiers = {
        tier_key: public_rows
        for tier_key, items in tiers.items()
        if (public_rows := [_channel_public(channel["key"], channel)
                            for channel in items if is_public_channel(channel["key"])])
    }
    stats = _channel_stats_public()
    return {
        "brand": "మన వివాహ | Mana Vivaha",
        "site": "https://manavivaha.in",
        "stats": stats,
        "tiers": {
            tier_key: label for tier_key, label in {
                "L0_OFFICIAL": "Official service-information listing",
                "L1_REGION": "Telangana, Andhra Pradesh and NRI directory listings",
                "L2_RELIGION": "Religion and community directory listings",
                "L3_CASTE": "Selected community and gender listings",
                "L4_SPECIAL": "Additional member-submitted profile categories",
            }.items() if tier_key in out_tiers
        },
        "channels_by_tier": out_tiers,
        "routing_eligible": [_channel_public(c["key"], c) for c in live_channels() if is_public_channel(c["key"])],
        "not_routing_eligible": [_channel_public(c["key"], c) for c in pending_channels() if is_public_channel(c["key"])],
        "external_status_checked": False,
        "total_routing_eligible": stats["routing_eligible"],
        "total_listed": stats["total"],
    }


# The directory is public and identical for every caller (the only input is the
# optional `tier` filter), so one process-wide copy is safe to share. Building it
# is expensive (~0.35 s, 129 KB), so it is rebuilt at most once per TTL, and at
# once when the admin channel overrides change. 0 disables the cache.
def _channels_cache_ttl() -> float:
    raw = str(os.getenv("CHANNELS_CACHE_TTL_SECONDS", "") or "").strip()
    try:
        value = float(raw) if raw else 60.0
    except ValueError:
        return 60.0
    return value if 0 <= value <= 600 else 60.0


_CHANNELS_CACHE_TTL_SECONDS = _channels_cache_ttl()
_CHANNELS_CACHE: Dict[str, Any] = {"at": 0.0, "fingerprint": None, "payload": None}
_CHANNELS_CACHE_LOCK = threading.Lock()


def _channels_cache_now() -> float:
    return time.monotonic()


def _channels_overrides_fingerprint() -> str:
    """Cheap digest of the admin channel overrides, so an admin edit shows up immediately."""
    try:
        blob = json.dumps(CHAN.OVERRIDES, sort_keys=True, default=str, ensure_ascii=False)
    except Exception:
        return "unhashable:%s" % time.monotonic()  # never matches, so the cache is bypassed
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _channels_directory_cached() -> dict:
    """Shared read-only payload. Callers must not mutate the returned dict."""
    ttl = _CHANNELS_CACHE_TTL_SECONDS
    if ttl <= 0:
        return _build_channels_directory()
    fingerprint = _channels_overrides_fingerprint()
    now = _channels_cache_now()
    with _CHANNELS_CACHE_LOCK:
        cached = _CHANNELS_CACHE["payload"]
        if (cached is not None and _CHANNELS_CACHE["fingerprint"] == fingerprint
                and 0 <= now - _CHANNELS_CACHE["at"] < ttl):
            return cached
        # Built under the lock so a burst of requests after expiry triggers one rebuild.
        payload = _build_channels_directory()
        _CHANNELS_CACHE.update(at=now, fingerprint=fingerprint, payload=payload)
        return payload


@app.get("/api/channels")
def channels(tier: Optional[str] = None):
    """Canonical channel directory; external usernames and permissions are not checked here."""
    payload = _channels_directory_cached()
    if tier:
        items = payload["channels_by_tier"].get(tier, [])
        return {"tier": tier, "channels": items, "count": len(items), "stats": payload["stats"]}
    return payload

@app.post("/api/channels/route")
def channels_route(payload: dict):
    """
    Profile → ee channels lo post avutundi (preview). Bot + website iddariki same logic.
    Body: {"gender":"Bride","state":"TS","caste":"Reddy","age":24,"job":"Software Engineer", ...}
    """
    r = route_profile(payload)
    return {
        "success": True,
        "channels": r["usernames"],
        "keys": r["keys"],
        "reasons": r["reasons"],
        "hashtags": r["hashtags"],
        "count": r["count"],
        "notes": r["notes"],
        "preview_caption": build_caption(payload, str(payload.get("tsap_id") or "")),
    }

@app.get("/api/publish/status")
def publish_status_endpoint(request: Request = None):
    """Telegram + WhatsApp auto-publish status (dry-run? tokens unnai? enni targets?).

    🔒 WAVE 9: mundu ee endpoint lo anti-ban event details lo FULL phone numbers vachedi (public leak).
    Ippudu public ki mask (98••••••45), admin key unte full details.
    """
    if not is_admin(request):
        return {"success": True, "restricted": True, "pii_masked": True,
                "note_telugu": "🔒 Operator details admin login తో మాత్రమే (X-Admin-Key)"}
    return {"success": True, **publish_status(), "worker_running": worker_running()}

@app.get("/api/publish/log")
def publish_log_endpoint(limit: int = 20, request: Request = None):
    """ఇప్పటివరకు publish అయిన profiles log (audit). 🔒 WAVE 9: public కి PII mask."""
    limit = clamp_int(limit, "limit", 1, 200, 20)
    out = {"success": True, "count": limit, "log": read_log(limit)}
    if not is_admin(request):
        out = mask_pii(out)
        out["pii_masked"] = True
    return out

@app.post("/api/publish/now/{tsap_id}")
async def publish_now(tsap_id: str, request: Request = None):
    """Manual re-post (admin) — already register అయిన profile ని మళ్లీ channels కి pampu."""
    require_admin(request, staff_ok=True)   # 🛡️ WAVE 9: admin key lekunda 403 (PII/money/)
    user = next((u for u in DB_USERS if u["tsap_id"] == tsap_id), None)
    if not user:
        raise HTTPException(404, "Profile not found")
    res = await publish_profile(user, tsap_id)
    return {"success": True, **res}

@app.post("/api/publish/preview")
def publish_preview(payload: dict, request: Request = None):
    """Preview is public-safe by default; full message bodies require admin access."""
    profile = payload or {}
    tsap_id = str(profile.get("tsap_id") or "")
    targets = post_targets(profile)
    if not is_admin(request):
        return {"success": True, "preview_available": False,
                "target_count": len(targets.get("routing_candidates", [])),
                "message": "Preview content is withheld outside the protected operator workflow."}
    return {
        "success": True,
        "preview_available": True,
        "telegram_caption": build_caption(profile, tsap_id),
        "whatsapp_text": build_whatsapp_text(profile, tsap_id),
        "share_text": build_share_text(profile, tsap_id),
        "targets": targets,
    }

@app.get("/api/channels/routing-eligible")
def channels_routing_eligible():
    rows = [_channel_public(c["key"], c) for c in live_channels() if is_public_channel(c["key"])]
    return {"routing_eligible": rows, "count": len(rows),
            "external_status_checked": False,
            "status": "Registry eligibility only; external availability and bot permissions are unchecked"}


# ===========================================================================
# 💌 INTEREST / REQUEST + 💳 CREDITS + 🛡️ WHATSAPP ANTI-BAN CONTROL
# ===========================================================================
_USERS_ID_MAP: dict = {}
_USERS_PHONE_MAP: dict = {}

def _ensure_db_initialized():
    global DB_USERS
    if not DB_USERS:
        try:
            _snap = DBSTORE.load()
            if _snap and _snap.get("users"):
                DB_USERS.extend(u for u in _snap["users"] if isinstance(u, dict) and not _is_synthetic_profile(u))
                _reindex_users()
        except Exception:
            pass

async def _photo_quality_gate(data: bytes, checks: dict, staff_hints: Optional[dict] = None) -> None:
    """PHOTO_QUALITY_V2: off (default) / shadow (record face_sharp + face ratio, never reject) / enforce."""
    mode = os.environ.get("PHOTO_QUALITY_V2", "").strip().lower()
    if mode in ("1", "true", "on"):
        mode = "enforce"
    if mode not in ("shadow", "enforce"):
        return
    checks["quality_mode"] = mode
    _qv = await run_in_threadpool(photo_quality.face_quality, data)  # one worker run per request
    if mode == "shadow":
        if staff_hints is not None:
            try:
                # Shadow only, staff-only (never in a member response), never rejects.
                # Off the event loop: a 10 MB JPEG decode takes ~200 ms.
                staff_hints["synthetic_signals"] = await run_in_threadpool(photo_quality.synthetic_signals, data)
            except Exception:
                pass
        checks.update(_qv["checks"])
        if not _qv["ok"]:
            checks["quality_shadow_reason"] = _qv["reason"]  # distinguishes unavailable from not recorded
        return
    if not _qv["ok"]:
        raise HTTPException(503 if _qv["reason"] == "FACE_CHECK_UNAVAILABLE" else 422, {
            "reason": _qv["reason"], "message_en": _qv["en"], "message_telugu": _qv["te"],
            "en": _qv["en"], "te": _qv["te"]})
    checks.update(_qv["checks"])


def _photo_source_check(data: bytes, staff_hints: dict, filename: str = "") -> None:
    """Record where the file says it came from. Never rejects: staff evidence only.

    A stock portrait used once has no duplicate to match, so this is the only signal
    available on first use. It reads metadata only - no pixel analysis beyond what
    the photo pipeline already does - and a clean result proves nothing, because
    metadata can be stripped or forged. A file that names a stock origin goes to the
    staff queue. Every band is stored, clear included, so a reviewer can tell a
    clean result from a check that never ran.
    """
    if os.environ.get("TRUST_SIGNALS", "").strip().lower() not in _TRUST_MODES:
        return
    try:
        import photo_source

        sig = photo_source.signals(data, filename)
    except Exception:
        return
    band = str(sig.get("band") or "")
    if band in ("clear", "watch", "review"):
        # Every band is stored, clear included: an absent key means the check did not run.
        staff_hints["photo_source"] = {
            "band": band,
            "score": int(sig.get("score") or 0),
            "reasons": [{"code": str(r.get("code") or ""), "detail": str(r.get("detail") or "")[:120]}
                        for r in (sig.get("reasons") or [])[:4]],
            "note": str(sig.get("note") or "")[:160],
        }


def _photo_dup_check(data: bytes, checks: dict, exclude_tid: str = "", face_box=None):
    """Record the photo's perceptual hash; with PHOTO_DUP_GATE on, reject a near-identical
    photo already on another profile. The hash is a similarity key, not a recognition feature.

    PHOTO_DUP_GATE MUST STAY OFF until DUP_MAX_DISTANCE is calibrated on a set of different
    people with a stated false-positive rate: the current value is only validated on re-encodes
    of one fixture (true positives), and has no measured false-positive rate. The phash is
    recorded even with the flag off on purpose (it only surfaces in the admin moderation queue)
    so the known-hash set exists when calibration is done. The check and the profile insert are
    not atomic; concurrent identical uploads can both pass."""
    try:
        h = photo_quality.phash(data)
        checks["phash"] = format(h, "016x")
    except Exception:
        h = None
    # Second fingerprint, aligned to the detected face box: it survives a recrop or
    # a re-encode where a whole-frame hash does not (scripts/calibrate_photo_dup.py).
    fp = None
    try:
        fp = photo_dup.fingerprint(data, face_box)
        checks["photo_fp"] = fp
    except Exception:
        fp = None
    # Shadow duplicate match: recorded for a staff reviewer, never a rejection. A
    # genuine member may be re-registering, and a wrong auto-reject turns away a
    # real person, so a match only puts both photos in front of a human.
    if fp is not None and os.environ.get("TRUST_SIGNALS", "").strip().lower() in _TRUST_MODES:
        known = {}
        for _u in DB_USERS:
            if not isinstance(_u, dict) or not _u.get("tsap_id"):
                continue
            if exclude_tid and str(_u.get("tsap_id")) == exclude_tid:
                continue
            _fp = _photo_fp_of(_u)
            if isinstance(_fp, dict):
                known[str(_u["tsap_id"])] = _fp
        _dup_owner, _dup_match = photo_dup.best_match(fp, known)
        if _dup_owner and _dup_match and photo_dup.rank(_dup_match["verdict"]) >= 1:
            checks["photo_dup_match"] = {
                "tsap_id": _dup_owner,
                "verdict": _dup_match["verdict"],
                "dhash": _dup_match["dhash"],
                "corr": _dup_match["corr"],
                "label": photo_dup.verdict_label(_dup_match["verdict"]),
            }
    if h is None or os.environ.get("PHOTO_DUP_GATE", "").lower() not in ("1", "true", "on"):
        return
    known = {}
    for _u in DB_USERS:
        _hx = (_u.get("photo_checks") or {}).get("phash") if isinstance(_u, dict) else None
        if _hx and _u.get("tsap_id"):
            try:
                known[str(_u["tsap_id"])] = int(_hx, 16)
            except ValueError:
                pass
    if photo_quality.is_duplicate(h, known, exclude=exclude_tid or None):
        raise HTTPException(422, {
            "reason": "PHOTO_REUSED",
            "message_en": "This photo is already used on another profile. Upload your own recent photo.",
            "message_telugu": "ఈ ఫోటో ఇప్పటికే మరో ప్రొఫైల్‌లో ఉంది. మీ స్వంత ఇటీవలి ఫోటోను అప్‌లోడ్ చేయండి.",
            "en": "This photo is already used on another profile. Upload your own recent photo.",
            "te": "ఈ ఫోటో ఇప్పటికే మరో ప్రొఫైల్‌లో ఉంది. మీ స్వంత ఇటీవలి ఫోటోను అప్‌లోడ్ చేయండి."})

_TRUST_MODES = ("shadow", "on", "1", "true")

# One rule for every long free-text field a member can write. Registration and
# profile edit must reject the same content with the same words; they used to
# disagree, so a clean registration could be edited into a phone number.
_CONTACT_TEXT_MESSAGES = {
    "about_myself": "🔒 Do not add a phone number or email to About — keep contact details private",
    "expectations": "🔒 Do not add a phone number or email to Expectations — keep contact details private",
}


def _photo_fp_of(u) -> dict | None:
    """Stored duplicate-detection fingerprint for one profile, if any."""
    checks = u.get("photo_checks") if isinstance(u, dict) else None
    fp = checks.get("photo_fp") if isinstance(checks, dict) else None
    return fp if isinstance(fp, dict) else None


def _trust_signals_for(user: dict, request=None) -> dict | None:
    """Registration trust signals: duplicate-account, contact quality and bio wording.

    Returns None when TRUST_SIGNALS is unset, so an unflagged deploy writes nothing
    and behaves exactly as before. Never rejects or hides: the result is stored for
    the staff review queue and is not part of any member-facing serializer."""
    if os.environ.get("TRUST_SIGNALS", "").strip().lower() not in _TRUST_MODES:
        return None
    try:
        accounts = []
        for other in DB_USERS:
            if not isinstance(other, dict) or not other.get("tsap_id"):
                continue
            if str(other.get("tsap_id")) == str(user.get("tsap_id")):
                continue
            accounts.append({"tsap_id": other.get("tsap_id"), "phone": other.get("phone"),
                             "email": other.get("email"), "name": other.get("full_name"),
                             "dob": other.get("dob"), "device_hash": other.get("device_hash"),
                             "photo_fp": _photo_fp_of(other)})
        device = str(user.get("device_hash") or "")
        if not device and request is not None:
            try:
                device = device_hash_from_headers(request.headers)
            except Exception:
                device = ""
        return trust_signals.registration_signals(
            phone=str(user.get("phone") or ""),
            email=str(user.get("email") or ""),
            name=str(user.get("full_name") or ""),
            dob=str(user.get("dob") or ""),
            device_hash=device,
            photo=_photo_fp_of(user),
            existing_accounts=accounts,
            is_nri=bool(user.get("is_nri")),
            country=str(user.get("country") or "India"),
            bio=" ".join(str(user.get(k) or "") for k in ("about_myself", "about_family", "expectations")))
    except Exception:
        return None


def _record_text_signals(user: dict) -> None:
    """Re-score the member's own prose after a profile edit. Staff-only field."""
    if os.environ.get("TRUST_SIGNALS", "").strip().lower() not in _TRUST_MODES:
        return
    try:
        text = " ".join(str(user.get(k) or "") for k in ("about_myself", "about_family", "expectations"))
        if not text.strip():
            user.pop("text_checks", None)
            return
        user["text_checks"] = trust_signals.text_signals(text)
    except Exception:
        pass


def _attach_message_signals(rec: dict, note: str, from_id: str) -> None:
    """Record scam wording and copy-paste repetition on an interest message.

    Record-only: the request is still delivered. One member asking many others for
    money or an off-site number is the pattern worth showing a reviewer."""
    if os.environ.get("TRUST_SIGNALS", "").strip().lower() not in _TRUST_MODES or not note:
        return
    try:
        text = trust_signals.text_signals(note)
        previous = [str(i.get("note") or "") for i in DB_INTERESTS
                    if isinstance(i, dict) and str(i.get("from_id")) == str(from_id)]
        repeat = trust_signals.repetition_signals(note, previous)
        if text["score"] or repeat["score"]:
            rec["message_checks"] = {
                "text": text,
                "repetition": repeat,
                "band": trust_signals.worse_band(text["band"], repeat["band"]),
            }
    except Exception:
        pass


def _trust_queue(limit: int = 100) -> dict:
    """Staff review queue built from stored signals. Read-only: no mutation, no action."""
    items = []
    for u in DB_USERS:
        if not isinstance(u, dict) or not u.get("tsap_id"):
            continue
        tsap_id = str(u.get("tsap_id"))
        trust = u.get("trust") if isinstance(u.get("trust"), dict) else None
        if trust and trust.get("band") in ("review", "high"):
            items.append(trust_signals.review_item(
                tsap_id=tsap_id, kind="registration", signals=trust,
                detail="; ".join(str(r.get("detail") or r.get("code")) for r in trust.get("reasons", [])[:6])))
        person = (u.get("person_staff_hints") or {}).get("possible_duplicate")
        if isinstance(person, dict) and person.get("tsap_id"):
            other = str(person.get("tsap_id") or "")
            if other and not duplicate_pairs.is_resolved(tsap_id, other):
                matched = [str(f) for f in (person.get("matched") or [])]
                items.append({"tsap_id": tsap_id, "other": other,
                              "kind": "possible_duplicate_person", "score": 45, "band": "review",
                              "reasons": [("MATCHED_%s" % f.upper()) for f in matched],
                              "categories": [],
                              "detail": "resembles %s on %s" % (other, ", ".join(matched) or "name+dob")})
        dup = (u.get("photo_staff_hints") or {}).get("photo_duplicate")
        if (isinstance(dup, dict) and dup.get("verdict") in ("near_duplicate", "same_file")
                and not duplicate_pairs.is_resolved(tsap_id, str(dup.get("tsap_id") or ""))):
            other_tid = str(dup.get("tsap_id") or "").upper()
            other_user = _find_user(other_tid) if other_tid else None
            # What the signal actually measures: the same photo, not the same person. A
            # reviewer who reads it as "same person" makes a wrong decision on a correct
            # signal, so the row says photo and carries both images to compare.
            items.append({"tsap_id": tsap_id, "other": other_tid, "kind": "photo_duplicate",
                          "kind_label_en": "Same photo file on another profile",
                          "kind_label_te": "అదే ఫోటో ఫైల్ మరో ప్రొఫైల్‌లో ఉంది",
                          "score": 50 if dup.get("verdict") == "same_file" else 40,
                          "band": "review", "reasons": ["PHOTO_ALREADY_USED"], "categories": [],
                          "verdict": dup.get("verdict"),
                          "label_en": dup.get("label") or photo_dup.verdict_label(dup.get("verdict")),
                          "label_te": photo_dup.verdict_label(dup.get("verdict"), "te"),
                          "photo_url": u.get("photo_url") or "",
                          "other_photo_url": (other_user or {}).get("photo_url") or "",
                          "detail": "%s (%s) — dHash %s, corr %s" % (
                              dup.get("label", ""), other_tid, dup.get("dhash"), dup.get("corr"))})
        text = u.get("text_checks") if isinstance(u.get("text_checks"), dict) else None
        if text and text.get("band") in ("review", "high"):
            items.append(trust_signals.review_item(
                tsap_id=tsap_id, kind="profile_text", signals=text,
                detail=", ".join(str(h.get("phrase")) for h in text.get("hits", [])[:4])))
    for rec in DB_INTERESTS:
        if not isinstance(rec, dict):
            continue
        checks = rec.get("message_checks") if isinstance(rec.get("message_checks"), dict) else None
        if not checks or checks.get("band") not in ("review", "high"):
            continue
        text = checks.get("text") or {}
        repeat = checks.get("repetition") or {}
        items.append(trust_signals.review_item(
            tsap_id=str(rec.get("from_id") or ""), kind="interest_message",
            signals={"score": max(int(text.get("score") or 0), int(repeat.get("score") or 0)),
                     "band": checks.get("band"), "categories": text.get("categories", []),
                     "reasons": [{"code": c} for c in repeat.get("reasons", [])]},
            detail="to %s: %s" % (rec.get("to_id", ""),
                                   ", ".join(str(h.get("phrase")) for h in text.get("hits", [])[:4]))))
    # Label, never exclude. A signal about a member who has left is still a signal a
    # reviewer has to close, and the row is evidence, so dropping it to tidy the list would
    # drop a safety signal. The reviewer gets the state instead of having to infer it from
    # fields that say the same thing about three different states.
    for item in items:
        owner_record = _find_user(str(item.get("tsap_id") or ""))
        item["member_state"] = member_state(owner_record) if owner_record else ""
    items.sort(key=lambda r: (-int(r.get("score") or 0), str(r.get("tsap_id"))))
    cap = max(1, min(int(limit or 100), 500))
    return {"count": len(items), "items": items[:cap],
            "note": "Signals for a human reviewer. Nothing here has been actioned."}


def _reindex_users():
    global _USERS_ID_MAP, _USERS_PHONE_MAP
    real_users = [u for u in DB_USERS if isinstance(u, dict) and not _is_synthetic_profile(u)]
    _USERS_ID_MAP = {str(u.get("tsap_id", "")).upper(): u for u in real_users if u.get("tsap_id")}
    _USERS_PHONE_MAP = {str(u.get("phone", "")).strip(): u for u in real_users if u.get("phone")}

def _find_user(tsap_id: str):
    """Exact profile-ID lookup (case-insensitive). Nothing else.

    This used to fall back to digit-suffix, phone-substring and name-substring matching. Behind public,
    ID-guessable routes (GET /api/search/{id}) that made a phone number, a phone fragment or even one letter
    of a name resolve a member: a reverse-lookup oracle that contradicts the anti-enumeration contract.
    Staff lookups by phone use _admin_find_user (exact full number only)."""
    if not tsap_id:
        return None
    _ensure_db_initialized()
    raw = str(tsap_id).strip().upper()
    if not raw:
        return None
    if raw in _USERS_ID_MAP:
        return _USERS_ID_MAP[raw]
    found = next((u for u in DB_USERS if not _is_synthetic_profile(u) and str(u.get("tsap_id", "")).upper() == raw), None)
    if found:
        _USERS_ID_MAP[raw] = found
    return found


def _phone_digits(value: Any) -> str:
    digits = re.sub(r"\D", "", str(value or ""))
    return digits[-10:] if len(digits) >= 10 else ""


def _admin_find_user(ident: str):
    """Staff lookup: exact profile ID, else the member's exact full phone number (last 10 digits).
    Never a substring, suffix or name match: a staff action (plan grant) must not land on a near miss."""
    found = _find_user(ident)
    if found:
        return found
    want = _phone_digits(ident)
    if not want:
        return None
    matches = [u for u in DB_USERS if not _is_synthetic_profile(u) and _phone_digits(u.get("phone")) == want]
    return matches[0] if len(matches) == 1 else None


@app.get("/api/plans")
def plans_endpoint():
    """Pricing ladder: FREE 3 → ₹99=5 → ₹199=12 → ₹299=25 → ₹499=50 (VIP) + add-ons."""
    return {
        "currency": "INR",
        "chatting": False,
        "model": "Interest requests; contact sharing only after the profile owner accepts (chatting లేదు)",
        "free_first": 3,
        "plans": plan_list_with_free(),
        "addons": addon_list(),
        "renewal": renewal_offer(),
        "bureau": bureau_list(),  # WAVE 29: pricing B2B single-source (page fallback tho match)
        "value_ladder": [f"₹{p['price']} plan: {p['profiles']} interest requests" for p in plan_list()],
        "note_telugu": "ఒక్క రిక్వెస్ట్ పంపేందుకు 1 క్రెడిట్ ఖర్చవుతుంది. బహిరంగ వెతుకుడులో సంప్రదింపు వివరాలు కనిపించవు. ఎదుటి వ్యక్తి అంగీకరించాక మీ ఖాతాలో ఆ రిక్వెస్ట్ వద్ద కనిపిస్తాయి. WhatsApp సందేశం తప్పక చేరుతుందని హామీ లేదు. రిక్వెస్ట్ను తిరస్కరిస్తే ఖర్చయిన 1 క్రెడిట్ ఒక్కసారి తిరిగి వస్తుంది; ఇది డబ్బు వాపసు కాదు. "
                       "₹299, ₹499 ప్లాన్ల గడువు ముగిసేవరకు మీ ప్రొఫైల్ చూసిన వారి పేర్లు చూడవచ్చు. సంబంధం కుదురుతుందని లేదా స్పందన వస్తుందని హామీ లేదు.",
    }


@app.get("/api/credits/{tsap_id}")
def credits_endpoint(tsap_id: str, request: Request = None):
    require_owner(request, tsap_id)   # 🛡️ WAVE 9: IDOR fix — own data matrame
    u = _find_user(tsap_id)
    if not u:
        raise HTTPException(404, "⚠️ User దొరకలేదు — TSAP ID check చెయ్యండి")
    sent = [i for i in DB_INTERESTS if i["from_id"] == tsap_id]
    return {
        "tsap_id": tsap_id,
        "credits": u.get("credits", 0),
        "plan": u.get("plan", "FREE"),
        "plan_label": get_plan(u.get("plan", "FREE"))["label"],
        "requests_sent": len(sent),
        "pending": len([i for i in sent if i["status"] == "pending"]),
        "accepted": len([i for i in sent if i["status"] == "accepted"]),
        "refunded": len([i for i in sent if i.get("credit_refunded")]),
        "plans": plan_list(),
        "message_telugu": ("✅ మీ దగ్గర %d interest-request credits ఉన్నాయి" % u.get("credits", 0)) if u.get("credits", 0) > 0
                          else "⚠️ Credits అయిపోయాయి. పెయిడ్ ప్లాన్లు, ధరలు /pricing లో; చెల్లింపు ఇంకా తెరవలేదు",
    }


@app.post("/api/credits/buy")
def credits_buy(payload: dict, request: Request):
    """Compatibility purchase route: an explicit isolated test fixture or verified PayPro order."""
    d = payload or {}
    tsap_id = str(d.get("tsap_id") or "").strip().upper()
    require_owner(request, tsap_id)
    user = _find_user(tsap_id)
    if not user:
        raise HTTPException(404, "User not found — register first.")
    _require_verified_email(user)
    plan_code = str(d.get("plan") or d.get("plan_id") or "S_99").strip().upper()
    plan = get_plan(plan_code)
    if plan.get("code") == "FREE" or int(plan.get("price", 0) or 0) <= 0:
        raise HTTPException(400, "Choose a valid paid plan or add-on.")

    # Explicit fixture mode is test-only; normal dev/preview and production stay fail-closed.
    if _test_payment_fixtures_enabled():
        applied = apply_payment(user, int(plan["price"]), plan_code)
        if not applied.get("ok"):
            raise HTTPException(400, applied.get("error", "Plan could not be applied."))
        order_id = "DEV-" + datetime.utcnow().strftime("%y%m%d%H%M%S") + str(len(DB_PAYMENTS) + 1).zfill(3)
        order = {
            "order_id": order_id,
            "tsap_id": tsap_id,
            "plan": plan_code,
            "amount": int(plan["price"]),
            "credits_added": int(applied.get("profiles_added", 0) or 0),
            "at": datetime.utcnow().isoformat(),
            "status": "paid",
            "kind": applied.get("kind", "plan"),
            "development_fixture": True,
        }
        DB_PAYMENTS.append(order)
        return {"success": True, "order": order, "credits_now": user.get("credits", 0),
                "plan": plan, "message_telugu": applied.get("message_telugu", "Development payment applied.")}

    result = PP.create_pay_order(tsap_id, "credits", plan_code,
                                 device_hash=device_hash_from_headers(request.headers))
    if not result.get("success"):
        raise HTTPException(503, result.get("message_telugu", "Payment is not configured."))
    pay_order = result["pay_order"]
    return {"success": True, "order": {"order_id": pay_order["id"], "tsap_id": tsap_id,
            "plan": plan_code, "amount": pay_order["final_amount"], "status": pay_order["status"],
            "payment_required": True}, "pay_order": pay_order, "credits_now": user.get("credits", 0),
            "plan": plan, "message_telugu": result.get("message_telugu", "Payment order created.")}


@app.post("/api/interest/send")
async def interest_send(payload: dict, request: Request = None):
    """
    💌 Interest pampu — 1 credit. Owner ki WhatsApp lo REQUESTER PROFILE + card veltundi.
    (idi user adigina core flow: chatting ledu, WhatsApp lo profile share matrame)
    """
    d = payload or {}
    from_id = d.get("from_id", "").strip()
    to_id = d.get("to_id", "").strip()
    note = d.get("note", "")
    require_owner(request, from_id)   # 🛡️ IDOR: mee ID tarvupuna matrame interest pampali
    note = clean(note, 300, "interest_note", allow_newlines=True)
    # The first message is the one place a stranger can hand over a phone number,
    # and /requests promises contact details follow the owner's acceptance. The
    # profile text fields already refuse this content, so the note refuses it with
    # the same detector and the same kind of message rather than scrubbing silently.
    if trust_signals.contact_details_in_text(note):
        abuse_log("interest_note_contact", f"{from_id}→{to_id}")
        return JSONResponse(status_code=400, content={
            "success": False, "reason": "contact_details_in_note",
            "message_en": "🔒 Keep phone numbers and email addresses out of your message — contact details are shared only if the profile owner accepts.",
            "message_telugu": "🔒 మీ సందేశంలో ఫోన్ నంబర్ లేదా ఈమెయిల్ పెట్టవద్దు — ప్రొఫైల్ యజమాని అంగీకరించిన తర్వాతే సంప్రదింపు వివరాలు పంచుకుంటాం.",
        })

    frm, to = _find_user(from_id), _find_user(to_id)
    if not frm:
        raise HTTPException(404, f"మీ TSAP ID దొరకలేదు: {from_id} — ముందు register చెయ్యండి")
    if not to:
        # Same refusal as hidden, removed, banned or blocked: from the sender's side
        # all five look alike, so none of them reveals a moderation or block state.
        raise HTTPException(404, f"Active approved profile not found: {to_id}")
    if not _is_approved_profile(frm):
        raise HTTPException(403, "Only an approved active member can send an interest request")
    _require_verified_email(frm)
    if not _is_approved_profile(to):
        # Do not let guessed IDs send requests to hidden, pending, or synthetic profiles.
        raise HTTPException(404, f"Active approved profile not found: {to_id}")

    # A block, a hidden profile and a removed profile must look identical from here.
    # Naming the block tells the person who was blocked that they were blocked, which
    # is a social event the blocker did not consent to causing; the member retrying
    # costs them nothing, because the daily limit caps it and no credit is charged.
    # The reason stays in the internal abuse log only.
    if safety.is_blocked(from_id, to_id, DB_BLOCKS):
        abuse_log("blocked_interest_attempt", f"{from_id}→{to_id}")
        abuse_count("blocked_interest")
        raise HTTPException(404, f"Active approved profile not found: {to_id}")
    if to.get("is_banned"):
        raise HTTPException(404, f"Active approved profile not found: {to_id}")

    _expire_interest_state()
    # 💬 ready-made Telugu template (optional)
    _tpl = str(d.get("template_id", "")).strip()
    if _tpl and not note:
        note = next((t["text"] for t in quality_templates() if t["id"] == _tpl), "")
    # WAVE 27 — check+deduct+append atomic per sender (double-click → okati matrame)
    with _INTEREST_LOCKS[from_id]:
        ok, reason = can_send_interest(frm, to, DB_INTERESTS)
        if not ok:
            if reason == "credits_ledu":
                return JSONResponse(status_code=402, content={
                    "success": False, "reason": "credits_ledu", "credits": frm.get("credits", 0),
                    "plans": plan_list(), "pay_url": "/requests#plans",
                    "message_telugu": "⚠️ Credits అయిపోయాయి. పెయిడ్ ప్లాన్లు, ధరలు /pricing లో; చెల్లింపు ఇంకా తెరవలేదు",
                    "message_en": "No request credits remain. Choose a plan to continue.",
                })
            _en = ("You already sent a request to this profile. Please wait for their reply." if "already" in reason
                   else "Interest requests are only for the opposite gender." if "opposite gender" in reason
                   else "You cannot send a request to your own profile." if "mee profile" in reason.lower() or "మీ profile కి మీరు" in reason
                   else "You withdrew a request to this profile, so it stays closed until the date the original request would have expired." if "withdraw" in reason
                   else "Daily request limit reached. Please try again tomorrow." if "Rojuki" in reason
                   else "Please enter a valid Profile ID." if "TSAP ID" in reason
                   else "")
            _body = {"success": False, "reason": reason, "message_telugu": reason}
            if _en:
                _body["message_en"] = _en
            return JSONResponse(status_code=400, content=_body)

        sender_before = copy.deepcopy(frm)
        comparison = {}
        observations = []
        try:
            comparison = topmatch.score_match_v2(frm, to)
            observations = (comparison.get("observations", []) + comparison.get("preference_notes", []))[:4]
        except Exception:
            observations = []

        rec = create_interest(frm, to, note=note, observations=observations,
                              channel=d.get("channel", "website"))
        deduct = deduct_credit(frm)
        if not deduct.get("success"):
            return JSONResponse(status_code=402, content={"success": False, "plans": plan_list(),
                                                          "message_telugu": deduct.get("message_telugu", "Credits లేదు")})
        DB_INTERESTS.append(rec)
        _attach_message_signals(rec, note, from_id)
        if not _persist_core_state():
            if rec in DB_INTERESTS:
                DB_INTERESTS.remove(rec)
            frm.clear()
            frm.update(sender_before)
            raise HTTPException(503, "Interest request could not be saved safely. Please try again.")

    # ── WhatsApp: owner ki requester profile (+ card image) | requester ki confirmation ──
    # Astrology is intentionally absent from interest notifications. An interest
    # request must never carry an unverified score, dosha flag, or horoscope claim.
    owner_text = interest_to_owner_text(frm, to, rec)
    notify_text = interest_notify_text(frm, to, rec)
    owner_phone = to.get("phone", "")
    frm_phone = frm.get("phone", "")
    wa_plan = enqueue_whatsapp([owner_phone], owner_text, image_id=from_id, priority=0,
                               kind="interest_to_owner")
    wa_plan2 = enqueue_whatsapp([frm_phone], notify_text, image_id=to_id, priority=0,
                                kind="interest_confirm")
    rec["notification_queue"] = {
        "owner_queued": bool(wa_plan.get("queued")),
        "requester_queued": bool(wa_plan2.get("queued")),
        "delivery_confirmed": False,
        "recorded_at": datetime.utcnow().isoformat(),
    }
    _persist_core_state()
    if not wa_plan.get("queued"):
        start_wa_worker()

    return {
        "success": True,
        "request_id": rec["request_id"],
        "status": rec["status"],
        "expires_in_days": INTEREST_EXPIRY_DAYS,
        "comparison": {
            "observations": comparison.get("observations", []),
            "differences": comparison.get("differences", []),
            "preferences": comparison.get("preferences", []),
            "notice": comparison.get("notice", "Member-entered profile details only; no compatibility score is calculated."),
        },
        "observations": observations,
        "credits_left": frm.get("credits", 0),
        "sent_to": safe_user(to),
        "whatsapp": {
            "mode": publish_config()["wa_mode"],
            "owner_queued": wa_plan.get("queued", False),
            "requester_queued": wa_plan2.get("queued", False),
            # Never return a click-to-chat URL containing the recipient's phone before consent.
            "owner_link_manual": "",
            "manual_notification_note": "No manual recipient link is exposed before owner acceptance; queue status does not confirm delivery.",
            "anti_ban": f"{int(WA_ENGINE.cfg()['min_gap_interest'])}–{int(WA_ENGINE.cfg()['max_gap_interest'])}s random gap (fast lane)",
        },
        "owner_message_preview": owner_text,
        "message_telugu": (f"💌 Interest request {safe_user(to)['full_name']} కి నమోదు అయ్యింది. "
                           "Configured notification queue కావచ్చు; delivery హామీ లేదు. Accept చేస్తే accepted-request account flows లో contact details అందుబాటులోకి వస్తాయి. "
                           f"మిగిలిన credits: {frm.get('credits', 0)}"),
    }


def _interest_pair_blocked(rec: dict) -> bool:
    """A safety block overrides prior acceptance in every request account view."""
    return safety.is_blocked(str(rec.get("from_id", "")), str(rec.get("to_id", "")), DB_BLOCKS)


def _visible_interest_records() -> list:
    # Preserve the durable request history. Blocking hides the pair's account
    # views without inventing a new permanent consent/unblock policy.
    return [rec for rec in DB_INTERESTS if not _interest_pair_blocked(rec)]


def _expire_interest_state():
    """Do not present an expiry/refund as saved when the core write failed.

    Credit buckets reconcile from the canonical user balance on ledger access.
    No separate bucket mutation is needed for this existing expiry path.
    """
    with INTEREST_RETURN_LOCK:
        if not has_expirable(DB_INTERESTS):
            return  # nothing can expire: skip the full-store snapshot (it deep-copied every member)
        records = [(rec, copy.deepcopy(rec)) for rec in DB_INTERESTS]
        users = [(user, copy.deepcopy(user)) for user in DB_USERS]
        if expire_old(DB_INTERESTS, DB_USERS) and not _persist_core_state():
            for ref, before in records + users:
                ref.clear()
                ref.update(before)
            raise HTTPException(503, "Request expiry and credit return could not be saved safely. Please try again.")


@app.get("/api/interest/inbox/{tsap_id}")
def interest_inbox(tsap_id: str, request: Request = None):
    require_owner(request, tsap_id)   # 🛡️ WAVE 9: IDOR fix — own data matrame
    u = _find_user(tsap_id)
    if not u:
        raise HTTPException(404, "⚠️ User దొరకలేదు — TSAP ID check చెయ్యండి")
    _expire_interest_state()
    data = inbox_for(u, DB_USERS, _visible_interest_records(), member_visible_fn=_is_approved_profile)
    data["credits"] = u.get("credits", 0)
    data["model"] = "owner acceptance → contact access in accepted-request account views; notification delivery is not guaranteed"
    return data


@app.get("/api/interest/sent/{tsap_id}")
def interest_sent(tsap_id: str, request: Request = None):
    require_owner(request, tsap_id)   # 🛡️ WAVE 9: IDOR fix — own data matrame
    u = _find_user(tsap_id)
    if not u:
        raise HTTPException(404, "⚠️ User దొరకలేదు — TSAP ID check చెయ్యండి")
    _expire_interest_state()
    data = sent_for(u, DB_USERS, _visible_interest_records(), member_visible_fn=_is_approved_profile)
    data["credits"] = u.get("credits", 0)
    return data


@app.post("/api/interest/respond")
async def interest_respond(payload: dict, request: Request = None):
    """Record the owner's decision (accept/decline) or sender's withdrawal (MV-004)."""
    with INTEREST_RETURN_LOCK:
        return _interest_respond_locked(payload, request)


def _interest_respond_locked(payload: dict, request: Request = None):
    d = payload or {}
    tsap_id = str(d.get("tsap_id", "")).strip().upper()
    request_id = d.get("request_id", "")
    action = (d.get("action", "") or "").lower()
    require_owner(request, tsap_id)   # 🛡️ IDOR: caller must own tsap_id
    caller = _find_user(tsap_id)
    if not caller:
        raise HTTPException(404, "⚠️ User దొరకలేదు — TSAP ID check చెయ్యండి")
    rec = next((i for i in DB_INTERESTS if i["request_id"] == request_id), None)
    if not rec:
        raise HTTPException(404, f"Request దొరకలేదు: {request_id}")
    if action == "withdraw":
        if str(rec.get("from_id", "")).upper() != tsap_id:
            raise HTTPException(403, "ఈ request మీరు పంపినది కాదు — sender మాత్రమే withdraw చేయగలరు")
        requester = caller
        owner = _find_user(rec["to_id"]) or {}
    else:
        if str(rec.get("to_id", "")).upper() != tsap_id:
            raise HTTPException(403, "ఈ request మీకు కాదు")
        owner = caller
        requester = _find_user(rec["from_id"])
    if _interest_pair_blocked(rec):
        raise HTTPException(403, "Contact and request actions are unavailable for this blocked pair")
    rec_before = copy.deepcopy(rec)
    requester_before = copy.deepcopy(requester) if requester is not None else None
    consent_before = copy.deepcopy(CONSENT_LEDGER)
    res = respond_interest(rec, owner, requester or {}, action)
    if not res.get("success"):
        return JSONResponse(status_code=400, content=res)
    if action in ("decline", "withdraw"):
        # Outstanding contact QR tokens for the pair die with the interest.
        contact_reveal.invalidate_pair(rec.get("from_id", ""), rec.get("to_id", ""))

    wa = {"queued": False, "delivery_confirmed": False}
    if action == "accept" and requester:
        requester_text = interest_accepted_text(requester, owner, rec)
        owner_text = interest_accepted_owner_text(owner, requester, rec)
        requester_wa = enqueue_whatsapp([requester.get("phone", "")], requester_text,
                                       image_id=owner["tsap_id"], priority=0, kind="interest_accepted")
        owner_wa = enqueue_whatsapp([owner.get("phone", "")], owner_text,
                                    image_id=requester["tsap_id"], priority=0, kind="interest_accepted_owner")
        wa = {
            "queued": bool(requester_wa.get("queued") or owner_wa.get("queued")),
            "requester_queued": bool(requester_wa.get("queued")),
            "owner_queued": bool(owner_wa.get("queued")),
            "delivery_confirmed": False,
            "note": "Queue state only; external WhatsApp delivery was not checked.",
        }
        res["contact"] = {"name": requester.get("full_name"), "phone": mask_phone(requester.get("phone", ""))}
        # This records the access grant from owner acceptance, not message delivery.
        try:
            log_consent("interest_accepted", owner.get("tsap_id", ""), requester.get("tsap_id", ""),
                        request_id=request_id, contact_access_granted=True,
                        note="Owner acceptance enabled contact access in accepted-request views.")
        except RuntimeError as exc:
            if str(exc).startswith("persistence_failed"):
                rec.clear()
                rec.update(rec_before)
                if requester is not None and requester_before is not None:
                    requester.clear()
                    requester.update(requester_before)
                raise HTTPException(503, "Consent event could not be saved safely. Please try again.")
            raise
        res["consent_record_telugu"] = "📜 Owner acceptance వల్ల accepted-request account views లో contact access ఇచ్చిన event నమోదు అయింది; message delivery proof కాదు."
    elif action == "decline":
        try:
            log_consent("interest_declined", owner.get("tsap_id", ""), (requester or {}).get("tsap_id", ""),
                        request_id=request_id, contact_access_granted=False,
                        note="Request declined; contact access not granted.")
        except RuntimeError as exc:
            if str(exc).startswith("persistence_failed"):
                rec.clear()
                rec.update(rec_before)
                if requester is not None and requester_before is not None:
                    requester.clear()
                    requester.update(requester_before)
                raise HTTPException(503, "Consent event could not be saved safely. Please try again.")
            raise
        if rec.get("credit_refunded") and requester:
            ECOSYSTEM3.refund_credit_bucket(requester, reason="interest_declined_refund", ref_id=request_id)
        if requester:
            txt = interest_declined_text(requester, owner, rec)
            decline_wa = enqueue_whatsapp([requester.get("phone", "")], txt, priority=0,
                                          kind="interest_declined")
            wa = {"queued": bool(decline_wa.get("queued")), "delivery_confirmed": False,
                  "note": "Queue state only; external WhatsApp delivery was not checked."}
    elif action == "withdraw":
        try:
            log_consent("interest_withdrawn", requester.get("tsap_id", ""), (owner or {}).get("tsap_id", ""),
                        request_id=request_id, contact_access_granted=False,
                        note="Sender withdrew pending interest request before recipient decision.")
        except RuntimeError as exc:
            if str(exc).startswith("persistence_failed"):
                rec.clear()
                rec.update(rec_before)
                if requester is not None and requester_before is not None:
                    requester.clear()
                    requester.update(requester_before)
                raise HTTPException(503, "Consent event could not be saved safely. Please try again.")
            raise
        rec["credit_refunded"] = True
        if requester:
            ECOSYSTEM3.refund_credit_bucket(requester, reason="interest_withdrawn_refund", ref_id=request_id)
            res["credits"] = requester.get("credits", 0)
            res["refund"] = 1
            res["message"] = "Request withdraw అయ్యింది — మీ credit refund అయ్యింది ✅"

    if not _persist_core_state():
        rec.clear()
        rec.update(rec_before)
        if requester is not None and requester_before is not None:
            requester.clear()
            requester.update(requester_before)
        CONSENT_LEDGER[:] = consent_before
        save_consent_ledger()
        raise HTTPException(503, "Interest response could not be saved safely. Please try again.")
    return {"success": True, "request": rec, "whatsapp": wa, "result": res,
            "message_telugu": res.get("message"), "credits": caller.get("credits", 0)}


@app.get("/api/interest/status/{request_id}")
def interest_status(request_id: str, request: Request):
    rec = next((i for i in DB_INTERESTS if i["request_id"] == request_id), None)
    if not rec:
        raise HTTPException(404, "Request not found")
    # 🛡️ WAVE 25: full names + private note — sender/receiver (leda admin) matrame
    try:
        require_owner(request, rec.get("from_id", ""))
    except HTTPException:
        require_owner(request, rec.get("to_id", ""))
    if _interest_pair_blocked(rec):
        raise HTTPException(403, "Request details are unavailable for this blocked pair")
    queue_state = rec.get("notification_queue") if isinstance(rec.get("notification_queue"), dict) else None
    status = str(rec.get("status", "pending"))
    response_done = status in {"accepted", "declined", "expired", "withdrawn"}
    contact_granted = bool(rec.get("contact_shared")) and status == "accepted"
    owner_queued = bool(queue_state and queue_state.get("owner_queued"))
    queue_label_en = ("Owner notification queued" if owner_queued else
                      "Owner notification was not queued" if queue_state else
                      "Owner notification queue status not recorded")
    queue_label_te = ("Owner notification queue లో చేర్చబడింది" if owner_queued else
                      "Owner notification queue కాలేదు" if queue_state else
                      "Owner notification queue స్థితి నమోదు కాలేదు")
    steps = [
        {"step": "Interest request recorded", "step_telugu": "Interest request నమోదు అయ్యింది", "done": True},
        {"step": queue_label_en, "step_telugu": queue_label_te, "done": owner_queued,
         "note": "Queue state only; external delivery is not confirmed."},
        {"step": f"Owner response: {status}", "step_telugu": f"Owner response: {status}", "done": response_done},
        {"step": "Contact access in accepted-request account views", "step_telugu": "Accepted-request account views లో contact access", "done": contact_granted},
    ]
    return {"request": rec, "steps": steps,
            "notification_queue": queue_state or {"status_recorded": False, "delivery_confirmed": False},
            "note": "WhatsApp queue status does not confirm external delivery or reading.",
            "note_telugu": "WhatsApp queue స్థితి మాత్రమే; external delivery లేదా message చదివినట్లు నిర్ధారణ కాదు."}


# ============================================================================
#  🧠 MEMBER INTELLIGENCE (WAVE 43) — explainable, fact-only, owner-private
# ============================================================================
@app.get("/api/verification/{tsap_id}/progress")
def api_verification_progress(tsap_id: str, request: Request = None):
    """Every recorded check for this profile, what it means, and the next step."""
    require_owner(request, tsap_id)
    user = _find_user(tsap_id)
    if not user:
        raise HTTPException(404, "Profile dorakaledu")
    return member_intel.verification_progress(user)


@app.get("/api/matches/{viewer_id}/insights/{profile_id}")
def api_profile_insights(viewer_id: str, profile_id: str, request: Request = None):
    """Why a profile appears: shared facts, differences, unknowns, saved-search overlap."""
    require_owner(request, viewer_id)
    viewer = _find_user(viewer_id)
    if not viewer:
        raise HTTPException(404, "Mee profile dorakaledu")
    profile = _find_user(profile_id)
    if not profile or not _is_approved_profile(profile):
        raise _approved_profile_404()
    try:
        searches = quality.saved_for(viewer_id)
    except Exception:
        searches = []
    return member_intel.profile_insights(viewer, profile, searches)


@app.get("/api/interest/coach")
def api_interest_coach(from_id: str = "", to_id: str = "", request: Request = None):
    """What sending this request really does — checked before any credit is spent."""
    from_id, to_id = from_id.strip().upper(), to_id.strip().upper()
    if not from_id or not to_id:
        validation_error("from_id", "⚠️ from_id and to_id are required")
    require_owner(request, from_id)
    sender = _find_user(from_id)
    if not sender:
        raise HTTPException(404, "Mee profile dorakaledu")
    owner = _find_user(to_id)
    if not owner or not _is_approved_profile(owner):
        raise _approved_profile_404()
    blocked = safety.is_blocked(from_id, to_id, DB_BLOCKS)
    return member_intel.interest_coach(
        sender, owner, DB_INTERESTS, blocked=blocked,
        plans=plan_list(), daily_limit=INTEREST_MAX_PER_DAY,
    )


@app.get("/api/interest/{request_id}/timeline")
def api_interest_timeline(request_id: str, request: Request = None):
    """Status steps with the timestamps that were actually recorded."""
    rec = next((i for i in DB_INTERESTS if i.get("request_id") == request_id), None)
    if not rec:
        raise HTTPException(404, "Request not found")
    try:
        require_owner(request, rec.get("from_id", ""))
    except HTTPException:
        require_owner(request, rec.get("to_id", ""))
    if _interest_pair_blocked(rec):
        raise HTTPException(403, "Request details are unavailable for this blocked pair")
    return member_intel.request_timeline(rec)


@app.get("/api/me/{tsap_id}/activity")
def api_member_activity(tsap_id: str, request: Request = None):
    """This member's own request counts and response times — no forecasts."""
    require_owner(request, tsap_id)
    user = _find_user(tsap_id)
    if not user:
        raise HTTPException(404, "Mee profile dorakaledu")
    return member_intel.member_activity(user, DB_INTERESTS)


# ---------------------------------------------------------------- WhatsApp control

def _wa_owner(request: Request, write: bool = False) -> Dict[str, Any]:
    """Allow the owner control session or the existing automation admin key.

    Cookie-authenticated writes require the control CSRF token. The bridge token
    itself is never accepted from the browser and is only used server-to-server.
    """
    session = CONTROL_AUTH.session(request)
    if session:
        if session.get("role") != "owner":
            CONTROL_AUTH.audit("control_forbidden", session.get("username", "unknown"), request,
                               required=["owner"], role=session.get("role", ""))
            raise HTTPException(403, "Owner permission required")
        if write and session.get("sid") != "api_key_session" and not CONTROL_AUTH.csrf_valid(request, session):
            raise HTTPException(403, "Control CSRF validation failed")
        return session
    require_admin(request)
    return {"role": "owner", "username": "api-admin", "sid": "api_key_session"}


def _admin_guard(request: Request, write: bool = False) -> Dict[str, Any]:
    """Named owner/admin guard retained for route-audit tooling and reviewers."""
    return _wa_owner(request, write=write)


def _wa_actor(request: Request, owner: Optional[Dict[str, Any]] = None) -> str:
    item = owner or CONTROL_AUTH.session(request)
    return str((item or {}).get("username") or "api-admin")[:80]


def _wa_safe_failure(result: Dict[str, Any], fallback: str, not_found_status: int = 404) -> None:
    reason = str(result.get("reason") or "")
    if reason == "not_found":
        raise HTTPException(not_found_status, fallback)
    if reason in {"invalid_phone", "phone_not_authorized"}:
        raise HTTPException(400, "The authorized phone number does not match this bridge instance.")
    status = int(result.get("status") or 502)
    if status < 400 or status > 599:
        status = 502
    raise HTTPException(status, fallback, headers={"Cache-Control": "no-store"})


@app.get("/api/wa/status")
def wa_status(request: Request):
    """WhatsApp operations summary. Admin gets the worker/pool detail; everyone
    else gets only the aggregate queue count the member requests page shows."""
    if not is_admin(request):
        return {"ok": True, "restricted": True, "queued": wa_queue_stats().get("queued", 0)}
    health = wa_pool.wa_health()
    return {"ok": True, **wa_queue_stats(),
            "instances": health,
            "per_number": {i["name"]: {"lane": i.get("lane"), "cap": i.get("daily_cap"),
                                       "status": i.get("status"), "auth_state": i.get("auth_state"),
                                       "available": i.get("available"), "cooldown_s": i.get("cooldown_s", 0)}
                           for i in health.get("instances", [])}}


@app.get("/api/control/worker/ops")
def control_worker_ops(request: Request):
    """Least-privilege worker dashboard: operational counts and safe error categories only."""
    item = CONTROL_AUTH.require(request, {"owner", "worker", "moderator", "support"})
    result = worker_ops_status()
    result["actor_role"] = item["role"]
    return JSONResponse(content=result, headers={"Cache-Control": "no-store"})


@app.get("/api/system/health")
def system_health(request: Request = None):
    """
    🩺 FULL SYSTEM HEALTH — bots (failover order) + WhatsApp numbers + queue + dead-letters.
    Dashboard lo idi chudandi: okati down ayithe pakkadi automatic ga pani chestundi.
    """
    bt = bot_pool.bot_health()
    wa = wa_pool.wa_health()
    dead = dead_letters(5)
    problems = []
    if bt["configured"] == 0:
        problems.append("Telegram bots configure చెయ్యలేదు (BOT_TOKEN)")
    elif bt["available"] == 0:
        problems.append("అన్నీ Telegram bots cooldown/dead లో ఉన్నాయి")
    if wa["configured"] == 0:
        problems.append("WhatsApp instances లేదు (WA_INSTANCES / WHATSAPP_BRIDGE_URL)")
    elif wa["available"] == 0:
        problems.append("అన్నీ WhatsApp numbers unavailable (QR/caps/cooldown)")
    if not is_admin(request):
        return {"ok": True, "restricted": True}  # constant: health/config state is admin-only
    return {"ok": not problems, "problems": problems,
            "bots": bt, "whatsapp": wa,
            "queue": {"pending": len(WA_QUEUE), "dead": len(WA_DEAD)},
            "dead_letters_preview": dead["items"],
            "message_telugu": ("అన్నీ healthy ✅ — okati fail aina pakkadi వెంటనే pampistundi"
                               if not problems else " ⚠️ ".join(problems))}


@app.get("/api/wa/dead")
def wa_dead(limit: int = 50, request: Request = None):
    """💀 Dead-letter list — 3 tries అయ్యాక కూడా deliver కానీ messages (bridge problem)."""
    require_admin(request)   # 🛡️ WAVE 9: admin key lekunda 403 (PII/money/)
    return dead_letters(limit)


@app.post("/api/wa/dead/requeue")
def wa_dead_requeue(limit: int = 20, request: Request = None):
    """Bridge fix అయ్యాక dead-letters ని మళ్లీ queue లో vey."""
    require_admin(request)   # 🛡️ WAVE 9: admin key lekunda 403 (PII/money/)
    return requeue_dead(limit)


@app.get("/api/bots/health")
def bots_health(request: Request = None):
    """🤖 Telegram bots health + failover order (primary → backup → alert)."""
    require_admin(request)   # 🛡️ WAVE 9: admin key lekunda 403 (PII/money/)
    return {"ok": True, **bot_pool.bot_health()}


@app.post("/api/wa/pause")
def wa_pause(reason: str = "manual", request: Request = None):
    owner = _admin_guard(request, write=True)
    pause_reason = str(reason or "manual")[:120]
    result = WA_ENGINE.pause(pause_reason)
    if not result.get("ok", True):
        raise HTTPException(503, "WhatsApp pause state could not be saved safely. Please try again.")
    CONTROL_AUTH.audit("wa_pause", _wa_actor(request, owner), request, reason=pause_reason)
    return result


@app.post("/api/wa/resume")
def wa_resume(request: Request = None):
    owner = _admin_guard(request, write=True)
    result = WA_ENGINE.resume()
    if not result.get("ok", True):
        raise HTTPException(503, "WhatsApp resume state could not be saved safely. Please try again.")
    CONTROL_AUTH.audit("wa_resume", _wa_actor(request, owner), request)
    return result


@app.post("/api/wa/reset_day")
def wa_reset_day(request: Request = None):
    """Test tip: ee రోజు counters reset (caps fresh). Production లో వద్దు."""
    require_admin(request)   # 🛡️ WAVE 9: admin key lekunda 403 (PII/money/)
    result = WA_ENGINE.reset_today()
    if not result.get("ok", True):
        raise HTTPException(503, "WhatsApp day reset could not be saved safely. Please try again.")
    return result


@app.get("/api/admin/wa/numbers")
def admin_wa_numbers(request: Request):
    """📱🌊 OWNER — lane configuration and local sender health."""
    owner = _admin_guard(request)
    h = wa_pool.wa_health()
    return JSONResponse(content={"success": True, **h,
            "lanes_telugu": {"otp": "🔑 OTPలు మాత్రమే", "channels": "📢 Channel posts",
                             "personal": "💬 Consent-based interest/referral messaging",
                             "both": "🛟 Purpose-lane backup/failover"},
            "auth_boundary": "QR and pairing-code material is available only through the owner session and is never included here."},
                        headers={"Cache-Control": "no-store"})


@app.post("/api/admin/wa/numbers")
def admin_wa_number_add(payload: dict, request: Request):
    """📱 OWNER — configure an authorized bridge instance."""
    owner = _admin_guard(request, write=True)
    d = payload or {}
    if not str(d.get("url", "")).strip():
        raise HTTPException(400, "Bridge URL is required")
    result = wa_pool.get_pool().add_instance(
        str(d.get("name", "")), str(d.get("url", "")), str(d.get("lane", "both")),
        d.get("daily_cap", 60), str(d.get("token", "")), str(d.get("number", "")))
    if not result.get("success"):
        status = 503 if result.get("reason") == "persistence_failed" else 400
        raise HTTPException(status, result.get("message_telugu") or "Bridge instance could not be saved")
    CONTROL_AUTH.audit("wa_number_configured", _wa_actor(request, owner), request,
                       instance=result.get("name", ""), lane=result.get("lane", ""),
                       token_supplied=bool(str(d.get("token", ""))), number_configured=bool(str(d.get("number", ""))))
    return result


@app.post("/api/admin/wa/numbers/{name}")
def admin_wa_number_update(name: str, payload: dict, request: Request):
    """📱 OWNER — update/pause/resume an instance without returning its token."""
    owner = _admin_guard(request, write=True)
    d = payload or {}
    kw = {k: d[k] for k in ("url", "lane", "daily_cap", "token", "number", "paused") if k in d}
    res = wa_pool.get_pool().update_instance(name, **kw)
    if not res.get("success"):
        status = 503 if res.get("reason") == "persistence_failed" else 400 if str(res.get("reason", "")).startswith("invalid_") else 404
        raise HTTPException(status, res.get("message_telugu") or "Bridge instance could not be updated")
    CONTROL_AUTH.audit("wa_number_configured", _wa_actor(request, owner), request,
                       instance=name, changed=sorted(kw.keys()),
                       token_rotated="token" in kw, number_configured="number" in kw)
    return res


@app.delete("/api/admin/wa/numbers/{name}")
def admin_wa_number_delete(name: str, request: Request):
    """📱 OWNER — remove an instance configuration."""
    owner = _admin_guard(request, write=True)
    res = wa_pool.get_pool().remove_instance(name)
    if not res.get("success"):
        raise HTTPException(503 if res.get("reason") == "persistence_failed" else 404,
                            res.get("message_telugu") or "Bridge instance not found")
    CONTROL_AUTH.audit("wa_number_configuration_removed", _wa_actor(request, owner), request, instance=name)
    return res


@app.get("/api/admin/wa/numbers/{name}/auth")
@app.get("/api/admin/wa/numbers/{name}/auth/status")
def admin_wa_auth_status(name: str, request: Request):
    """Owner-only metadata status; no QR, pairing code, token, phone, or message body."""
    owner = _admin_guard(request)
    pool = wa_pool.get_pool()
    instance = pool._instance(name)
    before = getattr(instance, "bridge_connected", None) if instance else None
    result = pool.auth_status(name)
    after = result.get("connected") if result.get("success") else False
    if instance and before is not None and before != after:
        CONTROL_AUTH.audit("wa_bridge_auth_state_changed", _wa_actor(request, owner), request,
                           instance=name, connected=bool(after))
    if not result.get("success"):
        _wa_safe_failure(result, "Bridge authentication status is unavailable.")
    return JSONResponse(content=result, headers={"Cache-Control": "no-store"})


@app.get("/api/admin/wa/numbers/{name}/auth/qr")
def admin_wa_auth_qr(name: str, request: Request):
    """Owner-only QR retrieval through the application boundary."""
    owner = _admin_guard(request)
    result = wa_pool.get_pool().auth_qr(name)
    if not result.get("success"):
        _wa_safe_failure(result, "QR is not available from this bridge.")
    CONTROL_AUTH.audit("wa_qr_viewed", _wa_actor(request, owner), request, instance=name)
    return JSONResponse(content=result, headers={"Cache-Control": "no-store"})


def _validate_pairing_phone(value: object) -> str:
    raw = str(value or "").strip()
    if not re.fullmatch(r"\+?[1-9][0-9]{7,14}", raw):
        raise HTTPException(400, "Enter the authorized WhatsApp phone number with country code.")
    return raw.lstrip("+")


@app.post("/api/admin/wa/numbers/{name}/auth/pairing-code")
def admin_wa_pairing_code(name: str, payload: dict, request: Request):
    """Owner-only, cooldown/rate-limited pairing request; the code is never persisted or audited."""
    owner = _admin_guard(request, write=True)
    phone = _validate_pairing_phone((payload or {}).get("phone"))
    actor = _wa_actor(request, owner)
    key = (actor, name)
    now = time.time()
    with _WA_PAIRING_LOCK:
        previous = _WA_PAIRING_COOLDOWNS.get(key, 0.0)
        if key in _WA_PAIRING_INFLIGHT or now - previous < _WA_PAIRING_COOLDOWN_SECONDS:
            retry_after = max(1, int(_WA_PAIRING_COOLDOWN_SECONDS - (now - previous)))
            raise HTTPException(429, "Pairing-code cooldown is active. Try again later.",
                                headers={"Retry-After": str(retry_after), "Cache-Control": "no-store"})
        _WA_PAIRING_INFLIGHT.add(key)
    try:
        result = wa_pool.get_pool().request_pairing_code(name, phone)
        if not result.get("success"):
            _wa_safe_failure(result, "Pairing code could not be requested.")
    finally:
        with _WA_PAIRING_LOCK:
            _WA_PAIRING_INFLIGHT.discard(key)
    with _WA_PAIRING_LOCK:
        _WA_PAIRING_COOLDOWNS[key] = time.time()
    # Deliberately record only the action and instance. No phone, code, token, or body.
    CONTROL_AUTH.audit("wa_login_code_requested", actor, request, instance=name)
    return JSONResponse(content={"success": True, "name": name,
                                 "pairing_code": result.get("pairing_code", ""),
                                 "message_en": "Pairing code ready. It is not stored by the application."},
                        headers={"Cache-Control": "no-store"})


@app.post("/api/demo/seed")
def retired_demo_seed(request: Request = None):
    """Retired: live-facing endpoints never create fictional member records."""
    if request is not None:
        require_admin(request)
    raise HTTPException(410, "Demo profile seeding is retired")


def _jathakam_result_unavailable(bride_id: str = "", groom_id: str = "") -> Dict:
    """Shared fail-closed response for retired star-only live calculations."""
    evidence = {}
    for label, value in (("bride", bride_id), ("groom", groom_id)):
        if value:
            evidence[label] = AST.jathakam_status(value).get("state")
    return {
        "available": False,
        "calculation_available": False,
        "status": "jathakam_required",
        "evidence": evidence,
        "reason_en": "No Porutham result is generated from star/rasi fields alone. Upload the authentic horoscope documents for both people and obtain an appropriate professional review; missing chart data is never guessed.",
        "reason": "star/rasi వివరాల ఆధారంగా మాత్రమే Porutham ఫలితం తయారు చేయము. ఇద్దరి అసలైన జాతక పత్రాలను upload చేసి తగిన professional రివ్యూ పొందండి; లేని chart వివరాలను ఊహించము.",
        "passed_checks": None, "total_checks": None, "items": [], "doshas": [], "doshas_en": [],
    }


@app.get("/api/porutham")
def porutham_by_id(bride: str = "", groom: str = "", boy_star: str = "", girl_star: str = "",
                   groom_star: str = "", bride_star: str = "", star1: str = "", star2: str = "",
                   boy_rasi: str = "", girl_rasi: str = "", groom_rasi: str = "", bride_rasi: str = ""):
    """Retired live calculation route: return evidence-required state only."""
    if any((boy_star, girl_star, groom_star, bride_star, star1, star2, boy_rasi, girl_rasi, groom_rasi, bride_rasi)):
        return _jathakam_result_unavailable()
    b = _find_user(bride)
    g = _find_user(groom)
    if not b or not g or not _is_approved_profile(b) or not _is_approved_profile(g):
        raise HTTPException(404, "Active approved Bride/Groom profile IDs are required")
    return _jathakam_result_unavailable(b.get("tsap_id", ""), g.get("tsap_id", ""))


@app.post("/api/porutham")
def porutham_raw(payload: dict):
    """Retired star-only endpoint; never turns arbitrary input into a result."""
    d = payload or {}
    return _jathakam_result_unavailable(str(d.get("bride_id", "")), str(d.get("groom_id", "")))


@app.post("/api/lagna-patrika/generate")
def api_generate_lagna_patrika(payload: dict):
    """
    🪔 Traditional Telugu Marriage Lagna Patrika Generator API.
    Returns structured Sanskrit slokas, muhurtham details, and WhatsApp ready invitation text.
    """
    d = payload or {}
    # ✅ One route, one contract: names are required, everything else has a traditional default.
    bride_name = str(d.get("bride_name", "") or "").strip()
    groom_name = str(d.get("groom_name", "") or "").strip()
    if not bride_name or not groom_name:
        raise HTTPException(400, "వధూవరుల పేర్లు తప్పనిసరిగా ఇవ్వాలి")
    bride_gothram = str(d.get("bride_gothram", "") or "").strip() or "జనకుల"
    bride_parents = d.get("bride_parents", "తల్లిదండ్రులు")
    bride_native = d.get("bride_native", "విజయవాడ")

    groom_gothram = str(d.get("groom_gothram", "") or "").strip() or "కాశ్యపస"
    groom_parents = d.get("groom_parents", "తల్లిదండ్రులు")
    groom_native = d.get("groom_native", "హైదరాబాద్")

    muhurtham_date = d.get("muhurtham_date", "2026 నవంబర్ 18")
    muhurtham_time = d.get("muhurtham_time", "ఉదయం 09:15 గంటలకు")
    muhurtham_lagnam = d.get("muhurtham_lagnam", "ధనూ లగ్నం")
    muhurtham_star = d.get("muhurtham_star", "ఉత్తరాభాద్ర")
    venue = d.get("venue", "శ్రీ వేంకటేశ్వర కల్యాణ మండపం")
    inviter = d.get("inviter", "వధూవరుల తల్లిదండ్రులు మరియు బంధుమిత్రులు")
    theme = d.get("theme", "royal_gold")

    wa_text = (
        f"• *మన వివాహ — శుభ లగ్న పత్రిక* •\n\n"
        f"• *శ్రీరస్తు - శుభమస్తు - అవిఘ్నమస్తు*\n\n"
        f"• *వధువు:* {bride_name} ({bride_gothram} గోత్రం)\n"
        f"తల్లిదండ్రులు: {bride_parents} · స్వస్థలం: {bride_native}\n\n"
        f"• *వరుడు:* {groom_name} ({groom_gothram} గోత్రం)\n"
        f"తల్లిదండ్రులు: {groom_parents} · స్వస్థలం: {groom_native}\n\n"
        f"• *వివాహ తేదీ:* {muhurtham_date}\n"
        f"• *శుభ ముహూర్తం:* {muhurtham_time} ({muhurtham_lagnam})\n"
        f"• *నక్షత్రం:* {muhurtham_star}\n"
        f"• *కల్యాణ వేదిక:* {venue}\n\n"
        f"• అందరూ విచ్చేసి నూతన వధూవరులను ఆశీర్వదించగలరు\n\n"
        f"• మన వివాహ | manavivaha.in/lagna-patrika"
    )

    return {
        "success": True,
        "theme": theme,
        "bride": {"name": bride_name, "gothram": bride_gothram, "parents": bride_parents, "native": bride_native},
        "groom": {"name": groom_name, "gothram": groom_gothram, "parents": groom_parents, "native": groom_native},
        "muhurtham": {
            "date": muhurtham_date,
            "time": muhurtham_time,
            "lagnam": muhurtham_lagnam,
            "star": muhurtham_star,
            "venue": venue,
            "inviter": inviter,
        },
        "whatsapp_share_text": wa_text,
        # Compatibility aliases for clients that read the flat keys.
        "whatsapp_text": wa_text,
        "whatsapp_url": "https://wa.me/?text=" + urllib.parse.quote(wa_text),
        "bride_name": bride_name,
        "groom_name": groom_name,
        "muhurtham_date": muhurtham_date,
        "muhurtham_time": muhurtham_time,
        "venue": venue,
        "message_telugu": "శుభ లగ్న పత్రిక విజయవంతంగా రూపొందించబడింది",
    }

@app.get("/api/matches/compatibility-radar/{applicant_id}/{candidate_id}")
def api_compatibility_radar(applicant_id: str, candidate_id: str, request: Request = None):
    """Return factual profile observations for the authenticated applicant; no compatibility score."""
    left_id, right_id = applicant_id.strip().upper(), candidate_id.strip().upper()
    if not left_id or not right_id or left_id == right_id:
        raise HTTPException(400, "Provide two different profile IDs")
    require_owner(request, left_id)
    app_user = next((u for u in DB_USERS if str(u.get("tsap_id", "")).strip().upper() == left_id), None)
    candidate = next((u for u in DB_USERS if str(u.get("tsap_id", "")).strip().upper() == right_id), None)
    if not app_user or not candidate or app_user.get("is_approved") is False or candidate.get("is_approved") is False:
        raise HTTPException(404, "An approved profile was not found")
    if app_user.get("is_banned") or candidate.get("is_banned") or safety.is_blocked(left_id, right_id, DB_BLOCKS):
        # Same status and same wording as "no such profile": a distinct message would
        # confirm the block to the person on the other side of it.
        raise HTTPException(404, "An approved profile was not found")
    comparison = topmatch.score_match_v2(app_user, candidate)
    return {
        "success": True,
        "applicant_id": left_id,
        "candidate_id": right_id,
        "observations": comparison.get("observations", []),
        "differences": comparison.get("differences", []),
        "preferences": comparison.get("preferences", []),
        "notice": "Profile fields are member-provided. These observations are not a compatibility or identity verdict.",
    }

@app.post("/api/view")
def record_view(payload: dict, request: Request = None):
    """
    Profile view record — "ఎవరు chusaru" feature (top matrimony sites lo idi paid).
    Same viewer 6 గంటల్లో malli chuste duplicate ga count avvadu.
    """
    d = payload or {}
    tsap_id = (d.get("tsap_id") or "").strip()
    viewer_id = (d.get("viewer_id") or "").strip()
    require_owner(request, viewer_id)   # 🛡️ IDOR: view mee peru tarvupuna
    if not tsap_id:
        raise HTTPException(400, "tsap_id కావాలి")
    if viewer_id and viewer_id == tsap_id:
        return {"success": True, "self_view": True, "counted": False}
    # duplicate debounce (6h)
    now = datetime.utcnow()
    for v in reversed(DB_VIEWS[-500:]):
        if v["tsap_id"] == tsap_id and v.get("viewer_id") == viewer_id:
            try:
                if (now - datetime.fromisoformat(v["at"])).total_seconds() < 6 * 3600:
                    # 🐞 FIX (R12): duplicate-skip response lo kuda stats keys —
                    # client shape consistent (mundu keys levu → frontend 0/false confusion)
                    _tot = len([x for x in DB_VIEWS if x["tsap_id"] == tsap_id])
                    return {"success": True, "counted": False, "note": "6h లో duplicate view skip",
                            "total_views": _tot, "views_total": _tot,
                            "unique_viewers": len({x.get("viewer_id") for x in DB_VIEWS
                                                   if x["tsap_id"] == tsap_id and x.get("viewer_id")})}
            except Exception:
                pass
    if not _find_user(tsap_id):
        raise HTTPException(404, "ఈ profile దొరకలేదు (view record చెయ్యలేదు)")
    DB_VIEWS.append({"tsap_id": tsap_id, "viewer_id": viewer_id, "at": now.isoformat()})
    total = len([v for v in DB_VIEWS if v["tsap_id"] == tsap_id])
    # 🐞 FIX: mundu key mismatch (`total_views` vs `views_total`) — frontend lo 0 kanipinchedu. Ippudu rendu keys.
    return {"success": True, "counted": True, "total_views": total, "views_total": total,
            "unique_viewers": len({v.get("viewer_id") for v in DB_VIEWS if v["tsap_id"] == tsap_id and v.get("viewer_id")})}


@app.get("/api/views/{tsap_id}")
def views_for(tsap_id: str, request: Request = None):
    """
    Views summary. FREE users ki count + city/caste level info;
    paid (credits/plan) unte **names tho** full list (whoviewed add-on leda ₹299+ plan).
    """
    require_owner(request, tsap_id)   # 🛡️ WAVE 9: IDOR fix — own data matrame
    u = _find_user(tsap_id)
    mine = [v for v in DB_VIEWS if v["tsap_id"] == tsap_id]
    unique_viewers = []
    for v in mine:
        vid = v.get("viewer_id")
        if vid and vid not in [x["tsap_id"] for x in unique_viewers]:
            vu = _find_user(vid)
            if vu:
                unique_viewers.append(vu)
    # A block ends the relationship in both directions (safety.is_blocked is
    # symmetric). Without this, a member who blocked you still appears by name in
    # your "who viewed me" list - which tells the blocker's target they are still
    # being looked at.
    owner_id = str(tsap_id or "").strip().upper()
    unique_viewers = [v for v in unique_viewers
                      if _is_approved_profile(v)
                      and not safety.is_blocked(owner_id, str(v.get("tsap_id") or "").strip().upper(), DB_BLOCKS)]
    plan = (u or {}).get("plan", "FREE")
    whoviewed_until = str((u or {}).get("whoviewed_until") or "").strip()
    addon_active = False
    if whoviewed_until:
        try:
            expiry = datetime.fromisoformat(whoviewed_until.replace("Z", "+00:00"))
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            addon_active = expiry > datetime.now(timezone.utc)
        except (TypeError, ValueError):
            addon_active = False
    plan_expiry = str((u or {}).get("plan_expiry") or "").strip()
    plan_active = False
    if plan in ("S_299", "S_499", "PREMIUM_299", "VIP_999") and plan_expiry:
        try:
            expiry = datetime.fromisoformat(plan_expiry.replace("Z", "+00:00"))
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            plan_active = expiry > datetime.now(timezone.utc)
        except (TypeError, ValueError):
            plan_active = False
    whoviewed = addon_active or plan_active
    return {
        "tsap_id": tsap_id,
        "total_views": len(mine),
        "views_total": len(mine),                    # 🐞 FIX: frontend ee key expect chestundi (alias)
        "unique_viewers": len(unique_viewers),
        "today": len([v for v in mine if str(v["at"]).startswith(datetime.utcnow().strftime("%Y-%m-%d"))]),
        "whoviewed_unlocked": whoviewed,
        "viewers": [safe_user(v) for v in unique_viewers[-20:]] if whoviewed else [],
        "viewers_masked": [{"caste": v.get("caste", "—"), "district": v.get("district", "—"),
                            "age": v.get("age", "—")} for v in unique_viewers[-20:]] if not whoviewed else [],
        "unlock_addon": ADDONS["WHOVIEWED_49"],
        "message_telugu": (f"👀 మీ profile ని {len(mine)} sarlu chusaru ({len(unique_viewers)} మంది)"
                           + ("" if whoviewed else " — ఎవరు chusaro telusukovali అంటే ₹49 (30 days)")),
    }


@app.post("/api/save")
def toggle_save(payload: dict, request: Request = None):
    """❤️ Shortlist — profile save/remove (top matrimony sites లో idi must feature)."""
    d = payload or {}
    tsap_id = clean(d.get("tsap_id"), 30, "tsap_id")
    saved_id = clean(d.get("saved_id") or d.get("target_id"), 30, "saved_id")   # 🐞 FIX: target_id alias
    require_owner(request, tsap_id)   # 🛡️ IDOR: mee shortlist matrame
    if not tsap_id or not saved_id:
        raise HTTPException(400, "tsap_id + saved_id (లేదా target_id) కావాలి")
    if tsap_id == saved_id:
        raise HTTPException(400, "మీ profile ని మీరు save cheyyakkarledu 🙂")
    # One answer for "no such profile" and for "this pair is blocked", in status and in
    # wording. The interest flow already refuses to disclose a block (interest.py), and
    # naming one here would tell the blocked member that the other person blocked them:
    # a social event the blocker did not consent to causing. A status code or an error
    # message is a disclosure.
    if not _find_user(saved_id) or safety.is_blocked(tsap_id, saved_id, DB_BLOCKS):
        raise HTTPException(404, "Save cheyyalsina profile దొరకలేదు")
    existing = next((x for x in DB_SAVES if x["tsap_id"] == tsap_id and x["saved_id"] == saved_id), None)
    desired = req_bool(d.get("saved")) if "saved" in d else existing is None
    if bool(existing) == desired:
        return {"success": True, "saved": desired, "total_saved": len([x for x in DB_SAVES if x["tsap_id"] == tsap_id])}
    if existing:
        previous_index = DB_SAVES.index(existing)
        DB_SAVES.remove(existing)
        # 🧊 WAVE 41: the shortlist used to live only in memory, so every entry
        # disappeared on restart. Persist both directions like the payment state.
        if not _persist_core_state():
            DB_SAVES.insert(previous_index, existing)
            raise HTTPException(503, "Shortlist could not be updated safely. Please try again.")
        return {"success": True, "saved": False, "message_telugu": "Shortlist నుంచి teesesaaru",
                "total_saved": len([x for x in DB_SAVES if x["tsap_id"] == tsap_id])}
    record = {"tsap_id": tsap_id, "saved_id": saved_id, "at": datetime.utcnow().isoformat(),
              "note": "", "note_at": ""}
    DB_SAVES.append(record)
    if not _persist_core_state():
        DB_SAVES.remove(record)
        raise HTTPException(503, "Shortlist could not be updated safely. Please try again.")
    return {"success": True, "saved": True, "message_telugu": "❤️ Shortlist లో save అయ్యింది",
            "total_saved": len([x for x in DB_SAVES if x["tsap_id"] == tsap_id])}


@app.get("/api/saved/{tsap_id}")
def saved_list(tsap_id: str, request: Request = None):
    require_owner(request, tsap_id)   # 🛡️ WAVE 9: IDOR fix — own data matrame
    rows = [x for x in DB_SAVES if x["tsap_id"] == tsap_id]
    out = []
    for r in rows:
        u = _find_user(r["saved_id"])
        if not u:
            continue
        # A deactivated profile is no longer a shortlist entry. The row is kept,
        # so restoring the profile brings the entry back without pruning anybody
        # else's list. One rule, imported from interest.py, so the shortlist and the
        # request lists cannot drift apart on what "deactivated" means.
        if not _is_approved_profile(u):
            continue
        # A blocked member is not a shortlist entry either: this is the list a
        # member reads when deciding who to contact, and the block is symmetric.
        if safety.is_blocked(tsap_id, str(u.get("tsap_id") or "").strip().upper(), DB_BLOCKS):
            continue
        out.append({"saved_at": r["at"], "profile": safe_user(u),
                    "note": str(r.get("note") or ""), "note_at": str(r.get("note_at") or ""),
                    "porutham": None})
    # Saved profiles contain no astrology result. The Jathakam review flow is
    # separate and never derives a score from profile fields.
    return {"tsap_id": tsap_id, "count": len(out), "saved": out[::-1],
            "message_telugu": f"❤️ {len(out)} profiles shortlist లో ఉన్నాయి"}


# Members keep their own private reminders on a shortlisted profile. The note is
# only ever readable by the owner (owner-gated read and write), is sanitized with
# the same `clean()` pass used for profile text, and is capped so it can never be
# used as a general-purpose storage field.
SHORTLIST_NOTE_MAX = 280


@app.post("/api/saved/{tsap_id}/{saved_id}/note")
def saved_note_set(tsap_id: str, saved_id: str, payload: dict = Body(default={}), request: Request = None):
    """📝 Private note on a shortlisted profile — owner-only, sanitized, capped."""
    tsap_id = clean(tsap_id, 30, "tsap_id")
    saved_id = clean(saved_id, 30, "saved_id")
    require_owner(request, tsap_id)   # 🛡️ IDOR: mee note matrame
    if not tsap_id or not saved_id:
        raise HTTPException(400, "tsap_id + saved_id కావాలి")
    record = next((x for x in DB_SAVES if x["tsap_id"] == tsap_id and x["saved_id"] == saved_id), None)
    if not record:
        raise HTTPException(404, "Shortlist లో ఈ profile లేదు")
    raw = payload.get("note") if isinstance(payload, dict) else ""
    note = clean(raw if isinstance(raw, str) else "", SHORTLIST_NOTE_MAX, "note")
    missing = object()
    previous = {key: record.get(key, missing) for key in ("note", "note_at")}
    record["note"] = note
    record["note_at"] = datetime.utcnow().isoformat()
    if not _persist_core_state():
        for key, value in previous.items():
            if value is missing:
                record.pop(key, None)
            else:
                record[key] = value
        raise HTTPException(503, "Shortlist note could not be saved safely. Please try again.")
    return {"success": True, "saved_id": saved_id, "note": note, "note_at": record["note_at"],
            "message_telugu": "నోట్ save అయ్యింది" if note else "నోట్ తీసివేశారు"}




# ===========================================================================
# 📱 OTP VERIFY (phone) + 🔎 ADVANCED SEARCH FILTERS
# ===========================================================================
# Serializes upload/review commits so a displayed revision cannot approve a replacement.
_PHOTO_REVIEW_LOCK = threading.RLock()


def _photo_review_revision(profile: dict, kind: str) -> str:
    import hashlib
    media_url = str(profile.get("selfie_url" if kind == "selfie" else "photo_url") or "")
    return hashlib.sha256((kind + "\0" + media_url).encode("utf-8")).hexdigest()


@app.post("/api/photo/upload")
async def photo_upload(file: UploadFile = File(...), tsap_id: str = Form(""), request: Request = None):
    """
    📸 Real photo upload — phone lo camera/gallery nunchi.
    Validation: decoded JPEG/PNG/WebP image, max 5 MB, safe dimensions and clarity checks.
    Member uploads stay private until staff approval and the member's privacy choice allow visibility.
    """
    # Authenticate the target before reading or validating uploaded bytes.
    _tid = re.sub(r"[^A-Z0-9-]", "", (tsap_id or "").strip().upper())[:24]
    if _tid:
        _owner = _find_user(_tid)
        if not _owner:
            raise HTTPException(404, "Profile not found")
        require_owner(request, _tid)
    else:
        # Unattached CMS/media uploads are an admin operation, never anonymous storage.
        require_admin(request)
    data = await file.read(5 * 1024 * 1024 + 1)
    # 🌊 WAVE 17 — Layer-1 automatic validation (thappu photo iste asalu thisukovaddu)
    verdict = validate_photo(data, file.filename or "")
    if not verdict["ok"]:
        raise HTTPException(422, {"reason": verdict["reason"], "en": verdict["en"],
                                  "te": verdict["te"],
                                  "message_telugu": f"📸 {verdict['te']}",
                                  "checks": verdict["checks"]})
    _staff_hints: dict = {}
    if _tid:
        text_verdict = await run_in_threadpool(check_photo_text, data)
        if not text_verdict["ok"]:
            raise HTTPException(422, {
                "reason": text_verdict["reason"], "en": text_verdict["en"], "te": text_verdict["te"],
                "message_en": text_verdict["en"],
                "message_telugu": f"📸 {text_verdict['te']}",
                "checks": {**verdict["checks"], **text_verdict["checks"]},
            })
        verdict["checks"].update(text_verdict["checks"])
        face_verdict = await run_in_threadpool(check_photo_face, data)
        if not face_verdict["ok"]:
            raise HTTPException(503 if face_verdict["reason"] == "FACE_CHECK_UNAVAILABLE" else 422, {
                "reason": face_verdict["reason"], "en": face_verdict["en"], "te": face_verdict["te"],
                "message_en": face_verdict["en"], "message_telugu": face_verdict["te"],
            })
        verdict["checks"].update(face_verdict["checks"])
        await _photo_quality_gate(data, verdict["checks"], _staff_hints)
        _photo_dup_check(data, verdict["checks"], exclude_tid=_tid,
                         face_box=(face_verdict.get("checks") or {}).get("face_box"))
        _photo_source_check(data, _staff_hints, file.filename or "")
        _dup = verdict["checks"].pop("photo_dup_match", None)
        if _dup:
            _staff_hints["photo_duplicate"] = _dup
    try:
        data = sanitize_photo(data, verdict["checks"]["format"])
        verdict["checks"]["sanitized_bytes"] = len(data)
    except ValueError:
        raise HTTPException(422, {
            "reason": "PHOTO_SANITIZE_FAILED",
            "en": "The photo could not be safely prepared. Please choose another image.",
            "te": "ఫోటోను సురక్షితంగా సిద్ధం చేయలేకపోయాం — మరో అసలు ఫోటోను ఎంచుకోండి.",
            "message_telugu": "ఫోటోను సురక్షితంగా సిద్ధం చేయలేకపోయాం — మరో అసలు ఫోటోను ఎంచుకోండి.",
            "checks": verdict["checks"],
        })
    # Use the decoded image format, never the user-controlled filename extension.
    ext = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[verdict["checks"]["format"]]
    os.makedirs(PHOTO_MEDIA_DIR, exist_ok=True)
    safe_owner = _tid or "admin"
    token = safe_owner + "-" + datetime.utcnow().strftime("%y%m%d%H%M%S") + "-" + secrets.token_hex(6)
    name = f"{token}.{ext}"
    path = os.path.join(PHOTO_MEDIA_DIR, name)
    try:
        atomic_write_bytes(path, data)
    except Exception as e:
        raise HTTPException(500, f"Photo save failed: {str(e)[:80]}")
    if _tid:
        with _PHOTO_REVIEW_LOCK:
            owner_before = copy.deepcopy(_owner)
            _owner["photo_url"] = f"/photos/{name}"
            _owner["photo_urls"] = [f"/photos/{name}"]
            _owner["photo_status"] = "pending"  # A human review is still required.
            _owner["photo_checks"] = verdict["checks"]
            if _staff_hints:
                _owner["photo_staff_hints"] = _staff_hints
            else:
                _owner.pop("photo_staff_hints", None)  # a replacement never keeps stale hints
            _owner["photo_uploaded_at"] = datetime.utcnow().isoformat()
            # A replacement upload must not leave the old photo-bearing card live.
            # The pending card is rebuilt as a monogram until the new photo is reviewed.
            _regenerate_profile_card(_owner)
            if not _persist_core_state():
                _owner.clear()
                _owner.update(owner_before)
                _regenerate_profile_card(_owner)
                try:
                    os.remove(path)
                except OSError:
                    pass
                raise HTTPException(503, "Photo could not be saved safely. Please try again.")
    return {"success": True, "url": f"/photos/{name}", "bytes": len(data),
            "kb": round(len(data) / 1024, 1),
            "status": "pending", "checks": verdict["checks"],
            "message_telugu": f"📸 Photo clear గా ఉంది ({round(len(data)/1024)} KB) — admin approval కి వెళ్లింది ✅"}


@app.get("/api/photo/status/{tsap_id}")
def photo_status(tsap_id: str, request: Request):
    """Owner-only photo/selfie review status; never expose moderation reasons by guessed ID."""
    _require_session_before_lookup(request)
    u = _find_user(tsap_id)
    if not u:
        raise HTTPException(404, "Profile dorakaledu")
    require_owner(request, str(u.get("tsap_id", "")))
    photo_filename = _media_filename(u.get("photo_url"), "/photos/")
    return {"success": True, "tsap_id": u.get("tsap_id", tsap_id),
            "photo_url": f"/photos/{photo_filename}" if photo_filename else "",
            "photo_status": u.get("photo_status", "none"),
            "photo_reason": u.get("photo_reason", ""), "photo_reason_te": u.get("photo_reason_te", ""),
            "selfie_status": u.get("selfie_status", "none"),
            "selfie_verified": bool(u.get("selfie_verified", False)),
            "selfie_reason": u.get("selfie_reason", ""), "selfie_reason_te": u.get("selfie_reason_te", "")}


@app.post("/api/verify/selfie")
async def verify_selfie(file: UploadFile = File(...), tsap_id: str = Form(""), request: Request = None):
    """Live-selfie upload path for technical checks and separately recorded admin review status."""
    u = next((x for x in DB_USERS if x.get("tsap_id") == (tsap_id or "").strip()), None)
    if not u:
        raise HTTPException(404, "Profile దొరకలేదు — ముందు register అవ్వండి")
    require_owner(request, u["tsap_id"])  # 🌊 WAVE 23 — vere vaalla peru tho selfie vaddu
    data = await file.read(5 * 1024 * 1024 + 1)
    verdict = validate_photo(data, file.filename or "", selfie=True)
    if not verdict["ok"]:
        raise HTTPException(422, {"reason": verdict["reason"], "en": verdict["en"],
                                  "te": verdict["te"],
                                  "message_telugu": f"🤳 {verdict['te']}",
                                  "checks": verdict["checks"]})
    try:
        data = sanitize_photo(data, verdict["checks"]["format"])
        verdict["checks"]["sanitized_bytes"] = len(data)
    except ValueError:
        raise HTTPException(422, {
            "reason": "PHOTO_SANITIZE_FAILED",
            "en": "The selfie could not be safely prepared. Please choose another image.",
            "te": "సెల్ఫీని సురక్షితంగా సిద్ధం చేయలేకపోయాం — మరో ఫోటోను ఎంచుకోండి.",
            "message_telugu": "సెల్ఫీని సురక్షితంగా సిద్ధం చేయలేకపోయాం — మరో ఫోటోను ఎంచుకోండి.",
            "checks": verdict["checks"],
        })
    os.makedirs(PHOTO_MEDIA_DIR, exist_ok=True)
    name = f"{u['tsap_id']}-selfie-" + datetime.utcnow().strftime("%y%m%d%H%M%S") + "-" + secrets.token_hex(6) + ".jpg"
    selfie_path = os.path.join(PHOTO_MEDIA_DIR, name)
    try:
        atomic_write_bytes(selfie_path, data)
    except Exception as exc:
        raise HTTPException(500, f"Selfie save failed: {str(exc)[:80]}") from exc
    with _PHOTO_REVIEW_LOCK:
        user_before = copy.deepcopy(u)
        u["selfie_url"] = f"/photos/{name}"
        u["selfie_status"] = "pending"
        u["selfie_checks"] = verdict["checks"]
        u["selfie_verified"] = False
        u["selfie_reason"] = ""
        u["selfie_reason_te"] = ""
        try:
            saved = _persist_core_state()
        except Exception:
            saved = False
        if not saved:
            u.clear()
            u.update(user_before)
            try:
                os.remove(selfie_path)
            except OSError:
                pass
            raise HTTPException(503, "Selfie could not be saved safely. Please try again.")
    return {"success": True, "url": u["selfie_url"], "status": "pending", "checks": verdict["checks"],
            "message_telugu": "🤳 Selfie upload అయింది — staff రివ్యూ పూర్తయ్యాక status update అవుతుంది. ఇది అన్ని profile వివరాలను verify చేయదు."}


def _photo_review_departed(user: Optional[dict]) -> bool:
    """True when this member has left, or asked to be forgotten and is inside the window.

    The review queue is staff looking at a member's face. A member who confirmed
    "Delete my account" is inside a stated 14-day window in which the account can
    still be restored - but they have asked to be forgotten, and their pending
    photographs must not sit in front of reviewers for that window, nor be fetchable
    by anyone holding a staff key and a tsap_id they saw in yesterday's queue.
    Erased members are covered too, so a row that survives erasure is still refused.
    """
    if not isinstance(user, dict):
        return False
    if ERASURE.is_pending(user) or ERASURE.is_erased(user):
        return True
    return str(user.get("status") or "").strip().lower() == "deleted"


@app.get("/api/admin/photos/pending")
def admin_photos_pending(request: Request):
    """📸 ADMIN — photo + selfie moderation queue (Layer-2 human review)."""
    require_admin(request, staff_ok=True)
    with _PHOTO_REVIEW_LOCK:
        q = []
        for u in DB_USERS:
            # A member who has left is not a review task. Selecting on the photo status
            # alone put a departed member's face in front of reviewers for the whole
            # erasure window, which is the one thing "Delete my account" promises not
            # to do.
            if _photo_review_departed(u):
                continue
            _first = str(u.get("full_name", "")).split()[0] if str(u.get("full_name", "")).split() else ""
            if u.get("photo_status") == "pending":
                revision = _photo_review_revision(u, "photo")
                q.append({"kind": "photo", "tsap_id": u.get("tsap_id"), "name": _first,
                          "url": f"/api/admin/photos/{urllib.parse.quote(str(u.get('tsap_id', '')), safe='')}/content?kind=photo&revision={revision}",
                          "revision": _photo_review_revision(u, "photo"), "checks": {**u.get("photo_checks", {}), **(u.get("photo_staff_hints") or {})}, "at": u.get("photo_uploaded_at", "")})
            if u.get("selfie_status") == "pending":
                revision = _photo_review_revision(u, "selfie")
                q.append({"kind": "selfie", "tsap_id": u.get("tsap_id"), "name": _first,
                          "url": f"/api/admin/photos/{urllib.parse.quote(str(u.get('tsap_id', '')), safe='')}/content?kind=selfie&revision={revision}",
                          "revision": _photo_review_revision(u, "selfie"), "checks": u.get("selfie_checks", {}), "at": ""})
        return {"success": True, "count": len(q), "queue": q}


@app.get("/api/admin/photos/{tsap_id}/content")
def admin_photo_content(tsap_id: str, request: Request, kind: str = "photo", revision: str = ""):
    """Admin/staff-only binary access to pending review media; never publish storage URLs."""
    require_admin(request, staff_ok=True)
    with _PHOTO_REVIEW_LOCK:
        profile = _find_user(str(tsap_id or "").strip().upper())
        if not profile:
            raise HTTPException(404, "Photo not found")
        # Refused before the revision check, so a correct revision cannot carry a
        # departed member's image out of here. The message is the same "not found" the
        # route already gives, because a distinct refusal would confirm that an id
        # belongs to a member who asked to be forgotten.
        if _photo_review_departed(profile):
            raise HTTPException(404, "Pending review media not found")
        media_kind = str(kind or "photo").strip().lower()
        if media_kind == "photo":
            status, media_url = profile.get("photo_status"), profile.get("photo_url")
        elif media_kind == "selfie":
            status, media_url = profile.get("selfie_status"), profile.get("selfie_url")
        else:
            raise HTTPException(400, "kind must be photo or selfie")
        if not revision or revision != _photo_review_revision(profile, media_kind):
            raise HTTPException(409, "Review image changed. Refresh the queue before reviewing.")
        if status != "pending":
            raise HTTPException(404, "Pending review media not found")
        filename = _media_filename(media_url, "/photos/")
        if not filename:
            raise HTTPException(404, "Pending review media not found")
        path = _media_file(PHOTO_MEDIA_DIR, filename)
        if not os.path.isfile(path):
            raise HTTPException(404, "Pending review media not found")
        return FileResponse(path, headers={"Cache-Control": "private, no-store",
                                           "X-Content-Type-Options": "nosniff"})


@app.post("/api/admin/photos/review")
def admin_photos_review(payload: dict, request: Request):
    """📸 ADMIN — approve/reject photo or selfie (wrong-person/group/celebrity → reject)."""
    actor_role = require_admin(request, staff_ok=True)
    with _PHOTO_REVIEW_LOCK:
        d = payload or {}
        u = next((x for x in DB_USERS if x.get("tsap_id") == str(d.get("tsap_id", ""))), None)
        if not u:
            raise HTTPException(404, "Profile dorakaledu")
        kind = str(d.get("kind", "photo"))
        decision = str(d.get("decision", ""))
        if kind not in ("photo", "selfie") or decision not in ("approved", "rejected"):
            raise HTTPException(400, "kind=photo/selfie, decision=approved/rejected ఇవ్వండి")
        if not d.get("revision") or d["revision"] != _photo_review_revision(u, kind) or u.get("photo_status" if kind == "photo" else "selfie_status") != "pending":
            raise HTTPException(409, "Review image changed or was already reviewed. Refresh the queue.")
        user_before = copy.deepcopy(u)
        te_reason = str(d.get("reason_te", "") or d.get("reason", "")).strip()
        if kind == "photo":
            previous = {key: u.get(key) for key in ("photo_status", "has_photo", "photo_urls", "photo_reason", "photo_reason_te")}
            u["photo_status"] = decision
            if decision == "approved":
                u["has_photo"] = True
                u["photo_urls"] = [u.get("photo_url", "")] if u.get("photo_url") else []
                u["photo_reason"] = ""
                u["photo_reason_te"] = ""
            else:
                u["has_photo"] = False
                u["photo_reason"] = str(d.get("reason", "Photo not approved") or "Photo not approved")
                u["photo_reason_te"] = te_reason or "ఈ ఫోటో approve కాలేదు — మీ clear original ఫోటో మళ్లీ పంపండి"
                # A rejected photo on an approved profile sends it back to the queue. The
                # reviewer has decided this profile is not ready to be seen; leaving it
                # approved and faceless is a state nobody chose and no screen explains -
                # the photograph vanishes from a live listing and the member is not told.
                # Un-approving makes the record match the decision, and the reason above
                # travels with it so the member has something to act on. This runs BEFORE
                # the card rebuild below, so the card is built from the new state.
                if u.get("is_approved"):
                    u["is_approved"] = False
                    u["status"] = "pending"
        else:
            previous = {key: u.get(key) for key in ("selfie_status", "selfie_verified")}
            u["selfie_status"] = decision
            u["selfie_verified"] = (decision == "approved")
            u["selfie_reason"] = str(d.get("reason") or "Selfie not approved") if decision == "rejected" else ""
            u["selfie_reason_te"] = (te_reason or "సెల్ఫీ approve కాలేదు. మరో clear ఫోటో పంపండి.") if decision == "rejected" else ""
        if kind == "photo" and not _regenerate_profile_card(u):
            u.clear()
            u.update(user_before)
            _regenerate_profile_card(u)
            raise HTTPException(503, "Profile card could not be regenerated safely. Please try again.")
        try:
            saved = _persist_core_state()
        except Exception:
            saved = False
        if not saved:
            u.clear()
            u.update(user_before)
            if kind == "photo":
                _regenerate_profile_card(u)
            raise HTTPException(503, "Photo review could not be saved safely. Please try again.")
        # One line per reviewer click, on the same audit trail the control actions use:
        # who, when, which profile, which kind, the decision and the revision it was
        # made against. Written only after the decision is durable, so a 400/409/503
        # never reads as a decision later. Before this, a click left no trace anywhere.
        CONTROL_AUTH.audit("control_photo_review", actor_role, request,
                           tsap_id=u.get("tsap_id"), kind=kind, decision=decision,
                           revision=d.get("revision"),
                           status=u.get("photo_status") if kind == "photo" else u.get("selfie_status"),
                           reason=(u.get("photo_reason") if kind == "photo" else u.get("selfie_reason")))
        # Say what actually happens. The reason is stored and the member sees it on
        # their own photo screen; nothing is sent to them when this decision is made.
        return {"success": True, "tsap_id": u["tsap_id"], "kind": kind, "decision": decision,
                "message_telugu": ("✅ Approve అయ్యింది" if decision == "approved"
                                   else "❌ Reject అయ్యింది — reason సేవ్ అయింది. సభ్యుడు తమ ఫోటో స్టేటస్ స్క్రీన్‌లో చూస్తారు; ఇప్పుడు ఎవరికీ నోటిఫికేషన్ పంపబడదు."),
                "message_en": ("Approved" if decision == "approved"
                               else "Rejected — the reason is saved and the member sees it on their photo status screen. No notification is sent to them now.")}


# ---------------------------------------------------------------------------
# 🌊 WAVE 18 — PASSWORD AUTH (number + password login, forgot/reset via OTP)
# pbkdf2_hmac-sha256 + random salt (stdlib only — bcrypt dependency vaddu).
# ---------------------------------------------------------------------------
import hashlib as _hashlib
import secrets as _secrets

# 🔑 Login failure throttle.
#
# A failed password must never deny the member access. The phone number is the
# identifier members give each other on this site, so a counter keyed on the
# phone alone is a denial weapon: five wrong guesses from anywhere refused the
# real member for fifteen minutes, repeatable every fifteen minutes for five
# POSTs. Throttling is therefore keyed on the PAIR (phone, client address): a
# stranger gets slow on one number from one address, and the member on their own
# address is untouched. The phone-wide counter below is kept for detection only
# and never refuses a request - no second factor exists in production today
# (phone OTP is unavailable, email is optional), so any phone-wide refusal would
# be a refusal of the real member.
#
# What this does NOT stop, recorded here so the patch is not read as more than it is:
# - Distributed guessing. The phone-wide tally no longer refuses anyone, so many
#   addresses can keep guessing on one account, bounded only by the per-client bucket
#   (20 POSTs / 300 s per address) and by PBKDF2 at 600k iterations, ~757 ms per hash
#   on the live 1/8-core VM. The server, not the attacker, is the bottleneck there,
#   and that CPU-cost denial exists today for any distributed flood: this change
#   neither creates nor fixes it.
# - An attacker who shares the member's public address still burns that address's
#   bucket. On Indian mobile networks that is the common case, not the exotic one:
#   carrier CGNAT puts many subscribers behind one public IPv4, and home Wi-Fi is the
#   same story. The member then gets 429 for up to ~5 minutes (the bucket window),
#   not 15, and it ends when they switch network.
#   What that member actually sees: they open the app, type the right password once,
#   and are told the network has made too many requests - a message about a crowd
#   they are standing in, not about them. Waiting up to five minutes or switching to
#   Wi-Fi/mobile data clears it. So yes, an ordinary member on Indian mobile data can
#   meet this 429 without doing anything wrong, which is why the sentence says the
#   limit is shared instead of accusing them.
# - These counters live in memory and die with a restart, so a deploy clears an
#   attacker's cooldown. Pre-existing, unchanged, and not fixed here.
PW_FAIL_LIMIT = 5                          # wrong passwords per (phone, client) ...
PW_FAIL_WINDOW = timedelta(minutes=15)     # ... inside this window
PW_FAIL_MAX_PAIRS = 20000                  # memory bound for the pair table
PW_FLOOD_PHONE = "*"                       # overflow key: per-client counting when the table is full
# Durable home for the throttle. It sits in the same directory as the token-revocation
# index, which in production is MANA_VIVAHA_STATE_DIR, so it needs no new configuration
# and inherits the state directory's own startup checks. It is deliberately NOT part of
# the core database file: that file is written by several modules that build a fresh
# snapshot from a fixed key list, so a lockout stored there would be erased by the next
# unrelated save. This is the pattern the token-revocation index already uses.
PW_STATE_PATH = os.path.abspath(
    os.getenv("TSAP_PW_FAIL_FILE", "").strip()
    or os.path.join(os.path.dirname(TOKEN_VERSIONS_PATH), "pw_fails.json")
)
PW_STATE_MAX_BYTES = 4 * 1024 * 1024
PW_PHONE_FAIL_ALERT = 25                   # phone-wide failures that raise an abuse event
# How often the expiry sweep in _pw_prune_locked() may walk the whole table. Not a throttle
# limit: it decides how stale a record may be before it is dropped, and one minute is far
# inside the 15-minute window it enforces. See the sweep for why it is not every attempt.
PW_EXPIRY_SWEEP_INTERVAL = timedelta(seconds=60)
PW_PAIRS: Dict[str, Dict[str, Any]] = {}        # "phone|client" → {fails, locked_until}
PW_PHONE_FAILS: Dict[str, Dict[str, Any]] = {}  # phone → {fails, first} — detection only
_PW_SWEEP_AT: Optional[datetime] = None         # next time a full expiry sweep is due
_PW_LOCK = threading.RLock()


def _hash_password(pw: str) -> str:
    # 🛡️ Phase 15: OWASP Password Storage Cheat Sheet (2023) recommends
    # >=600,000 iterations for PBKDF2-HMAC-SHA256 (this repo's prior default
    # of 120,000 was the older 2017-era guidance). The iteration count is
    # now stamped into the stored hash itself (4-part format) so it can be
    # bumped again in the future without invalidating hashes created today.
    salt = _secrets.token_hex(16)
    iterations = PBKDF2_ITERATIONS
    h = _hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), bytes.fromhex(salt), iterations)
    return f"pbkdf2${iterations}${salt}${h.hex()}"


PBKDF2_ITERATIONS = 600_000
PBKDF2_ITERATIONS_LEGACY = 120_000  # 🛡️ pre-Phase-15 hashes (3-part format, no stamped count)


# 🔐 Audit M1 — uniform password strength policy (registration + both reset paths).
_COMMON_PASSWORDS = frozenset({
    "123456", "password", "12345678", "qwerty", "123456789", "12345",
    "111111", "1234567", "dragon", "123123", "baseball", "iloveyou", "trustno1",
    "sunshine", "master", "welcome", "shadow", "ashley", "football", "jesus",
    "michael", "ninja", "mustang", "password1", "password123", "admin123",
    "letmein", "monkey", "abc123", "qwerty123", "1q2w3e4r", "passw0rd",
    "p@ssw0rd", "india123", "andhra123", "telangana", "namaste", "jai1234",
})


def _password_policy_error(password: str, phone: str = "") -> str:
    """Audit M1: return a Telugu-English error when a password fails policy, else ''."""
    pw = str(password or "").strip()
    if len(pw) < 8:
        return "🔑 Password minimum 8 characters"
    if len(pw) > 72:
        return "🔑 Password maximum 72 characters"
    if phone and pw == phone:
        return "🔑 మీ phone number నే password గా పెట్టకూడదు"
    if pw.isdigit():
        return "🔑 Numbers మాత్రమే password గా వాడకూడదు — letters కూడా కలపండి"
    if pw.lower() in _COMMON_PASSWORDS:
        return "🔑 ఈ password చాలా common — కొంచెం కష్టమైనది ఎంచుకోండి"
    return ""


def _check_password(pw: str, stored: str) -> bool:
    try:
        parts = (stored or "").split("$")
        if len(parts) == 4:
            # current format: pbkdf2$<iterations>$<salt>$<hash>
            algo, iters_s, salt, hexh = parts
            iterations = int(iters_s)
        elif len(parts) == 3:
            # 🛡️ backward compat: hashes created before Phase 15 didn't stamp
            # the iteration count — they were always hashed with the old
            # default. Verify against that fixed count so existing users'
            # passwords (set before this change shipped) keep working.
            algo, salt, hexh = parts
            iterations = PBKDF2_ITERATIONS_LEGACY
        else:
            return False
        if algo != "pbkdf2":
            return False
        h = _hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), bytes.fromhex(salt), iterations)
        return _secrets.compare_digest(h.hex(), hexh)
    except Exception:
        return False


def _pw_pair(phone: str, client: str) -> str:
    return f"{phone}|{client or 'unknown'}"


def _pw_record_expired(rec: Dict[str, Any], now: datetime) -> bool:
    """A pair record is droppable once neither its lock nor its counting window is live.

    The timestamps in an IN-MEMORY record must stay naive UTC, because the comparison
    below raises TypeError on a zoned one and the handler would then treat a LIVE LOCK as
    expired - fail-open, with no trace, and it would look like the throttle randomly not
    working. Only the ON-DISK copy is zoned, through _pw_iso_utc() on the way out and
    _pw_parse_utc() on the way back in, which converts to naive UTC before a record ever
    reaches this function. If you are here to "clean up" the naive timestamps, that pair
    of functions is the seam, not this comparison.
    """
    try:
        until = rec.get("locked_until")
        if until and datetime.fromisoformat(until) > now:
            return False
        first = rec.get("first")
        return not first or datetime.fromisoformat(first) <= now - PW_FAIL_WINDOW
    except (TypeError, ValueError):
        return True


def _pw_iso_utc(value: Any) -> str:
    """Serialise an in-memory (naive UTC) timestamp with its zone attached."""
    try:
        dt = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def _pw_parse_utc(value: Any) -> Optional[datetime]:
    """Read a stored timestamp back as naive UTC, the zone this module works in.

    A zoned value is converted; a naive one is read as UTC, which is how this process
    has always written it, so a file from before this change still loads. Unparseable
    values return None and the record is treated as expired rather than guessed at.
    """
    try:
        dt = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _pw_save_state_locked() -> bool:
    """Write the throttle state durably. Caller holds _PW_LOCK, so the mutation and the
    write are one step: no reader of the file can see a counter the process has not
    committed, and no other failed login can interleave between them.

    Cost: one small JSON file (a few hundred bytes in normal use, bounded by the pair
    cap) written per failed password, a successful login and a reset. At the route's own
    limit of 20 login POSTs per 300 s per address that is a handful of writes a minute
    even under attack, and each is an atomic replace of a tiny file.

    A failed write is logged and ignored rather than failing the login. Do not make it
    fatal: durability must never become a new way to deny a member their own account.
    """
    try:
        atomic_json_dump(PW_STATE_PATH, {
            "storage_format": "mana-vivaha-pw-fails-v1",
            "saved_at": datetime.now(timezone.utc).isoformat(),
            # Every timestamp leaves this process with its zone attached. A lockout is
            # a decision about time; a stored "until" with no zone expires early or
            # late depending on who reads it, and neither shows up as an error.
            "pairs": {key: {"fails": int(rec.get("fails", 0) or 0),
                            "first": _pw_iso_utc(rec.get("first")),
                            "locked_until": _pw_iso_utc(rec.get("locked_until")) or None}
                      for key, rec in PW_PAIRS.items()},
        })
        return True
    except Exception as exc:
        print("[AUTH] throttle state save failed:", str(exc)[:120])
        return False


def _pw_load_state() -> None:
    """Restore the throttle state at boot, so a restart or a deploy does not hand an
    attacker a fresh five attempts. A missing file is a fresh install; a corrupt or
    unreadable one is reported and skipped, because refusing every login at boot would
    be a worse failure than starting with an empty throttle."""
    try:
        with open(PW_STATE_PATH, "rb") as handle:
            raw = handle.read(PW_STATE_MAX_BYTES + 1)
    except FileNotFoundError:
        return
    except OSError as exc:
        print("[AUTH] throttle state unreadable:", str(exc)[:120])
        return
    try:
        data = json.loads(raw.decode("utf-8")) or {}
    except Exception:
        print("[AUTH] throttle state corrupt — starting with an empty throttle")
        return
    pairs = data.get("pairs") if isinstance(data, dict) else None
    if not isinstance(pairs, dict):
        return
    now = datetime.utcnow()
    restored = 0
    unreadable = 0
    with _PW_LOCK:
        for key, rec in pairs.items():
            if not isinstance(key, str) or not isinstance(rec, dict):
                unreadable += 1
                continue
            raw_until = rec.get("locked_until")
            first = _pw_parse_utc(rec.get("first"))
            locked_until = _pw_parse_utc(raw_until)
            if raw_until and locked_until is None:
                # Fails open on purpose - a corrupt record must not lock a member out of
                # their own account - but never silently: the day this starts happening
                # every hour is the day something is writing this file wrong.
                unreadable += 1
                phone_tail, _, client = key.partition("|")
                abuse_log("pw_lock_unreadable", phone_tail[-4:],
                          {"client": client[:64], "field": "locked_until"})
            normalised = {"fails": int(rec.get("fails", 0) or 0),
                          "first": first.isoformat() if first else "",
                          "locked_until": locked_until.isoformat() if locked_until else None}
            if _pw_record_expired(normalised, now):
                continue
            PW_PAIRS[key] = normalised
            restored += 1
    if restored:
        print(f"[AUTH] throttle state restored: {restored} pair(s)")
    if unreadable:
        print(f"[AUTH] throttle state: {unreadable} unreadable record(s) treated as expired")


def _pw_prune_locked(now: datetime) -> None:
    """Drop only records whose lock and counting window have both expired.

    Nothing live is ever evicted. Dropping a live lock would mean an attacker could
    turn throttling off by flooding the table with fresh pairs until the entry they
    want gone is the oldest one - the cap would then be a switch, not a bound. When
    the table is full of live records, _pw_fail() stops creating per-pair entries and
    counts the attempt against the client instead (see PW_FLOOD_PHONE), so a flood of
    new numbers still runs into a limit.
    """
    if len(PW_PAIRS) > PW_FAIL_MAX_PAIRS:
        for key in [k for k, rec in PW_PAIRS.items() if _pw_record_expired(rec, now)]:
            PW_PAIRS.pop(key, None)
    # The detection-only tally is trimmed on EVERY failure, never from inside the pair-table
    # branch above. It used to sit below a `return` taken whenever the pair table was within
    # its cap, and within its cap is where that table normally sits: _pw_fail() sends a new
    # pair to the overflow key at PW_FAIL_MAX_PAIRS, so the table reaches the cap and stops,
    # and the trim therefore ran only while an overflow record was holding the table one over
    # it. Once an expiry sweep emptied the table the guard took over again and this map grew
    # unchecked until the next overflow record. Measured with the failure window shortened so
    # the table empties between rounds, it settled at 2x the cap - 40,000 entries, ~15 MB of
    # phone numbers held on the login route - and stayed there. That is a bound, but it is not
    # the bound this cap states, and nothing here enforced it on purpose. Keep this trim
    # outside the branch above.
    if len(PW_PHONE_FAILS) > PW_FAIL_MAX_PAIRS:
        # Detection-only tally: dropping the oldest entries loses alerting history,
        # never a refusal, so this one may be trimmed rather than frozen.
        for key in list(PW_PHONE_FAILS)[: len(PW_PHONE_FAILS) - PW_FAIL_MAX_PAIRS]:
            PW_PHONE_FAILS.pop(key, None)
    # A record also expires with the WINDOW, not only with the cap. Both maps below sit below
    # their cap for as long as ordinary traffic keeps them there, and a record whose counting
    # window closed and whose lock has run out cannot change any decision - it is only a
    # member's phone number, and the address that tried it, still being held. In memory that
    # is retention; the pair table is also the thing _pw_save_state_locked() writes to disk,
    # so an entry that is never dropped is a phone number that stays in the state file too.
    #
    # This is the only O(n) walk here, so it is time-throttled rather than run per attempt: at
    # the cap that walk is ~20,000 records, which is fine once a minute and not fine on every
    # wrong password during the flood that created them. The cap trims above are the hard bound
    # in between, and they are unaffected. A stale record therefore outlives its window by at
    # most PW_EXPIRY_SWEEP_INTERVAL, and only until the next failed login asks for a sweep.
    global _PW_SWEEP_AT
    if _PW_SWEEP_AT is None or now >= _PW_SWEEP_AT:
        _PW_SWEEP_AT = now + PW_EXPIRY_SWEEP_INTERVAL
        for store in (PW_PAIRS, PW_PHONE_FAILS):
            for key in [k for k, rec in store.items() if _pw_record_expired(rec, now)]:
                store.pop(key, None)


def _pw_locked(phone: str, client: str = "") -> str:
    """The ISO lock expiry when this client is throttled for this phone, else "".

    Deliberately client-scoped: another address's failed logins never refuse this one.

    The client's OVERFLOW bucket is consulted as well as the (phone, client) pair, because
    _pw_fail() sends a new pair there once the pair table is full, and the attempts that
    bucket holds are this client's across many phones. It used to be written and never read
    here: the bucket counted, reached its limit and refused nobody, so the client-wide limit
    the throttle documents did not exist - a client walking distinct numbers with wrong
    passwords was refused only by the pair table filling up, never by its own budget. Both
    keys are keyed on the same client, so this still refuses no address but the one that
    spent the budget.
    """
    with _PW_LOCK:
        for key in (_pw_pair(phone, client), _pw_pair(PW_FLOOD_PHONE, client)):
            rec = PW_PAIRS.get(key) or {}
            try:
                if rec.get("locked_until") and datetime.fromisoformat(rec["locked_until"]) > datetime.utcnow():
                    return rec["locked_until"]
            except Exception:
                pass
        return ""


def _pw_snapshot(phone: str) -> Dict[str, Any]:
    """Every failure record this phone owns, for a reset's rollback path."""
    prefix = phone + "|"
    with _PW_LOCK:
        return {"pairs": {k: copy.deepcopy(v) for k, v in PW_PAIRS.items() if k.startswith(prefix)},
                "wide": copy.deepcopy(PW_PHONE_FAILS.get(phone))}


def _pw_clear(phone: str, client: str = "") -> None:
    """A correct password clears THIS pair's failures. Other addresses keep theirs:
    a member signing in must not hand a stranger a fresh budget to guess with."""
    with _PW_LOCK:
        PW_PAIRS.pop(_pw_pair(phone, client), None)
        _pw_save_state_locked()


def _pw_clear_all(phone: str) -> None:
    """A completed reset clears this phone's whole failure state."""
    prefix = phone + "|"
    with _PW_LOCK:
        for key in [k for k in PW_PAIRS if k.startswith(prefix)]:
            PW_PAIRS.pop(key, None)
        PW_PHONE_FAILS.pop(phone, None)
        _pw_save_state_locked()


def _pw_restore(phone: str, snapshot: Dict[str, Any]) -> None:
    """Put a phone's failure records back exactly as _pw_snapshot() found them."""
    prefix = phone + "|"
    with _PW_LOCK:
        for key in [k for k in PW_PAIRS if k.startswith(prefix)]:
            PW_PAIRS.pop(key, None)
        PW_PAIRS.update(copy.deepcopy((snapshot or {}).get("pairs") or {}))
        wide = (snapshot or {}).get("wide")
        if wide is None:
            PW_PHONE_FAILS.pop(phone, None)
        else:
            PW_PHONE_FAILS[phone] = copy.deepcopy(wide)


# ---------------------------------------------------------------------------
# 🔑 Password hashing runs on its own bounded pool, never on the event loop.
#
# PBKDF2-HMAC-SHA256 releases the GIL, so it does not need the loop. But a hash
# computed ON the loop holds the single uvicorn worker for its whole duration
# (600,000 iterations: ~110 ms on a 2.9 GHz Xeon core, 757 ms measured on the
# live 1/8-core VM), and every other request that worker owes waits behind it.
# Moving it to a thread keeps the loop serving; capping the pool keeps a login
# burst from spawning threads that fight each other for one core.
#
# Algorithm, iteration count, salt handling and the stored format are unchanged:
# this is scheduling, not cryptography. Size with PW_HASH_POOL_SIZE.
# ---------------------------------------------------------------------------
def _pw_hash_pool_size() -> int:
    """One hashing thread per core, capped at 4; PW_HASH_POOL_SIZE overrides it.

    Measured on a single core with 60 simultaneous logins, the cheap-endpoint p95
    during the burst was 7.0 ms at one thread, 9.8 ms at two and 15.7 ms at four,
    while the logins themselves finished in 9.3 s, 8.7 s and 8.1 s: fewer threads
    keeps the rest of the API responsive, more threads drain the queue slightly
    sooner. A bad value must not stop the app booting.
    """
    try:
        return max(1, int(os.environ.get("PW_HASH_POOL_SIZE", "")))
    except (TypeError, ValueError):
        return max(1, min(4, os.cpu_count() or 1))


PW_HASH_POOL_SIZE = _pw_hash_pool_size()
_PW_HASH_POOL = _ThreadPoolExecutor(max_workers=PW_HASH_POOL_SIZE,
                                    thread_name_prefix="pw-hash")


def _hash_password_blocking(pw: str) -> str:
    """Hash on the bounded pool, blocking the calling worker thread (sync routes)."""
    return _PW_HASH_POOL.submit(_hash_password, pw).result()


def _check_password_blocking(pw: str, stored: str) -> bool:
    """Verify on the bounded pool, blocking the calling worker thread (sync routes)."""
    return _PW_HASH_POOL.submit(_check_password, pw, stored).result()


async def _hash_password_async(pw: str) -> str:
    """Hash on the bounded pool without holding the event loop (async routes)."""
    return await asyncio.get_running_loop().run_in_executor(_PW_HASH_POOL, _hash_password, pw)


async def _check_password_async(pw: str, stored: str) -> bool:
    """Verify on the bounded pool without holding the event loop (async routes)."""
    return await asyncio.get_running_loop().run_in_executor(_PW_HASH_POOL, _check_password, pw, stored)


def _login_throttled(locked_until: str, u: Optional[Dict[str, Any]]) -> HTTPException:
    """The 429 for a throttled (phone, client) pair, written for THIS member.

    Email recovery needs a verified email, which registration does not require, and
    phone OTP is unavailable in production, so offering a reset by email to a member
    who has neither sends them to a door that does not open. The wait is the real
    number of minutes left, in both languages. A member with a verified email is
    offered that route; a member without one is offered only what exists for them.
    Neither message states whether the account has an email, so the refusal tells a
    caller with the phone number nothing about the account behind it.
    """
    try:
        wait_min = max(1, int((datetime.fromisoformat(locked_until) - datetime.utcnow()).total_seconds() // 60) + 1)
    except (TypeError, ValueError):
        wait_min = int(PW_FAIL_WINDOW.total_seconds() // 60)
    has_verified_email = bool(u and str(u.get("email") or "").strip() and u.get("email_verified"))
    if has_verified_email:
        message_te = (f"🔒 ఈ నంబర్‌కి ఇక్కడ 5 సార్లు తప్పు పాస్‌వర్డ్ వచ్చింది — ఇంకా {wait_min} నిమిషాలు "
                      f"ఆగి మళ్లీ ప్రయత్నించండి, లేదా మీ వెరిఫై చేసిన ఈమెయిల్‌తో 'పాస్‌వర్డ్ మర్చిపోయారా?' "
                      f"ద్వారా రీసెట్ చేసుకోండి.")
        message_en = (f"Too many wrong passwords on this number here. Wait {wait_min} more minute(s) and "
                      f"try again, or reset the password with your verified email.")
    else:
        message_te = (f"🔒 ఈ నంబర్‌కి ఇక్కడ 5 సార్లు తప్పు పాస్‌వర్డ్ వచ్చింది — ఇంకా {wait_min} నిమిషాలు "
                      f"ఆగి మళ్లీ ప్రయత్నించండి. పాస్‌వర్డ్ గుర్తులేకపోతే 'Help' పేజీలో సహాయం తీసుకోండి.")
        message_en = (f"Too many wrong passwords on this number here. Wait {wait_min} more minute(s) and "
                      f"try again. If you have forgotten the password, the Help page has the way to get help.")
    return HTTPException(
        429,
        detail={"reason": "LOGIN_THROTTLED", "wait_minutes": wait_min,
                "message_te": message_te, "message_en": message_en},
        headers={"Retry-After": str(wait_min * 60)},
    )


def _pw_fail(phone: str, client: str = "") -> int:
    """Count one wrong password for this (phone, client) pair and return the pair's
    remaining count. Only the pair can become throttled; the phone-wide tally is
    recorded for detection and alerts and never refuses anyone."""
    now = datetime.utcnow()
    with _PW_LOCK:
        key = _pw_pair(phone, client)
        rec = PW_PAIRS.get(key)
        if rec is None and len(PW_PAIRS) >= PW_FAIL_MAX_PAIRS:
            # Full of live records: count this attempt on the client as a whole, so a
            # flood of fresh numbers is still bounded and no live lock is evicted.
            key = _pw_pair(PW_FLOOD_PHONE, client)
            rec = PW_PAIRS.get(key)
        try:
            counting = bool(rec) and datetime.fromisoformat(rec.get("first", "")) > now - PW_FAIL_WINDOW
        except (TypeError, ValueError):
            counting = False
        if not counting:
            rec = {"fails": 0, "first": now.isoformat()}
        rec["fails"] = int(rec.get("fails", 0)) + 1
        fails = rec["fails"]
        if rec["fails"] >= PW_FAIL_LIMIT:
            rec["locked_until"] = (now + PW_FAIL_WINDOW).isoformat()
            rec["fails"] = 0
            rec["first"] = now.isoformat()
            abuse_log("pw_locked", phone[-4:], {"client": client or "unknown"})
        PW_PAIRS[key] = rec
        wide = PW_PHONE_FAILS.get(phone)
        try:
            fresh = bool(wide) and datetime.fromisoformat(wide.get("first", "")) > now - PW_FAIL_WINDOW
        except (TypeError, ValueError):
            fresh = False
        if not fresh:
            wide = {"fails": 0, "first": now.isoformat()}
        wide["fails"] = int(wide.get("fails", 0)) + 1
        PW_PHONE_FAILS[phone] = wide
        if wide["fails"] % PW_PHONE_FAIL_ALERT == 0:
            # Many addresses failing on one number is worth seeing; it blocks nobody.
            abuse_log("pw_phone_burst", phone[-4:], {"fails": wide["fails"]})
        # Prune once BOTH maps have taken this attempt, not between them. The trim used to
        # run before the phone tally was written, so every call put one entry back after the
        # trim had finished: the detection map sat at cap+1 and the cap it states was never
        # the cap it held. The pair table is untouched by the move - its record went in
        # above - and the save now writes the pruned table rather than one about to shrink.
        _pw_prune_locked(now)
        _pw_save_state_locked()
        # Return the count INCLUDING this failure, not the post-reset one: on the fifth
        # wrong password the reset above would otherwise report a fresh budget to the
        # member who has just used their last attempt.
        return fails


_pw_load_state()


@app.post("/api/auth/login-password")
async def auth_login_password(payload: dict, request: Request, response: Response = None):
    """🔑 Number + password login (OTP alternative).

    Five wrong passwords throttle THAT address for this number for fifteen minutes.
    A stranger's failures never refuse the member on another address: the phone
    number is a shared identifier here, so it cannot be the unit of denial.
    """
    d = payload or {}
    phone = "".join(ch for ch in str(d.get("phone", "")) if ch.isdigit())
    pw = str(d.get("password", ""))
    client = client_ip(request) if request is not None else ""
    if len(phone) != 10 or not pw:
        raise HTTPException(400, "10-digit number + password ఇవ్వండి")
    # The member is looked up before the lock check so the refusal can be written for
    # them: an email reset is offered only when that member really has a verified email.
    u = next((x for x in DB_USERS if x.get("phone") == phone), None)
    locked_until = _pw_locked(phone, client)
    if locked_until:
        raise _login_throttled(locked_until, u)
    if not u or not u.get("password_hash") or not (await _check_password_async(pw, u["password_hash"])):
        remaining = max(0, PW_FAIL_LIMIT - _pw_fail(phone, client))
        # Same rule as the 429 below: say what to do, not what is missing. Naming the
        # verified email and then ruling out phone OTP told a phone-only member only
        # what they cannot use; Help is the route every member has. And when the
        # attempt just spent was the last one, say so instead of printing a count.
        if remaining == 0:
            raise HTTPException(401, f"❌ నంబర్ లేదా పాస్‌వర్డ్ తప్పు. {PW_FAIL_LIMIT} సార్లు తప్పు అయ్యాయి — ఈ నంబర్‌కి ఇక్కడ 15 నిమిషాలు ఆగాలి. పాస్‌వర్డ్ గుర్తులేకపోతే 'Help' పేజీలో సహాయం తీసుకోండి.")
        raise HTTPException(401, f"❌ నంబర్ లేదా పాస్‌వర్డ్ తప్పు (మిగిలిన ప్రయత్నాలు: {remaining}). పాస్‌వర్డ్ గుర్తులేకపోతే 'Help' పేజీలో సహాయం తీసుకోండి.")
    _pw_clear(phone, client)
    # A closed account keeps the way back and nothing else. The credential below is
    # scoped so it opens no member route at all - not the profile, not search, not
    # contacts - and the closed screen is the only place that reads it. No profile
    # is returned here on purpose: the member is inside a closed account, and its
    # details are not a session's to show.
    _closed = _closed_account_window(u)
    if _closed:
        _closed_token = sign_token(u["tsap_id"], scope=CLOSED_SCOPE)
        _set_member_session_cookie(response, _closed_token)
        return {"success": True, "tsap_id": u["tsap_id"],
                "auth_token": _browser_auth_token(_closed_token),
                "has_account": True, "closed_only": True, "account_closed": _closed,
                "message_telugu": _closed["message_te"], "message_en": _closed["message_en"],
                "profile": None}
    auth_token = sign_token(u["tsap_id"])
    _set_member_session_cookie(response, auth_token)
    return {"success": True, "tsap_id": u["tsap_id"], "auth_token": _browser_auth_token(auth_token),
            "has_account": True, "profile": safe_user(u),
            "message_telugu": f"✅ Welcome back, {str(u.get('full_name', '')).split()[0] if str(u.get('full_name', '')).split() else ''}! 🙏"}


@app.post("/api/auth/forgot")
def auth_forgot(payload: dict):
    """🔑 Forgot password — reset OTP (purpose=reset) pampistham."""
    d = dict(payload or {})
    d["purpose"] = "reset"
    phone = "".join(ch for ch in str(d.get("phone", "")) if ch.isdigit())
    if len(phone) != 10:
        raise HTTPException(400, "10 digit mobile number ఇవ్వండి")
    return otp_send(d)


@app.post("/api/auth/reset")
def auth_reset(payload: dict, response: Response = None):
    # Consume the reset OTP, mutate credentials, and invalidate sessions as one
    # serialized authentication transition.
    with _OTP_VERIFY_LOCK:
        return _auth_reset_locked(payload, response)


def _auth_reset_locked(payload: dict, response: Response = None):
    """🔑 Reset password — OTP verify + కొత్త password set."""
    d = payload or {}
    phone = req_phone(d.get("phone", ""))
    code = str(d.get("code", "")).strip()
    new_pw = str(d.get("new_password", ""))
    if not re.fullmatch(r"\d{4}", code):
        raise HTTPException(400, "Enter the four-digit OTP")
    _pw_err = _password_policy_error(new_pw, phone)
    if _pw_err:
        raise HTTPException(400, _pw_err)
    rec = DB_OTPS.get(phone)
    if not rec or rec.get("purpose") != "reset":
        raise HTTPException(400, "மుందు password reset OTP పంపండి")
    rec_before = copy.deepcopy(rec)
    try:
        if datetime.fromisoformat(rec["expires"]) < datetime.utcnow():
            DB_OTPS.pop(phone, None)
            raise HTTPException(400, "OTP expire అయ్యింది — మళ్లీ పంపండి")
    except HTTPException:
        raise
    except (KeyError, TypeError, ValueError):
        DB_OTPS.pop(phone, None)
        raise HTTPException(400, "OTP invalid లేదా expire అయ్యింది — మళ్లీ పంపండి")
    rec["tries"] = int(rec.get("tries", 0)) + 1
    if rec["tries"] > 5:
        DB_OTPS.pop(phone, None)
        if not _persist_core_state():
            DB_OTPS[phone] = rec_before
            raise HTTPException(503, "OTP lock state could not be saved safely. Please try again.")
        abuse_log("otp_locked", phone[-4:])
        raise HTTPException(429, "చాలా సార్లు ప్రయత్నించారు — కొత్త OTP తీసుకోండి")
    expected = str(rec.get("code_hash", ""))
    if not expected or not hmac.compare_digest(_otp_digest(code), expected):
        if not _persist_core_state():
            DB_OTPS[phone] = rec_before
            raise HTTPException(503, "OTP attempt could not be saved safely. Please try again.")
        raise HTTPException(400, "❌ OTP తప్పు లేదా invalid — మళ్లీ ప్రయత్నించండి")
    u = next((x for x in DB_USERS if x.get("phone") == phone), None)
    if not u:
        raise HTTPException(404, "ఈ number తో account లేదు — ముందు register అవ్వండి")
    user_before = copy.deepcopy(u)
    was_verified = phone in VERIFIED_PHONES
    previous_verified_at = VERIFIED_PHONE_AT.get(phone)
    previous_pw_lock = _pw_snapshot(phone)
    u["password_hash"] = _hash_password_blocking(new_pw)
    u["phone_verified"] = True
    VERIFIED_PHONES.add(phone)
    DB_OTPS.pop(phone, None)
    _pw_clear_all(phone)
    # 🔐 Phase 14: a password reset is a security event — invalidate every
    # token issued before this moment (any device/session that was logged
    # in with the old credentials, or any token an attacker may have
    # obtained, stops working immediately). The fresh token below is signed
    # *after* the bump so it carries the new version and keeps working.
    revoke_all_tokens(u["tsap_id"])
    if not _persist_core_state():
        u.clear()
        u.update(user_before)
        if rec_before:
            DB_OTPS[phone] = rec_before
        else:
            DB_OTPS.pop(phone, None)
        if not was_verified:
            VERIFIED_PHONES.discard(phone)
        if previous_verified_at is None:
            VERIFIED_PHONE_AT.pop(phone, None)
        else:
            VERIFIED_PHONE_AT[phone] = previous_verified_at
        _pw_restore(phone, previous_pw_lock)
        raise HTTPException(503, "Password reset could not be saved safely. Please try again.")
    auth_token = sign_token(u["tsap_id"])
    _set_member_session_cookie(response, auth_token)
    return {"success": True, "tsap_id": u["tsap_id"], "auth_token": _browser_auth_token(auth_token),
            "message_telugu": "✅ Password మారింది — పాత sessions అన్నీ logout అయ్యాయి, ఇప్పుడు number + password తో login చెయ్యండి 🔑"}


# 📧 WAVE 22 — EMAIL AUTH (verification + password recovery)
# Approved scope (2026-11-11): email+password with verified-email recovery first,
# passkeys next, no paid services. Fail closed: codes never returned to clients;
# provider/send errors surface as 503.

_EMAIL_KEY_PREFIX = "email:"
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_EMAIL_CODE_LEN = 8   # email codes are 8 digits (defensible entropy; phone OTP stays 4)
_EMAIL_IP_HITS: Dict[str, list] = {}
_EMAIL_IP_LOCK = threading.Lock()
_EMAIL_SEND_LOCK = threading.Lock()    # one email-code issue per address at a time
_ADD_EMAIL_LOCK = threading.Lock()     # add-email: check, send and bind are one step
_EMAIL_VERIFY_LOCK = threading.Lock()  # code consume is atomic (single-use under concurrency)


def _email_ip_limit(ip: str, limit: int = 10, window_seconds: int = 3600) -> Optional[Dict[str, Any]]:
    """Per-IP bound: max `limit` email-auth calls per window (in-memory, single process).

    Returns the 429 envelope when the address has spent its budget and None when the
    call is allowed (and counts it). The bucket is keyed on the client address, which
    in India is usually shared, so the envelope carries the shared-network sentence
    and the numbers behind it: the limit, the window, and how long to wait. It used to
    return a bare bool and the caller answered with one Telugu line, so the member was
    given no wait and no window, and an English member was given nothing at all.
    """
    now = datetime.utcnow()
    cutoff = (now - timedelta(seconds=window_seconds)).isoformat()
    with _EMAIL_IP_LOCK:
        hits = [t for t in _EMAIL_IP_HITS.get(ip, []) if t > cutoff]
        if len(hits) >= limit:
            _EMAIL_IP_HITS[ip] = hits
            retry = max(1, int(window_seconds - (now - datetime.fromisoformat(hits[0])).total_seconds()) + 1)
            return {"limit": limit, "window_seconds": window_seconds, "retry_after": retry,
                    "reason": "EMAIL_IP_LIMIT",
                    **network_limit_messages(retry, "email code requests", "ఈమెయిల్ కోడ్ కోసం రిక్వెస్ట్‌లు")}
        hits.append(now.isoformat())
        _EMAIL_IP_HITS[ip] = hits
        return None


def _email_ip_guard(ip: str) -> None:
    """Raise the address-keyed 429 with the same numbers and headers as the rest."""
    limited = _email_ip_limit(ip)
    if limited:
        raise HTTPException(429, detail=limited,
                            headers={"Retry-After": str(limited["retry_after"])})


def _email_daily_allow() -> None:
    """Global daily send cap (default 90 < Resend free 100/day). Attempted sends
    count even on rollback — conservative on purpose to protect the provider quota."""
    today = datetime.utcnow().date().isoformat()
    grec = DB_OTPS.get("_email_global") or {}
    if str(grec.get("day", "")) != today:
        grec = {"day": today, "count": 0}
    cap = int(os.getenv("EMAIL_DAILY_CAP", "90") or "90")
    if int(grec.get("count", 0)) >= cap:
        raise HTTPException(429, "📧 ఈ రోజు email limit అయ్యింది — రేపు మళ్లీ ప్రయత్నించండి")
    grec["count"] = int(grec.get("count", 0)) + 1
    DB_OTPS["_email_global"] = grec


def _email_otp_issue(addr: str, purpose: str) -> Dict[str, Any]:
    """Issue an 8-digit email code with 60s cooldown + 5/hour per address.
    Delivery failure rolls the record back (fail closed). Serialized so two
    concurrent issues cannot both pass the same cooldown check."""
    with _EMAIL_SEND_LOCK:
        return _email_otp_issue_locked(addr, purpose)


def _email_otp_issue_locked(addr: str, purpose: str) -> Dict[str, Any]:
    addr = (addr or "").strip().lower()
    if not addr or not _EMAIL_RE.fullmatch(addr):
        raise HTTPException(400, "📧 Email address సరిగా లేదు")
    _email_daily_allow()
    key = _EMAIL_KEY_PREFIX + addr
    now = datetime.utcnow()
    prev = DB_OTPS.get(key)
    rec_before = copy.deepcopy(prev) if prev else None
    sent_at = str((prev or {}).get("sent_at", ""))
    if sent_at:
        try:
            if (now - datetime.fromisoformat(sent_at)).total_seconds() < 60:
                raise HTTPException(429, "OTP already పంపించాం — 1 నిమిషం ఆగి మళ్లీ ప్రయత్నించండి")
        except HTTPException:
            raise
        except (TypeError, ValueError):
            pass
    hist = [t for t in ((prev or {}).get("history") or []) if isinstance(t, str)]
    cutoff = (now - timedelta(hours=1)).isoformat()
    hist = [t for t in hist if t > cutoff]
    if len(hist) >= 5:
        raise HTTPException(429, "చాలా సార్లు ప్రయత్నించారు — 1 గంట ఆగి మళ్లీ ప్రయత్నించండి")
    code = f"{secrets.randbelow(10 ** _EMAIL_CODE_LEN):0{_EMAIL_CODE_LEN}d}"
    DB_OTPS[key] = {
        "code_hash": _otp_digest(code),
        "expires": (now + timedelta(minutes=10)).isoformat(),
        "tries": 0,
        "sent_at": now.isoformat(),
        "purpose": purpose,
        "history": hist + [now.isoformat()],
        "channel": "email",
    }
    if not _persist_core_state():
        if rec_before:
            DB_OTPS[key] = rec_before
        else:
            DB_OTPS.pop(key, None)
        raise HTTPException(503, "OTP could not be saved safely. Please try again.")
    if purpose == "email_verify":
        text = email_channel.verify_email_text(code)
        subject = email_channel.APP_NAME + " - email verification"
    else:
        text = email_channel.otp_email_text(code)
        subject = email_channel.APP_NAME + " OTP"
    sent = email_channel.send_email(addr, subject, text)
    if not sent.get("ok"):
        # Fail closed: rollback the issued record so a retry is not blocked by
        # the cooldown of a code that never left the server.
        if rec_before:
            DB_OTPS[key] = rec_before
        else:
            DB_OTPS.pop(key, None)
        if not _persist_core_state():
            raise HTTPException(503, "Email service state could not be saved safely. Please try again.")
        raise HTTPException(503, "📧 Email ఇప్పుడు పంపలేకపోయాం — కొద్దిసేపు ఆగి మళ్లీ ప్రయత్నించండి")
    return {"ok": True, "channel": "email"}


def _email_otp_check(key: str, code: str, purpose: str) -> None:
    """Verify an email code (expiry, 5 tries, digest). Pops the record on success.
    Raises HTTPException on any failure; counter changes are persisted.
    Serialized: concurrent retries cannot both consume the same code."""
    with _EMAIL_VERIFY_LOCK:
        _email_otp_check_locked(key, code, purpose)


def _email_otp_check_locked(key: str, code: str, purpose: str) -> None:
    rec = DB_OTPS.get(key)
    if not rec or rec.get("purpose") != purpose:
        raise HTTPException(400, "ముందు email కి code పంపించండి")
    rec_before = copy.deepcopy(rec)
    try:
        if datetime.fromisoformat(rec["expires"]) < datetime.utcnow():
            DB_OTPS.pop(key, None)
            raise HTTPException(400, "Code expire అయ్యింది — మళ్లీ పంపించండి")
    except HTTPException:
        raise
    except (KeyError, TypeError, ValueError):
        DB_OTPS.pop(key, None)
        raise HTTPException(400, "Code invalid లేదా expire అయ్యింది — మళ్లీ పంపించండి")
    rec["tries"] = int(rec.get("tries", 0)) + 1
    if rec["tries"] > 5:
        DB_OTPS.pop(key, None)
        if not _persist_core_state():
            DB_OTPS[key] = rec_before
            raise HTTPException(503, "OTP lock state could not be saved safely. Please try again.")
        raise HTTPException(429, "చాలా సార్లు ప్రయత్నించారు — కొత్త code తీసుకోండి")
    expected = str(rec.get("code_hash", ""))
    if not expected or not hmac.compare_digest(_otp_digest(code), expected):
        if not _persist_core_state():
            DB_OTPS[key] = rec_before
            raise HTTPException(503, "OTP attempt could not be saved safely. Please try again.")
        raise HTTPException(400, "❌ Code తప్పు లేదా invalid — మళ్లీ ప్రయత్నించండి")
    DB_OTPS.pop(key, None)


def _email_user(addr: str) -> Optional[Dict[str, Any]]:
    """Find the user whose VERIFIED email matches (recovery/binding only)."""
    addr = (addr or "").strip().lower()
    if not addr:
        return None
    matches = [u for u in DB_USERS
               if str(u.get("email", "")).strip().lower() == addr
               and u.get("email_verified")]
    if len(matches) > 1:
        # Ambiguous recovery target — refuse rather than reset the wrong account.
        abuse_log("email_ambiguous", addr.split("@")[0][:3])
        return None
    return matches[0] if matches else None


@app.post("/api/auth/send-verify-email")
def send_verify_email(payload: dict, request: Request):
    """(Re)send the email verification code. Fresh password re-auth REQUIRED —
    email binding must never ride on a session alone (session-forgery guard)."""
    ip = client_ip(request)  # F2: honor TRUSTED_PROXY_CIDRS; bare client.host buckets all users behind Caddy
    _email_ip_guard(ip)
    d = payload or {}
    tsap_id = str(d.get("tsap_id", "")).strip().upper()
    password = str(d.get("password", ""))
    u = next((x for x in DB_USERS if str(x.get("tsap_id", "")).upper() == tsap_id), None)
    if not u:
        raise HTTPException(404, "ఈ ID తో account లేదు")
    if not _check_password_blocking(password, str(u.get("password_hash") or "")):
        raise HTTPException(401, "❌ Password సరిగా లేదు")
    addr = str(u.get("email", "")).strip().lower()
    if not addr:
        raise HTTPException(400, "ఈ account కి email లేదు")
    if u.get("email_verified"):
        return {"success": True, "already_verified": True,
                "message_telugu": "✅ ఈ email already verify అయ్యింది"}
    _email_otp_issue(addr, "email_verify")
    return {"success": True, "sent": True,
            "message_telugu": "📧 మీ email కి verification code పంపించాం (10 min valid)"}


@app.post("/api/auth/add-email")
def add_email(payload: dict, request: Request):
    """Attach an email to a member who has none (phone-only registration), then send the
    verification code. Finish with /api/auth/verify-email (unchanged).

    Same guard as send-verify-email: fresh password re-auth is REQUIRED, never a session
    alone. Scope is deliberately narrow: only an account with NO email on file can add one
    here. Replacing an existing email changes the recovery channel and stays a support
    action. Until the code is verified the email is stored unverified, so it never grants
    email login or password recovery (_email_user needs email_verified)."""
    ip = client_ip(request)
    _email_ip_guard(ip)
    d = payload or {}
    tsap_id = str(d.get("tsap_id", "")).strip().upper()
    password = str(d.get("password", ""))
    addr = str(d.get("email", "")).strip().lower()
    u = next((x for x in DB_USERS if str(x.get("tsap_id", "")).upper() == tsap_id), None)
    if not u:
        raise HTTPException(404, "ఈ ID తో account లేదు")
    if not _check_password_blocking(password, str(u.get("password_hash") or "")):
        raise HTTPException(401, "❌ Password సరిగా లేదు")
    if str(u.get("email", "")).strip():
        raise HTTPException(409, "ఈ account కి ఇప్పటికే email ఉంది — మార్చడానికి support కి చెప్పండి")
    if not addr or len(addr) > 254 or not _EMAIL_RE.fullmatch(addr):
        raise HTTPException(400, "📧 Email address సరిగా లేదు — మళ్లీ చూసుకోండి")
    clash = next((x for x in DB_USERS if x is not u
                  and str(x.get("email", "")).strip().lower() == addr
                  and x.get("email_verified")), None)
    if clash:
        raise HTTPException(409, "ఈ email already మరో account తో verify అయ్యింది — మరో email వాడండి")
    # Serialized: the empty-email check, the code send and the bind are one step per request, so two
    # add-email calls cannot interleave. Send FIRST, bind AFTER: a failed send or save never leaves
    # the new email on the record (durably or in memory), and on a failed bind only the two fields
    # this endpoint owns are restored, never a whole-record snapshot that could revert concurrent edits.
    with _ADD_EMAIL_LOCK:
        if str(u.get("email", "")).strip():
            raise HTTPException(409, "ఈ account కి ఇప్పటికే email ఉంది — మార్చడానికి support కి చెప్పండి")
        key = _EMAIL_KEY_PREFIX + addr
        otp_before = copy.deepcopy(DB_OTPS.get(key))
        had_email, had_verified = ("email" in u), ("email_verified" in u)
        prev_email, prev_verified = u.get("email"), u.get("email_verified")
        _email_otp_issue(addr, "email_verify")  # persists only the code; raises (and rolls its own record back) on failure
        u["email"] = addr
        u["email_verified"] = False
        if not _persist_core_state():
            if had_email:
                u["email"] = prev_email
            else:
                u.pop("email", None)
            if had_verified:
                u["email_verified"] = prev_verified
            else:
                u.pop("email_verified", None)
            if otp_before is None:
                DB_OTPS.pop(key, None)
            else:
                DB_OTPS[key] = otp_before
            _persist_core_state()
            raise HTTPException(503, "Email could not be saved safely. Please try again.")
    return {"success": True, "sent": True,
            "message_telugu": "📧 మీ email కి verification code పంపించాం (10 min valid)"}


@app.post("/api/auth/verify-email")
def verify_email(payload: dict, request: Request):
    """Mark the account email verified with the emailed 8-digit code."""
    ip = client_ip(request)  # F2: honor TRUSTED_PROXY_CIDRS; bare client.host buckets all users behind Caddy
    _email_ip_guard(ip)
    d = payload or {}
    tsap_id = str(d.get("tsap_id", "")).strip().upper()
    code = str(d.get("code", "")).strip()
    if not re.fullmatch(r"\d{8}", code):
        raise HTTPException(400, "Enter the eight-digit code")
    u = next((x for x in DB_USERS if str(x.get("tsap_id", "")).upper() == tsap_id), None)
    if not u:
        raise HTTPException(404, "ఈ ID తో account లేదు")
    addr = str(u.get("email", "")).strip().lower()
    if not addr:
        raise HTTPException(400, "ఈ account కి email లేదు")
    if u.get("email_verified"):
        return {"success": True, "already_verified": True,
                "message_telugu": "✅ ఈ email already verify అయ్యింది"}
    key = _EMAIL_KEY_PREFIX + addr
    clash = next((x for x in DB_USERS if x is not u
                  and str(x.get("email", "")).strip().lower() == addr
                  and x.get("email_verified")), None)
    if clash:
        # Never let one verified email bind to two accounts (recovery ambiguity).
        raise HTTPException(409, "ఈ email already మరో account కి verified — support కి చెప్పండి")
    user_before = copy.deepcopy(u)
    _email_otp_check(key, code, "email_verify")
    u["email_verified"] = True
    if not _persist_core_state():
        u.clear()
        u.update(user_before)
        raise HTTPException(503, "Verification could not be saved safely. Please request a new code.")
    return {"success": True, "email_verified": True,
            "message_telugu": "✅ Email verify అయ్యింది — password మర్చిపోయినా ఇప్పుడు email tho reset cheyyavachu 🔑"}


@app.post("/api/auth/forgot-email")
def forgot_email(payload: dict, request: Request):
    """Start password recovery via a VERIFIED email. Always a generic response —
    never reveals whether the email belongs to an account."""
    ip = client_ip(request)  # F2: honor TRUSTED_PROXY_CIDRS; bare client.host buckets all users behind Caddy
    _email_ip_guard(ip)
    d = payload or {}
    addr = str(d.get("email", "")).strip().lower()
    if not addr or not _EMAIL_RE.fullmatch(addr):
        raise HTTPException(400, "📧 Email address సరిగా లేదు")
    u = _email_user(addr)
    if u:
        _email_otp_issue(addr, "reset_email")
    return {"success": True,
            "message_telugu": "రికవరీ రిక్వెస్ట్ స్వీకరించాం. అర్హత ఉన్న వెరిఫై చేసిన ఖాతా ఉంటే ఈమెయిల్ కోడ్ కోసం ఇన్‌బాక్స్ చూడండి (10 min valid).",
            "message_en": "Recovery requested. If this email belongs to an eligible verified account, check your inbox for a code (valid for 10 minutes)."}


@app.post("/api/auth/reset-email")
def reset_email(payload: dict, response: Response, request: Request):
    """Complete password recovery via verified email. Mirrors the phone OTP reset:
    fresh hash, every prior token revoked, new session issued."""
    ip = client_ip(request)  # F2: honor TRUSTED_PROXY_CIDRS; bare client.host buckets all users behind Caddy
    _email_ip_guard(ip)
    d = payload or {}
    addr = str(d.get("email", "")).strip().lower()
    code = str(d.get("code", "")).strip()
    new_pw = str(d.get("new_password", ""))
    if not re.fullmatch(r"\d{8}", code):
        raise HTTPException(400, "Enter the eight-digit code")
    _pw_err = _password_policy_error(new_pw)
    if _pw_err:
        raise HTTPException(400, _pw_err)
    u = _email_user(addr)
    if not u:
        # Generic: account existence must not leak through a different error.
        raise HTTPException(400, "❌ Code తప్పు లేదా invalid — మళ్లీ ప్రయత్నించండి")
    key = _EMAIL_KEY_PREFIX + addr
    user_before = copy.deepcopy(u)
    _email_otp_check(key, code, "reset_email")
    u["password_hash"] = _hash_password_blocking(new_pw)
    # A password reset is a security event — every token issued before this
    # moment stops working immediately; the fresh token below is signed after
    # the bump so it carries the new version.
    revoke_all_tokens(u["tsap_id"])
    if not _persist_core_state():
        u.clear()
        u.update(user_before)
        raise HTTPException(503, "Password reset could not be saved safely. Please request a new code.")
    auth_token = sign_token(u["tsap_id"])
    _set_member_session_cookie(response, auth_token)
    return {"success": True, "tsap_id": u["tsap_id"],
            "auth_token": _browser_auth_token(auth_token),
            "message_telugu": "✅ Password మారింది — పాత sessions అన్నీ logout అయ్యాయి 🔑"}


_OTP_HASH_KEY = os.getenv("TSAP_AUTH_SECRET", "").encode("utf-8") or secrets.token_bytes(32)


def _otp_digest(code: str) -> str:
    return hmac.new(_OTP_HASH_KEY, str(code).encode("utf-8"), hashlib.sha256).hexdigest()


@app.post("/api/otp/send")
def otp_send(payload: dict):
    if _is_production_environment() and not AUTH_POLICY.capabilities(os.environ)["phone_otp"]:
        raise HTTPException(503, "Phone OTP is unavailable. Use your phone number and password, or recover with a previously verified email.")
    # Serialize the cooldown/history reservation and delivery result per phone;
    # two concurrent resends must not both pass the same 60-second check.
    with _OTP_SEND_LOCK:
        return _otp_send_locked(payload)


def _otp_send_locked(payload: dict):
    """Send a short-lived login/reset OTP through a configured delivery channel."""
    d = payload or {}
    phone = req_phone(d.get("phone", ""))
    purpose = str(d.get("purpose", "login")).strip().lower()
    if purpose not in {"login", "reset"}:
        raise HTTPException(400, "Unsupported OTP purpose")

    now = datetime.utcnow()
    previous = DB_OTPS.get(phone) or {}
    if previous.get("sent_at"):
        try:
            age = (now - datetime.fromisoformat(previous["sent_at"])).total_seconds()
            if age < 60:
                retry_after = max(1, int(60 - age))
                return JSONResponse(status_code=429, content={
                    "success": False,
                    "retry_after": retry_after,
                    "message_telugu": f"{retry_after} sec తర్వాత మళ్లీ ప్రయత్నించండి",
                })
        except (TypeError, ValueError):
            pass

    cutoff = (now - timedelta(hours=1)).isoformat()
    history = [stamp for stamp in previous.get("history", [])
               if isinstance(stamp, str) and stamp > cutoff]
    if len(history) >= 5:
        abuse_log("otp_hour_limit", phone[-4:])
        return JSONResponse(status_code=429, content={
            "success": False,
            "message_telugu": "⚠️ గంటలో 5 OTP పరిమితి చేరుకుంది; తర్వాత మళ్లీ ప్రయత్నించండి",
        })

    code = str(secrets.randbelow(9000) + 1000)
    sent_at = now.isoformat()
    DB_OTPS[phone] = {
        "code_hash": _otp_digest(code),
        "expires": (now + timedelta(minutes=10)).isoformat(),
        "tries": 0,
        "sent_at": sent_at,
        "purpose": purpose,
        "history": (history + [sent_at])[-10:],
    }

    delivery = otp_channel_send(phone, code, DB_USERS)
    if not isinstance(delivery, dict) or not delivery.get("ok"):
        DB_OTPS.pop(phone, None)
        raise HTTPException(503, "OTP delivery is temporarily unavailable; please try again later")

    DB_OTPS[phone]["channel"] = str(delivery.get("channel", "configured"))[:40]
    # Do not return 200 for an OTP that would disappear on restart.  The code
    # itself is stored as a digest, and the delivery response never includes it.
    if not _persist_core_state():
        DB_OTPS.pop(phone, None)
        raise HTTPException(503, "OTP could not be saved safely. Please try again.")
    return {
        "success": True,
        "phone": f"XXXXXX{phone[-4:]}",
        "expires_in_min": 10,
        "channel": DB_OTPS[phone]["channel"],
        "purpose": purpose,
        "message_telugu": f"📱 OTP పంపించాం (+91 XXXXXX{phone[-4:]}). 10 నిమిషాల్లో నమోదు చేయండి.",
    }


@app.post("/api/otp/verify")
def otp_verify(payload: dict, response: Response = None):
    d = payload or {}
    phone = req_phone(d.get("phone", ""))
    code = str(d.get("code", "")).strip()
    if not re.fullmatch(r"\d{4}", code):
        raise HTTPException(400, "Enter the four-digit OTP")

    # Lookup, attempt counting, digest comparison, and consume are one atomic
    # operation. Concurrent retries cannot all reuse the same login code.
    with _OTP_VERIFY_LOCK:
        rec = DB_OTPS.get(phone)
        if not rec or rec.get("purpose") != "login":
            raise HTTPException(400, "Request a login OTP first")
        try:
            if datetime.fromisoformat(rec["expires"]) < datetime.utcnow():
                DB_OTPS.pop(phone, None)
                raise HTTPException(400, "OTP expire అయ్యింది — మళ్లీ పంపండి")
        except HTTPException:
            raise
        except (KeyError, TypeError, ValueError):
            DB_OTPS.pop(phone, None)
            raise HTTPException(400, "OTP invalid లేదా expire అయ్యింది — మళ్లీ పంపండి")

        previous_otp = copy.deepcopy(rec)
        rec["tries"] = int(rec.get("tries", 0)) + 1
        if rec["tries"] > 5:
            DB_OTPS.pop(phone, None)
            if not _persist_core_state():
                DB_OTPS[phone] = previous_otp
                raise HTTPException(503, "OTP lock state could not be saved safely. Please try again.")
            abuse_log("otp_locked", phone[-4:])
            abuse_count("otp_locked")
            raise HTTPException(429, "చాలా సార్లు ప్రయత్నించారు — కొత్త OTP తీసుకోండి")

        expected = str(rec.get("code_hash", ""))
        valid = bool(expected) and hmac.compare_digest(_otp_digest(code), expected)
        if not valid:
            if not _persist_core_state():
                DB_OTPS[phone] = previous_otp
                raise HTTPException(503, "OTP attempt could not be saved safely. Please try again.")
            return JSONResponse(status_code=400, content={
                "success": False,
                "error": "invalid_otp",
                "message_telugu": "❌ OTP తప్పు లేదా invalid — సరైన OTP నమోదు చేయండి",
                "tries_left": max(0, 5 - rec["tries"]),
            })

        was_verified = phone in VERIFIED_PHONES
        previous_verified_at = VERIFIED_PHONE_AT.get(phone)
        u = next((x for x in DB_USERS if x.get("phone") == phone), None)
        previous_phone_verified = u.get("phone_verified") if u else None

        VERIFIED_PHONES.add(phone)
        VERIFIED_PHONE_AT[phone] = int(time.time())
        DB_OTPS.pop(phone, None)
        if u:
            u["phone_verified"] = True

        # Phone verification is an authentication state transition, not a
        # best-effort analytics write.  Persist it before issuing the token and
        # restore every in-memory mutation if storage is unavailable.
        if not _persist_core_state():
            if previous_otp:
                DB_OTPS[phone] = previous_otp
            else:
                DB_OTPS.pop(phone, None)
            if not was_verified:
                VERIFIED_PHONES.discard(phone)
            if previous_verified_at is None:
                VERIFIED_PHONE_AT.pop(phone, None)
            else:
                VERIFIED_PHONE_AT[phone] = previous_verified_at
            if u:
                if previous_phone_verified is None:
                    u.pop("phone_verified", None)
                else:
                    u["phone_verified"] = previous_phone_verified
            raise HTTPException(503, "Phone verification could not be saved safely. Please try again.")

        tsap_id = (u or {}).get("tsap_id", "")
        auth_token = sign_token(tsap_id) if tsap_id else ""
        _set_member_session_cookie(response, auth_token)
        return {
            "success": True,
            "phone_verified": True,
            "tsap_id": tsap_id,
            "auth_token": _browser_auth_token(auth_token),
            "has_account": bool(u),
            "profile": safe_user(u) if u else None,
            "quality": profile_completeness(u) if u else None,
            "message_telugu": ("✅ Number verify అయ్యింది"
                               if u else "✅ Number verify అయ్యింది — ఇప్పుడు register చేయండి"),
        }


# ---------------------------------------------------------------------------
# PUBLIC PROFILE WINDOW - gated, consent-only.
#
# A logged-out visitor may see a profile only when the record is BOTH approved
# and carries the member's own public_preview_consent flag. The flag is a
# nullable boolean on the member record, absent or false on every existing row,
# so nothing can appear until someone sets it true for that member.
#
# The endpoint is off unless PUBLIC_WINDOW_ENABLED is on. With the flag off it
# answers an empty list and no profile field is computed at all.
# ---------------------------------------------------------------------------
PUBLIC_WINDOW_LIMIT_MAX = 12


def _public_window_enabled() -> bool:
    return os.getenv("PUBLIC_WINDOW_ENABLED", "").strip().lower() in {"1", "true", "yes", "on"}


def _public_window_row(record: Dict[str, Any]) -> Dict[str, Any]:
    """The allow-list for the window. It is _public_teaser's fixed field set.

    Every field here is already served to a signed-out caller by /api/search on
    this same server: profile_for, gender, age, marital_status, district, state,
    has_photo and the selfie/id review flags. Nothing else may be added without a
    member consent that names the field, and _public_teaser is the one place that
    decides it.
    """
    return _public_teaser(record)


@app.get("/api/public/window")
def public_window(limit: int = 8):
    """Real approved profiles a signed-out visitor may see, consent first."""
    if not _public_window_enabled():
        return {"success": True, "enabled": False, "count": 0, "profiles": [],
                "total_eligible": 0,
                "note": "The public window is switched off on this server."}
    cap = max(1, min(int(limit or 8), PUBLIC_WINDOW_LIMIT_MAX))
    # Approval is not consent. Both must hold, and the consent value must be the
    # boolean true itself - a missing key, null, 0 or "true" all fail closed.
    eligible = [u for u in DB_USERS
                if _is_approved_profile(u) and u.get("public_preview_consent") is True]
    rows = [_public_window_row(u) for u in eligible[:cap]]
    return {"success": True, "enabled": True, "count": len(rows), "profiles": rows,
            "total_eligible": len(eligible),
            "note": "Age, marital status and district are public; contact, name, community and photo stay members-only."}


# ---------------------------------------------------------------------------
# MEMBER CONSENT - the member sets and clears the window flag themselves.
#
# The only writer is the profile owner's own authenticated request. No operator
# route, migration or fixture sets it on a real record, and there is no bulk path.
# ---------------------------------------------------------------------------
PUBLIC_PREVIEW_SHOWN = ["age", "gender", "marital_status", "district", "state",
                        "review_badges", "whether_a_photo_exists"]
PUBLIC_PREVIEW_HIDDEN = ["full_name", "community", "education", "occupation", "salary",
                         "photo", "phone", "email", "any_contact_or_message"]


def _public_preview_state(user: Dict[str, Any]) -> Dict[str, Any]:
    consent = user.get("public_preview_consent") is True
    approved = _is_approved_profile(user)
    return {
        "success": True,
        "consent": consent,
        "approved": approved,
        "visible_now": bool(consent and approved),
        "shown_fields": PUBLIC_PREVIEW_SHOWN,
        "hidden_fields": PUBLIC_PREVIEW_HIDDEN,
        "note": "On: a visitor who is not signed in can see the shown fields. Off: the profile leaves that window on the next request.",
    }


@app.get("/api/me/{tsap_id}/public-preview-consent")
def get_public_preview_consent(tsap_id: str, request: Request = None):
    """The owner's current choice and what it does and does not show."""
    require_owner(request, tsap_id)
    user = _user_or_404(tsap_id)
    return _public_preview_state(user)


def _record_consent_reconciliation(actor_id: str, action: str, exc: Exception) -> None:
    """A withdrawal we honoured but could not audit.

    Turning the preview off is a request to stop being exposed, so the hide stands
    whether or not the ledger can be written. This line is the record of the gap:
    the member id, the action, the time and the reason, so the missing entry can be
    reconciled later. It is a log line on purpose; when the ledger moves to its own
    store this becomes a real retry.
    """
    try:
        print("[CONSENT-RECONCILE] withdrawal honoured without a ledger entry "
              f"actor={actor_id} action={action} at={datetime.utcnow().isoformat()} "
              f"reason={type(exc).__name__}: {str(exc)[:120]}")
    except Exception:
        pass


@app.post("/api/me/{tsap_id}/public-preview-consent")
def set_public_preview_consent(tsap_id: str, payload: dict = Body(default={}), request: Request = None):
    """Record the member's own decision. Explicit true or false only.

    The two directions do not carry the same harm, so they are not symmetric.

    ON is an act of exposure: the ledger entry is written first, and a consent that
    cannot be recorded is never stored and never acted on. A member who gets an
    error and retries has lost nothing; a member who got a silent success with an
    empty audit trail would have been failed invisibly.

    OFF is a request to stop being exposed: the flag is stored first so the profile
    leaves the window on the next request whatever the ledger does, and a ledger
    failure is recorded as a reconciliation line instead of being shown to the
    member as a failed change. Keeping someone visible because an audit write failed
    is the one outcome a privacy control must never produce.
    """
    require_owner(request, tsap_id)
    user = _user_or_404(tsap_id)
    consent = req_bool_strict((payload or {}).get("consent"), "consent")
    had_key = "public_preview_consent" in user
    before = user.get("public_preview_consent")
    action = "public_preview_" + ("on" if consent else "off")
    actor = str(user.get("tsap_id") or tsap_id)

    def _restore_previous_choice() -> None:
        if had_key:
            user["public_preview_consent"] = before
        else:
            user.pop("public_preview_consent", None)

    if consent:
        try:
            log_consent(action, actor, "", note="member set public preview consent")
        except Exception:
            raise HTTPException(503, "Your choice was not saved, because it could not be recorded. Please try again.")
        user["public_preview_consent"] = True
        if not _persist_core_state():
            _restore_previous_choice()
            raise HTTPException(503, "Your choice could not be saved safely. Please try again.")
        return _public_preview_state(user)

    user["public_preview_consent"] = False
    if not _persist_core_state():
        _restore_previous_choice()
        raise HTTPException(503, "Your choice could not be saved safely. Please try again.")
    try:
        log_consent(action, actor, "", note="member set public preview consent")
    except Exception as exc:
        _record_consent_reconciliation(actor, action, exc)
    return _public_preview_state(user)


def _notification_state(user: Dict) -> Dict:
    """The member's own answer to "may we send you match messages", from the gate itself.

    digest_engine.is_opted_out is the single authority: it reads user["digest_opt_out"],
    the notifications sub-flags and consent-ledger rows. The control must not keep its
    own opinion, so it reports whatever that gate would decide right now.
    """
    opted_out = bool(digest_engine.is_opted_out(user))
    return {"success": True, "marketing_messages": (not opted_out), "opted_out": opted_out}


@app.get("/api/me/{tsap_id}/notifications")
def get_notification_prefs(tsap_id: str, request: Request = None):
    require_owner(request, tsap_id)
    return _notification_state(_user_or_404(tsap_id))


@app.post("/api/me/{tsap_id}/notifications")
def set_notification_prefs(tsap_id: str, payload: dict = Body(default={}), request: Request = None):
    """Member-facing switch for the match messages the digest engine sends.

    The gate already honours user["digest_opt_out"]; this route writes the flag that
    gate reads and records the decision in the consent ledger. The two directions are
    not symmetric, for the same reason as public preview consent: OFF is a request to
    stop being messaged, so the flag is stored first and a ledger failure becomes a
    reconciliation line rather than an error shown to the member.
    """
    require_owner(request, tsap_id)
    user = _user_or_404(tsap_id)
    wanted = req_bool_strict((payload or {}).get("marketing_messages"), "marketing_messages")
    had_key = "digest_opt_out" in user
    before = user.get("digest_opt_out")
    user["digest_opt_out"] = (not wanted)
    action = "digest_opt_in" if wanted else "digest_opt_out"
    actor = str(user.get("tsap_id") or tsap_id)
    if not _persist_core_state():
        if had_key:
            user["digest_opt_out"] = before
        else:
            user.pop("digest_opt_out", None)
        raise HTTPException(503, "Your choice could not be saved safely. Please try again.")
    try:
        log_consent(action, actor, "", note="member set marketing message preference")
    except Exception as exc:
        _record_consent_reconciliation(actor, action, exc)
    return _notification_state(user)


def _public_member_counts_allowed() -> bool:
    """Whether a signed-out caller may see real member rows and counts of members.

    Off by default. The teaser strip and the facet counts are a reason to register, but
    a total plus a shuffled sample of real profiles is also an enumeration route:
    repeated calls collect the whole set, and with a small member base a caste-and-
    district count of one describes an individual. PUBLIC_MEMBER_COUNTS=on restores
    the previous behaviour once the owner has decided what a logged-out visitor may
    see; until then an anonymous caller gets the envelope and no data.
    """
    return os.environ.get("PUBLIC_MEMBER_COUNTS", "").strip().lower() in ("1", "true", "on")


def _caller_signed_in(request) -> bool:
    """True when the request carries a real member token; never trusts a query id."""
    try:
        return bool(token_from_request(request)) if request is not None else False
    except Exception:
        return False


@app.get("/api/home/teasers")
def home_teasers(limit: int = 8, request: Request = None):
    """Public window onto real approved profiles — teaser fields only, never a name.

    This route used to return safe_user(), which carries the member's name, community,
    education, occupation, salary and a masked phone to any anonymous caller.
    """
    if not _public_member_counts_allowed() and not _caller_signed_in(request):
        return {"success": True, "count": 0, "total_approved": 0, "teasers": [],
                "signin_required": True,
                "cta_telugu": "🔒 పూర్తి వివరాలు, సంప్రదింపు కోసం ఉచితంగా రిజిస్టర్ చేసుకోండి."}
    pool = [u for u in DB_USERS if _is_approved_profile(u)]
    total_approved = len(pool)
    random.shuffle(pool)
    cap = max(1, min(int(limit or 8), 12))
    rows = [_public_teaser(u) for u in pool[:cap]]
    return {"success": True, "count": len(rows), "total_approved": total_approved,
            "teasers": rows,
            "cta_telugu": "🔒 పూర్తి వివరాలు, సంప్రదింపు కోసం ఉచితంగా రిజిస్టర్ చేసుకోండి."}


@app.get("/api/search")
def advanced_search(
    gender: Optional[str] = None, caste: Optional[str] = None, sub_caste: Optional[str] = None,
    district: Optional[str] = None, state: Optional[str] = None, job: Optional[str] = None,
    education: Optional[str] = None,
    age_min: int = 18, age_max: int = 60, salary_min: int = 0,
    marital_status: Optional[str] = None, children: Optional[str] = None,
    second_marriage: bool = False,
    verified_only: bool = False, photo_only: bool = False,
    religion: Optional[str] = None, mother_tongue: Optional[str] = None,
    country: Optional[str] = None, city: Optional[str] = None,
    verification_level: Optional[str] = None, q: Optional[str] = None,
    sort: str = "new", viewer_id: Optional[str] = None, limit: int = 30, offset: int = 0,
    nri_only: bool = False, profession_first: bool = False,
    salary_max: int = 0, height_min: str = "", height_max: str = "", dosham: Optional[str] = None,
    star: Optional[str] = None, rasi: Optional[str] = None, min_completeness: int = 0, exclude_viewed: bool = False,
    exclude_interested: bool = False, with_facets: bool = False,
    family_type: Optional[str] = None, diet: Optional[str] = None, skip_same_gothram: bool = False,
    request: Request = None,
):
    """
    🔎 Advanced filters — caste / district / age range / salary / job / verified / photo / search text.
    Frontend /matches page idi use chestundi; an approved-member-empty result stays empty (no demo fallback).
    """
    _list_viewer = _member_viewer(request)
    _search_limited = _search_rate_limit(request, _list_viewer is not None)
    if _search_limited:
        return too_many(_search_limited)
    # WAVE 9 - clamp + sanitize (mundu limit=-1 -> 75 rows; age_min>age_max silently 0 results)
    limit = clamp_int(limit, "limit", 1, 100, 30)
    offset = clamp_int(offset, "offset", 0, 100000, 0)
    for _b in (verified_only, photo_only, exclude_viewed, exclude_interested, with_facets):
        pass  # bool params — FastAPI coerce chestundi
    age_min = clamp_int(age_min, "age_min", 18, 70, 18)
    age_max = clamp_int(age_max, "age_max", 18, 70, 60)
    if age_min > age_max:
        validation_error("age_min", "⚠️ age_min < age_max ఉండాలి (age range tappu)")
    salary_min = clamp_int(salary_min, "salary_min", 0, 100_000_000, 0)
    legacy_porutham_sort_ignored = sort == "porutham"
    if legacy_porutham_sort_ignored:
        sort = "new"
    # Compatibility score (score-v1). This is the route the matches page actually
    # loads, so this is where ranking by the score has to live. Off unless the
    # operator sets the flag; a caller asking for an order this deployment cannot
    # produce is told so in the response rather than quietly given another one,
    # which is the same lie as a filter that removes nobody.
    import match_score as _MS
    score_requested = sort == "score" and _MS.score_enabled()
    score_sort_ignored = sort == "score" and not _MS.score_enabled()
    if score_sort_ignored:
        sort = "new"
    if sort not in ("new", "age", "boosted", "score"):
        validation_error("sort", "⚠️ sort కి valid values: new | age | boosted | score")
    q = clean(q, 60, "q") if q else None
    for _f in (gender, caste, sub_caste, district, state, job, education, marital_status, children, religion, dosham, star, rasi, family_type, diet, mother_tongue, country, city, verification_level):
        if _f and len(str(_f)) > 500:
            validation_error("filter", "⚠️ Filter value చాలా పెద్దది (500 chars max)")
    if min_completeness:
        min_completeness = req_int(min_completeness, "min_completeness", 0, 100, default=0)

    # Never trust a caller-supplied profile ID as viewer identity.
    identity = token_from_request(request) if request else None
    viewer_id = str(identity.get("tsap_id", "")).strip().upper() if identity else ""

    items = [u for u in DB_USERS if _is_approved_profile(u)]
    if viewer_id:
        items = [u for u in items if not safety.is_blocked(viewer_id, u.get("tsap_id", ""), DB_BLOCKS)]
    else:
        items = [u for u in items if not u.get("is_banned")]
    if gender:
        _g = {"male": "groom", "female": "bride"}.get(gender.lower(), gender.lower())  # WAVE 29: male/female alias
        items = [u for u in items if str(u.get("gender", "")).lower() == _g]
    if caste:
        c_list = [c.strip().lower() for c in str(caste).split(",") if c.strip()]
        if c_list:
            # Cluster match, not substring: a hub asks for its display label, and
            # "Brahmin" must not count "Viswabrahmin". See caste_matches.
            items = [u for u in items if caste_matches((u.get("caste", ""), u.get("sub_caste", "")), c_list)]
    if sub_caste:
        sc_list = [sc.strip().lower() for sc in str(sub_caste).split(",") if sc.strip()]
        if sc_list:
            items = [u for u in items if any(sc in str(u.get("sub_caste", "")).lower() for sc in sc_list)]
    if district:
        d_list = [d.strip().lower() for d in str(district).split(",") if d.strip()]
        if d_list:
            items = [u for u in items if any(d in str(u.get("district", "")).lower() or d in str(u.get("current_city", "")).lower() for d in d_list)]
    if state:
        s_list = [s.strip().upper() for s in str(state).split(",") if s.strip()]
        if s_list:
            items = [u for u in items if any(s == str(u.get("state", "")).upper() for s in s_list)]
    if job:
        j_list = [j.strip().lower() for j in str(job).split(",") if j.strip()]
        if j_list:
            items = [u for u in items if any(
                j in str(u.get("job", "")).lower() or
                j in str(u.get("work_type", "")).lower() or
                (("housewife" in j or "homemaker" in j or "గృహిణి" in j or "not working" in j) and
                 (not str(u.get("job", "")).strip() or any(hk in str(u.get("job", "")).lower() for hk in ["housewife", "homemaker", "not working", "student", "గృహిణి", "none", "no job"])))
                for j in j_list
            )]
    if education:
        e_list = [e.strip().lower() for e in str(education).split(",") if e.strip()]
        if e_list:
            items = [u for u in items if any(e in str(u.get("education", "")).lower() for e in e_list)]
    # 💍 First/second marriage labels are normalized through one alias-aware policy.
    _marital_raw = str(marital_status or "").lower()
    _second_marriage_filter = second_marriage or any(
        marker in _marital_raw for marker in ("second_marriage", "second marriage", "remarriage", "punarvivaham", "punar vivaham")
    )
    if _second_marriage_filter:
        items = [u for u in items
                 if str(u.get("marital_status", "")).strip()
                 and not is_never_married_status(u.get("marital_status"))]
    elif marital_status:
        m_list = [m.strip().lower() for m in str(marital_status).split(",") if m.strip()]

        def _matches_marital_filter(profile_status, selected):
            actual = str(profile_status or "").strip().lower()
            if is_never_married_status(selected):
                return is_never_married_status(actual)
            if is_never_married_status(actual):
                return False
            if selected in ("divorced", "vidakuulu"):
                return any(k in actual for k in ("divorc", "vidak", "విడాకు"))
            if selected in ("widow", "widower", "widowed", "vidhava", "vidhurudu"):
                return any(k in actual for k in ("widow", "vidh", "వితంతు", "విధురు"))
            if selected in ("awaiting divorce", "separated"):
                return any(k in actual for k in ("awaiting", "separat", "విడాకుల", "నిరీక్షణ"))
            return bool(selected and selected in actual)

        if m_list:
            items = [u for u in items
                     if any(_matches_marital_filter(u.get("marital_status"), selected) for selected in m_list)]
    selected_marital_values = [value.strip() for value in str(marital_status or "").split(",") if value.strip()]
    children_filter_ignored = bool(selected_marital_values) and all(
        is_never_married_status(value) for value in selected_marital_values
    )
    if children and not children_filter_ignored:
        c_str = str(children).strip().lower()

        def _children_count(value):
            raw = str(value or "").strip().lower()
            if raw in ("none", "no", "no children", "0", "పిల్లలు లేరు"):
                return 0
            match = re.search(r"\d+", raw)
            return int(match.group()) if match else None

        def _has_children_match(profile, predicate):
            # Old rows may contain stale counts. First-marriage profiles never
            # participate in child-count searches, regardless of legacy values.
            return (not is_never_married_status(profile.get("marital_status"))
                    and predicate(_children_count(profile.get("children"))))

        if c_str in ("none", "no", "no children", "0", "పిల్లలు లేరు"):
            items = [u for u in items if _has_children_match(u, lambda count: count == 0)]
        elif c_str in ("with_children", "has_children", "yes", "పిల్లలు ఉన్నారు"):
            items = [u for u in items if _has_children_match(u, lambda count: (count or 0) > 0)]
        elif c_str.endswith("+") and c_str[:-1].isdigit():
            minimum = int(c_str[:-1])
            items = [u for u in items if _has_children_match(u, lambda count: count is not None and count >= minimum)]
        elif c_str.isdigit():
            target_count = int(c_str)
            items = [u for u in items if _has_children_match(u, lambda count: count == target_count)]
        else:
            items = [u for u in items if _has_children_match(
                u, lambda count: c_str in str(u.get("children", "")).lower())]
    if religion:
        religion_terms = [term.strip().casefold() for term in str(religion).split(",") if term.strip()]
        if religion_terms:
            items = [u for u in items if str(u.get("religion", "")).strip().casefold() in religion_terms]
    if mother_tongue:
        mt_terms = [term.strip().casefold() for term in str(mother_tongue).split(",") if term.strip()]
        if mt_terms:
            items = [u for u in items if any(t in str(u.get("mother_tongue", "")).strip().casefold() for t in mt_terms)]
    if country:
        c_terms = [term.strip().casefold() for term in str(country).split(",") if term.strip()]
        if c_terms:
            items = [u for u in items if any(
                t in str(u.get("country", "")).strip().casefold()
                or t in str(u.get("work_location", "")).strip().casefold()
                for t in c_terms
            )]
    if city:
        city_terms = [term.strip().casefold() for term in str(city).split(",") if term.strip()]
        if city_terms:
            items = [u for u in items if any(
                t in str(u.get("current_city", "")).strip().casefold()
                or t in str(u.get("work_location", "")).strip().casefold()
                or t in str(u.get("district", "")).strip().casefold()
                for t in city_terms
            )]
    if family_type:
        ft_terms = [term.strip().casefold() for term in str(family_type).split(",") if term.strip()]
        if ft_terms:
            items = [u for u in items if str(u.get("family_type", "")).strip().casefold() in ft_terms]
    if diet:
        # Members who never set a diet stay unknown and never match a diet selection.
        diet_terms = [term.strip().casefold() for term in str(diet).split(",") if term.strip()]
        if diet_terms:
            items = [u for u in items if str(u.get("diet", "")).strip().casefold() in diet_terms]
    gothram_exclusion = {"requested": bool(skip_same_gothram), "applied": False, "reason": ""}
    if skip_same_gothram:
        # Explicit opt-in only. Uses the signed-in member's own stored gothram; profiles whose
        # gothram is unknown stay visible (no guessing), and nothing hidden is revealed.
        _viewer_rec = _find_user(viewer_id) if viewer_id else None
        _own_gothram = str((_viewer_rec or {}).get("gothram", "")).strip().casefold()
        if not viewer_id:
            gothram_exclusion["reason"] = "sign_in_required"
        elif not _own_gothram or _own_gothram in ("-", "—", "unknown", "don't know", "dont know"):
            gothram_exclusion["reason"] = "own_gothram_missing"
        else:
            items = [u for u in items if str(u.get("gothram", "")).strip().casefold() != _own_gothram]
            gothram_exclusion["applied"] = True
    if verification_level:
        vl_terms = {term.strip().lower() for term in str(verification_level).split(",") if term.strip()}
        if vl_terms:
            items = [u for u in items if safety.verification_badge(u)["level"] in vl_terms]
    if nri_only:                                    # 🌊 WAVE 14 — NRI-only browse
        items = [u for u in items if _is_nri(u)]
    if verified_only:
        items = [u for u in items if safety.has_verification_evidence(u)]
    if photo_only:
        items = [u for u in items if u.get("photo_status") == "approved"
                 and not (u.get("photo_private") or u.get("privacy_mode") == "private")
                 and any(spotlight._profile_photo_url(value) for value in (
                     (u.get("photo_urls") if isinstance(u.get("photo_urls"), list) else []) + [u.get("photo_url")]
                 ))]
    items = [u for u in items if age_min <= _member_age_num(u) <= age_max]
    if salary_max:
        def _sal_within_max(u):
            lo_inr, hi_inr = ECOSYSTEM3.parse_salary_bounds_inr(u.get("salary", ""))
            # A range like 8–12L matches salary_max=10L if its lower bound is <= salary_max
            return hi_inr > 0 and lo_inr <= salary_max
        items = [u for u in items if _sal_within_max(u)]
    if height_min or height_max:
        from quality import _height_cm
        lo_cm, hi_cm = _height_cm(height_min) if height_min else 0, _height_cm(height_max) if height_max else 999
        items = [u for u in items if _height_cm(u.get("height")) and lo_cm <= _height_cm(u.get("height")) <= hi_cm]
    if dosham:
        dosham_terms = [term.strip().lower() for term in str(dosham).split(",") if term.strip()]
        if dosham_terms:
            # Missing member-entered data stays unknown; do not infer "No dosham".
            items = [u for u in items if any(
                term in str(u.get("dosham", "")).lower() for term in dosham_terms
            )]
    if star:
        st_list = [st.strip().lower() for st in str(star).split(",") if st.strip()]
        if st_list:
            items = [u for u in items if any(st in str(u.get("star", "")).lower() for st in st_list)]
    if rasi:
        rasi_terms = [term.strip().lower() for term in str(rasi).split(",") if term.strip()]
        if rasi_terms:
            items = [u for u in items if any(
                term in str(u.get("rasi", "")).lower() for term in rasi_terms
            )]
    if min_completeness:
        items = [u for u in items if profile_completeness(u)["percent"] >= min_completeness]
    if exclude_viewed and viewer_id:
        viewed = {v.get("tsap_id") for v in DB_VIEWS if v.get("viewer_id") == viewer_id}
        items = [u for u in items if u.get("tsap_id") not in viewed]
    if exclude_interested and viewer_id:
        touched = {i.get("to_id") for i in DB_INTERESTS if i.get("from_id") == viewer_id}
        touched |= {i.get("from_id") for i in DB_INTERESTS if i.get("to_id") == viewer_id}
        items = [u for u in items if u.get("tsap_id") not in touched]
    if salary_min:
        def _sal_meets_min(u):
            _, hi_inr = ECOSYSTEM3.parse_salary_bounds_inr(u.get("salary", ""))
            return hi_inr >= salary_min
        items = [u for u in items if _sal_meets_min(u)]
    if q:
        ql = q.casefold()
        searchable_fields = ("tsap_id", "full_name", "district", "current_city", "caste", "sub_caste",
                             "job", "education", "gothram")
        items = [u for u in items if any(ql in str(u.get(field, "")).casefold() for field in searchable_fields)]

    viewer = _find_user(viewer_id) if viewer_id else None

    # Sort raw matched profiles BEFORE expensive serialization/comparison (MV-018)
    score_by_id: Dict[str, dict] = {}
    if score_requested and viewer:
        # One pass over the pool this route already filtered. Nothing is removed:
        # a missed preference lowers a rank, it never hides a profile. The decay
        # clock is a day bucket, so two pages of one list cannot disagree about
        # the order and duplicate or skip a row.
        score_as_of = _MS.as_of_bucket()
        signal_index = _MS.build_signal_index(viewer_id, DB_INTERESTS, DB_VIEWS)
        scored_items = []
        for candidate in items:
            candidate_id = str(candidate.get("tsap_id") or "").upper()
            birth_visible = PROFILE_GRANTS.birth_public_visible(candidate_id, viewer_id)
            scored_items.append((_MS.score_pair(viewer, candidate, as_of=score_as_of,
                                                signals=signal_index.get(candidate_id, ()),
                                                birth_visible=birth_visible), candidate))
        scored_items.sort(key=lambda item: _MS.sort_key(item[0], item[1]))
        items = [candidate for _pair_score, candidate in scored_items]
        score_by_id = {str(candidate.get("tsap_id") or "").upper(): pair_score
                       for pair_score, candidate in scored_items}
    elif sort == "age":
        items.sort(key=lambda u: _member_age_num(u) or 99)
    elif sort == "boosted":
        items.sort(key=lambda u: str(u.get("created_at", "")), reverse=True)
        items.sort(key=lambda u: not A11.is_boosted(u))
    else:
        items.sort(key=lambda u: str(u.get("created_at", "")), reverse=True)

    total_matched = len(items)
    facets_payload = search_facets(items, 10) if with_facets else {}

    # When profession_first rerank is inactive, only serialize the paginated slice!
    # Two rerankers cannot both own the order: when the score is the sort, the
    # profession rerank stands down rather than reordering the scored page.
    rerank_profession = bool(profession_first and viewer and not score_by_id)
    target_slice = items if rerank_profession else items[offset:offset + limit]

    def _serialize_search_row(u: dict) -> dict:
        row = safe_user(u)
        row["phone_verified"] = bool(u.get("phone_verified"))
        row["is_verified"] = safety.has_verification_evidence(u)
        row["id_verified"] = bool(u.get("id_verified"))
        row["has_photo"] = bool(row.get("photo_url"))
        row["marital_status"] = u.get("marital_status", "—")
        row["salary"] = sanitize_public_text(u.get("salary", "—"))
        row["company"] = sanitize_public_text(u.get("company", ""))
        row["sub_caste"] = sanitize_public_text(u.get("sub_caste", ""))
        row["moola_nakshatram"] = sanitize_public_text(u.get("moola_nakshatram", ""))
        row["is_nri"] = _is_nri(u)
        row["profession_label"] = sanitize_public_text(_prof_label(u))
        row["country"] = sanitize_public_text(u.get("country", ""))
        row["boosted"] = A11.is_boosted(u)
        badge = safety.verification_badge(u)
        row["verification"] = badge["level"]
        row["verification_telugu"] = badge["telugu"]
        if viewer and viewer.get("gender") != u.get("gender"):
            try:
                comparison = topmatch.score_match_v2(viewer, u)
                row["observations"] = comparison.get("observations", [])
                row["differences"] = comparison.get("differences", [])
                row["preference_checks"] = comparison.get("preferences", [])
            except Exception:
                row["observations"] = []
                row["differences"] = []
                row["preference_checks"] = []
            row["jathakam_status"] = "review_required"
        # Why this profile sits where it sits: the score's parts, with the facts
        # each one was read from. Absent - not null - when the score is off, so
        # the flag-off row is byte-identical to the one this route shipped before.
        pair_score = score_by_id.get(str(u.get("tsap_id") or "").upper()) if score_by_id else None
        if pair_score is not None:
            row["match_score"] = _MS.public_block(pair_score)
        return row

    serialized = [_serialize_search_row(u) for u in target_slice]
    if rerank_profession:
        serialized = MP.rerank_profession(viewer, serialized)
        results_page = serialized[offset:offset + limit]
    else:
        results_page = serialized

    if _list_viewer is None and not _search_is_staff(request):
        # Build teasers from the raw records: a serialized row has already dropped
        # photo_private/photo_status, so the public-photo rule could not be applied.
        teaser_page = [_public_teaser(u) for u in target_slice]
        # Same envelope shape as the signed-in response, with the member-bearing
        # sections empty, so a page never has to know two shapes.
        return {
            "total": total_matched, "count": len(teaser_page), "offset": offset, "limit": limit,
            "sort": sort, "results": teaser_page, "teaser": True, "signin_required": True,
            "signin_cta_telugu": "పూర్తి ప్రొఫైల్స్ చూడాలంటే లాగిన్ చేయండి — నమోదు ఉచితం.",
            "filters": {}, "facets": {}, "gothram_exclusion": {},
            "legacy_porutham_sort_ignored": legacy_porutham_sort_ignored,
        }
    return {
        "total": total_matched, "count": len(results_page), "offset": offset, "limit": limit,
        "sort": sort,
        "legacy_porutham_sort_ignored": legacy_porutham_sort_ignored,
        "filters": {"gender": gender, "caste": caste, "district": district, "state": state, "job": job,
                    "education": education, "age": [age_min, age_max], "salary_min": salary_min,
                    "marital_status": marital_status, "verified_only": verified_only, "photo_only": photo_only,
                    "religion": religion, "mother_tongue": mother_tongue, "country": country,
                    "city": city, "verification_level": verification_level, "q": q,
                    "family_type": family_type, "skip_same_gothram": skip_same_gothram},
        "gothram_exclusion": gothram_exclusion,
        # Which rule produced this order, said in the response rather than left to
        # the reader. The page renders its Best fit / Newest control from this, so
        # a toggle and an order cannot disagree.
        "ranking_basis": ("compatibility_score_v1" if score_by_id else
                          ("creation_time_descending" if sort == "new" else sort)),
        "compatibility_score_calculated": bool(score_by_id),
        "compatibility_score_version": "score-v1" if score_by_id else None,
        "score_sort_ignored": score_sort_ignored,
        "results": results_page,
        "facets": facets_payload,
        "message_telugu": f"🔎 {total_matched} profiles dorikayi (filters: caste={caste or 'Any'}, district={district or 'Any'}, age={age_min}-{age_max})",
    }


INTERNAL_SNAPSHOT_PATH = "/internal/community-snapshot"


@app.get(INTERNAL_SNAPSHOT_PATH)
def internal_community_snapshot(caste: str = "", gender: str = "", district: str = "", request: Request = None):
    """Count and three anonymised previews for one community hub, for our own server render.

    The hub needs a member count to render. It used to get it from /api/search, which is the
    public anonymous surface and carries a per-IP budget of 20 requests a minute
    (SEARCH_READ_LIMITS). Because the fetch is issued by the Next server, every visitor's
    render spent from one shared bucket, and a crawl of the hub set answered 429 for every
    page after the twentieth - so those pages rendered "count not available".

    That budget exists to stop a browser enumerating members, and it stays exactly as it is.
    What changes is that our own render no longer travels over the public surface at all.
    This path is outside every prefix frontend/next.config.mjs rewrites (/api, /docs,
    /openapi.json, /cards, /photos, /voice, /metrics), so the edge never forwards it, and
    the backend publishes no host port (docker-compose.prod.yml exposes 8000 on the compose
    network only). Two independent layers; either one alone would do.

    INTERNAL_SNAPSHOT_TOKEN is optional and off by default: when the owner sets it, the
    caller must present it in X-Internal-Snapshot, so a mistake in one layer is not a hole
    on its own. Unset, the network boundary is the control and nothing a visitor could hold
    is involved either way.

    What it returns is what a signed-out visitor already sees on the hub when the public
    route answers: a count and three previews of the same fields, computed by the same
    handler. No identifiers, no member rows beyond those three, no wider query.
    """
    expected = os.environ.get("INTERNAL_SNAPSHOT_TOKEN", "").strip()
    if expected:
        presented = ""
        try:
            presented = (request.headers.get("x-internal-snapshot") or "") if request is not None else ""
        except Exception:
            presented = ""
        if not presented or not secrets.compare_digest(presented, expected):
            raise HTTPException(403, "internal snapshot: credential required")
    # This route does NOT apply the count policy; it reports it. The page needs the true
    # number to decide which of its three sentences is honest, and that decision lives with
    # the copy, in the loader:
    #   total is zero            -> the zero sentence, whether or not counts are published,
    #                               because "no approved profile is recorded here" describes
    #                               nobody and identifies nobody;
    #   total above zero, closed -> the "count not available" fallback, and the number is
    #                               never printed (stricter than /api/search, which ignores
    #                               the gate entirely);
    #   total above zero, open   -> the count.
    # counts_published comes from the same switch the public facets surface reads, so the
    # two surfaces cannot drift into different answers to the same privacy question.
    # request=None: anonymous, exactly the signed-out view, and therefore outside the
    # browser budget this route exists to avoid spending.
    payload = advanced_search(
        gender=gender or None,
        caste=caste or None,
        district=district or None,
        age_min=18,
        age_max=70,
        limit=3,
        request=None,
    )
    rows = payload.get("results") if isinstance(payload, dict) else None
    preview = []
    for row in (rows or [])[:3]:
        preview.append({
            "age": row.get("age"),
            "marital_status": row.get("marital_status", ""),
            "district": row.get("district", ""),
            "state": row.get("state", ""),
            "has_photo": bool(row.get("has_photo")),
            "selfie_verified": bool(row.get("selfie_verified")),
            "id_verified": bool(row.get("id_verified")),
        })
    total = payload.get("total") if isinstance(payload, dict) else 0
    try:
        total = max(0, int(total or 0))
    except Exception:
        total = 0
    return {"success": True, "total": total, "preview": preview,
            "counts_published": _public_member_counts_allowed()}


@app.get("/api/recently-viewed/{viewer_id}")
def recently_viewed_profiles(viewer_id: str, request: Request, limit: int = 12):
    """Profiles this member viewed recently — private, deduplicated, safe fields only."""
    viewer_id = str(viewer_id or "").strip().upper()
    require_owner(request, viewer_id)
    if not _find_user(viewer_id):
        raise HTTPException(404, "మీ profile దొరకలేదు")
    limit = clamp_int(limit, "limit", 1, 24, 12)
    seen, rows = set(), []
    for event in reversed(DB_VIEWS):
        target_id = str(event.get("tsap_id", "")).upper()
        if event.get("viewer_id") != viewer_id or not target_id or target_id in seen:
            continue
        seen.add(target_id)
        profile = _find_user(target_id)
        if not profile or not _is_approved_profile(profile) or safety.is_blocked(viewer_id, target_id, DB_BLOCKS):
            continue
        row = dict(safe_user(profile))
        private_photo = bool(profile.get("privacy_mode") == "private" or profile.get("photo_private"))
        photo_candidates = profile.get("photo_urls", []) if isinstance(profile.get("photo_urls"), list) else []
        photo_candidates = [profile.get("photo_url"), *photo_candidates]
        public_photo = ""
        if profile.get("photo_status") == "approved" and not private_photo:
            public_photo = next((spotlight._profile_photo_url(value) for value in photo_candidates
                                 if spotlight._profile_photo_url(value)), "")
        # A member who restricted their photo to named viewers is not advertised as
        # openable to a viewer they did not grant, here or on the route.
        allowed = PROFILE_GRANTS.photo_urls_for_viewer(target_id, viewer_id, [public_photo])
        public_photo = allowed[0] if allowed else ""
        row.update({
            "viewed_at": event.get("at", ""),
            "id_verified": bool(profile.get("id_verified")),
            "has_photo": bool(public_photo),
            "photo_url": public_photo,
        })
        rows.append(row)
        if len(rows) >= limit:
            break
    return {"success": True, "count": len(rows), "profiles": rows,
            "message_telugu": "ఇటీవల మీరు చూసిన ప్రొఫైళ్లు"}


@app.get("/api/profiles/{tsap_id}/similar")
def similar_profiles(tsap_id: str, limit: int = 8, request: Request = None):
    """Legacy route returning more approved profiles of the same gender, newest first."""
    target = _find_user(str(tsap_id or "").strip().upper())
    if not _is_approved_profile(target):
        raise HTTPException(404, "Approved active profile not found")
    limit = clamp_int(limit, "limit", 1, 12, 8)
    target_gender = str(target.get("gender") or "").strip().casefold()
    candidates = [
        profile for profile in DB_USERS
        if isinstance(profile, dict) and profile.get("tsap_id") != target.get("tsap_id")
        and str(profile.get("gender") or "").strip().casefold() == target_gender
        and _is_approved_profile(profile)
    ] if target_gender else []
    candidates.sort(key=lambda profile: (str(profile.get("created_at") or ""),
                                         str(profile.get("tsap_id") or "")), reverse=True)
    rows = []
    _member = _member_viewer(request)
    # A block is a safety control, and this route is a list of other members: without
    # this check a member who blocked someone still appears in that person's strip
    # with name, age, district, caste and a masked phone. /api/search/{tsap_id} makes
    # the same check. Anonymous callers have no block relationship, so the branch
    # below is unchanged for them.
    _viewer_id = str((_member or {}).get("tsap_id") or "").strip().upper()
    for candidate in candidates[:limit]:
        if _viewer_id and safety.is_blocked(_viewer_id, str(candidate.get("tsap_id") or "").strip().upper(), DB_BLOCKS):
            continue
        if not _member:
            # Anonymous surface: teaser fields only.
            rows.append(_public_teaser(candidate))
            continue
        row = dict(safe_user(candidate))
        row.update({
            "id_verified": bool(candidate.get("id_verified")),
            "has_photo": bool(row.get("photo_url")),
        })
        rows.append(row)
    return {
        "success": True,
        "profile_id": target.get("tsap_id"),
        "count": len(rows),
        "profiles": rows,
        "ranking_basis": "creation_time_descending",
        "similarity_calculated": False,
        "message_telugu": "ఇదే gender category లోని తాజా profiles — compatibility లేదా similarity score లెక్కించలేదు.",
    }


DIGEST_HISTORY_MAX = 200  # persisted digest history is bounded (availability guard)


def _append_digest(entry: dict) -> None:
    """Append to the durable digest history with a hard retention cap.

    The history lives in the core DB, so an unbounded append is an
    availability risk on small hosts (RAM + every full-file save + backups).
    Trim in place so other references to DB_DIGEST stay valid.
    """
    DB_DIGEST.append(entry)
    if len(DB_DIGEST) > DIGEST_HISTORY_MAX:
        del DB_DIGEST[: len(DB_DIGEST) - DIGEST_HISTORY_MAX]


@app.get("/api/digest/preview")
def digest_preview(request: Request = None):
    """🛡️ ADMIN (route map contract) — daily digest text preview.
    📅 Daily 9AM digest — Telegram + WhatsApp ki pampadaniki ready text.
    Unauthenticated calls must not write to the durable digest history."""
    require_admin(request)
    today = datetime.utcnow().strftime("%Y-%m-%d")
    approved_profiles = [u for u in DB_USERS if _is_approved_profile(u)]
    brides = [u for u in approved_profiles if u.get("gender") == "Bride"]
    grooms = [u for u in approved_profiles if u.get("gender") == "Groom"]
    by_caste: Dict[str, int] = {}
    for u in approved_profiles:
        c = u.get("caste") or "Other"
        by_caste[c] = by_caste.get(c, 0) + 1
    top = sorted(by_caste.items(), key=lambda x: -x[1])[:6]
    text = (
        f"🌅 *MANA VIVAHA — Nedu కొత్త Profiles* ({today})\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"👰 Brides: *{len(brides)}*   🤵 Grooms: *{len(grooms)}*\n"
        f"🔥 Top castes: " + ", ".join(f"{c} ({n})" for c, n in top) + "\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"💌 Interest pampu → WhatsApp లో మీ profile share\n"
        f"🎁 మొదటి 3 requests FREE • ప్లాన్ ధరలు /pricing లో\n"
        f"📝 FREE register: {os.getenv('SITE_URL', 'https://manavivaha.in')}/register"
    )
    entry = {"at": datetime.utcnow().isoformat(), "brides": len(brides), "grooms": len(grooms)}
    _append_digest(entry)
    return {"success": True, "text": text, "brides": len(brides), "grooms": len(grooms),
            "top_castes": top,
            "how_to_post": "POST /api/publish/digest చెయ్యండి → Telegram + WhatsApp (anti-ban gap తో) వెళ్తుంది"}


@app.post("/api/publish/digest")
async def publish_digest(request: Request = None):
    """Digest ని Telegram live channels + WhatsApp queue కి (anti-ban gap తో) pampu."""
    require_admin(request)   # 🛡️ WAVE 9: admin key lekunda 403 (PII/money/)
    prev = digest_preview(request)
    text = prev["text"].replace("*", "*")  # WhatsApp formatting ki same
    targets = cfg_live = [c["chat_id"] for c in live_channels() if c.get("chat_id")]
    res = enqueue_whatsapp(publish_config()["wa_bridge_targets"], text, priority=1, kind="digest")
    tg = []
    for chat in targets:
        tg.append(await _send_telegram_public(chat, text))
    return {"success": True, "telegram": tg, "whatsapp": res, "text": text}


async def _send_telegram_public(chat: str, text: str):
    try:
        from publisher import _send_telegram as _st  # type: ignore
        return await _st(chat, text, None, publish_config())
    except Exception as e:
        return {"ok": False, "channel": chat, "error": str(e)[:120]}






# ============================================================================
#  📬 PERSONALIZED DAILY DIGEST (digest_engine.py)
#  Existing /api/digest = GLOBAL broadcast. These = PER-USER personalized.
#  🛡️ Generation NEVER sends; real WhatsApp send is gated behind
#     DIGEST_PERSONAL_SEND=1 AND WHATSAPP_MODE (queue no-ops when wa off).
# ============================================================================
def _digest_send_enabled() -> bool:
    return str(os.getenv("DIGEST_PERSONAL_SEND", "0")).lower() in ("1", "true", "yes", "on")


def _personal_digest_batch(lang: str = "te", engaged_only: bool = True):
    """Generate today's personalized-digest queue from current approved member profiles."""
    approved_members = [u for u in DB_USERS if _is_approved_profile(u)]
    return digest_engine.run_personal_digests(
        approved_members, approved_members, DB_INTERESTS, DB_VIEWS, DB_SAVES,
        saved_searches=SAVED_SEARCHES, new_matches_fn=new_matches_for,
        consent_fn=consent_for, lang=lang, engaged_only=engaged_only)


@app.get("/api/digest/personal/preview")
def digest_personal_preview(request: Request = None, lang: str = "te"):
    """🛡️ ADMIN — dry run: ఎంతమందికి personalized digest వెళ్తుంది, sample texts.
    No state change, no send. Review చేసి తర్వాత run చెయ్యండి."""
    require_admin(request)
    language = "en" if str(lang or "").lower() == "en" else "te"
    batch = _personal_digest_batch(language, True)
    return {"success": True, "dry_run": True, "lang": language, "counts": batch["counts"],
            "queued": batch["queued"], "samples": batch["samples"],
            "send_gated": not _digest_send_enabled(),
            "wa_mode": publish_config()["wa_mode"],
            "how_to_send": "POST /api/digest/personal/run (DIGEST_PERSONAL_SEND=1 + WHATSAPP_MODE on ఉంటేనే పంపుతుంది)",
            "how_to_send_en": "Send only when DIGEST_PERSONAL_SEND=1 and WhatsApp is configured and enabled."}


@app.post("/api/digest/personal/run")
def digest_personal_run(payload: dict = Body(default={}), request: Request = None):
    """🛡️ ADMIN — personalized digest queue generate + log. Send ONLY if
    DIGEST_PERSONAL_SEND=1 AND wa_mode != off (default OFF → live site కి safe)."""
    require_admin(request)
    d = payload or {}
    lang = "en" if str(d.get("lang", "te")).lower() == "en" else "te"
    engaged_only = req_bool(d.get("engaged_only", True))
    batch = _personal_digest_batch(lang, engaged_only)

    # log summary to the persisted digest history (kind=personal)
    _append_digest({"at": batch["at"], "kind": "personal", "lang": lang,
                    "queued": batch["queued"], "counts": batch["counts"]})

    send_enabled = _digest_send_enabled()
    wa_on = publish_config()["wa_mode"] != "off"
    if send_enabled and wa_on:
        def _send(rec):
            u = _find_user(rec.get("tsap_id", "")) or {}
            phone = str(u.get("phone", "") or "")
            if len(phone) < 10:
                return {"tsap_id": rec.get("tsap_id"), "queued": False, "reason": "no_phone"}
            q = enqueue_whatsapp([phone], rec.get("text", ""), priority=1, kind="personal_digest")
            # dedup for next run: mark the saved searches that produced hits
            hits = {s["search_id"]: s.get("ids", []) for s in rec.get("saved_searches", []) if s.get("ids")}
            if hits:
                for sr in saved_for(rec.get("tsap_id", "")):
                    ids = hits.get(sr.get("search_id"))
                    if ids:
                        mark_alerted(sr, ids)
            return {"tsap_id": rec.get("tsap_id"), **q}
        send_result = digest_engine.send_digest_queue(batch["queue"], _send)
        send_result["skipped"] = False
    else:
        send_result = {"sent": 0, "failed": 0, "skipped": True,
                       "reason": "gated_off" if not send_enabled else "wa_mode_off"}

    return {"success": True, "counts": batch["counts"], "queued": batch["queued"],
            "samples": batch["samples"], "send_enabled": send_enabled, "wa_on": wa_on,
            "send": send_result,
            "message_telugu": ("📬 Personalized digest queue సిద్ధం (%d మంది). Send gated — "
                               "DIGEST_PERSONAL_SEND=1 + WhatsApp on ఉంటేనే పంపుతుంది." % batch["queued"]),
            "message_en": ("Personalized digest queue prepared for %d recipients. Sending is gated and requires DIGEST_PERSONAL_SEND=1 plus configured WhatsApp."
                           % batch["queued"])}


@app.get("/api/assistant/digest/{tsap_id}")
def api_assistant_digest(tsap_id: str, request: Request = None):
    """🧠 OWNER — మీ personal digest preview (ఈ రోజు మీకు ఏమి పంపుతామో). Owner-guarded."""
    require_owner(request, tsap_id)
    me = _find_user(tsap_id)
    if not me:
        raise HTTPException(404, "మీ ప్రొఫైల్ దొరకలేదు")
    public_candidates = [u for u in DB_USERS if _is_approved_profile(u)]
    rec = digest_engine.build_personal_digest(
        me, public_candidates, DB_INTERESTS, DB_VIEWS, DB_SAVES,
        saved_searches=SAVED_SEARCHES, new_matches_fn=new_matches_for,
        consent_rows=consent_for(tsap_id), engaged_only=False)  # owner preview: always show
    return {"success": True, **rec}


# ============================================================================
#  VISITOR + LEAD CAPTURE  ("chusina vallu antha DB lo save")
# ============================================================================
@app.post("/api/track")
def api_track(payload: dict, request: Request):
    """Accept a small analytics beacon without trusting client-supplied IP/UA or returning visitor IDs."""
    p = payload or {}
    ua = request.headers.get("user-agent", "")
    ref = request.headers.get("referer", "")
    rec = track_visit(
        client_ip(request), ua, str(p.get("path", "/")), ref,
        str(p.get("utm", "")), "",
        extra={"screen": p.get("screen", ""), "lang": p.get("lang", ""),
               "seconds": p.get("seconds", "")},
    )
    return {"success": True, "channel": rec["channel"]}


@app.post("/api/leads/quick")
def api_lead_quick(payload: dict):
    """Save a callback request only after explicit, purpose-limited contact consent."""
    p = payload or {}
    if p.get("contact_consent") is not True:
        raise HTTPException(400, "Explicit consent to registration-assistance follow-up is required.")
    # 🛡️ validation: phone 10-digit, name sanitize (mundu "x" phone tho junk leads vachevi)
    _pname = clean(p.get("name", ""), 60, "lead_name")
    _pphone = req_phone(p.get("phone", ""), "phone")
    ok, kind, lead = save_lead(_pname, _pphone,
                               gender=str(p.get("gender", "")), district=str(p.get("district", "")),
                               caste=str(p.get("caste", "")), age=str(p.get("age", "")),
                               source=str(p.get("source", "quick_form")), notes=str(p.get("notes", "")),
                               contact_consent=True)
    if not ok:
        raise HTTPException(400, kind)
    cfg = publish_config()
    queued = {"queued": False}
    if cfg["wa_mode"] != "off" and kind == "new_lead" and lead.get("contact_consent") is True:
        queued = enqueue_whatsapp([lead["phone"]], lead_followup_text(lead), priority=0, kind="lead_followup")
        if queued.get("queued"):
            lead["followup"] = "whatsapp_queued"
            lead["followup_queued_at"] = datetime.utcnow().isoformat()
    return {"success": True, "lead_id": lead["id"], "kind": kind, "lead_status": lead.get("status"),
            "followup_queued": bool(queued.get("queued")), "wa_mode": cfg["wa_mode"],
            "message_en": "Your request is recorded. A registration-assistance follow-up may be attempted using the contact method you approved; timing is not guaranteed. Your number is not shown publicly.",
            "message_telugu": "మీ రిక్వెస్ట్ నమోదు అయింది. మీరు అంగీకరించిన contact method ద్వారా registration సహాయం కోసం ప్రయత్నించవచ్చు; సమయం హామీ కాదు. మీ number public లో చూపించము."}


@app.get("/api/leads")
def api_leads(status: str = "", limit: int = 100, request: Request = None):
    """Admin — leads list (follow-up కి). Deploy లో ADMIN_TOKEN env తో protect చెయ్యాలి."""
    require_admin(request)   # 🛡️ WAVE 9: admin key lekunda 403 (PII/money/)
    return leads_list(status, limit)


@app.get("/api/leads/stats")
def api_lead_stats(request: Request = None):
    """Traffic + conversion dashboard: visits, channels, top pages, lead sources, inventory."""
    require_admin(request)   # 🛡️ WAVE 9: admin key lekunda 403 (PII/money/)
    st = lead_stats()
    st["inventory"] = inventory_status(len(DB_USERS))
    st["whatsapp"] = wa_queue_stats()
    # 🐞 FIX: mundu ee endpoint lo user/lead phone numbers (10-digit) public ga vachedi → mask
    if not is_admin(request):
        st = mask_pii(st)
        st["pii_masked"] = True
    return st


@app.post("/api/leads/followup/{lead_id}")
def api_lead_followup(lead_id: str, request: Request = None):
    """Queue one registration-assistance message only when this lead explicitly opted in."""
    require_admin(request)   # 🛡️ WAVE 9: admin key lekunda 403 (PII/money/)
    lead = next((l for l in growth.DB_LEADS if l["id"] == lead_id), None)
    if not lead:
        raise HTTPException(404, "Lead dorakaledu")
    if lead.get("contact_consent") is not True:
        raise HTTPException(409, "Lead did not consent to contact; do not send a follow-up.")
    if lead.get("followup_queued_at"):
        raise HTTPException(409, "A follow-up is already queued for this request.")
    cfg = publish_config()
    if cfg["wa_mode"] == "off":
        raise HTTPException(503, "WhatsApp follow-up is not configured.")
    res = enqueue_whatsapp([lead["phone"]], lead_followup_text(lead), priority=0, kind="lead_followup")
    if not res.get("queued"):
        return {"success": False, "lead_id": lead["id"], "whatsapp": res, "wa_mode": cfg["wa_mode"],
                "message_en": "Follow-up was not queued. No message delivery is confirmed.",
                "message_telugu": "Follow-up queue కాలేదు; message చేరినట్లు నిర్ధారణ లేదు."}
    lead["status"] = "contacted"
    lead["followup"] = "whatsapp_queued"
    lead["followup_queued_at"] = datetime.utcnow().isoformat()
    lead["touches"] = int(lead.get("touches", 1)) + 1
    lead["contacted_at"] = datetime.utcnow().isoformat()
    return {"success": True, "lead_id": lead["id"], "whatsapp": res, "wa_mode": cfg["wa_mode"],
            "message_en": "One opt-in registration-assistance message was queued; delivery is not confirmed.",
            "message_telugu": "మీ opt-in ప్రకారం ఒక registration-assistance message queue అయింది; delivery నిర్ధారణ లేదు."}


# ============================================================================
#  SHARE KIT — member-directed share text; no reach guarantee
# ============================================================================
@app.get("/api/share/kit/{tsap_id}")
def api_share_kit(tsap_id: str, request: Request = None):
    _require_session_before_lookup(request)
    u = _find_user(tsap_id) or _find_user(tsap_id.upper())
    if not u or u.get("is_banned") or _is_synthetic_profile(u):
        raise HTTPException(404, "Profile dorakaledu")
    require_owner(request, str(u.get("tsap_id") or ""))
    return share_kit(u, u["tsap_id"], hashtags=u.get("post_hashtags"))


@app.get("/api/inventory")
def api_inventory(request: Request = None):
    """Aggregate current member records; hidden/deactivated accounts are excluded.

    This is the ops dashboard's inventory card, so it is staff data: approved and
    pending counts, recorded checks and community coverage. It used to answer any
    caller, including a signed-out one, which made a page nobody is linked to
    irrelevant as a control. The growth dashboard reads it with the same admin
    credential it uses for leads, and an anonymous or member request gets 403.
    """
    require_admin(request)
    hidden_statuses = {"deleted", "married_fixed", "banned", "inactive", "hidden", "rejected"}
    members = [u for u in DB_USERS if isinstance(u, dict) and not _is_synthetic_profile(u)
               and not u.get("is_banned")
               and str(u.get("status", "")).strip().lower() not in hidden_statuses
               and (u.get("is_active") is None or str(u.get("is_active")).strip().lower() in {"1", "true", "yes", "on", "active", "approved"})]
    approved = [u for u in members if _is_approved_profile(u)]
    pending = [u for u in members if not _is_approved_profile(u)
               and (u.get("is_approved") is False or str(u.get("status", "")).strip().lower() == "pending")]
    return {
        "success": True,
        **inventory_status(len(members)),
        "approved_profiles": len(approved),
        "pending_profiles": len(pending),
        "brides": len([u for u in approved if u.get("gender") == "Bride"]),
        "grooms": len([u for u in approved if u.get("gender") == "Groom"]),
        "castes_covered": len({str(u.get("caste", "")).strip() for u in approved if str(u.get("caste", "")).strip()}),
        "districts_covered": len({canonicalize_district(str(u.get("state", "")), str(u.get("district", ""))) for u in approved if str(u.get("district", "")).strip()}),
        "recorded_checks": len([u for u in approved if safety.has_verification_evidence(u)]),
        "photos": len([u for u in approved if u.get("photo_status") == "approved" and u.get("photo_url")
                        and not u.get("photo_private") and u.get("privacy_mode") != "private"]),
    }


# Synthetic profile imports and launch seeding were retired. Keep explicit tombstones
# so old deploy scripts fail clearly instead of loading fictional member records.
@app.post("/api/admin/bulk-profiles")
@app.post("/api/admin/seed-launch")
def retired_profile_seed_routes(request: Request = None):
    if request is not None:
        require_admin(request)
    raise HTTPException(410, "Synthetic profile imports are retired; register real members with consent")


# ============================================================================
#  LEGACY MATCH-SCORE ROUTE — factual profile comparisons only (no score)
# ============================================================================
@app.get("/api/match/score")
def api_match_score(a: str, b: str, request: Request = None):
    """Legacy URL returning factual profile comparisons only; no compatibility score/verdict."""
    a = str(a or "").strip().upper()
    b = str(b or "").strip().upper()
    require_owner(request, a)
    me, other = _find_user(a), _find_user(b)
    if not _is_approved_profile(me) or not _is_approved_profile(other):
        raise HTTPException(404, "రెండు active, approved TSAP profiles అవసరం")
    if safety.is_blocked(a, b, DB_BLOCKS):
        raise HTTPException(404, "Profile pair unavailable")
    res = topmatch.score_match_v2(me, other)
    res["viewer"] = a
    res["other"] = sanitize_public_payload({"tsap_id": other.get("tsap_id"), "full_name": other.get("full_name"),
                                           "verification": safety.verification_badge(other)})
    res["compatibility_score_calculated"] = False
    res["comparison_basis"] = "member_entered_profile_facts_and_explicit_preferences"
    return res


@app.post("/api/match/score")
def api_match_score_raw(payload: dict):
    """Legacy raw-dictionary preview; returns factual observations, never a score."""
    d = payload or {}
    a, b = d.get("a") or {}, d.get("b") or {}
    if not isinstance(a, dict) or not isinstance(b, dict) or not a or not b:
        raise HTTPException(400, "a + b (profile dicts) కావాలి")
    result = topmatch.score_match_v2(a, b)
    result["compatibility_score_calculated"] = False
    result["comparison_basis"] = "member_entered_profile_facts_and_explicit_preferences"
    return result


@app.get("/api/top-matches/{tsap_id}")
def api_top_matches(tsap_id: str, limit: int = 10, min_score: int = 65, include_same_gothram: int = 0,
                      include_same_surname: int = 0, include_age_block: int = 0, nri_only: int = 0,
                      request: Request = None):
    """Return owner-only approved candidates; active paid placement then recency, not compatibility."""
    require_owner(request, tsap_id)  # 🌊 WAVE 23 — naa match ranking naake (privacy)
    me = _find_user(tsap_id)
    if not _is_approved_profile(me):
        raise _approved_profile_404()
    pool = [u for u in DB_USERS if _is_approved_profile(u)
            and not safety.is_blocked(tsap_id, u.get("tsap_id", ""), DB_BLOCKS)
            and str(u.get("tsap_id", "")) != str(me.get("tsap_id", ""))]
    # Legacy exclusion flags remain accepted for old clients but never decide eligibility.
    if nri_only:
        pool = [c for c in pool if _is_nri(c)]
    rows = topmatch.find_top_matches_v2(me, pool, limit=limit, min_score=min_score)
    # Paid promotion is kept separate from profile observations.
    rows.sort(key=lambda r: A11.boost_rank_key(r.get("profile", {})), reverse=True)
    out = []
    for r in rows:
        prof = r.pop("profile")
        r["tsap_id"] = prof.get("tsap_id")
        r["full_name"] = prof.get("full_name")
        r["age"] = interest_rules.member_age(prof)
        r["caste"] = prof.get("caste")
        r["district"] = prof.get("district")
        r["state"] = prof.get("state")
        r["education"] = prof.get("education")
        r["job"] = prof.get("job")
        # P1-9: star is grant-controlled, so it comes from the public serializer rather
        # than the raw record. A per-viewer member's star is withheld here like everywhere
        # else, and this row no longer has a door of its own.
        r["star"] = safe_user(prof).get("star", "")
        r["verification"] = safety.verification_badge(prof)["level"]
        r["boosted"] = A11.is_boosted(prof)
        # Private-by-default voice intros must not leak a URL or has_voice to other members.
        _vis_voice = "" if _voice_is_private(prof) else prof.get("voice_url", "")
        r["voice_url"] = _vis_voice
        r["has_voice"] = bool(_vis_voice)
        r["children"] = "" if is_never_married_status(prof.get("marital_status")) else prof.get("children", "")
        r["is_nri"] = _is_nri(prof)
        r["profession_label"] = _prof_label(prof)
        out.append(sanitize_public_payload(r))
    return {"tsap_id": tsap_id, "count": len(out),
            "nri_only": bool(nri_only), "ranking_basis": "active_paid_boost_then_recency",
            "compatibility_score_calculated": False, "min_score_ignored": True,
            "legacy_exclusion_flags_ignored": True,
            "results": out,
            "message_telugu": f"{len(out)} approved profiles — active paid boost placement, then recency; name/gothram/age-based eligibility and compatibility scores are not inferred."}


# ============================================================================
#  🧠 SMART MATCH ASSISTANT — personalized daily briefing + actionable tips
#  (matchbot.py: factual profile observations + completeness nudge + activity counts)
# ============================================================================
@app.get("/api/assistant/briefing/{tsap_id}")
def api_assistant_briefing(tsap_id: str, limit: int = 3, request: Request = None):
    """🧠 "ఈ రోజు మీ కోసం" — per-user smart digest: top NEW/mutual matches
    (explainable why), who noticed you (interests received + views), profile
    nudge. Owner-guarded (IDOR). Output privacy-safe (safe_user — no raw phone)."""
    require_owner(request, tsap_id)
    me = _find_user(tsap_id)
    if not me:
        raise HTTPException(404, "మీ ప్రొఫైల్ దొరకలేదు")
    lim = clamp_int(limit, "limit", 1, 6, 3)
    # Candidate details are member-facing: only current active, approved, real profiles enter.
    pool = [u for u in DB_USERS if _is_approved_profile(u)
            and not safety.is_blocked(tsap_id, u.get("tsap_id", ""), DB_BLOCKS)]
    brief = matchbot.daily_briefing(me, pool, DB_INTERESTS, DB_VIEWS, DB_SAVES,
                                    blocks=DB_BLOCKS, limit=lim)
    brief["tips"] = matchbot.assistant_tips(me, brief)
    return brief


@app.get("/api/assistant/tips/{tsap_id}")
def api_assistant_tips(tsap_id: str, request: Request = None):
    """🧠 Actionable next-steps only (profile complete / photo / respond / verify)."""
    require_owner(request, tsap_id)
    me = _find_user(tsap_id)
    if not me:
        raise HTTPException(404, "మీ ప్రొఫైల్ దొరకలేదు")
    pool = [u for u in DB_USERS if _is_approved_profile(u)
            and not safety.is_blocked(tsap_id, u.get("tsap_id", ""), DB_BLOCKS)]
    brief = matchbot.daily_briefing(me, pool, DB_INTERESTS, DB_VIEWS, DB_SAVES,
                                    blocks=DB_BLOCKS, limit=3)
    return {"success": True, "tsap_id": tsap_id.upper(),
            "tips": matchbot.assistant_tips(me, brief),
            "summary_telugu": brief.get("summary_telugu", "")}


# ============================================================================
#  TRUST & SAFETY — report / block / verify / moderation
# ============================================================================
@app.get("/api/safety/tips")
def api_safety_tips():
    return {"tips": safety.safety_tips(),
            "verify_levels": [{"level": k, "telugu": v, "english": safety.VERIFY_ENGLISH[k]} for k, v in safety.VERIFY_TELUGU.items()],
            "report_categories": [{"key": k, **v} for k, v in safety.REPORT_CATEGORIES.items()],
            "message_telugu": "Safety first: advance money వద్దు, public లో kalthi, video call తో verify 🙏"}


@app.post("/api/report")
def api_report(payload: dict, request: Request = None):
    d = payload or {}
    require_owner(request, str(d.get("reporter_id", "")))   # 🛡️ IDOR: report mee peru tarvupuna
    _reporter = clean(d.get("reporter_id"), 30, "reporter_id")
    _target = clean(d.get("target_id"), 30, "target_id")
    if _reporter and _target and _reporter == _target:
        validation_error("target_id", "⚠️ మీ profile ని మీరు report cheyyakkarledu")
    _detail = clean(d.get("detail", ""), 500, "detail", allow_newlines=True)
    _cat = clean(d.get("category", ""), 40, "category")
    dup = next((r for r in DB_REPORTS if r.get("reporter_id") == _reporter and r.get("target_id") == _target
                and str(r.get("category", "")) == _cat and r.get("status", "open") == "open"), None)
    if dup:
        return {"success": True, "kind": "already_reported", "report": dup,
                "message_telugu": "ℹ️ ఈ profile‌ను మీరు ముందు report చేశారు — రివ్యూ కొనసాగుతుంది; చర్య సమయం మారవచ్చు."}
    # Auto-flagging may also change the target's approval and add fields.
    # Restore that exact object and remove only this attempt's appended row
    # if the durable checkpoint fails. Unrelated records keep their identity.
    targets_before = [(user, copy.deepcopy(user)) for user in DB_USERS
                      if str(user.get("tsap_id", "")) == _target]
    ok, kind, rec = safety.submit_report(_reporter, _target, _cat, _detail,
                                         reports=DB_REPORTS, users=DB_USERS)
    if not ok:
        raise HTTPException(400, kind)
    if not _persist_core_state():
        DB_REPORTS[:] = [report for report in DB_REPORTS if report is not rec]
        for current, before in targets_before:
            current.clear()
            current.update(before)
        raise HTTPException(503, "Report could not be saved safely. Please retry.")
    # Contact goes on hold pending moderation: outstanding QR tokens die on report.
    contact_reveal.invalidate_pair(_reporter, _target)
    return {"success": True, "kind": kind, "report": rec,
            "auto_hidden": bool(rec.get("auto_flagged")),
            "ack_telugu": safety.report_ack_text(),
            "stats": safety.report_stats(DB_REPORTS)}


@app.get("/api/reports/mine")
def api_reports_mine(tsap_id: str = "", request: Request = None):
    """The member's own reports and what came of them.

    Status and outcome only: the staff note stays internal, and no other
    reporter's row is ever visible. A member who reports and hears nothing has
    no way to tell a report from a lost message.
    """
    require_owner(request, tsap_id)
    tid = str(tsap_id or "").strip().upper()
    items = []
    for r in DB_REPORTS:
        if not isinstance(r, dict) or str(r.get("reporter_id", "")).upper() != tid:
            continue
        items.append({
            "id": r.get("id", ""),
            "target_id": r.get("target_id", ""),
            "category": r.get("category", ""),
            "category_en": r.get("category_en") or r.get("category", ""),
            "category_te": r.get("category_telugu") or r.get("category_en") or r.get("category", ""),
            "severity": r.get("severity", ""),
            "status": r.get("status", "open"),
            "at": r.get("at", ""),
            "resolved_at": r.get("resolved_at", ""),
            "action": r.get("action", ""),
            "action_telugu": r.get("action_telugu", ""),
            "repeat_count": int(r.get("repeat_count", 1) or 1),
        })
    items.sort(key=lambda x: str(x.get("at") or ""), reverse=True)
    return {"count": len(items), "items": items, "sla": moderation_sla.sla(),
            "note": "Your own reports only. Staff notes stay internal."}


@app.get("/api/trust/queue")
def api_trust_queue(limit: int = 100, request: Request = None):
    """Staff-only trust review queue: account clusters, reused photos, scam wording.

    Read-only. Every row is evidence for a human: the site's rule is that a
    signal never hides, bans or rejects a profile on its own."""
    require_admin(request, staff_ok=True)
    return _trust_queue(limit)


@app.get("/api/safety/sla")
def api_safety_sla():
    """The published moderation service levels. Public on purpose.

    A published number is a promise to members, so it lives in one module
    (moderation_sla) that also produces the waiting clock and the monthly summary.
    A member and a reviewer therefore never see two different answers.
    """
    return moderation_sla.sla()


@app.get("/api/moderation/summary")
def api_moderation_summary(month: str = "", request: Request = None):
    """Monthly moderation counts, computed from the stored rows.

    Nothing here is typed by hand and nothing is accepted from the caller: every
    figure is counted from DB_REPORTS and the appeal store at request time.
    """
    require_admin(request, staff_ok=True)
    try:
        appeals = ECOSYSTEM3.list_admin_appeals("all")
    except Exception:
        appeals = []
    return moderation_sla.monthly_summary(DB_REPORTS, appeals, month)


@app.post("/api/moderation/duplicate/resolve")
def api_moderation_duplicate_resolve(payload: dict, request: Request = None):
    """Staff decision on a pair of look-alike profiles.

    same_person      ban the NEWER profile (no merge: combining two members' contact
                     details and photos is its own consent problem)
    different_people dismiss the pair for good - stored against the pair key, never
                     against either profile, so a later edit or a fresh flag cannot
                     resurrect a pair a human already judged
    not_sure         leave it open; nothing is written
    """
    require_admin(request, staff_ok=True)
    session = CONTROL_AUTH.session(request)
    if session and session.get("sid") != "api_key_session":
        if not CONTROL_AUTH.csrf_valid(request, session):
            raise HTTPException(403, "CSRF validation failed")
    body = payload or {}
    a = str(body.get("a") or "").strip().upper()
    b = str(body.get("b") or "").strip().upper()
    action = str(body.get("action") or "").strip().lower()
    note = str(body.get("note") or "")[:200]
    if not a or not b or a == b:
        raise HTTPException(400, "two different profile ids are required")
    if action == "different_people":
        record = duplicate_pairs.dismiss(a, b, note=note)
        MAUD.audit("duplicate_pair_dismissed", "admin", {"pair": record["pair"], "note": note})
        if not record.get("saved"):
            raise HTTPException(500, "the decision could not be stored")
        return {"success": True, "action": action, "pair": record["pair"], "saved": True,
                "message_en": "Marked as different people. This pair will not come back.",
                "message_telugu": "వేరే వ్యక్తులు అని గుర్తించాం. ఈ జంట మళ్లీ కనిపించదు."}
    if action == "same_person":
        first, second = _find_user(a), _find_user(b)
        if not first or not second:
            raise HTTPException(404, "one of the profiles was not found")
        newer = max((first, second), key=lambda u: str(u.get("created_at") or ""))
        older = second if newer is first else first
        newer["is_banned"] = True
        newer["is_approved"] = False
        newer["banned_at"] = datetime.utcnow().isoformat()
        newer["banned_reason"] = ("duplicate of %s" % older.get("tsap_id"))[:200]
        # Resolving the pair, either way, must stop it coming back: a decision
        # that leaves the row in the queue is a row staff press again next week.
        duplicate_pairs.decide(a, b, "same_person", note=note)
        MAUD.audit("duplicate_pair_same_person", "admin",
                   {"kept": older.get("tsap_id"), "banned": newer.get("tsap_id"), "note": note})
        return {"success": True, "action": action, "kept": older.get("tsap_id"),
                "banned": newer.get("tsap_id"),
                "message_en": "%s kept, %s banned as the newer duplicate." % (older.get("tsap_id"), newer.get("tsap_id")),
                "message_telugu": "%s ఉంచాం, కొత్త ప్రొఫైల్ %s నిషేధించాం." % (older.get("tsap_id"), newer.get("tsap_id"))}
    if action == "not_sure":
        return {"success": True, "action": action, "pair": duplicate_pairs.pair_key(a, b),
                "message_en": "Left open for another look.",
                "message_telugu": "మళ్లీ చూడడానికి తెరిచే ఉంచాం."}
    raise HTTPException(400, "action must be same_person, different_people or not_sure")


@app.get("/api/moderation/queue")
def api_moderation_queue(limit: int = 50, request: Request = None):
    """The one staff queue: open reports first, then trust signals.

    Signals used to live only on /api/trust/queue, which no screen called, so a
    flagged profile reached nobody. They are merged here because this is the queue
    staff open. Reports are unchanged and still first."""
    require_admin(request, staff_ok=True)
    try:
        _signals = _trust_queue(limit).get("items") or []
    except Exception:
        _signals = []
    return safety.moderation_queue(DB_REPORTS, DB_USERS, limit, signals=_signals,
                                   member_state=member_state)


@app.post("/api/moderation/resolve/{report_id}")
def api_moderation_resolve(report_id: str, payload: dict = None, request: Request = None):
    role = require_admin(request, staff_ok=True)
    # Cookie-authenticated callers must meet the same CSRF boundary as the
    # control panel. Explicit legacy API credentials remain supported.
    session = CONTROL_AUTH.session(request)
    if session and session.get("sid") != "api_key_session":
        if not CONTROL_AUTH.csrf_valid(request, session):
            raise HTTPException(403, "CSRF validation failed")
    d = payload or {}
    action = str(d.get("action", "")).strip().lower()
    note = str(d.get("note", ""))[:300]
    if action == "ban" and role != "owner":
        raise HTTPException(403, "Only an owner may permanently ban a profile")
    selected = next((report for report in DB_REPORTS if isinstance(report, dict)
                     and str(report.get("id", "")) == str(report_id)), {})
    target_id = str(selected.get("target_id", ""))
    users_before = [(user, copy.deepcopy(user)) for user in DB_USERS
                    if target_id and str(user.get("tsap_id", "")) == target_id]
    reports_before = [(report, copy.deepcopy(report)) for report in DB_REPORTS
                      if isinstance(report, dict) and (report is selected or
                         (target_id and str(report.get("target_id", "")) == target_id
                          and str(report.get("status", "")) == "open"))]
    ok, msg, rec = safety.resolve_report(report_id, action, note,
                                         reports=DB_REPORTS, users=DB_USERS)
    if not ok:
        raise HTTPException(400, msg)
    if not _persist_core_state():
        for current, before in users_before + reports_before:
            current.clear()
            current.update(before)
        raise HTTPException(503, "Report resolution could not be saved safely. Please retry.")
    CONTROL_AUTH.audit("legacy_report_resolve", session.get("username", role) if session else role,
                       request, report_id=report_id, moderation_action=action, note=note)
    return {"success": True, "action": msg, "report": rec, "queue": safety.report_stats(DB_REPORTS)}


@app.post("/api/block")
def api_block(payload: dict, request: Request = None):
    """🚫 Block — safety first (blocked వల్ల profile/interest రెండు vaipula hide అవుతాయి)."""
    d = payload or {}
    me = clean(d.get("tsap_id") or d.get("owner"), 30, "tsap_id")
    you = clean(d.get("block_id") or d.get("blocked") or d.get("target_id"), 30, "block_id")
    require_owner(request, me)                     # 🛡️ WAVE 9: IDOR fix
    if not me or not you:
        validation_error("block_id", "⚠️ tsap_id + block_id (లేదా owner + blocked) పంపండి")
    if me == you:
        validation_error("block_id", "⚠️ మీరే మీకు block ఎందుకు 🙂")
    if not _find_user(me) or not _find_user(you):
        raise HTTPException(404, "Profile దొరకలేదు — TSAP ID check చెయ్యండి")
    _already = next((b for b in DB_BLOCKS
                     if (b.get("tsap_id") or b.get("owner")) == me
                     and (b.get("block_id") or b.get("blocked")) == you), None)
    if _already:
        return {"success": True, "already_blocked": True, "block": _already,
                "total_blocks": len(safety.block_list(me, DB_BLOCKS)),
                "message_telugu": "🚫 ఈ profile ముందు nunche block లో ఉంది"}
    ok, kind, rec = safety.block_user(me, you, clean(d.get("reason", ""), 120, "reason"), DB_BLOCKS)
    if not ok:
        raise HTTPException(400, kind)
    rec.setdefault("block_id", you)                 # safety module 'blocked' key vadachu — rendu unchey
    if not _persist_core_state():
        DB_BLOCKS[:] = [block for block in DB_BLOCKS if block is not rec]
        raise HTTPException(503, "Block could not be saved safely. Please retry.")
    contact_reveal.invalidate_pair(me, you)   # block kills outstanding contact QR tokens
    return {"success": True, "kind": kind, "block": rec,
            "total_blocks": len(safety.block_list(me, DB_BLOCKS)),
            "message_telugu": "🚫 Block చేశారు — వాళ్లు మీ profile chudalenu, interest కూడా pampalenru"}


@app.post("/api/unblock")
def api_unblock(payload: dict, request: Request = None):
    d = payload or {}
    me = clean(d.get("tsap_id") or d.get("owner"), 30, "tsap_id")
    you = clean(d.get("block_id") or d.get("blocked") or d.get("target_id"), 30, "block_id")  # WAVE 29: target_id alias (block tho consistency, silent no-op ban)
    require_owner(request, me)                     # 🛡️ WAVE 9: IDOR fix
    removed = [(index, block) for index, block in enumerate(DB_BLOCKS)
               if block.get("owner") == me and block.get("blocked") == you]
    ok, msg = safety.unblock_user(me, you, DB_BLOCKS)
    if ok and not _persist_core_state():
        # Restore original records and order, without replacing unrelated rows.
        for index, block in removed:
            DB_BLOCKS.insert(min(index, len(DB_BLOCKS)), block)
        raise HTTPException(503, "Unblock could not be saved safely. Please retry.")
    return {"success": ok, "kind": msg, "total_blocks": len(safety.block_list(me, DB_BLOCKS)),
            "message_telugu": "✅ Unblock అయ్యింది — ఇప్పుడు interest కూడా పంపొచ్చు" if ok else "ఈ user block list లో లేదు"}


@app.get("/api/blocks/{tsap_id}")
def api_blocks(tsap_id: str, request: Request = None):
    require_owner(request, tsap_id)   # 🛡️ WAVE 9: IDOR fix — own data matrame
    rows = safety.block_list(tsap_id, DB_BLOCKS)
    return {"tsap_id": tsap_id, "count": len(rows), "items": rows}


@app.post("/api/verify/request")
def api_verify_request(payload: dict, request: Request = None):
    """Refresh the caller's recorded verification evidence; never mutate another account."""
    d = payload or {}
    clean_id = clean(d.get("tsap_id", ""), 60, "tsap_id").strip().upper()
    # Authorise before looking the profile up. The lookup used to come first, so an
    # unauthenticated caller got 404 for an id that does not exist and 401 for one that
    # does - a member-id existence oracle on a route anyone can call, with ids minted as
    # MV%04d from 1000 (card_generator.py:56), which is a walkable space. The sibling
    # route below, GET /api/verification/{tsap_id}, has always had this order; this brings
    # the POST into line with it. Nothing writes before the guard, so moving it earlier
    # cannot break a write path.
    require_owner(request, clean_id)
    u = _find_user(clean_id)
    if not u:
        raise HTTPException(404, "Profile dorakaledu")
    kind = str(d.get("kind", "")).lower()
    ok, msg, _ = safety.set_verification(u, kind)
    if not ok:
        raise HTTPException(400, msg)
    _persist_core_state()
    badge = safety.verification_badge(u)
    return {"success": True, "kind": msg, "verification": badge,
            "message_telugu": "✅ %s — %s" % (badge["telugu"], badge["next_step_telugu"])}


@app.get("/api/verification/{tsap_id}")
def api_verification(tsap_id: str, request: Request = None):
    require_owner(request, tsap_id)   # 🛡️ WAVE 9: IDOR fix — own data matrame
    u = _find_user(tsap_id)
    if not u:
        raise HTTPException(404, "Profile dorakaledu")
    b = safety.verification_badge(u)
    return {"tsap_id": tsap_id, **b}


# ============================================================================
#  SOCIAL PREVIEW IMAGES (WhatsApp/Telegram link preview — reach booster)
# ============================================================================
def _og_generic_card() -> FileResponse:
    """The site card every share-card route falls back to.

    A share card's job is to answer with an image. A stale WhatsApp or Telegram
    link, a member who left, a profile still pending review and an id that never
    existed are all normal things for a link preview to ask about, and all of them
    used to get a JSON 404 that renders as a broken preview. They get the generic
    card with a 200 instead; only a malformed id is a caller error.
    """
    generic = preview.og_generic_png("మన వివాహ — Telugu Matrimony",
                                     "Telugu community options • TS + AP", name="site")
    if not generic or not os.path.exists(generic):
        raise HTTPException(503, "Preview image not available")
    return FileResponse(generic, media_type="image/png",
                        headers={"Cache-Control": "public, max-age=0, must-revalidate"})


@app.get("/api/og/profile/{tsap_id}.png")
def api_og_profile(tsap_id: str, request: Request = None):
    """The share card for a profile link: the site image, never member data.

    Link previews are fetched by anonymous crawlers and by caches keyed on the URL
    alone, so this path has to answer the same bytes to everyone. The member card used
    to be produced here for a signed-in viewer, which made one cache slot hold both the
    site image and a card carrying the member's name, community, education and star; the
    only thing keeping them apart was a Cache-Control directive. A path is a fact where
    a directive is a promise, so the member card moved to
    /api/og/profile/{tsap_id}/card.png and this path answers the site image always.
    """
    _og_id = str(tsap_id or "").strip().upper()
    if not _og_id or len(_og_id) > 40 or not all(ch.isalnum() or ch in "-_" for ch in _og_id):
        raise HTTPException(400, "Malformed profile id")
    # Unknown, deleted, renamed, pending, rejected and a perfectly ordinary member all
    # get the same image here, which is what keeps a crawler and a shared cache from
    # learning that an id exists.
    return _og_generic_card()


@app.get("/api/og/profile/{tsap_id}/card.png")
def api_og_profile_card(tsap_id: str, request: Request = None):
    """The member card, for the owner or a viewer the member named, and nobody else.

    Stricter than the profile payload on purpose: a payload is read in a session, a
    card is an image that can be saved and forwarded, so a public-mode profile is not
    by itself permission to fetch a picture of the member's record. The decision
    lives in profile_grants.card_visible_to so the rule, its log row and its reason
    are in one place. A caller with no session, another member without a grant and an
    id that does not exist all get the same 404, so the refusal cannot be used to
    learn that a member is there. Every answer on this path is private, no-store: a
    URL that can produce member data is not a URL a shared cache may hold.
    """
    _og_id = str(tsap_id or "").strip().upper()
    if not _og_id or len(_og_id) > 40 or not all(ch.isalnum() or ch in "-_" for ch in _og_id):
        raise HTTPException(400, "Malformed profile id")
    u = _find_user(tsap_id)
    if not _is_approved_profile(u):
        raise HTTPException(404, "Card not found")
    _og_viewer = _member_viewer(request)
    _og_viewer_id = str((_og_viewer or {}).get("tsap_id", "")).strip().upper()
    _og_owner_id = str(u.get("tsap_id", "")).strip().upper()
    if not _og_viewer_id:
        # No session, no card. The public path is the one a link preview uses.
        raise HTTPException(404, "Card not found")
    if not PROFILE_GRANTS.card_visible_to(_og_owner_id, _og_viewer_id, surface="og_profile"):
        # The same refusal an unknown id gets: a card path that answers differently for
        # a real member would be an existence oracle for the one surface that renders
        # their name, community, education and star.
        raise HTTPException(404, "Card not found")
    path = preview.og_profile_png(u)
    if not path or not os.path.exists(path):
        raise HTTPException(500, "Preview generate అవ్వలేదు (Pillow/font check చెయ్యండి)")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "private, no-store"})


@app.get("/api/og/porutham/{bride}/{groom}.png")
def api_og_porutham(bride: str, groom: str):
    """Retired: do not create a shareable image from an incomplete chart."""
    raise HTTPException(410, "Porutham preview images are retired; upload a real Jathakam for review")


@app.get("/api/og/site.png")
def api_og_site(title: str = "మన వివాహ — Telugu Matrimony", subtitle: str = "Telugu community options • TS + AP"):
    path = preview.og_generic_png(title, subtitle, name="site")
    if not path or not os.path.exists(path):
        raise HTTPException(500, "Preview generate అవ్వలేదు")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "public, max-age=3600"})



# ---------------------------------------------------------------------------
# 🏪 VENDOR ADS + PROMOTIONS — catering / photography / decorations / halls...
#    "Pelli sambandham related vaallaki promotions kooda cheyyali bestga"
# ---------------------------------------------------------------------------
# ============================================================================
# 🛡️ WAVE 9 — HARDENING / TRUST / ADVANCED ENDPOINTS
# ============================================================================
@app.get("/api/security/posture")
def security_posture_endpoint(request: Request = None):
    """Security posture: operator only. Public callers get the numbers policy only."""
    p = security_posture()
    p["numbers_policy_telugu"] = ("🔒 Public profile/search responses లో phone number చూపించము; accepted interest తర్వాత మాత్రమే "
                                  "restricted account flows లో contact access వస్తుంది. WhatsApp delivery హామీ లేదు.")
    p["data_practices_telugu"] = [
        "Public profile/search serializers contact fields ను omit లేదా mask చేస్తాయి; ఇది database/backups at-rest encryption హామీ కాదు.",
        "Consent log owner acceptance వల్ల contact access grant అయిన event ను నమోదు చేస్తుంది; WhatsApp delivery proof కాదు.",
        "Rate limits మరియు OTP checks abuse తగ్గించేందుకు controls మాత్రమే; అన్ని spam లేదా unwanted contact ను అడ్డుకుంటాయని హామీ లేదు.",
        "Admin routes role/key protected; production storage, backups మరియు access permissions ను operator వేరుగా secure చేయాలి.",
    ]
    if not is_admin(request):
        # Config values (auth mode, key flags, rate rules, token lifetime, header list) stay operator-only.
        return {"success": True, "restricted": True,
                **{k: v for k, v in p.items() if k.endswith("_telugu") or k == "numbers_policy"}}
    return p


@app.get("/api/auth/verify")
def auth_verify(request: Request = None):
    """Token valid aa? Frontend login state కి (ఎవరికీ token undo cheptundi, PII లేదు).

    Two different questions used to share one 401. "Nobody signed in" is not an
    authentication failure: every public page load asks this before anyone signs
    in, and a 401 made every anonymous visit log a failed request in the browser
    console. No credential now answers 200 with valid false. A credential that
    was actually presented and is wrong or expired stays a 401.
    """
    ident = token_from_request(request)
    if not ident:
        if not member_credential_presented(request):
            return {"success": True, "valid": False, "tsap_id": ""}
        return JSONResponse(status_code=401, content={"success": False, "valid": False,
                                                      "message_telugu": "🔒 Token లేదు/expire — OTP login చెయ్యండి"})
    u = _find_user(ident["tsap_id"])
    return {"success": True, "valid": True, "tsap_id": ident["tsap_id"],
            "expires_in_hours": int((ident["exp"] - datetime.utcnow().timestamp()) // 3600),
            "user": safe_user(u) if u else None,
            "admin_key_ok": is_admin(request)}


@app.post("/api/auth/demo-token")
def retired_demo_token(payload: dict = Body(default={}), request: Request = None):
    """Demo tokens could impersonate members; this endpoint is retired."""
    raise HTTPException(410, "Demo sign-in is retired. Use phone OTP or password login.")


@app.post("/api/auth/logout-everywhere")
def auth_logout_everywhere(payload: dict, request: Request, response: Response):
    """🔐 Phase 14 — user-initiated "log out of all devices": invalidates
    EVERY token issued to this account so far (phone lost/stolen, suspected
    account compromise, or just routine hygiene), not just the current
    session's cookie/localStorage. Requires the caller to already hold a
    currently-valid token for this exact account (require_owner) — this is
    a self-service action, not a way to log someone else out."""
    tsap_id = str((payload or {}).get("tsap_id") or "").strip().upper()
    if not tsap_id:
        raise HTTPException(400, "tsap_id ఇవ్వండి")
    u = _find_user(tsap_id)
    if not u:
        raise HTTPException(404, "Profile దొరకలేదు")
    require_owner(request, tsap_id)
    new_version = revoke_all_tokens(tsap_id)
    _clear_member_session_cookie(response)
    return {"success": True, "tsap_id": tsap_id, "token_version": new_version,
            "message_telugu": "🔐 అన్ని devices నుండి logout అయ్యారు — అన్ని browser sessions కూడా ముగిశాయి"}


@app.post("/api/admin/users/{tsap_id}/force-logout")
def admin_force_logout(tsap_id: str, request: Request):
    """🔐 Phase 14 — ADMIN: force-logout every session for a specific
    account (incident response for a reported/compromised profile) without
    needing the user's own credentials."""
    require_admin(request, staff_ok=True)
    u = _find_user(tsap_id)
    if not u:
        raise HTTPException(404, "Profile దొరకలేదు")
    new_version = revoke_all_tokens(tsap_id)
    return {"success": True, "tsap_id": tsap_id, "token_version": new_version,
            "message_telugu": f"🔐 {tsap_id} — అన్ని sessions force-logout అయ్యాయి"}


@app.get("/api/profile/{tsap_id}/quality")
def profile_quality(tsap_id: str, request: Request = None):
    """Return profile-completeness guidance only; it is not an identity or match score.

    Owner-only: completeness names the fields a member has not filled in, which is
    their private business. Every sibling endpoint on the requests page was already
    owner-gated; this one was not (found 2026-12-15 by a cross-member read test)."""
    require_owner(request, tsap_id)
    u = _find_user(tsap_id)
    if not u:
        raise HTTPException(404, "Profile dorakaledu")
    comp = profile_completeness(u)
    return {"tsap_id": tsap_id, "completeness": comp,
            "review": review_gate.state_block(u),
            "grade_telugu": "Profile‌లో సభ్యుడు అందించిన fields మాత్రమే completeness‌లో లెక్కించబడతాయి; అవి స్వతంత్రంగా verify చేయబడవు.",
            "grade_en": "Completeness counts profile fields supplied by the member; it does not independently verify them.",
            "photo_tip_telugu": "📸 స్పష్టమైన ఫోటో profile‌ను గుర్తించడంలో సహాయపడవచ్చు; visibility మీ privacy settings‌పై ఆధారపడి ఉంటుంది. ఫలితాలు మారవచ్చు.",
            "photo_tip_en": "📸 A clear photo may help identify the profile. Visibility depends on your privacy settings; results may vary."}


@app.post("/api/profile/{tsap_id}/submit-for-review")
def submit_profile_for_review(tsap_id: str, request: Request = None):
    """Member submits a complete profile for staff review.

    The bar is the named core set (review_gate.CORE_REVIEW_FIELDS), not a
    percentage. A refusal names the missing fields so the account page can show
    them; nothing is approved here and the profile stays invisible until staff
    approve it."""
    require_owner(request, tsap_id)
    u = _find_user(tsap_id)
    if not u:
        raise HTTPException(404, "Profile dorakaledu")
    before = copy.deepcopy(u)
    block = review_gate.submit(u)
    if not block["can_submit"]:
        raise HTTPException(400, {"reason": "PROFILE_INCOMPLETE", "review": block,
                                  "message_en": "Fill the missing fields before sending your profile for review.",
                                  "message_te": "రివ్యూకి పంపే ముందు మిగిలిన వివరాలు నింపండి."})
    # A resubmission has to land in the queue a reviewer actually works from. That
    # queue filters on status (control_profile_queue compares status), and
    # review_gate.submit only sets review_state, so a rejected member's resubmit
    # used to leave status "rejected": the member was told it went for review and
    # no reviewer ever saw it. Put it back to "pending", which is the state every
    # new profile enters review in, and keep the rejection on record for audit -
    # the note is not overwritten and the prior status is kept.
    if str(u.get("status") or "").strip().lower() == "rejected":
        u["status_before_resubmit"] = "rejected"
        u["resubmitted_at"] = datetime.now(timezone.utc).isoformat()
        u["status"] = "pending"
    if not _persist_core_state():
        u.clear(); u.update(before)
        raise HTTPException(503, "Your submission could not be saved safely. Please try again.")
    return {"success": True, "review": block}


@app.get("/api/facets")
def search_facets_endpoint(gender: Optional[str] = None, limit: int = 12, request: Request = None):
    """🔎 Search UI chips కి counts (caste/district/education/job) — advanced filter UX."""
    limit = clamp_int(limit, "limit", 1, 30, 12)
    if not _public_member_counts_allowed() and not _caller_signed_in(request):
        return {"total": 0,
                "facets": {"caste": [], "district": [], "education": [], "job": [],
                           "marital_status": [], "state": [], "star": []},
                "signin_required": True,
                "note_telugu": "🔒 ఈ counts చూడాలంటే లాగిన్ చేయండి — నమోదు ఉచితం."}
    items = [u for u in DB_USERS if _is_approved_profile(u)]
    if gender:
        items = [u for u in items if str(u.get("gender", "")).lower() == clean(gender, 10).lower()]
    return {"total": len(items), "facets": search_facets(items, limit),
            "note_telugu": "ఈ counts ఇప్పుడు ఉన్న profiles batti — filter click చేసి చూడండి"}


@app.get("/api/templates/interest")
def interest_template_list():
    """💬 Ready-made Telugu interest messages (spam తక్కువ, response ఎక్కువ)."""
    return {"templates": quality_templates(),
            "tip_telugu": "సందేశాన్ని సంక్షిప్తంగా, గౌరవంగా మీ మాటల్లో రాయండి; పునరావృత సందేశాలు spam‌గా పరిగణించబడవచ్చు. Reply వస్తుందనే హామీ లేదు.",
            "rule_telugu": "Copy చేసి మీ style లో edit cheskovachu — numbers ee stage లో ఇవ్వము (consent తో తర్వాత)"}


@app.post("/api/saved-searches")
def saved_search_create(payload: dict = Body(default={}), request: Request = None):
    """Save owner-private search criteria; notifications require explicit opt-in."""
    d = payload or {}
    tsap_id = clean(d.get("tsap_id"), 30, "tsap_id")
    require_owner(request, tsap_id)
    if not _find_user(tsap_id):
        raise HTTPException(404, "Mee profile dorakaledu")
    alert_enabled = req_bool(d.get("alert", False))
    if alert_enabled and not req_bool(d.get("alert_consent_confirmed", False)):
        validation_error("alert_consent_confirmed", "⚠️ WhatsApp alerts కోసం స్పష్టమైన సమ్మతి అవసరం")
    try:
        rec = save_search(tsap_id, d.get("name", ""), d.get("filters") or {}, alert=alert_enabled, request_id=d.get("request_id", ""))
    except RuntimeError as exc:
        if str(exc).startswith("persistence_failed"):
            raise HTTPException(503, "Saved search could not be saved safely. Please try again.")
        raise
    alert_enabled = bool(rec.get("alert"))
    message_telugu = ("🔔 Search save అయ్యింది — మీరు alerts‌కు సమ్మతి ఇచ్చారు"
                      if alert_enabled else "🔒 Search మీ ఖాతాలో మాత్రమే save అయ్యింది; notifications ఆఫ్‌లో ఉన్నాయి")
    message_en = ("Search saved. Alerts were explicitly enabled."
                  if alert_enabled else "Search saved privately to your account; notifications are off.")
    return {"success": True, "search": rec, "total": len(saved_for(tsap_id)),
            "message_telugu": message_telugu, "message_en": message_en,
            "alert_enabled": alert_enabled}


def _saved_search_candidates(owner_id: str):
    """Mirror public search visibility for previews and alerts; never expose pending or blocked members."""
    return [u for u in DB_USERS if _is_approved_profile(u)
            and not safety.is_blocked(owner_id, str(u.get("tsap_id") or ""), DB_BLOCKS)]


@app.get("/api/saved-searches/{tsap_id}")
def saved_search_list(tsap_id: str, request: Request = None):
    require_owner(request, tsap_id)
    rows = saved_for(tsap_id)
    candidates = _saved_search_candidates(tsap_id)
    out = []
    for r in rows:
        fresh = new_matches_for(r, candidates, exclude=[tsap_id], limit=5)
        out.append({**r, "new_matches": len(fresh), "sample": [safe_user(x) for x in fresh[:3]]})
    return {"tsap_id": tsap_id, "count": len(out), "searches": out}


@app.put("/api/saved-searches/{tsap_id}/{search_id}")
def saved_search_update(tsap_id: str, search_id: str, payload: dict = Body(default={}), request: Request = None):
    require_owner(request, tsap_id)
    d = payload or {}
    if "alert" not in d:
        validation_error("alert", "⚠️ Alert setting ఇవ్వండి")
    alert_enabled = req_bool(d.get("alert"))
    if alert_enabled and not req_bool(d.get("alert_consent_confirmed", False)):
        validation_error("alert_consent_confirmed", "⚠️ WhatsApp alerts కోసం స్పష్టమైన సమ్మతి అవసరం")
    try:
        rec = set_search_alert(tsap_id, search_id, alert_enabled)
    except RuntimeError as exc:
        if str(exc).startswith("persistence_failed"):
            raise HTTPException(503, "Saved-search alert setting could not be saved safely. Please try again.")
        raise
    if not rec:
        raise HTTPException(404, "Ee search dorakaledu")
    enabled = bool(rec.get("alert"))
    return {"success": True, "search_id": search_id, "alert_enabled": enabled,
            "message_telugu": ("🔔 ఈ search‌కు alerts ఆన్ చేశారు" if enabled else "🔒 ఈ search‌కు notifications ఆఫ్ చేశారు"),
            "message_en": ("Alerts are enabled for this search." if enabled else "Notifications are off for this search.")}


@app.delete("/api/saved-searches/{tsap_id}/{search_id}")
def saved_search_delete(tsap_id: str, search_id: str, request: Request = None):
    require_owner(request, tsap_id)
    try:
        ok = delete_search(tsap_id, search_id)
    except RuntimeError as exc:
        if str(exc).startswith("persistence_failed"):
            raise HTTPException(503, "Saved search could not be deleted safely. Please try again.")
        raise
    if not ok:
        raise HTTPException(404, "Ee search dorakaledu")
    return {"success": True, "message_telugu": "🗑️ Search delete అయ్యింది", "message_en": "Saved search deleted."}


@app.post("/api/saved-searches/{tsap_id}/alerts")
def saved_search_alerts(tsap_id: str, request: Request = None):
    """కొత్త matches ని WhatsApp కి pampu (anti-ban gap తో) — 'saved search alert'."""
    require_owner(request, tsap_id)
    u = _find_user(tsap_id)
    if not u:
        raise HTTPException(404, "Mee profile dorakaledu")
    total = 0
    skipped = 0
    details = []
    candidates = _saved_search_candidates(tsap_id)
    wa_mode = publish_config()["wa_mode"]
    for r in saved_for(tsap_id):
        alert_enabled = r.get("alert") in (True, 1, "1", "true", "yes", "on")
        if not alert_enabled or not str(r.get("alert_consent_at") or "").strip():
            skipped += 1
            continue
        fresh = new_matches_for(r, candidates, exclude=[tsap_id], limit=5)
        if not fresh:
            continue
        total += len(fresh)
        names = ", ".join(x.get("full_name", x.get("tsap_id", "")) for x in fresh[:3])
        txt = (f"🔔 {r['name']} — మీ saved search కి {len(fresh)} కొత్త profiles dorikayi!\n{names}\n"
               f"Chudataniki: manavivaha.in/matches?search={r['search_id']}")
        q = {"queued": False}
        if wa_mode != "off":
            q = enqueue_whatsapp([u.get("phone", "")], txt, priority=1, kind="saved_search_alert")
        if q.get("queued"):
            try:
                mark_alerted(r, [x["tsap_id"] for x in fresh])
            except RuntimeError as exc:
                if str(exc).startswith("persistence_failed"):
                    raise HTTPException(503, "Saved-search alert state could not be saved safely. Please try again.")
                raise
        details.append({"search_id": r["search_id"], "new_matches": len(fresh), "queued": bool(q.get("queued")),
                        "text": txt})
    alerts_queued = sum(1 for item in details if item.get("queued"))
    if alerts_queued:
        message_telugu = f"🔔 {alerts_queued} saved search alerts WhatsApp queue లో పెట్టాం"
        message_en = f"{alerts_queued} saved-search alert(s) queued for WhatsApp."
    elif total and wa_mode == "off":
        message_telugu = "ℹ️ కొత్త matches ఉన్నాయి, కానీ WhatsApp ప్రస్తుతం ఆఫ్‌లో ఉంది — queue చేయలేదు"
        message_en = "New matches are available, but WhatsApp is off; no alerts were queued."
    elif skipped:
        message_telugu = "🔒 Alerts ఆఫ్‌లో ఉన్నాయి లేదా స్పష్టమైన సమ్మతి లేదు; ఏ notification పంపలేదు"
        message_en = "Alerts are off or explicit consent is missing; no notifications were sent."
    else:
        message_telugu = "ℹ️ ఇప్పుడు కొత్త matches లేవు — filters మార్చి మళ్లీ చూడండి"
        message_en = "There are no new saved-search matches right now."
    return {"success": True, "alerts_sent": alerts_queued, "alerts_queued": alerts_queued,
            "alerts_skipped": skipped, "new_matches_total": total, "details": details,
            "message_telugu": message_telugu, "message_en": message_en}


@app.get("/api/consent/log/{tsap_id}")
def consent_log_endpoint(tsap_id: str, request: Request = None):
    """
    Owner-only record of contact-access grants/declines; this does not prove WhatsApp delivery.
    """
    require_owner(request, tsap_id)
    rows = consent_for(tsap_id)
    safe_rows = [{"at": r.get("at"), "action": r.get("action"),
                  "with": mask_phone(str(r.get("other_id", ""))[-10:]) if str(r.get("other_id", "")).isdigit() else r.get("other_id"),
                  "request_id": r.get("request_id"),
                  "contact_access_granted": bool(r.get("contact_access_granted", r.get("numbers_exchanged", False)))}
                 for r in rows]
    return {"tsap_id": tsap_id, "count": len(safe_rows), "consents": safe_rows,
            "policy_telugu": "ఈ operational ledger owner acceptance వల్ల contact access ఇచ్చిన/నిరాకరించిన events మాత్రమే చూపిస్తుంది; WhatsApp delivery proof కాదు. గరిష్ఠంగా తాజా 5,000 events నిల్వ ఉంటాయి; age-based auto-purge అమలు కాలేదు.",
            "your_rights_telugu": ["Stored-data access/correction/erasure request కోసం /privacy లోని contact ను సంప్రదించండి; request స్వయంగా instant erasure కాదు",
                                   "Block చేసిన profiles కు మీ data కనిపించదు; ఇది stored records erase చేయదు",
                                   "Contact details public profile/search లో ఉండవు; accepted request తర్వాత account flows లో కనిపించవచ్చు"]}


@app.get("/api/admin/abuse")
def admin_abuse(request: Request = None):
    """🚨 Abuse dashboard — rate limits, OTP locks, webhook attacks, validation errors."""
    require_admin(request)
    snap = abuse_snapshot()
    snap["otp_active"] = len(DB_OTPS)
    snap["verified_phones"] = len(VERIFIED_PHONES)
    snap["duplicate_phone_accounts"] = len([u for u in DB_USERS if u.get("duplicate_phone")])
    snap["consent_events"] = len(CONSENT_LEDGER)
    snap["message_telugu"] = "ఈ numbers periguthunte attack/spam — rate limit tight చెయ్యండి (TSAP_RATE_LIMIT)"
    return snap


@app.get("/api/trust/board")
def trust_board():
    """Retired: synthetic trust leaderboards overstated what profile checks establish."""
    raise HTTPException(410, "This trust leaderboard has been retired. Verification checks are listed individually.")


@app.get("/api/vendors/categories")
def vendor_categories():
    """18 vendor categories (Telugu names తో) + active counts."""
    return {"success": True, "count": len(VENDOR_CATEGORIES), "categories": VENDOR_CATEGORIES,
            "headline": "పెళ్లి సంబంధం related అన్నీ services — ఒకటే చోట"}


@app.get("/api/vendors/stats")
def vendor_stats_api():
    return {"success": True, **vendor_stats()}


@app.get("/api/vendors/packages")
def vendor_packages():
    """🏷️ Share kits, directory listings and placements with separate terms, plus add-ons/slots."""
    return {"success": True, **vendor_packages_public()}


@app.get("/api/vendors/ads")
def vendor_ads(slot: str = "home_top_banner", limit: int = 2, track: bool = True):
    """📢 Ad rotation (paid-first weighted). Site home/strips లో vaadutunnam."""
    result = ad_rotation(slot, limit=min(max(limit, 1), 6), track=track)
    if not result.get("ok", True):
        raise HTTPException(503, result.get("message_telugu", "Ad metrics could not be saved safely."))
    return {"success": True, **result}


@app.get("/api/vendors")
def vendor_list(category: str = "", district: str = "", city: str = "", q: str = "",
                limit: int = 60, include_inactive: bool = False):
    """🏪 Vendor directory — category/district/city/search filters (paid-first order)."""
    # WAVE 25: public = active-approved ONLY (pending/spam numbers leak avvakudadu)
    return {"success": True, **vendors_directory(category=category, district=district, city=city,
                                                 q=q, limit=min(max(limit, 1), 200),
                                                 include_inactive=False)}


@app.post("/api/vendors/register")
def vendor_register(payload: Dict[str, Any] = Body(default={})):
    """
    🏪 Vendor signup (catering/photography/decoration/hall...) → pending → admin approve.
    Body: {business_name, category, phone, city, district, state, package, about, price_range...}
    """
    res = register_vendor(payload or {})
    if res.get("ok"):
        # 🔐 WAVE 9 — vendor dashboard token (X-Vendor-Token) — own data matrame chudochu
        # 🐞 FIX: register_vendor() "vendor_id" ni **top-level** lo isthundi (res["vendor"] lo కాదు)
        _vid = (res.get("vendor_id") or (res.get("vendor") or {}).get("vendor_id")
                or (res.get("vendor") or {}).get("id") or "")
        if _vid:
            res["vendor_token"] = vendor_token(_vid)
            res.setdefault("note_telugu", "🔐 ఈ vendor_token save చెయ్యండి — మీ dashboard (impressions/clicks/leads) కి కావాలి")
    if not res.get("ok"):
        return JSONResponse(status_code=400, content={"success": False, **res})
    # Optional admin notification queue; enqueue is not a delivery confirmation.
    try:
        admin_no = os.getenv("ADMIN_WHATSAPP_NUMBER", "").strip()
        v = res["vendor"]
        _txt = ("🏪 *NEW VENDOR REQUEST*\n%s (%s)\n📍 %s, %s\n📞 %s\n💼 Package: %s = ₹%d\n"
                "Vendor ID: %s\n\nOwner operations portal లో receipt/bank record సరిపోల్చి రివ్యూ చేయండి. "
                "Owner session + CSRF అవసరం; payment/listing రివ్యూ identity verification కాదు." %
                (v["business_name"], v["category_te"], v["city"], v["district"],
                 v["phone"], res["package"]["name"], res["amount"], v["id"]))
        if admin_no and publish_config()["wa_mode"] != "off":
            _admin_queue = enqueue_whatsapp([admin_no], _txt, priority=0, kind="vendor_request")
            res["admin_notification_queued"] = bool(_admin_queue.get("queued"))
        else:
            res["admin_notification_queued"] = False
    except Exception as e:
        res["notify_error"] = str(e)[:100]
    return {"success": True, **res}


def _require_active_public_vendor(vendor_id: str) -> dict:
    """Resolve only a currently active, unexpired vendor listing for public routes."""
    import vendors as VND
    vendor = next((x for x in VND.VENDORS if x.get("id") == vendor_id), None)
    if not VND.is_active_listing(vendor):
        raise HTTPException(404, "Active vendor listing not found")
    return vendor


@app.get("/api/vendors/{vendor_id}")
def vendor_detail(vendor_id: str, track: bool = False):
    """Public detail for active vendor listings only."""
    v = _require_active_public_vendor(vendor_id)
    if track:
        result = track_vendor_click(vendor_id, source="detail")
        if not result.get("ok"):
            raise HTTPException(404, "Active vendor listing not found")
    same_cat = [x for x in __import__("vendors").VENDORS
                if x.get("category") == v.get("category") and vendor_is_active_listing(x) and x.get("id") != vendor_id][:4]
    return {"success": True, "vendor": public_vendor(v), "package": VENDOR_PACKAGES and
            {p["code"]: p for p in VENDOR_PACKAGES}.get(v.get("package"), {}),
            "similar": [public_vendor(x) for x in same_cat],
            "review_note_telugu": "ఈ directory customer review/rating certification కాదు. Booking ముందు vendor వివరాలు, ధర, లభ్యతను నేరుగా నిర్ధారించండి."}


@app.get("/api/vendors/{vendor_id}/dashboard")
def vendor_dash(vendor_id: str, request: Request = None):
    """📊 Vendor performance: impressions, clicks, enquiries, days left, upsell."""
    require_vendor(request, vendor_id)   # 🛡️ WAVE 9: vendor token lekunda 401 (vendor data leak fix)
    d = vendor_dashboard(vendor_id)
    if not d.get("ok"):
        raise HTTPException(404, "Vendor dorakaledi")
    return {"success": True, **d}


@app.get("/api/vendors/{vendor_id}/kit")
def vendor_share_kit(vendor_id: str, variant: int = 0, request: Request = None):
    """Owner-only share-kit materials; a promo-kit purchase is not a public listing."""
    require_vendor(request, vendor_id)
    import vendors as VND
    vendor = next((x for x in VND.VENDORS if x.get("id") == vendor_id), None)
    if not vendor or str(vendor.get("package", "")).upper() not in VENDOR_SHARE_KIT_CODES:
        raise HTTPException(404, "Share kit not found")
    if vendor.get("status") != "kit_ready":
        raise HTTPException(409, "Share kit is not ready; payment-reference review may still be pending")
    if not VND.is_ready_share_kit(vendor):
        raise HTTPException(410, "Private share-kit access has expired")
    result = promo_post(vendor, variant=variant)
    result.update({
        "success": True,
        "kit_ready": True,
        "package": VND.PACKAGE_MAP.get(vendor.get("package"), {}),
        "vendor": public_vendor(vendor),
        "expires_at": vendor.get("expires_at", ""),
        "poster_square": "/api/vendors/%s/kit/poster.png?style=square" % vendor_id,
        "poster_status": "/api/vendors/%s/kit/poster.png?style=status" % vendor_id,
    })
    return result


@app.get("/api/vendors/{vendor_id}/kit/poster.png")
def vendor_share_kit_poster(vendor_id: str, style: str = "square", request: Request = None):
    """Owner-only PNG generation for an approved share-kit package."""
    require_vendor(request, vendor_id)
    import vendors as VND
    vendor = next((x for x in VND.VENDORS if x.get("id") == vendor_id), None)
    if (not vendor or str(vendor.get("package", "")).upper() not in VENDOR_SHARE_KIT_CODES
            or vendor.get("status") != "kit_ready"):
        raise HTTPException(404, "Ready share kit not found")
    if not VND.is_ready_share_kit(vendor):
        raise HTTPException(410, "Private share-kit access has expired")
    try:
        import vendor_kit
        path = vendor_kit.vendor_poster(vendor, style=("status" if style == "status" else "square"))
        return FileResponse(path, media_type="image/png",
                            filename="manavivaha-share-kit-%s-%s.png" % (vendor_id, style))
    except Exception as e:
        raise HTTPException(500, "Poster generate avvaledu: %s" % str(e)[:120])


@app.get("/api/vendors/{vendor_id}/promo")
def vendor_promo(vendor_id: str, variant: int = 0):
    """📝 Telugu promo post (Telegram + WhatsApp ready) + poster text."""
    v = _require_active_public_vendor(vendor_id)
    return {"success": True, **promo_post(v, variant=variant),
            "poster_square": "/api/vendors/%s/poster.png?style=square" % vendor_id,
            "poster_status": "/api/vendors/%s/poster.png?style=status" % vendor_id}


@app.get("/api/vendors/{vendor_id}/poster.png")
def vendor_poster_png(vendor_id: str, style: str = "square"):
    """🖼️ Vendor promo poster (QR తో) — square / status."""
    v = _require_active_public_vendor(vendor_id)
    try:
        import vendor_kit
        path = vendor_kit.vendor_poster(v, style=("status" if style == "status" else "square"))
        return FileResponse(path, media_type="image/png",
                            filename="manavivaha-vendor-%s-%s.png" % (v.get("id"), style))
    except Exception as e:
        raise HTTPException(500, "Poster generate avvaledu: %s" % str(e)[:120])


@app.post("/api/vendors/{vendor_id}/lead")
def vendor_lead_api(vendor_id: str, payload: Dict[str, Any] = Body(default={})):
    """Store an enquiry; WhatsApp notifications are queued only when explicitly configured."""
    res = vendor_lead(vendor_id, payload or {})
    if not res.get("ok"):
        if res.get("reason") == "persistence_failed":
            return JSONResponse(status_code=503, content={"success": False, **res})
        status_code = 404 if res.get("reason") in {"not_found", "not_active"} else 400
        return JSONResponse(status_code=status_code, content={"success": False, **res})
    try:
        v = res["vendor"]
        _to_vendor = res["vendor_whatsapp_text"]
        _phone = "".join(ch for ch in str(v.get("whatsapp_link", "")) if ch.isdigit())[2:12]
        _vend = next((x for x in __import__("vendors").VENDORS if x.get("id") == vendor_id), None)
        vnum = vendor_whatsapp_number(_vend or {})
        if vnum and publish_config()["wa_mode"] != "off":
            _vendor_queue = enqueue_whatsapp([vnum], _to_vendor, priority=0, kind="vendor_lead")
            res["vendor_notification_queued"] = bool(_vendor_queue.get("queued"))
        else:
            res["vendor_notification_queued"] = False
        admin_no = os.getenv("ADMIN_WHATSAPP_NUMBER", "").strip()
        if admin_no and publish_config()["wa_mode"] != "off":
            _admin_queue = enqueue_whatsapp([admin_no], "📩 Vendor enquiry: %s ← %s (%s)"
                                            % (v.get("business_name"), payload.get("name"), payload.get("phone")),
                                            priority=1, kind="vendor_lead_admin")
            res["admin_notification_queued"] = bool(_admin_queue.get("queued"))
    except Exception as e:
        res["notify_error"] = str(e)[:100]
    # Return additional matching vendor listings when available; no outbound message is implied.
    try:
        import vendors as _vmod
        _v = next((x for x in _vmod.VENDORS if x.get("id") == vendor_id), None)
        if _v:
            _more = [public_vendor(x) for x in _vmod.VENDORS
                     if x.get("category") == _v.get("category") and vendor_is_active_listing(x)
                     and x.get("id") != vendor_id][:3]
            res["more_options"] = _more
            if _more:
                res["compare_telugu"] = "Rate compare చెయ్యండి — %s category లో ఇంకా %d vendors ఉన్నారు మన side" % (
                    _v.get("category_te"), len(_more))
    except Exception:
        pass
    return {"success": True, **res}


@app.post("/api/vendors/{vendor_id}/click")
def vendor_click(vendor_id: str, source: str = ""):
    res = track_vendor_click(vendor_id, source)
    if not res.get("ok"):
        raise HTTPException(404, "Active vendor listing not found")
    return {"success": True, **res}


@app.get("/api/admin/vendors")
def admin_vendor_list(status: str = "pending", token: str = "", request: Request = None):
    """Legacy alias: vendor-review data still requires an owner session cookie."""
    _control_owner_session_guard(request)
    return {"success": True, **vendor_queue(status)}


@app.post("/api/admin/vendors/{vendor_id}/action")
def admin_vendor_action(vendor_id: str, action: str, package: str = "", utr: str = "",
                        reason: str = "", token: str = "", request: Request = None):
    """Legacy alias: every vendor-review mutation requires owner session + CSRF."""
    _control_owner_session_guard(request, mutating=True)
    if action == "approve":
        res = activate_vendor(vendor_id, package=package, utr=utr)
    elif action == "reject":
        res = reject_vendor(vendor_id, reason)
    elif action == "expire":
        v = next((x for x in __import__("vendors").VENDORS if x.get("id") == vendor_id), None)
        if not v:
            raise HTTPException(404, "Vendor dorakaledi")
        previous = copy.deepcopy(v)
        v["status"] = "expired"
        if not vendors_save_state().get("ok"):
            v.clear()
            v.update(previous)
            res = {"ok": False, "reason": "persistence_failed",
                   "message_telugu": "⚠️ Vendor expiry could not be saved safely. Please try again."}
        else:
            res = {"ok": True, "vendor": v, "message_telugu": "⏳ %s listing expire చేశాం" % v.get("business_name")}
    else:
        return JSONResponse(status_code=400, content={"success": False, "reason": "bad_action"})
    if not res.get("ok"):
        status_code = 503 if res.get("reason") == "persistence_failed" else 400
        return JSONResponse(status_code=status_code, content={"success": False, **res})
    return {"success": True, **res}


@app.get("/api/admin/vendors/revenue/summary")
def admin_vendor_revenue(token: str = "", request: Request = None):
    """Legacy alias: vendor revenue is owner-session protected."""
    _control_owner_session_guard(request)
    return {"success": True, **vendor_revenue()}


@app.get("/api/welcome-pack/{tsap_id}")
def welcome_pack_get(tsap_id: str, request: Request = None):
    """
    🎁 Mee welcome pack — 3 profiles + caste channel links (Telegram + WhatsApp).
    Owner-only (mee token tho). WhatsApp tho pampina message kooda ikkada chudochu.
    """
    _require_session_before_lookup(request)
    user = _user_or_404(tsap_id)
    require_owner(request, tsap_id)
    opposite = "Bride" if user.get("gender") == "Groom" else "Groom"
    cands = [u for u in DB_USERS if str(u.get("gender", "")) == opposite
             and str(u.get("tsap_id", "")) != tsap_id
             and _is_approved_profile(u)
             and not safety.is_blocked(tsap_id, str(u.get("tsap_id", "")), DB_BLOCKS)]
    rows = [{"profile": row["profile"]}
            for row in topmatch.find_top_matches_v2(user, cands, limit=3)]
    pack = build_welcome_pack(user, tsap_id, rows, directory_links=_public_channel_links())
    pack["queue"] = user.get("welcome_pack_queue", {"queued": False,
                                                    "note_telugu": "Register లో queue అవ్వలేదు — resend చెయ్యండి"})
    return {"success": True, **pack_public(pack)}


@app.post("/api/welcome-pack/{tsap_id}/resend")
def welcome_pack_resend(tsap_id: str, request: Request = None):
    """🔁 3 profiles + caste channel links ని మళ్లీ మీ WhatsApp కి pampu (owner-only)."""
    _require_session_before_lookup(request)
    user = _user_or_404(tsap_id)
    require_owner(request, tsap_id)
    opposite = "Bride" if user.get("gender") == "Groom" else "Groom"
    cands = [u for u in DB_USERS if str(u.get("gender", "")) == opposite
             and str(u.get("tsap_id", "")) != tsap_id
             and _is_approved_profile(u)
             and not safety.is_blocked(tsap_id, str(u.get("tsap_id", "")), DB_BLOCKS)]
    rows = [{"profile": row["profile"]}
            for row in topmatch.find_top_matches_v2(user, cands, limit=3)]
    pack = build_welcome_pack(user, tsap_id, rows, directory_links=_public_channel_links())
    phone = str(user.get("phone") or "").strip()
    res: Dict[str, Any] = {"queued": False}
    try:
        if phone and publish_config()["wa_mode"] != "off":
            res = enqueue_whatsapp([phone], pack["message_text"], priority=0, kind="welcome_pack_resend")
        else:
            res = {"queued": False, "reason": "whatsapp_mode_off" if phone else "phone_ledu",
                   "message_telugu": "WHATSAPP_MODE=bridge చేసి bridge connect చెయ్యండి — అప్పుడు resend పని చేస్తుంది"}
    except Exception as e:
        res = {"queued": False, "error": str(e)[:140]}
    res = _mask_queue_result(res, phone)
    user["welcome_pack_queue"] = res
    return {"success": True, "tsap_id": tsap_id, "queued": bool(res.get("queued")), "wa_result": res,
            "profiles": pack["profiles"], "channels": pack["channels"],
            "message_preview": pack["message_preview"],
            "message_telugu": ("✅ 3 profiles + caste channel links మళ్లీ పంపిస్తున్నాం"
                               if res.get("queued") else "⚠️ WhatsApp queue off — message ఇక్కడ చూడొచ్చు")}


@app.post("/api/admin/vendors/{vendor_id}/token")
def admin_vendor_token(vendor_id: str, request: Request = None):
    """
    🔐 Admin → vendor dashboard token (vendor token pogottukunte support ivvadaniki).
    Admin key tho matrame (X-Admin-Key). Vendor ki WhatsApp/phone tho pampistham.
    """
    require_admin(request)
    import vendors as _vmod_tok
    vendor = next((v for v in _vmod_tok.VENDORS if v.get("vendor_id") == vendor_id or v.get("id") == vendor_id), None)
    if not vendor:
        raise HTTPException(404, f"Vendor దొరకలేదు: {vendor_id}")
    _vid = vendor.get("vendor_id") or vendor.get("id")
    return {"success": True, "vendor_id": _vid, "vendor_token": vendor_token(_vid),
            "note_telugu": "🔐 ఈ token vendor కి పంపండి — వాళ్లు /vendors/" + str(_vid) + " లో dashboard చూడొచ్చు (token ఎవరికీ ivvakoodadu)"}


@app.get("/api/channels/links")
def channels_links(caste: str = "", gender: str = "", state: str = "", district: str = "",
                   religion: str = "Hindu", limit: int = 5):
    """📢 Caste-based channel links (Telegram + WhatsApp) — website లో చూపించడానికి (public, PII లేదు)."""
    prof = {"caste": clean(caste, 40, "caste"), "gender": clean(gender, 20, "gender"),
            "state": clean(state, 10, "state"), "district": clean(district, 40, "district"),
            "religion": clean(religion, 20, "religion")}
    public_directory_links = _public_channel_links()
    links = caste_channel_links(prof, limit=clamp_int(limit, "limit", 1, 10, 5),
                                directory_links=public_directory_links)
    if not str(caste or "").strip():
        note = "సమాజం, లింగం ఎంచుకుంటే registry లో configured URLs చూపిస్తాం; బయట availability తనిఖీ చేయలేదు."
    else:
        note = "ఇవి repository/admin configuration లోని URLs మాత్రమే; external channel availability లేదా posting frequency హామీ కాదు."
    return {"success": True, "channels": links, "stats": wa_links_stats(directory_links=public_directory_links),
            "external_status_checked": False, "note_telugu": note}


# ============================================================================
#  🚀 WAVE 11 — additional tools (gothram text comparison · stories · streak · push ·
#              voice · gamify · boost · support)
# ============================================================================
@app.get("/api/gothram/check")
def gothram_check(a: str, b: str, request: Request = None):
    """Compare only active public profiles; never expose their raw gothram or decide eligibility.

    Gothram is public under a member's default mode and withheld under per-viewer, so the
    answer to "same or different" is a disclosure of the field itself, one bit at a time:
    a caller learns whether a member they cannot see shares their gothram. The route asks
    the same visibility question /api/search asks for that field for that caller, so it
    stays public where the field is public and refuses where the member withheld it -
    with the same 404 the not-approved arm already returns, so the refusal says nothing
    about which reason applied.
    """
    a_id, b_id = str(a or "").strip().upper(), str(b or "").strip().upper()
    me, other = _find_user(a_id), _find_user(b_id)
    identity = token_from_request(request) if request is not None else None
    viewer_id = str((identity or {}).get("tsap_id") or "").strip().upper()
    if (not _is_approved_profile(me) or not _is_approved_profile(other)
            or safety.is_blocked(a_id, b_id, DB_BLOCKS)
            or not PROFILE_GRANTS.birth_public_visible(a_id, viewer_id, surface="gothram_check")
            or not PROFILE_GRANTS.birth_public_visible(b_id, viewer_id, surface="gothram_check")):
        raise HTTPException(404, "రెండు active, approved public profile IDs అవసరం")
    comparison = A11.gothram_check(me, other)
    return {"success": True, "a": a_id, "b": b_id,
            "same": comparison.get("same"), "blocked": False,
            "reason": comparison.get("reason", "details_unavailable"),
            "note_telugu": comparison.get("note_telugu", ""),
            "notice": comparison.get("notice", "Member-entered text comparison only; not a compatibility verdict.")}


# A story nudge is shown to members who have been here long enough, or who have a
# mutual connection, to have something real to share. It is a prompt, never a
# claim: nothing here says a match happened, that anyone was verified, or that a
# submitted story will be published.
STORY_PROMPT_MIN_DAYS = 30


@app.get("/api/stories/prompt")
def story_prompt(request: Request, tsap_id: str = ""):
    """Owner-only context for the "share your story" nudge.

    Answers only what the member's own record can answer: how long the profile
    has existed, whether an interest was mutually accepted, and what happened
    to stories they already sent. An unknown registration date stays unknown
    instead of being counted as time served.
    """
    tid = str(tsap_id or "").strip().upper()
    require_owner(request, tid)
    u = _find_user(tid)
    if not u:
        raise HTTPException(404, "మీ profile దొరకలేదు — ముందు register చెయ్యండి")

    raw_created = str(u.get("created_at", "") or "")
    try:
        member_days = (datetime.utcnow() - datetime.fromisoformat(raw_created.replace("Z", ""))).days
        days_known = member_days >= 0
    except Exception:
        member_days, days_known = 0, False

    accepted = 0
    for _row in DB_INTERESTS:
        if str(_row.get("status", "")).strip().lower() != "accepted":
            continue
        if tid in {str(_row.get("from_id", "")).strip().upper(), str(_row.get("to_id", "")).strip().upper()}:
            accepted += 1

    summary = A11.story_summary(tid)
    if summary["pending"]:
        reason = "already_pending"
    elif summary["approved"]:
        reason = "already_approved"
    elif accepted >= 1:
        reason = "accepted_interest"
    elif days_known and member_days >= STORY_PROMPT_MIN_DAYS:
        reason = "member_long_enough"
    else:
        reason = "not_yet"

    can_submit = reason in {"accepted_interest", "member_long_enough"}
    prompt = {
        "not_yet": (
            "💑 మీ story ఇంకా పంపలేదు",
            "You have not shared your story yet",
            "Members who have used the service for a while, or whose interest was accepted on "
            "both sides, get an invite to share theirs. Nothing is published without review.",
        ),
        "member_long_enough": (
            f"💑 {member_days} రోజులుగా మన వివాహలో ఉన్నారు — మీ story పంపండి",
            f"You have been here {member_days} days — share your story",
            "Members who have been here a while sometimes share how it went. It is optional, "
            "and it is reviewed before anything appears on the stories page.",
        ),
        "accepted_interest": (
            "💑 మీ interest ఒకరితో accept అయింది — జరిగింది చెప్పండి",
            "An interest was accepted on both sides — tell us how it went",
            "Only shares what your own account records: an accepted interest. Nothing about the "
            "conversation, the outcome or the other member is assumed or published.",
        ),
        "already_pending": (
            "⏳ మీ story రివ్యూలో ఉంది",
            "Your story is in review",
            "Review timing is not guaranteed, and review is not a promise to publish. You will "
            "see it on the stories page only if it is approved.",
        ),
        "already_approved": (
            "✅ మీ story stories page లో ఉంది — ధన్యవాదాలు",
            "Your story is on the stories page — thank you",
            "Shared stories keep only the words, names and district the member chose to give.",
        ),
    }[reason]

    return {
        "success": True,
        "tsap_id": tid,
        "member_days": member_days if days_known else None,
        "days_known": days_known,
        "min_days": STORY_PROMPT_MIN_DAYS,
        "accepted_interests": accepted,
        "stories": summary,
        "can_submit": can_submit,
        "reason": reason,
        "title_telugu": prompt[0],
        "title_en": prompt[1],
        "note_en": prompt[2],
        "note_telugu": {
            "not_yet": "కొంత కాలం పాటు వాడిన వారికి, లేదా interest రెండు వైపులా accept అయిన వారికి ఈ ఆహ్వానం కనిపిస్తుంది. రివ్యూ లేకుండా ఏదీ ప్రచురించబడదు.",
            "member_long_enough": "ఇది ఐచ్ఛికం. రివ్యూ తర్వాతే stories page లో కనిపిస్తుంది — ప్రచురణ హామీ కాదు.",
            "accepted_interest": "మీ account లో ఉన్నదే చూపిస్తాం: accept అయిన interest. సంభాషణ, ఫలితం, ఇతర సభ్యుల వివరాలు ఊహించి రాయము.",
            "already_pending": "రివ్యూ సమయం హామీ కాదు; approve అయితేనే stories page లో కనిపిస్తుంది.",
            "already_approved": "Story లో మీరు ఇచ్చిన మాటలు, పేర్లు, జిల్లా మాత్రమే ఉంటాయి.",
        }[reason],
        "share_url": "/stories",
        "verified_claim": False,
        "external_status_checked": False,
    }


@app.post("/api/stories/submit")
def story_submit(payload: dict, request: Request = None):
    """Accept a member-shared story for moderation; submission is not identity verification."""
    d = payload or {}
    require_owner(request, str(d.get("tsap_id", "")))
    u = _find_user(str(d.get("tsap_id", "")))
    if not u:
        raise HTTPException(404, "మీ profile దొరకలేదు — ముందు register చెయ్యండి")
    try:
        rec = A11.submit_story(str(d.get("tsap_id", "")), str(d.get("text", "")),
                               partner_id=str(d.get("partner_id", "")),
                               couple_names=str(d.get("couple_names", "")),
                               photo_url=str(d.get("photo_url", "")),
                               district=str(d.get("district", "")))
    except RuntimeError as exc:
        if str(exc).startswith("persistence_failed"):
            raise HTTPException(503, "Story could not be saved safely. Please try again.")
        raise
    return {"success": True, "story": rec,
            "message_telugu": "💑 మీ story రివ్యూ కోసం పంపబడింది. Approve అయితే /stories page‌లో కనిపిస్తుంది; రివ్యూ సమయం, ప్రచురణ హామీ కాదు."}


def _story_partner_hidden(rec: dict) -> bool:
    """A story stops being public when the partner it names stops being listed.

    The feed already hides a story whose submitter is no longer an approved
    member. It did not ask the same question about the partner, so a member who
    hid their profile stayed named as the other half of a couple in a story they
    are the subject of. Same predicate as the submitter filter, so nothing here
    is more permissive than the rest of the public surface.
    """
    partner = str((rec or {}).get("partner_id") or "").strip().upper()
    return bool(partner) and not _is_approved_profile(_find_user(partner))


def _public_story(rec: dict) -> dict:
    """Public story view: a submitter's profile identifiers never leave the server.

    The admin queue keeps them because moderators need to know who submitted a
    story; the public feed only needs the story, the names the submitter chose
    to give, and the district.
    """
    row = dict(rec or {})
    for key in ("tsap_id", "partner_id"):
        row.pop(key, None)
    return row


@app.get("/api/stories")
def stories_list(limit: int = 20):
    """Public member-submitted stories that were approved for display; approval is not verification."""
    rows = [row for row in A11.approved_stories(clamp_int(limit, "limit", 1, 50, 20))
            if _is_approved_profile(_find_user(str(row.get("tsap_id") or "").strip().upper()))
            and not _story_partner_hidden(row)]
    return {"success": True, "count": len(rows), "stories": [_public_story(row) for row in rows],
            "publication_note": "Stories are member-submitted and moderated for publication; identity and relationship details are not independently verified."}


@app.post("/api/stories/{story_id}/like")
def story_like(story_id: str):
    try:
        result = A11.like_story(story_id)
    except RuntimeError as exc:
        if str(exc).startswith("persistence_failed"):
            raise HTTPException(503, "Story like could not be saved safely. Please try again.")
        raise
    return {"success": True, **result}


@app.post("/api/admin/stories/{story_id}/action")
def admin_story_action(story_id: str, payload: dict = None, request: Request = None):
    """💑 Admin: story approve/reject (approve → share text ready)."""
    require_admin(request)
    d = payload or {}
    if not next((s for s in A11.STORIES if s.get("story_id") == story_id), None):
        raise HTTPException(404, "Story dorakaledu: %s" % story_id)
    try:
        rec = A11.review_story(story_id, str(d.get("action", "")), str(d.get("note", "")))
    except RuntimeError as exc:
        if str(exc).startswith("persistence_failed"):
            raise HTTPException(503, "Story review could not be saved safely. Please try again.")
        raise
    out = {"success": True, "story": rec}
    if rec.get("status") == "approved":
        out["share_text"] = A11.story_share_text(rec)
        out["share_note_telugu"] = "📢 Share చేయడం ఐచ్ఛికం. కథనం/పేర్లను సంబంధితుల స్పష్టమైన సమ్మతితో మాత్రమే పంచుకోండి; destinations ముందుగా operator స్వయంగా నిర్ధారించాలి. రివ్యూ గుర్తింపును verify చేయదు."
    return out


@app.get("/api/support/faq")
def support_faq(q: str = "", limit: int = 5):
    """💬 Telugu support Q&A — ?q=price అని search (widget + bot common)."""
    rows = A11.search_faq(q, clamp_int(limit, "limit", 1, 12, 5))
    return {"success": True, "count": len(rows), "faqs": rows,
            "human_telugu": "Contact options ఉన్నచోట వాటిని చూడండి. WhatsApp support contact configure కానప్పుడు ఆ link చూపించము; response time హామీ కాదు."}


@app.get("/api/streak/{tsap_id}")
def streak_get(tsap_id: str, request: Request = None):
    """🔥 Streak status (count, best, repu bonus)."""
    require_owner(request, tsap_id)
    u = _find_user(tsap_id)
    if not u:
        raise HTTPException(404, "Mee profile dorakaledu")
    return {"success": True, "tsap_id": tsap_id, **A11.streak_status(u)}


@app.post("/api/streak/claim")
def streak_claim(payload: dict, request: Request = None):
    """🔥 Daily bonus claim — rojoo okasari (streak penchithe bonus ఎక్కువ)."""
    tsap_id = str((payload or {}).get("tsap_id", ""))
    require_owner(request, tsap_id)
    u = _find_user(tsap_id)
    if not u:
        raise HTTPException(404, "Mee profile dorakaledu")
    previous = {key: u.get(key) for key in ("streak_last", "streak_count", "streak_best", "credits")}
    result = A11.claim_daily(u)
    if result.get("success") and not _persist_core_state():
        for key, value in previous.items():
            if value is None:
                u.pop(key, None)
            else:
                u[key] = value
        raise HTTPException(503, "Daily bonus could not be saved safely. Please try again.")
    return {"success": True, "tsap_id": tsap_id, **result}


@app.get("/api/push/vapid")
def push_vapid():
    """Expose a browser key only when server-side push sending is fully configured."""
    ready = A11.vapid_delivery_ready()
    key = A11.vapid_public_key() if ready else ""
    return {"success": True, "vapid_public_key": key,
            "vapid_ready": ready, "mode": "live-ready" if ready else "preview",
            "note_telugu": "🔔 Alerts ON చెయ్యండి — కొత్త matches వస్తే notification" if ready
                           else "ℹ️ Owner-configured VAPID keys, sender, contact లేకపోవడంతో alerts preview మాత్రమే.",
            "note_en": "Push alerts are available to enable." if ready
                       else "Push alerts remain in preview until owner-configured VAPID keys, sender, and contact are available."}


@app.post("/api/push/subscribe")
def push_subscribe(payload: dict, request: Request = None):
    """🔔 Browser push subscribe (matches page 🔔 button నుంచి)."""
    d = payload or {}
    tsap_id = str(d.get("tsap_id", ""))
    require_owner(request, tsap_id)
    if not _find_user(tsap_id):
        raise HTTPException(404, "Mee profile dorakaledu")
    result = A11.push_subscribe(tsap_id, str(d.get("endpoint", "")),
                                d.get("keys") or {}, ua=str(d.get("ua", "")))
    if not result.get("success") and result.get("reason") == "persistence_failed":
        raise HTTPException(503, result.get("message_telugu"))
    return result


@app.post("/api/push/unsubscribe")
def push_unsubscribe(payload: dict, request: Request = None):
    d = payload or {}
    tsap_id = str(d.get("tsap_id", ""))
    if tsap_id:
        require_owner(request, tsap_id)
    result = A11.push_unsubscribe(tsap_id=tsap_id, endpoint=str(d.get("endpoint", "")))
    if not result.get("success") and result.get("reason") == "persistence_failed":
        raise HTTPException(503, result.get("message_telugu"))
    return result


@app.post("/api/push/notify/{tsap_id}")
def push_notify(tsap_id: str, payload: dict, request: Request = None):
    """🔔 Notify pampu — owner (self digest) leda admin (broadcast)."""
    if not is_admin(request):
        require_owner(request, tsap_id)
    if not _find_user(tsap_id):
        raise HTTPException(404, "Profile dorakaledu")
    d = payload or {}
    result = A11.push_notify(
        tsap_id, str(d.get("title", "💍 మన వివాహ — కొత్త matches!")),
        str(d.get("body", "మీకు 2 కొత్త matches vachayi — చూడండి!")),
        str(d.get("url", "/matches")))
    if not result.get("success") and result.get("reason") == "persistence_failed":
        raise HTTPException(503, result.get("message_telugu"))
    return {"tsap_id": tsap_id, **result}


@app.get("/api/admin/push/queue")
def admin_push_queue(request: Request = None):
    require_admin(request)
    return {"success": True, "subs": len(A11.PUSH_SUBS),
            "queue": A11.PUSH_QUEUE[-30:][::-1],
            "vapid_ready": A11.vapid_delivery_ready()}


@app.post("/api/voice/upload")
async def voice_upload(request: Request, file: UploadFile = File(...), tsap_id: str = Form("")):
    """
    🎙️ Voice intro upload (30 sec) — phone recorder nunchi.
    MP3/WAV/OGG/M4A, max 2MB. Matches lo ▶️ play avutundi.
    """
    tid = (tsap_id or "").strip().upper()
    if tid:
        require_owner(request, tid)  # 🛡️ WAVE 25: vere vaalla profile ki voice spam ban
        u = _find_user(tid)
        if not u:
            raise HTTPException(404, "Profile dorakaledu")
    else:
        # An unowned upload is an anonymous storage/DoS vector, even if the file
        # is a valid audio clip. CMS/media uploads need an explicit admin key.
        require_admin(request)
        u = None
    data = await file.read(2 * 1024 * 1024 + 1)
    chk = A11.voice_validate(file.filename or "", len(data))
    if not chk.get("ok"):
        raise HTTPException(400, chk["error_telugu"])
    # Decode off the event loop so a slow or malformed clip cannot block reads.
    from starlette.concurrency import run_in_threadpool
    from voice_media import inspect_voice
    inspected = await run_in_threadpool(inspect_voice, data, chk["ext"])
    if not inspected.get("ok"):
        if inspected.get("unavailable"):
            raise HTTPException(503, {"en": "Voice validation is temporarily unavailable. Please retry later.", "te": "ఆడియో ఫైల్‌ను ఇప్పుడు తనిఖీ చేయలేకపోతున్నాం. కాసేపటి తర్వాత మళ్లీ ప్రయత్నించండి."})
        raise HTTPException(400, {"en": "This file is not a readable audio recording in the selected format. Please choose a valid audio file.", "te": "ఈ ఫైల్‌లో వినగలిగే ఆడియో లేదు లేదా ఫైల్ సరిగా లేదు. సరైన ఆడియో ఫైల్‌ను ఎంచుకోండి."})
    os.makedirs(VOICE_MEDIA_DIR, exist_ok=True)
    # 🛡️ P2 hardening (consistency w/ WAVE 23 fix on /api/photo/upload): tid is
    # always server-generated at registration so this isn't reachable today,
    # but sanitize anyway rather than relying on that invariant forever.
    _safe_tid = re.sub(r"[^A-Z0-9-]", "", tid.strip().upper())[:24]
    token = (_safe_tid or "admin") + "-" + datetime.utcnow().strftime("%y%m%d%H%M%S") + "-" + secrets.token_hex(6)
    name = f"{token}.{chk['ext']}"
    path = os.path.join(VOICE_MEDIA_DIR, name)
    try:
        atomic_write_bytes(path, data)
    except Exception as e:
        raise HTTPException(500, f"Voice save avvaledu: {str(e)[:80]}")
    url = f"/voice/{name}"
    if u is not None:
        previous = {key: u.get(key) for key in ("voice_url", "voice_at")}
        u["voice_url"] = url
        u["voice_at"] = datetime.utcnow().isoformat()
        if not _persist_core_state():
            for key, value in previous.items():
                if value is None:
                    u.pop(key, None)
                else:
                    u[key] = value
            try:
                os.remove(path)
            except OSError:
                pass
            raise HTTPException(503, "Voice intro could not be saved safely. Please try again.")
        # A successful replacement revokes the previous recording's access: no
        # profile references its URL anymore, so the guarded /voice route fails
        # closed (owner/staff only). The bytes are preserved; storage cleanup is
        # a separate owner-approved operation, not an implicit side effect.
    return {"success": True, "url": url, "tsap_id": tid, "bytes": len(data),
            "message_telugu": f"🎙️ Voice intro upload అయ్యింది ({round(len(data)/1024)} KB). Default ga PRIVATE - మీరు + staff మాత్రమే వినగలరు; matches వినాలంటే Voice tab లో toggle ఆన్ చేయండి."}


@app.get("/api/voice/{tsap_id}")
def voice_get(tsap_id: str, request: Request):
    """Voice metadata mirrors profile visibility: hidden/deactivated/blocked targets fail closed."""
    _require_session_before_lookup(request)
    u = _find_user(tsap_id)
    if not u:
        raise HTTPException(404, "Profile dorakaledu")
    identity = token_from_request(request)
    viewer_id = str(identity.get("tsap_id", "")).strip().upper() if identity else ""
    target_id = str(u.get("tsap_id", "")).strip().upper()
    is_owner = bool(viewer_id and viewer_id == target_id)
    if not is_owner:
        if (not viewer_id or _voice_is_private(u) or not _is_approved_profile(u)
                or not str(u.get("voice_url", "") or "").strip()
                or safety.is_blocked(viewer_id, target_id, DB_BLOCKS)
                or not PROFILE_GRANTS.voice_view_allowed([target_id], viewer_id, surface="voice")):
            # Uniform 404: do not confirm whether a hidden/private/deactivated recording
            # exists, and do not hand an anonymous caller even the metadata. A member's
            # voice note is served to signed-in members, never to the public web (see
            # /voice/{filename}); the metadata route answers the same 404 as a missing clip
            # so it cannot be used to learn that one exists.
            raise HTTPException(404, "Voice intro dorakaledu")
    url = str(u.get("voice_url", "") or "")
    return {"success": True, "tsap_id": tsap_id, "voice_url": url, "has_voice": bool(url),
            **({"voice_private": _voice_is_private(u)} if is_owner else {}),
            "uploaded_at": str(u.get("voice_at", "") or ""),
            "note_telugu": "🎙️ Voice clip వినడం pronunciation గురించి తెలియజేయవచ్చు; replies లేదా matches హామీ కాదు." if url
                           else "ℹ️ Voice intro లేదు — 30 sec record చేసి పంపండి"}


@app.post("/api/profile/complete-bonus/{tsap_id}")
def complete_bonus(tsap_id: str, request: Request = None):
    """🎮 Profile 90%+ → 2 credits FREE (okasari మాత్రమే — gamification)."""
    require_owner(request, tsap_id)
    u = _find_user(tsap_id)
    if not u:
        raise HTTPException(404, "Mee profile dorakaledu")
    pct = profile_completeness(u)["percent"]
    previous = {key: u.get(key) for key in ("complete_bonus_claimed", "credits")}
    res = A11.claim_complete_bonus(u, pct)
    if res.get("success") and not _persist_core_state():
        for key, value in previous.items():
            if value is None:
                u.pop(key, None)
            else:
                u[key] = value
        raise HTTPException(503, "Profile bonus could not be saved safely. Please try again.")
    return {"success": res.get("success", False), "tsap_id": tsap_id,
            "completeness": pct, **res}


@app.get("/api/boost/packs")
def boost_packs():
    """⚡ Boost packs list (B_1/B_3/B_7) + మీ boost status కోసం ?tsap_id=."""
    return {"success": True, "packs": list(A11.BOOST_PACKS.values()),
            "note_telugu": "⚡ Boost active అయితే matches + postings లో మీ profile TOP లో"}


@app.post("/api/boost/buy")
def boost_buy(payload: dict, request: Request):
    """Compatibility route: explicit isolated test fixture or real PayPro order, never a live fabricated payment."""
    d = payload or {}
    tsap_id = str(d.get("tsap_id") or "").strip().upper()
    require_owner(request, tsap_id)
    user = _find_user(tsap_id)
    if not user:
        raise HTTPException(404, "User not found — register first.")
    _require_verified_email(user)
    pack_code = str(d.get("pack") or d.get("pack_id") or "B_1").strip().upper()
    if pack_code not in A11.BOOST_PACKS:
        raise HTTPException(400, "Choose boost pack B_1, B_3, or B_7.")

    if _test_payment_fixtures_enabled():
        previous = {"boost_until": user.get("boost_until"), "payment_count": len(DB_PAYMENTS)}
        effect = A11.apply_boost(user, pack_code)
        order_id = "DEV-BOOST-" + datetime.utcnow().strftime("%y%m%d%H%M%S") + str(len(DB_PAYMENTS) + 1).zfill(3)
        order = {"order_id": order_id, "tsap_id": tsap_id, "plan": pack_code,
                 "kind": "boost", "amount": A11.BOOST_PACKS[pack_code]["price"],
                 "at": datetime.utcnow().isoformat(), "status": "paid", "development_fixture": True}
        DB_PAYMENTS.append(order)
        if not _persist_core_state():
            if previous["boost_until"] is None:
                user.pop("boost_until", None)
            else:
                user["boost_until"] = previous["boost_until"]
            del DB_PAYMENTS[previous["payment_count"]:]
            raise HTTPException(503, "Boost could not be saved safely. Please try again.")
        return {"success": True, "order": order, "boost_until": str(user.get("boost_until", "") or ""),
                "boosted": A11.is_boosted(user), "message_telugu": effect.get("message_telugu", "Development boost applied.")}

    result = PP.create_pay_order(tsap_id, "boost", pack_code,
                                 device_hash=device_hash_from_headers(request.headers))
    if not result.get("success"):
        raise HTTPException(503, result.get("message_telugu", "Payment is not configured."))
    order = result["pay_order"]
    return {"success": True, "order": {"order_id": order["id"], "tsap_id": tsap_id,
            "plan": pack_code, "kind": "boost", "amount": order["final_amount"],
            "status": order["status"], "payment_required": True},
            "pay_order": order, "boost_until": str(user.get("boost_until", "") or ""),
            "boosted": A11.is_boosted(user), "message_telugu": result.get("message_telugu", "Payment order created.")}


# ============================================================================
# 🔒 WAVE 12 — SMART REVEAL (masked channels + unlock + ₹500 assisted console)
# ============================================================================
@app.post("/api/link-telegram")
def api_link_telegram(payload: dict, request: Request = None):
    """🔗 Bot /link — Telegram chat_id ni profile tho link (personal delivery kosam).
    🌊 WAVE 22 — hijack fix: production lo automation key + phone last-4 match tappanidi."""
    d = payload or {}
    u = _find_user(str(d.get("tsap_id", "")).upper())
    if not u:
        raise HTTPException(404, "ID దొరకలేదు — website login లో మీ TSAP ID చూడండి")
    last4 = "".join(ch for ch in str(d.get("phone_last4", "")) if ch.isdigit())[-4:]
    if auth_enforced():
        if not is_automation(request):
            raise HTTPException(401, "🔒 Bot నుంచి మాత్రమే link అవుతుంది")
        if len(last4) != 4 or not str(u.get("phone", "")).endswith(last4):
            raise HTTPException(400, "⚠️ Phone last-4 digits tappu — /link ID LAST4 (register చేసిన numberivi)")
    elif last4 and not str(u.get("phone", "")).endswith(last4):
        raise HTTPException(400, "⚠️ Phone last-4 digits tappu")
    previous = {key: u.get(key) for key in ("telegram_chat_id", "telegram_linked_at")}
    u["telegram_chat_id"] = str(d.get("chat_id", ""))[:120]
    u["telegram_linked_at"] = datetime.utcnow().isoformat()
    if not _persist_core_state():
        for key, value in previous.items():
            if value is None:
                u.pop(key, None)
            else:
                u[key] = value
        raise HTTPException(503, "Telegram link could not be saved safely. Please try again.")
    return {"success": True, "tsap_id": u["tsap_id"],
            "message_telugu": f"✅ Link అయ్యింది! {u['tsap_id']} — ఇప్పుడు /unlock, /mylist vadachu"}


@app.post("/api/unlock")
def api_unlock(payload: dict, request: Request = None):
    """
    🔒 Contact reveal requires an accepted interest; credits never bypass contact consent.
    🌊 WAVE 22 — IDOR fix: viewer token match (website) leda automation key (bot) tappanidi.
    """
    d = payload or {}
    _vid = str(d.get("viewer_id", "")).upper()
    require_owner(request, _vid)
    viewer = _find_user(_vid)
    target = _find_user(str(d.get("target_id", "")).upper())
    if not viewer:
        raise HTTPException(404, "మీ profile దొరకలేదు — /link తో link చెయ్యండి")
    if not target:
        raise HTTPException(404, f"ID దొరకలేదు: {d.get('target_id', '')}")
    _require_verified_email(viewer)
    viewer_id = str(viewer.get("tsap_id", "")).upper()
    target_id = str(target.get("tsap_id", "")).upper()
    target_status = str(target.get("status") or "").strip().lower()
    if target_status in {"deleted", "married_fixed", "banned", "inactive", "hidden", "rejected"} or target.get("is_active") is False:
        # Existing consent does not survive account deletion/withdrawal.
        raise HTTPException(410, "Contact access is no longer available for this profile")
    if str(viewer.get("status") or "").strip().lower() in {"deleted", "married_fixed", "banned", "inactive", "hidden"}:
        raise HTTPException(410, {"reason": "viewer_inactive",
                                  "en": "Your account is no longer active",
                                  "te": "మీ ఖాతా ఇప్పుడు యాక్టివ్‌గా లేదు"})
    blocked_pair = any(
        {str(b.get("tsap_id") or b.get("owner", "")).upper(),
         str(b.get("block_id") or b.get("blocked", "")).upper()} == {viewer_id, target_id}
        for b in DB_BLOCKS
    )
    if blocked_pair:
        # 🚫 Block breaks contact access immediately, either direction — even
        # after a previously accepted interest. Safety outranks prior consent.
        raise HTTPException(403, "🚫 ఈ profile తో contact access అందుబాటులో లేదు")
    consented = viewer_id == target_id or any(
        str(i.get("status", "")).lower() == "accepted"
        and {str(i.get("from_id", "")).upper(), str(i.get("to_id", "")).upper()} == {viewer_id, target_id}
        for i in DB_INTERESTS
    )
    if not consented:
        result = S12.unlock_number(viewer, target, consent_granted=False)
        return JSONResponse(status_code=409, content=result)

    # Accepted interest is the consent gate; credits are only for sending requests, never for bypassing consent.
    res = S12.unlock_number(viewer, target, consent_granted=True)
    if res.get("success"):
        res["target"] = {"tsap_id": target["tsap_id"],
                         "name": S12.first_masked(target.get("full_name", "")),
                         # Same rule as the profile card: the age on the contact card is
                         # the member's age today, not the one stored at registration.
                         "age": interest_rules.member_age(target), "caste": target.get("caste")}
    elif res.get("reason") == "persistence_failed":
        raise HTTPException(503, res.get("message_telugu", "Contact access could not be saved safely."))
    return res


@app.get("/api/unlocks/{viewer_id}")
def api_my_unlocks(viewer_id: str, request: Request = None):
    """📋 నా unlocked list — MASKED (full number per-unlock మాత్రమే, logged)."""
    require_owner(request, viewer_id)  # 🌊 WAVE 22 — IDOR fix
    me = _find_user(viewer_id.upper())
    if not me:
        raise HTTPException(404, "Profile dorakaledu")
    me_id = str(me.get("tsap_id", "")).upper()
    accepted_targets = set()
    for interest in DB_INTERESTS:
        if str(interest.get("status", "")).lower() != "accepted":
            continue
        from_id = str(interest.get("from_id", "")).upper()
        to_id = str(interest.get("to_id", "")).upper()
        if from_id == me_id:
            accepted_targets.add(to_id)
        elif to_id == me_id:
            accepted_targets.add(from_id)
    accepted_targets = {
        target_id for target_id in accepted_targets
        if _is_approved_profile(_find_user(target_id))
    }
    out = S12.my_unlocks(me["tsap_id"], DB_USERS, accepted_targets=accepted_targets)
    out["credits"] = me.get("credits", 0)
    return out


# --- 🔒 Contact reveal via short-lived single-use QR token (full profile page) ---
_INACTIVE_STATUSES = {"deleted", "married_fixed", "banned", "inactive", "hidden", "rejected"}


@app.post("/api/contact/token")
def api_contact_token(payload: dict, request: Request = None):
    """Issue a 5-minute single-use contact token after an accepted interest.
    The token never carries the number; the QR on the profile page encodes only
    its resolve URL. Owner-gated, mutual-gated, block-aware, rate-limited."""
    d = payload or {}
    viewer_id = str(d.get("viewer_id", "")).strip().upper()
    target_id = str(d.get("target_id", "")).strip().upper()
    require_owner(request, viewer_id)
    if not viewer_id or not target_id or viewer_id == target_id:
        validation_error("target_id", "⚠️ viewer_id + మరో member target_id పంపండి")
    viewer = _find_user(viewer_id)
    target = _find_user(target_id)
    if not viewer or not target or _is_synthetic_profile(target):
        raise HTTPException(404, "Profile దొరకలేదు — TSAP ID check చెయ్యండి")
    _require_verified_email(viewer)  # same contact-reveal outcome as /api/unlock
    if str(target.get("status") or "").strip().lower() in _INACTIVE_STATUSES or target.get("is_active") is False:
        err = contact_reveal.message("target_unavailable")
        raise HTTPException(410, err)
    if str(viewer.get("status") or "").strip().lower() in _INACTIVE_STATUSES:
        raise HTTPException(410, {"reason": "viewer_inactive",
                                  "en": "Your account is no longer active",
                                  "te": "మీ ఖాతా ఇప్పుడు యాక్టివ్‌గా లేదు"})
    if safety.is_blocked(viewer_id, target_id, DB_BLOCKS) or safety.is_blocked(target_id, viewer_id, DB_BLOCKS):
        # The same 404 and the same sentence a profile that does not exist gets, so the
        # response cannot confirm that a block exists. A distinct "blocked" answer here
        # was the last place in the app that told a member they had been blocked.
        raise HTTPException(404, "Profile దొరకలేదు — TSAP ID check చెయ్యండి")
    if not contact_reveal.is_mutual_accepted(DB_INTERESTS, viewer_id, target_id):
        err = contact_reveal.message("not_mutual")
        raise HTTPException(403, err)
    # Quota is spent only for a request that passed every gate, so probing
    # blocked/non-mutual targets cannot exhaust a member's issue quota.
    limited = viewer_rate_limit_hit(request, viewer_id, 10, 3600)   # per member, not per shared IP
    if limited:
        raise HTTPException(429, {**limited, "message_en": "Too many QR requests. Please try again shortly."})
    issued = contact_reveal.issue_token(viewer_id, target_id)
    if not issued.get("ok"):
        raise HTTPException(429, issued)
    return {**issued,
            "message_en": "QR is valid for 5 minutes and works once. It contains a link, not the phone number.",
            "message_telugu": "ఈ QR 5 నిమిషాలు మాత్రమే చెల్లుంది, ఒక్కసారే పని చేస్తుంది. ఇందులో ఫోన్ నంబర్ కాదు, లింక్ మాత్రమే ఉంటుంది."}


@app.post("/api/contact/resolve")
def api_contact_resolve(payload: dict, request: Request = None):
    """Single-use resolve: returns a wa.me link + masked number to the owning
    member's session only. Raw digits still never render on the profile page.
    The token travels in the POST body, never in the URL path, so access logs,
    the abuse log and per-route counters cannot capture it."""
    token = str((payload or {}).get("token", ""))
    owner_of = contact_reveal.viewer_of(str(token)[:256])
    if owner_of:
        # Owner session is the binding; resolve_token re-checks it internally
        # as pure defence in depth. No dev-bypass branch lives here.
        require_owner(request, owner_of)
        caller = owner_of
        limited = viewer_rate_limit_hit(request, owner_of, 20, 600)
        if limited:
            raise HTTPException(429, {**limited, "message_en": "Too many QR requests. Please try again shortly."})
    else:
        # Force the same auth bar even for malformed tokens: no oracle.
        require_owner(request, "")
        caller = ""
    res = contact_reveal.resolve_token(str(token)[:256], caller, DB_INTERESTS,
                                       lambda a, b: safety.is_blocked(a, b, DB_BLOCKS))
    if not res.get("ok"):
        status = {"already_used": 410, "expired": 410, "revoked": 403, "blocked": 403,
                  "not_mutual": 403}.get(res["reason"], 404)
        raise HTTPException(status, res)
    target = _find_user(res["target"])
    if not target or str(target.get("status") or "").strip().lower() in _INACTIVE_STATUSES or target.get("is_active") is False:
        err = contact_reveal.message("target_unavailable")
        raise HTTPException(410, err)
    phone = str(target.get("phone", ""))
    link = contact_reveal.wa_link_for(phone)
    if not link:
        raise HTTPException(410, contact_reveal.message("target_unavailable"))
    return {"ok": True, "wa_link": link, "phone_masked": S12.mask_phone(phone),
            "message_en": "Opening WhatsApp starts the conversation; the number stays off this page.",
            "message_telugu": "WhatsApp ఓపెన్ చేస్తే సంభాషణ మొదలవుతుంది; నంబర్ ఈ పేజీలో కనిపించదు."}


# --- ₹500 assisted orders (admin) --------------------------------------------
@app.post("/api/admin/assist-orders")
def api_assist_create(payload: dict, request: Request):
    require_admin(request)  # financial order creation is owner-only
    # Deliberately NOT behind the verified-email gate: admin-mediated, operator confirms the buyer.
    d = payload or {}
    buyer = _find_user(str(d.get("buyer_id", "")).upper())
    if not buyer:
        raise HTTPException(404, f"Buyer ID దొరకలేదు: {d.get('buyer_id', '')}")
    try:
        order = S12.create_order(buyer["tsap_id"], S12.ASSISTED_PRICE,
                                 str(d.get("note", "")))
    except OSError:
        raise HTTPException(503, "Assisted order could not be saved safely. Please try again.")
    return {"success": True, "order": order,
            "message_telugu": f"✅ Order {order['id']} — ₹{order['amount']} (UTR vachhaka paid చెయ్యండి)"}


@app.get("/api/admin/assist-orders")
def api_assist_list(request: Request, status: str = ""):
    require_admin(request)  # order records may contain payment references
    items = [o for o in S12.ORDERS if not status or o.get("status") == status]
    return {"success": True, "count": len(items), "orders": list(reversed(items))}


@app.post("/api/admin/assist-orders/{order_id}/paid")
def api_assist_paid(order_id: str, payload: dict, request: Request):
    require_admin(request)  # payment-reference review is owner-only
    res = S12.mark_order_paid(order_id, str((payload or {}).get("utr", "")))
    if not res.get("success"):
        raise HTTPException(400, res.get("message_telugu"))
    return res


@app.post("/api/admin/assist-orders/{order_id}/profiles")
def api_assist_attach(order_id: str, payload: dict, request: Request):
    require_admin(request, staff_ok=True)
    order = S12.get_order(order_id)
    if not order:
        raise HTTPException(404, "Assisted order not found")
    ids = list(dict.fromkeys(str(x).strip().upper() for x in (payload or {}).get("profile_ids", []) if str(x).strip()))
    if not ids or len(ids) > S12.ASSISTED_DEFAULT_COUNT:
        raise HTTPException(400, f"Select 1–{S12.ASSISTED_DEFAULT_COUNT} profiles")
    missing = [i for i in ids if not _find_user(i)]
    if missing:
        raise HTTPException(404, f"IDs dorakalevu: {', '.join(missing)}")
    if any(not _is_approved_profile(_find_user(i)) for i in ids):
        raise HTTPException(404, "Inactive or unapproved profiles cannot be attached to a shortlist")
    if order.get("amount") != S12.ASSISTED_PRICE:
        raise HTTPException(400, "Assisted shortlist price mismatch")
    res = S12.attach_order_profiles(order_id, ids)
    if not res.get("success"):
        raise HTTPException(400, res.get("message_telugu"))
    return res


# --- 🎯 Match & Send console (admin) ------------------------------------------
@app.get("/api/admin/match-send/copy-list")
def api_copy_list(request: Request, buyer: str = "", ids: str = "", order_id: str = ""):
    """Admin copy of shortlisted profile summaries; contact details remain consent-gated."""
    require_admin(request, staff_ok=True)
    b = _find_user(buyer.upper())
    if not b:
        raise HTTPException(404, f"Buyer ID దొరకలేదు: {buyer}")
    wanted = list(dict.fromkeys(x.strip().upper() for x in (ids or "").split(",") if x.strip()))
    if not wanted or len(wanted) > S12.ASSISTED_DEFAULT_COUNT:
        raise HTTPException(400, f"Select 1–{S12.ASSISTED_DEFAULT_COUNT} profiles")
    targets = [_find_user(i) for i in wanted]
    if any(t is None for t in targets):
        raise HTTPException(404, "కొన్ని IDs dorakalevu — list సరి చూడండి")
    if any(_is_synthetic_profile(t) for t in targets):
        raise HTTPException(400, "Demo/test profile ను shortlist copy లో చేర్చలేరు")
    if any(not _is_approved_profile(t) for t in targets):
        raise HTTPException(404, "Inactive or unapproved profiles are not available for shortlist copy")
    if order_id:
        order = S12.get_order(order_id)
        if not order:
            raise HTTPException(404, "Assisted order not found")
        if order.get("buyer_id") != b.get("tsap_id") or int(order.get("amount", 0) or 0) != S12.ASSISTED_PRICE:
            raise HTTPException(403, "ఈ buyer/order pair సరిపోలలేదు")
        if order.get("status") not in ("paid", "delivered"):
            raise HTTPException(400, "Payment confirm అయిన తర్వాత మాత్రమే paid-service copy తయారు చేయండి")
    try:
        text = S12.build_copy_list(b, sanitize_public_payload(targets), order_id)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return {"success": True, "count": len(targets), "contact_access": "owner_acceptance_required",
            "text": sanitize_public_text(text)}


@app.get("/api/admin/match-send/{buyer_id}")
def api_match_send(buyer_id: str, request: Request, limit: int = 20, min_score: int = 0,
                     include_same_surname: int = 0, include_age_block: int = 0, nri_only: int = 0,
                     age_min: int = 0, age_max: int = 0, castes: str = "", districts: str = "",
                     state: str = "", religion: str = "", education: str = "", jobs: str = "",
                     salary_min: int = 0, marital: str = "", children: str = "",
                     photo_only: int = 0, verified_only: int = 0, nri_exclude: int = 0):
    """
    Admin-only filtered profile list for manual review; no synthetic score or suitability ranking.
    Candidate contact data stays locked until profile-owner acceptance.
    """
    role = require_admin(request, staff_ok=True)
    me = _find_user(buyer_id.upper())
    if not me:
        raise HTTPException(404, f"Buyer ID దొరకలేదు: {buyer_id}")
    pool = [u for u in DB_USERS if u.get("tsap_id") != me["tsap_id"]
            and _is_approved_profile(u)
            and not safety.is_blocked(me["tsap_id"], u.get("tsap_id", ""), DB_BLOCKS)]
    # Legacy exclusions remain accepted for old clients but do not decide eligibility.
    kept = list(pool)
    if nri_only:
        kept = [c for c in kept if _is_nri(c)]
    if nri_exclude:
        kept = [c for c in kept if not _is_nri(c)]
    # Advanced filters are explicit member-selected filters, not a suitability verdict.
    _fstate = (state or "").strip()
    _frel = (religion or "").strip()
    _fmari = [x.strip() for x in (marital or "").split(",") if x.strip()]
    _fkids = (children or "").strip()
    _children_filter_ignored = bool(_fmari) and all(is_never_married_status(value) for value in _fmari)
    _fcastes = [x.strip().lower() for x in (castes or "").split(",") if x.strip()]
    _fdists = [x.strip().lower() for x in (districts or "").split(",") if x.strip()]
    _fedu = [x.strip().lower() for x in (education or "").split(",") if x.strip()]
    _fjobs = [x.strip().lower() for x in (jobs or "").split(",") if x.strip()]

    def _sal_num(v):
        try:
            return float(str(v).replace(",", "").strip().split()[0])
        except Exception:
            return 0.0

    _f19skip = 0

    def _f19_ok(c):
        try:
            _age = int(interest_rules.member_age(c) or 0)
        except Exception:
            _age = 0
        if age_min and _age and _age < age_min:
            return False
        if age_max and _age and _age > age_max:
            return False
        if _fcastes and str(c.get("caste", "")).lower() not in _fcastes:
            return False
        if _fdists and str(c.get("district", "")).lower() not in _fdists:
            return False
        if _fstate and str(c.get("state", "")) != _fstate:
            return False
        if _frel and str(c.get("religion", "")) != _frel:
            return False
        if _fedu and str(c.get("education", "")).lower() not in _fedu:
            return False
        if _fjobs and str(c.get("job", "")).lower() not in _fjobs:
            return False
        if salary_min and _sal_num(c.get("salary", 0)) < salary_min:
            return False
        if _fmari and str(c.get("marital_status", "")) not in _fmari:
            return False
        if _fkids and not _children_filter_ignored:
            if is_never_married_status(c.get("marital_status")):
                return False
            if str(c.get("children", "None")) != _fkids:
                return False
        if photo_only and not (c.get("has_photo") or c.get("photo_url")):
            return False
        if verified_only and not safety.has_verification_evidence(c):
            return False
        return True

    _before = len(kept)
    kept = [c for c in kept if _f19_ok(c)]
    _f19skip = _before - len(kept)
    # ``min_score`` is accepted for legacy clients but is intentionally ignored.
    rows = topmatch.find_top_matches_v2(me, kept, limit=min(limit, 100))
    # A separately purchased active boost may affect placement; it is not a compatibility signal.
    rows.sort(key=lambda row: A11.boost_rank_key(row.get("profile", {})), reverse=True)
    out = []
    for r in rows:
        prof = r.pop("profile")
        # Authenticated admin/staff shortlist UI needs the internal profile ID to
        # select and deliver profiles; phone and other contact data stay locked.
        r.update({"tsap_id": prof.get("tsap_id"),
                  "full_name": prof.get("full_name"),
                  "contact_access": "owner_acceptance_required",
                  "age": interest_rules.member_age(prof), "gender": prof.get("gender"), "caste": prof.get("caste"),
                  "sub_caste": prof.get("sub_caste", ""), "district": prof.get("district"),
                  "state": prof.get("state"), "education": prof.get("education"),
                  "job": prof.get("job"), "salary": prof.get("salary", ""),
                  "marital_status": prof.get("marital_status", ""),
                  "children": "" if is_never_married_status(prof.get("marital_status")) else prof.get("children", ""),
                  "star": prof.get("star", ""),
                  "height": prof.get("height", ""),
                  "verification": safety.verification_badge(prof)["level"],
                  "phone_verified": bool(prof.get("phone_verified")),
                  "is_verified": safety.has_verification_evidence(prof),
                  "has_photo": bool(prof.get("photo_urls")),
                  "is_nri": _is_nri(prof),
                  "profession_label": _prof_label(prof)})
        out.append(sanitize_public_payload(r))
    buyer_summary = {"tsap_id": sanitize_public_text(me.get("tsap_id", "")),
                     "name": sanitize_public_text(me.get("full_name", ""))}
    if role == "owner":
        buyer_summary.update({"phone": me.get("phone", ""), "credits": me.get("credits", 0),
                              "telegram_chat_id": me.get("telegram_chat_id", ""),
                              "telegram_linked": bool(me.get("telegram_chat_id"))})
    return {"buyer": buyer_summary, "role": role, "sensitive_fields_visible": role == "owner",
            "count": len(out), "nri_only": bool(nri_only), "nri_excluded": bool(nri_exclude),
            "filters_skipped": _f19skip, "legacy_exclusion_flags_ignored": True,
            "ranking_basis": "active_paid_boost_then_recency",
            "results": out,
            "message_telugu": f"🎯 {len(out)} profiles — explicit filters applied; no name/gothram/age eligibility rule or compatibility score is inferred" + (" · ✈️ NRI-only" if nri_only else "") + (f" · 🔍 filters {_f19skip} skip" if _f19skip else "")}


@app.post("/api/admin/match-send/deliver")
async def api_match_deliver(payload: dict, request: Request):
    """Deliver profile summaries only; neither payment nor admin selection reveals member contacts."""
    role = require_admin(request, staff_ok=True)
    d = payload or {}
    buyer = _find_user(str(d.get("buyer_id", "")).upper())
    if not buyer:
        raise HTTPException(404, f"Buyer ID దొరకలేదు: {d.get('buyer_id', '')}")
    ids = list(dict.fromkeys(str(x).strip().upper() for x in d.get("profile_ids", []) if str(x).strip()))
    if not ids or len(ids) > S12.ASSISTED_DEFAULT_COUNT:
        raise HTTPException(400, f"Select 1–{S12.ASSISTED_DEFAULT_COUNT} profiles")
    targets = [_find_user(i) for i in ids]
    if any(t is None for t in targets):
        raise HTTPException(404, "కొన్ని profile IDs dorakalevu")
    for target in targets:
        if target.get("tsap_id") == buyer.get("tsap_id"):
            raise HTTPException(400, "మీ స్వంత profile ను shortlist చేయలేరు")
        if _is_synthetic_profile(target):
            raise HTTPException(400, "Demo/test profile ను member shortlist లో పంపలేరు")
        if not _is_approved_profile(target):
            raise HTTPException(404, "Inactive or unapproved profiles cannot be delivered in a shortlist")
        if safety.is_blocked(buyer["tsap_id"], target.get("tsap_id", ""), DB_BLOCKS):
            raise HTTPException(400, "Blocked profile ను shortlist చేయలేరు")

    order_id = str(d.get("order_id", "") or "").strip()
    order_before = None
    via = str(d.get("via", "both") or "both").lower()
    if via not in {"both", "telegram", "whatsapp"}:
        raise HTTPException(400, "Delivery method must be telegram, whatsapp, or both")
    if order_id:
        order = S12.get_order(order_id)
        if not order:
            raise HTTPException(404, f"Order దొరకలేదు: {order_id}")
        if order.get("buyer_id") != buyer.get("tsap_id"):
            raise HTTPException(403, "ఈ order వేరే buyer కి చెందింది")
        if int(order.get("amount", 0) or 0) != S12.ASSISTED_PRICE:
            raise HTTPException(400, f"Assisted service ధర ₹{S12.ASSISTED_PRICE} మాత్రమే")
        if order.get("status") not in ("paid", "delivered"):
            raise HTTPException(400, "Order paid కాకపోతే shortlist పంపలేరు — ముందుగా UTR/payment verify చేయండి")
        if order.get("status") == "delivered" and set(ids) != set(order.get("profile_ids", [])):
            raise HTTPException(409, "Delivered order లో shortlisted profile list మార్చలేరు")
        if order.get("status") == "paid":
            order_before = copy.deepcopy(order)
            order["profile_ids"] = ids
            order["via"] = [via]
            if not S12._persist():
                order.clear()
                order.update(order_before)
                raise HTTPException(503, "Assisted shortlist could not be saved safely. Please try again.")

    try:
        res = await S12.deliver_personal(buyer, sanitize_public_payload(targets), via=via, order_id=order_id)
    except ValueError as exc:
        raise HTTPException(422, sanitize_public_text(str(exc)))
    if role != "owner":
        telegram_result = res.get("telegram") if isinstance(res.get("telegram"), dict) else {}
        whatsapp_result = res.get("whatsapp") if isinstance(res.get("whatsapp"), dict) else {}
        res = {
            "ok": bool(res.get("ok")),
            "via": str(res.get("via", via)),
            "messages": int(res.get("messages", 0) or 0),
            "telegram": {"wanted": bool(telegram_result.get("wanted")),
                         "sent": int(telegram_result.get("sent", 0) or 0),
                         "failed": "delivery_unconfirmed" if telegram_result.get("failed") else ""},
            "whatsapp": {"wanted": bool(whatsapp_result.get("wanted")),
                         "queued": int(whatsapp_result.get("queued", 0) or 0),
                         "failed": "delivery_unconfirmed" if whatsapp_result.get("failed") else ""},
            "copy_list": sanitize_public_text(res.get("copy_list", "")),
            "message_telugu": sanitize_public_text(res.get("message_telugu", "")),
            "recipient_details_visible": False,
        }
    if order_id and res.get("ok"):
        order = S12.get_order(order_id)
        delivered_before = copy.deepcopy(order)
        order["status"] = "delivered"
        order["delivered_at"] = S12._now_iso()
        if not S12._persist():
            order.clear()
            order.update(delivered_before)
            raise HTTPException(503, "Assisted delivery status could not be saved safely. Please contact support before retrying.")
    MAUD.audit("assisted_shortlist_delivery", role, {
        "buyer_id": buyer["tsap_id"], "profile_ids": ids, "order_id": order_id,
        "delivery_ok": bool(res.get("ok")), "contact_access": "owner_acceptance_required",
    })
    res.update({"success": True, "buyer_id": buyer["tsap_id"], "shortlisted_count": len(ids),
                "contact_access": "owner_acceptance_required", "order_id": order_id, "role": role,
                "recipient_details_visible": role == "owner",
                "delivery_status": "sent_or_queued" if res.get("ok") else "preview_or_delivery_unavailable"})
    return res


@app.post("/api/admin/link-telegram")
def api_admin_link_tg(payload: dict, request: Request):
    """🔗 Admin manual link — buyer /myid chepthe ఇక్కడ link (DM delivery కోసం)."""
    require_admin(request)
    d = payload or {}
    u = _find_user(str(d.get("buyer_id", "")).upper())
    if not u:
        raise HTTPException(404, "Buyer ID dorakaledu")
    u["telegram_chat_id"] = str(d.get("chat_id", ""))
    u["telegram_linked_at"] = datetime.utcnow().isoformat()
    return {"success": True, "tsap_id": u["tsap_id"], "telegram_chat_id": u["telegram_chat_id"],
            "message_telugu": "✅ Telegram link అయ్యింది — personal DM ready"}


# ============================================================================
# 🪐 WAVE 13 — ASTROLOGY EVIDENCE (Jathakam upload + review status)
# ============================================================================
def _astro_refusal() -> HTTPException:
    """One answer for every astro read that must not say which reason applied.

    A missing id, a profile this caller may not see, a member who blocked the
    caller, a pair that is not a bride with a groom and a member who restricted
    their birth details to named viewers are five different reasons and one
    answer. Two answers, or two bodies under one status, are an oracle: a member
    id is MV plus six digits over a 900,000-value space, so a caller holding one
    known id can walk the other half and learn from the reply alone which ids
    exist, which are approved and who has a horoscope on file. Rate limiting
    slows that walk down; it does not close it, which is why the refusal is
    fixed here and nowhere else. Do not add a reason, a hint, a count or the
    rejected id to this message.
    """
    return HTTPException(404, "ఈ profile IDs కి జాతక వివరాలు అందుబాటులో లేవు — Jathakam evidence is not available for these profile IDs")


def _astro_public_or_refusal(tsap_id: str, request: Request = None) -> Dict:
    """Chart and dosha answer a signed-in caller, and say one thing to everyone else.

    These two routes are public for an approved profile, and a signed-out caller used to
    get 200 with the member's tsap_id for one while every other id got 404. That is the
    same oracle guna had, narrowed: it named every approved record, and on a site with a
    single approved member it named that one. The status must not depend on whether the
    record exists, so a signed-out caller is refused before the member is looked up, with
    the one refusal the other astro routes already use.

    Chosen over answering 200 for every id: that would make an id with no record look
    like a member with no chart, which is a lie about a typo and takes the 404 away from
    every caller who is entitled to it. Nothing signed out calls these routes (checked:
    no app or web caller), and the payload a signed-out caller would have received is a
    fail-closed "unavailable" placeholder with no chart data in it, so a shared link
    loses nothing it could show.

    A signed-in caller keeps the rule that was already here: an approved profile answers,
    anything else gets the same refusal, and the owner always sees their own record.
    """
    identity = token_from_request(request) if request is not None else None
    viewer_id = str((identity or {}).get("tsap_id") or "").strip().upper()
    trusted_surface = bool(request is not None and (is_admin(request) or is_automation(request)))
    if auth_enforced() and not viewer_id and not trusted_surface:
        raise _astro_refusal()
    return _astro_profile_or_404(tsap_id, request)


@app.get("/api/astro/guna")
def api_guna(bride_id: str = "", groom_id: str = "", request: Request = None):
    """Return an honest unavailable state instead of a profile-field score.

    The old endpoint calculated 36-guna from editable star/rasi fields. Those
    fields are not a complete, verified birth chart, so a live request must not
    turn them into a score or verdict. The pure reference tables remain in the
    module for historical/test tooling, but this product endpoint is fail-closed.

    Who may ask is part of the contract, not a detail of it. This route takes two
    member ids and used to answer an anonymous caller, so an id that answers
    differently when it exists was a member-existence oracle: absent ids were
    404, an existing pair was 200 or 400, and the 400 said the ids were real.
    The caller is now resolved before either id is looked up, the two profiles go
    through the same visibility rule the chart and dosha routes use, and every
    refusal - absent, invisible, blocked, not a bride with a groom - is
    ``_astro_refusal()`` byte for byte. A caller who is neither member is refused
    the same way, so holding one known id buys nothing.

    The horoscope state is a birth detail, so it follows the member's per-viewer
    grant exactly as star and rasi do: a viewer without the grant is told the
    same generic absence a member who never uploaded a document reports. No
    client calls this route today (checked: no app or web caller), so narrowing
    it costs no member anything.
    """
    a_id = str(bride_id or "").strip().upper()
    b_id = str(groom_id or "").strip().upper()
    identity = token_from_request(request) if request is not None else None
    viewer_id = str((identity or {}).get("tsap_id") or "").strip().upper()
    staff_surface = bool(request is not None and (is_admin(request) or is_automation(request)))
    if auth_enforced():
        # Auth first: an anonymous caller is told to sign in before any id is
        # read, so the answer cannot depend on whether an id exists.
        if not viewer_id and not staff_surface:
            require_owner(request, "")
        if not staff_surface and viewer_id not in (a_id, b_id):
            raise _astro_refusal()
    if not a_id or not b_id or a_id == b_id:
        raise _astro_refusal()
    a = _astro_profile_or_404(a_id, request)
    b = _astro_profile_or_404(b_id, request)
    if a.get("gender") == "Groom" and b.get("gender") == "Bride":
        bride, groom = b, a
    elif a.get("gender") == "Bride" and b.get("gender") == "Groom":
        bride, groom = a, b
    else:
        # Same bytes as an id that does not exist. This used to be a 400, which
        # told a caller both ids were real and both were approved.
        raise _astro_refusal()
    evidence = {}
    for label, profile in (("bride", bride), ("groom", groom)):
        owner_id = str(profile.get("tsap_id") or "").strip().upper()
        if PROFILE_GRANTS.birth_public_visible(owner_id, viewer_id, surface="astro_guna"):
            evidence[label] = AST.jathakam_status(owner_id).get("state")
        else:
            evidence[label] = "unavailable"
    return {
        "available": False,
        "calculation_available": False,
        "status": "jathakam_review_required",
        "bride_id": bride.get("tsap_id"), "groom_id": groom.get("tsap_id"),
        "evidence": evidence,
        "reason_en": "No 36-guna result is generated from member-entered star/rasi fields. Submit both real horoscope documents and obtain an appropriate professional review first.",
        "reason": "సభ్యులు నమోదు చేసిన star/rasi వివరాల నుంచి 36-guna ఫలితం తయారు చేయము. ఇద్దరి నిజమైన జాతక పత్రాలను సమర్పించి తగిన professional రివ్యూ పొందండి.",
    }


@app.get("/api/astro/report/download")
def api_download_astro_report(bride_id: str = "", groom_id: str = "", bride_star: str = "", bride_rasi: str = "", groom_star: str = "", groom_rasi: str = ""):
    """Retired: no PDF is generated from incomplete or unverified horoscope data."""
    raise HTTPException(410, "Porutham PDF is unavailable until an appropriate real-chart review exists")

def _astro_profile_or_404(tsap_id: str, request: Request = None) -> Dict:
    """Astrology routes expose only active public profiles or the authenticated owner's own record."""
    u = _find_user(str(tsap_id or "").strip().upper())
    if not u or _is_synthetic_profile(u):
        raise _astro_refusal()
    identity = token_from_request(request) if request else None
    viewer_id = str((identity or {}).get("tsap_id", "")).strip().upper()
    owner_id = str(u.get("tsap_id", "")).strip().upper()
    if viewer_id != owner_id:
        # One refusal for both branches: "Profile dorakaledu" for an id with no
        # record and "Active approved profile not found" for an id that exists but
        # is not visible told a caller which of the two it had, on the chart and
        # dosha routes as well as this one.
        if not _is_approved_profile(u) or (viewer_id and safety.is_blocked(viewer_id, owner_id, DB_BLOCKS)):
            raise _astro_refusal()
    return u


@app.get("/api/astro/dosha/{tsap_id}")
def api_dosha(tsap_id: str, request: Request = None):
    """Return pending/unavailable state; never infer dosha from profile fields."""
    u = _astro_public_or_refusal(tsap_id, request)
    evidence = AST.jathakam_status(u["tsap_id"])
    return {
        "success": True, "available": False, "calculation_available": False,
        "status": "jathakam_review_required", "tsap_id": u["tsap_id"],
        "evidence_state": evidence.get("state"), "flags": [], "verdict_telugu": "",
        "message_en": "No dosha screening is generated from unverified profile fields. A real chart and qualified review are required.",
        "message_telugu": "Verify కాని profile వివరాల నుంచి dosha screening తయారు చేయము. నిజమైన chart మరియు qualified రివ్యూ అవసరం.",
    }


@app.get("/api/astro/chart/{tsap_id}")
def api_astro_chart(tsap_id: str, request: Request = None):
    """Return evidence status, never a star/rasi-only chart."""
    u = _astro_public_or_refusal(tsap_id, request)
    evidence = AST.jathakam_status(u["tsap_id"])
    return {
        "success": False, "available": False, "calculation_available": False,
        "status": "jathakam_review_required", "tsap_id": u["tsap_id"],
        "evidence_state": evidence.get("state"), "style": None, "houses": [],
        "message_en": "A complete chart is unavailable. Member-entered star/rasi fields are not converted into a horoscope.",
        "message_telugu": "పూర్తి chart అందుబాటులో లేదు. సభ్యులు నమోదు చేసిన star/rasi వివరాలను జాతకంగా మార్చము.",
        "note_en": "Upload the real document from the owner account; missing birth time, place, lagna, and planetary positions are never guessed.",
        "note_telugu": "Owner account నుంచి నిజమైన పత్రాన్ని upload చేయండి; లేని birth time, place, lagna, గ్రహస్థానాలను ఊహించము.",
    }


@app.post("/api/astro/jathakam/upload")
async def api_jathakam_upload(file: UploadFile = File(...), tsap_id: str = Form(""), request: Request = None):
    """📜 Jathakam upload (photo/PDF, max 8MB) → pandit queue."""
    u = _find_user(tsap_id.strip().upper())
    if not u:
        raise HTTPException(404, "TSAP ID దొరకలేదు — ముందు register")
    require_owner(request, u["tsap_id"])  # 🌊 WAVE 23 — vere vaalla jathakam vaddu
    ext = (file.filename or "").split(".")[-1].lower()
    if ext not in {"jpg", "jpeg", "png", "webp", "pdf"}:
        raise HTTPException(400, "Jathakam photo (JPG/PNG) లేదా PDF మాత్రమే")
    data = await file.read(8 * 1024 * 1024 + 1)
    if len(data) > 8 * 1024 * 1024:
        raise HTTPException(413, "File 8MB kanna ఎక్కువ — compress చేసి పంపండి")
    if len(data) < 1024:
        raise HTTPException(400, "File khaali — మళ్లీ upload చెయ్యండి")
    os.makedirs(JATHAKAM_MEDIA_DIR, exist_ok=True)
    name = f"{u['tsap_id']}-{datetime.utcnow().strftime('%y%m%d%H%M%S')}-{secrets.token_hex(4)}.{ext}"
    atomic_write_bytes(os.path.join(JATHAKAM_MEDIA_DIR, name), data)
    j = AST.submit_jathakam(u["tsap_id"], name, "pdf" if ext == "pdf" else "photo")
    if not j.get("success"):
        try:
            os.remove(os.path.join(JATHAKAM_MEDIA_DIR, name))
        except OSError:
            pass
        raise HTTPException(503, j.get("message_telugu", "Jathakam could not be saved safely."))
    return {"success": True, "jathakam_id": j["id"],
            "state": "pending_review", "calculation_available": False,
            "message_en": f"The horoscope document was received ({j['id']}) and is pending review.",
            "message_telugu": f"✅ Jathakam వచ్చింది ({j['id']}) — pandit verify chesaka 🪐 badge వస్తుంది 🙏"}


@app.get("/api/astro/jathakam/{tsap_id}")
def api_jathakam_status(tsap_id: str, request: Request = None):
    """Owner-only evidence state; never returns a generated chart or result."""
    _require_session_before_lookup(request)
    u = _find_user(tsap_id.strip().upper())
    if not u:
        raise HTTPException(404, "Profile dorakaledu")
    require_owner(request, u["tsap_id"])
    return AST.jathakam_status(u["tsap_id"])


@app.get("/api/admin/astro/queue")
def api_astro_queue(request: Request, status: str = ""):
    require_admin(request)
    items = [j for j in AST.JATHAKAMS if not status or j.get("status") == status]
    return {"success": True, "count": len(items), "items": list(reversed(items))}


@app.get("/api/admin/astro/queue/{jid}/file")
def api_astro_jathakam_file(jid: str, request: Request):
    """📜 Admin/pandit: securely retrieve an uploaded jathakam file for review.
    🐞 FIX (completeness gap): jathakam upload stored the file but there was no way
    for the pandit/admin to actually view it before verify/reject — admin-gated here,
    filename is looked up server-side (never taken from the client), path-traversal safe."""
    require_admin(request)
    j = next((x for x in AST.JATHAKAMS if x.get("id") == jid), None)
    if not j:
        raise HTTPException(404, "Jathakam దొరకలేదు")
    filename = os.path.basename(str(j.get("file", "")))
    if not filename:
        raise HTTPException(404, "Jathakam file దొరకలేదు")
    path = _media_file(JATHAKAM_MEDIA_DIR, filename)
    if not os.path.isfile(path):
        raise HTTPException(404, "Jathakam file disk మీద దొరకలేదు (expired/cleared?)")
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    media = {"pdf": "application/pdf", "jpg": "image/jpeg", "jpeg": "image/jpeg",
             "png": "image/png", "webp": "image/webp"}.get(ext, "application/octet-stream")
    return FileResponse(path, media_type=media, filename=filename,
                         headers={"Cache-Control": "no-store"})


@app.post("/api/admin/astro/verify/{jid}")
def api_astro_verify(jid: str, payload: dict, request: Request):
    require_admin(request)
    d = payload or {}
    queued = next((item for item in AST.JATHAKAMS if item.get("id") == jid), None)
    if not queued:
        raise HTTPException(404, "⚠️ Jathakam దొరకలేదు")
    u = _find_user(queued.get("tsap_id", ""))
    if not u:
        raise HTTPException(404, "Jathakam owner profile not found")
    profile_before = copy.deepcopy(u)
    astro_before = copy.deepcopy(queued)
    res = AST.verify_jathakam(jid, req_bool(d.get("ok", True)), str(d.get("note", "")))
    if not res.get("success"):
        raise HTTPException(503 if "safely" in str(res.get("message_telugu", "")).lower() else 404,
                            res.get("message_telugu"))
    j = res["jathakam"]
    u["jathakam_verified"] = (j["status"] == "verified")
    if not _persist_core_state():
        u.clear()
        u.update(profile_before)
        queued.clear()
        queued.update(astro_before)
        # AST was committed before the profile store. Restore that record so a
        # failed cross-store commit cannot advertise a verification badge.
        AST._persist()
        raise HTTPException(503, "Jathakam verification could not be saved safely. Please try again.")
    return res


@app.get("/api/admin/astro/stats")
def api_astro_stats(request: Request):
    require_admin(request)
    return {"success": True, **AST.astro_stats(DB_USERS)}


# ============================================================================
# 📢 WAVE 13 — VENDOR ADS (campaigns + targeting + slots)
# ============================================================================
@app.get("/api/ads/rates")
def api_ads_rates():
    """💰 Public ad rates (vendor ki mundhe telustundi)."""
    return {"success": True, "rates": ADS.RATES, "slots": ADS.SLOTS, "slot_telugu": ADS.SLOT_TE}


@app.post("/api/ads/quote")
def api_ads_quote(payload: dict):
    d = payload or {}
    q = ADS.quote(str(d.get("level", "")), int(d.get("days", 0) or 0),
                  d.get("districts") or [], d.get("slots") or [], bool(d.get("video_url")))
    if not q.get("ok"):
        return JSONResponse(status_code=400, content={"success": False, **q})
    return {"success": True, **q}


@app.get("/api/ads")
def api_ads_serve(slot: str = "matches_sidebar", district: str = "", state: str = ""):
    """🎯 Targeted ad serve (slot + user district/state). No ad → house promo signal."""
    return ADS.serve(slot, district, state)


@app.post("/api/ads/{cid}/click")
def api_ads_click(cid: str):
    return ADS.track_click(cid)


@app.post("/api/vendors/{vendor_id}/campaigns")
def api_vendor_campaign_create(vendor_id: str, payload: dict, request: Request):
    """📢 Vendor campaign request (payment + admin approve తర్వాత live)."""
    require_vendor(request, vendor_id)
    import vendors as VND
    v = next((x for x in VND.VENDORS if x.get("id") == vendor_id), None)
    if not v:
        raise HTTPException(404, "Vendor dorakaledu")
    d = payload or {}
    res = ADS.create_campaign(vendor_id, str(d.get("title", "")), str(d.get("level", "")),
                              int(d.get("days", 0) or 0), d.get("districts") or [],
                              str(d.get("state", "")), d.get("slots") or [],
                              str(d.get("image_url", "")), str(d.get("banner_url", "")),
                              str(d.get("video_url", "")), str(d.get("offer", "")),
                              str(d.get("link", "")))
    if not res.get("success"):
        return JSONResponse(status_code=400, content=res)
    return res


@app.get("/api/vendors/{vendor_id}/campaigns")
def api_vendor_campaigns(vendor_id: str, request: Request):
    require_vendor(request, vendor_id)
    items = ADS.vendor_campaigns(vendor_id)
    return {"success": True, "count": len(items),
            "campaigns": list(reversed(items)),
            "totals": {"impressions": sum(int(c.get("impressions", 0) or 0) for c in items),
                       "clicks": sum(int(c.get("clicks", 0) or 0) for c in items),
                       "spent": sum(int(c.get("amount", 0) or 0) for c in items if c.get("utr"))}}


@app.get("/api/admin/ads")
def api_admin_ads(request: Request, status: str = ""):
    require_admin(request)
    items = [c for c in ADS.CAMPAIGNS if not status or c.get("status") == status]
    return {"success": True, "count": len(items), "campaigns": list(reversed(items))}


@app.post("/api/admin/ads/{cid}/approve")
def api_admin_ads_approve(cid: str, payload: dict, request: Request):
    require_admin(request)
    d = payload or {}
    res = ADS.approve_campaign(cid, str(d.get("utr", "")), int(d.get("days", 0) or 0))
    if not res.get("success"):
        raise HTTPException(400, res.get("message_telugu"))
    return res


@app.post("/api/admin/ads/{cid}/action")
def api_admin_ads_action(cid: str, payload: dict, request: Request):
    require_admin(request)
    d = payload or {}
    res = ADS.campaign_action(cid, str(d.get("action", "")), str(d.get("reason", "")))
    if not res.get("success"):
        raise HTTPException(400, res.get("message_telugu"))
    return res


@app.get("/api/admin/ads/stats")
def api_admin_ads_stats(request: Request):
    require_admin(request)
    return {"success": True, **ADS.ads_stats()}


# ============================================================================
#  🌊 WAVE 14 — META (religion→caste) + SAFE-PAY (Razorpay) + FESTIVAL OFFERS
# ============================================================================
@app.get("/api/meta/religions")
def api_meta_religions():
    return {"success": True, "religions": MP.RELIGIONS}


@app.get("/api/meta/castes")
def api_meta_castes(religion: str = "Hindu"):
    info = MP.castes_for(religion)
    if info.get("supported") is False:
        return {"success": True, **info, "allow_custom": False, "is_exhaustive": False}
    return {"success": True, **info, "allow_custom": True, "is_exhaustive": False,
            "note": "Community labels are optional aids, not an official exhaustive classification. Self-described names are accepted.",
            "message_telugu": f"🙏 {info['religion']} — {len(info['castes'])} supported options (A–Z); custom names accepted"}


@app.get("/api/meta/subcastes")
def api_meta_subcastes(religion: str = "Hindu", caste: str = ""):
    """Parent-dependent subcommunity labels with an explicit self-description path."""
    info = MP.castes_for(religion)
    if info.get("supported") is False:
        return {"success": True, "religion": info["religion"], "caste": "", "subcastes": [],
                "supported": False, "allow_custom": False, "is_exhaustive": False}
    selected = str(caste or "").strip()
    if selected and selected not in info["castes"] and selected != "Other / self-described":
        raise HTTPException(400, "Choose a community from the selected religion first")
    values = community_subcastes_for(info["religion"], selected)
    if selected and selected != "Other / self-described":
        values = sorted(set([*values, "Other / self-described"]), key=lambda value: (value.casefold(), value))
    return {
        "success": True,
        "religion": info["religion"],
        "caste": selected,
        "subcastes": values,
        "allow_custom": True,
        "is_exhaustive": False,
        "note": "Optional community-reported labels only; use a self-description when the correct label is not listed.",
    }


@app.get("/api/meta/home-stats")
def api_meta_home_stats():
    """Homepage aggregates use public listings and current plans; hidden operator rows stay internal."""
    ch = public_channel_stats()
    by_tier = ch.get("by_tier", {}) or {}
    plans = [{"code": p.get("code"), "price": p.get("price"), "profiles": p.get("profiles"),
              "label": p.get("label"), "telugu": p.get("telugu"), "badge": p.get("badge")}
             for p in plan_list_with_free()]
    _stats = real_platform_stats()
    return {"success": True,
            "channels_total": ch.get("total", 0), "channels_routing_eligible": ch.get("routing_eligible", 0),
            "channels_by_tier": by_tier,
            "castes_covered": len(MP.castes_for("Hindu").get("castes", [])),
            # 🛡️ HONEST live numbers — homepage/hero/trust-band ee values chupistundi
            # (10,000+ constant kaadu). Frontend `useLiveStats()` idi consume chestundi.
            "profiles_count": _stats.get("profiles_count", 0),
            "brides_count": _stats.get("brides_count", 0),
            "grooms_count": _stats.get("grooms_count", 0),
            "profiles_with_recorded_check": _stats.get("profiles_with_recorded_check", 0),
            "profiles_with_phone_otp": _stats.get("profiles_with_phone_otp", 0),
            "profiles_with_photo_review": _stats.get("profiles_with_photo_review", 0),
            "profiles_with_id_review": _stats.get("profiles_with_id_review", 0),
            "recorded_check_percentage": _stats.get("recorded_check_percentage", 0),
            "verification_scope": _stats.get("verification_scope", "Recorded checks only; no identity guarantee."),
            "districts_with_profiles": _stats.get("districts_with_profiles", 0),
            "castes_with_profiles": _stats.get("castes_with_profiles", 0),
            "interests_sent": _stats.get("interests_sent", 0),
            "stats_are_live": True,
            "free_first": 3,
            "plans": plans,
            "addons": [{"code": a.get("code"), "price": a.get("price"),
                        "label": a.get("label"), "telugu": a.get("telugu")}
                       for a in addon_list()],
            "renewal": {"price": renewal_offer().get("price"),
                        "profiles": renewal_offer().get("profiles")},
            "bureau": bureau_list(),
            "referral": {"per_pay": FIRST_PAY_COMMISSION,
                         "milestones": [{"paid": m.get("paid"), "title": m.get("title"),
                                         "telugu": m.get("telugu")}
                                        for m in REFERRAL_MILESTONES]},
            "message_telugu": "✅ Homepage numbers అన్నీ live — backend నుంచి"}


def _operational_health_payload() -> dict:
    """Build the detailed health view for an authenticated operator only."""
    try:
        import publisher as _PUB
        wa_q = len(getattr(_PUB, "WA_QUEUE", []) or [])
    except Exception:
        wa_q = -1
    return {
        "success": True,
        "service": "manavivaha-api",
        "version": "2.2-hardened",
        "time": datetime.utcnow().isoformat(),
        "pay_mode": PP.pay_config().get("mode", ""),
        "counts": {
            "users": len(DB_USERS),
            "interests": len(DB_INTERESTS),
            "payments": len(DB_PAYMENTS),
            "orders": len(PP.PAY_ORDERS),
        },
        "wa_queue": wa_q,
        # P1-9: a quarantined grant store restricts every member's birth details and
        # per-viewer photos. An operator has to be able to see that without opening a
        # member's grants page, so it sits here with the rest of the health view.
        "profile_grants": PROFILE_GRANTS.audit_health(),
        # A lifecycle row that failed to write must be a number an operator can see,
        # not a line on a box nobody reads. Fail open, never fail quietly.
        "member_audit": MEMBER_AUDIT.health(),
        "message_telugu": "✅ Server బాగానే ఉంది",
    }


@app.get("/api/auth/capabilities")
def auth_capabilities():
    # erasure_self_service is answered by the same function the delete route calls,
    # so the account page's control and the privacy copy cannot claim a door the
    # route would refuse. The page asks; it does not assume.
    payload = dict(AUTH_POLICY.capabilities(os.environ))
    payload["erasure_self_service"] = _destructive_delete_enabled()
    return JSONResponse(payload, headers={"Cache-Control": "no-store"})


@app.get("/api/ready")
def api_ready():
    """Readiness probe: startup gates must finish before traffic is promoted."""
    if not bool(getattr(app.state, "ready", False)):
        return JSONResponse(
            status_code=503,
            content={
                "success": False,
                "service": "manavivaha-api",
                "status": "starting",
                "message_en": "The service has not completed its startup checks.",
                "message_telugu": "సర్వర్ startup checks ఇంకా పూర్తికాలేదు.",
            },
            headers={"Cache-Control": "no-store"},
        )
    return JSONResponse(
        status_code=200,
        content={
            "success": True,
            "service": "manavivaha-api",
            "version": "2.2-hardened",
            "status": "ready",
            "message_en": "The service is ready for traffic.",
            "message_telugu": "సర్వర్ traffic కోసం సిద్ధంగా ఉంది.",
        },
        headers={"Cache-Control": "no-store"},
    )


@app.get("/metrics")
def prometheus_metrics(request: Request):
    """Opt-in Prometheus scrape endpoint; disabled unless explicitly tokenized."""
    candidate = request.headers.get("x-metrics-token", "")
    authorization = request.headers.get("authorization", "")
    if not candidate and authorization.lower().startswith("bearer "):
        candidate = authorization[7:].strip()
    if not OBS.configured() or not OBS.authorized(candidate):
        # Do not advertise an operational endpoint when the owner has not enabled it.
        raise HTTPException(status_code=404, detail="Not found")
    payload, content_type = OBS.render()
    return Response(content=payload, media_type=content_type, headers={"Cache-Control": "no-store"})


def _release_identity() -> str:
    """The release this process is actually running.

    The front's /healthz reports the build it was compiled as; this is the backend's
    equivalent. It is read from where this file lives rather than from an environment
    variable, because on 2026-12-20 the environment was the thing that went stale while the
    code was already the new one - the live API ran 0d90ecc9 with an env that still named the
    previous release. RELEASE_ID still wins when it is set explicitly.
    """
    explicit = (os.environ.get("RELEASE_ID") or "").strip()
    if explicit:
        return explicit
    name = os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    prefix = "manavivaha-back-"
    return name[len(prefix):] if name.startswith(prefix) else ""


@app.get("/api/health")
def api_health(request: Request, response: Response):
    """Public liveness only, in every environment.

    Operational counts/payment mode stay behind admin auth (/api/admin/health)
    or dev/test mode. Previously the detailed shape was exposed whenever
    APP_ENV was unset - which is exactly how the live VM runs.

    no-store on both branches: this endpoint answers "which release is live",
    and an answer served from a cache is an answer about an older release. On
    2026-12-23 it returned the previous build for minutes after a real flip,
    which is the one way a liveness probe can be actively misleading.
    """
    response.headers["Cache-Control"] = "no-store, max-age=0"
    if dev_mode() or is_admin(request):
        return _operational_health_payload()
    return {
        "success": True,
        "service": "manavivaha-api",
        "version": "2.2-hardened",
        # Which release answered. Without it /api/health cannot settle which release is live,
        # and two agents cited it as provenance on 2026-12-20 when it carried no such fact.
        "release": _release_identity(),
        "time": datetime.utcnow().isoformat(),
        "status": "ok",
        "message_telugu": "✅ Server బాగానే ఉంది",
    }


@app.get("/api/admin/health")
def api_admin_health(request: Request):
    """Authenticated operational health; never expose counts/payment mode publicly."""
    require_admin(request)
    return _operational_health_payload()


@app.get("/api/admin/audit")
def api_admin_audit(request: Request, event: str = "", limit: int = 100, since: str = ""):
    """🌊 WAVE 26 — Money audit trail (admin): approve/pay/payout/refund history."""
    require_admin(request)
    items = MAUD.read_audit(event=(event or "").strip(), limit=limit, since=(since or "").strip())
    return {"success": True, "count": len(items), "events": items,
            "message_telugu": f"🧾 {len(items)} audit records"}


# Fields staff may correct on a member's record, and members may not. Gender is
# here because it decides who is shown to whom: a member flipping it themselves is
# an abuse vector, so a member asks and an admin makes the change, with a trail.
ADMIN_CORRECTABLE_FIELDS = {"gender"}

# The same normalisation the register form's value goes through. Kept beside the
# admin correction rather than shared, because the registration path is live and
# this route must never change what registration accepts.
_GENDER_WORDS = {
    "Bride": ("bride", "female", "f", "అమ్మాయి", "వధువు", "woman", "girl"),
    "Groom": ("groom", "male", "m", "అబ్బాయి", "వరుడు", "man", "boy"),
}


def _normalise_gender_word(value: str) -> str:
    clean = str(value or "").strip().lower()
    for canonical, words in _GENDER_WORDS.items():
        if clean in words or canonical.lower() in clean:
            return canonical
    raise HTTPException(400, {
        "reason": "GENDER_VALUE_INVALID",
        "message_en": "Gender must be Bride or Groom.",
        "message_te": "వధువు లేదా వరుడు ఎంచుకోండి.",
    })


# ------------------------------------------------------------------ gender review
# A gender that disagrees with what the member themselves submitted, or with what a
# reviewer reads from the record, is not corrected by writing over it: a name and a
# photo are evidence, not proof, and flipping the field from a photograph is the
# same class of error as the bug that produced the disagreement. Instead the row is
# held at review time and cannot be approved until the member confirms, so nothing
# is rewritten in either direction and no profile is approved on a guess.
GENDER_REVIEW_STATES = ("held", "member_confirmed", "cleared")


def _gender_review(user: dict) -> dict:
    review = (user or {}).get("gender_review")
    return dict(review) if isinstance(review, dict) else {}


def _gender_review_block(user: dict) -> str:
    """Why this row may not be approved yet, or "" when it may.

    "mismatch" is the automatic case: the registration's relationship answer implied
    the other gender, so the stored value is one the member never chose.
    """
    review = _gender_review(user)
    state = str(review.get("state") or "")
    if state == "cleared":
        return ""
    if state == "held":
        return "held"
    if state == "member_confirmed":
        confirmed = str(review.get("confirmed_gender") or "")
        return "" if confirmed and confirmed == str(user.get("gender") or "") else "member_says_other"
    if state == "staff_recorded":
        # A staff-recorded answer is a different claim from the member's own, but it
        # is still the member's answer, so it settles the row the same way.
        recorded = str(review.get("recorded_gender") or "")
        return "" if recorded and recorded == str(user.get("gender") or "") else "member_said_other"
    if str(user.get("gender_source") or "") == "mismatch":
        return "mismatch"
    return ""


def _require_gender_confirmed(user: dict) -> None:
    reason = _gender_review_block(user)
    if not reason:
        return
    raise HTTPException(409, {
        "reason": "GENDER_CONFIRMATION_REQUIRED",
        "blocked_by": reason,
        "message_en": "This profile's gender is waiting for the member to confirm it. Nothing has been changed; the row cannot be approved until they do.",
        "message_te": "ఈ ప్రొఫైల్ లింగం సభ్యుడు ధృవీకరించే వరకు ఆమోదం చేయలేరు.",
    })


def _control_actor(request: Request, fallback: str = "admin") -> str:
    item = CONTROL_AUTH.session(request) or {}
    return "control:" + str(item.get("username") or fallback)


@app.post("/api/admin/profile/{tsap_id}/gender-hold")
def api_admin_gender_hold(payload: dict, request: Request, tsap_id: str):
    """Hold a pending row for the member's own confirmation, or release a hold.

    Staff do not decide the gender here. They flag the disagreement, and the row
    waits: the correction route stays the only way a stored gender changes, and it
    changes it to what the member confirmed, not to what a reviewer guessed.
    """
    role = require_admin(request)
    actor = _control_actor(request, role)
    d = payload or {}
    clean_id = str(tsap_id or "").strip().upper()
    user = _find_user(clean_id)
    if not user:
        raise HTTPException(404, f"Profile {clean_id} not found")
    release = bool(d.get("release"))
    reason = str(d.get("reason") or "").strip()[:200]
    if not release and not reason:
        raise HTTPException(400, "A hold needs a reason: what does the gender disagree with?")

    snapshot = copy.deepcopy(user)
    review = _gender_review(user)
    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    if release:
        review.update({"state": "cleared", "cleared_by": actor, "cleared_at": now_iso})
        event = "gender_review_cleared"
    else:
        review.update({"state": "held", "reason": reason, "held_by": actor, "held_at": now_iso})
        event = "gender_review_held"
    user["gender_review"] = review

    if not _persist_core_state():
        user.clear()
        user.update(snapshot)
        raise HTTPException(503, "The review flag could not be saved safely. Nothing was changed.")
    try:
        PROFILE_HISTORY.record_update(clean_id, snapshot, user, actor=actor, source="admin",
                                      event=event, fields=["gender_review"])
    except Exception:
        logging.getLogger("tsap").warning("gender review trail row failed for %s", clean_id)

    return {"success": True, "tsap_id": clean_id, "state": review.get("state"),
            "blocked": _gender_review_block(user), "actor": actor}


@app.post("/api/profile/gender-confirm")
def api_profile_gender_confirm(payload: dict, request: Request):
    """The member states their own gender. The record is not rewritten here.

    A confirmation that matches the stored value clears the row for approval. A
    confirmation that differs is recorded and leaves the row blocked, so the change
    goes through the admin correction route with a trail - the member's answer is
    the authority for the correction, and the correction is the thing that writes.
    """
    _require_session_before_lookup(request)
    d = payload or {}
    clean_id = str(d.get("tsap_id") or d.get("id") or "").strip().upper()
    user = _find_user(clean_id)
    if not user:
        raise HTTPException(404, f"Profile {clean_id} not found")
    require_owner(request, clean_id)
    value = _normalise_gender_word(d.get("gender"))

    snapshot = copy.deepcopy(user)
    review = _gender_review(user)
    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    review.update({"state": "member_confirmed", "confirmed_gender": value,
                   "confirmed_by": "member:" + clean_id, "confirmed_at": now_iso})
    user["gender_review"] = review

    if not _persist_core_state():
        user.clear()
        user.update(snapshot)
        raise HTTPException(503, "Your confirmation could not be saved. Please try again.")
    try:
        PROFILE_HISTORY.record_update(clean_id, snapshot, user, actor=clean_id, source="member",
                                      event="gender_confirmed", fields=["gender_review"])
    except Exception:
        logging.getLogger("tsap").warning("gender confirmation trail row failed for %s", clean_id)

    return {"success": True, "tsap_id": clean_id, "record_gender": user.get("gender"),
            "confirmed_gender": value, "matches_record": value == str(user.get("gender") or ""),
            "blocked": _gender_review_block(user)}


GENDER_CONFIRMATION_CHANNELS = ("phone", "in_person", "whatsapp", "email", "other")


@app.post("/api/admin/profile/{tsap_id}/gender-confirmation")
def api_admin_gender_confirmation(payload: dict, request: Request, tsap_id: str):
    """Staff record what the member told them. Not the same claim as the member's own.

    Most members cannot sign in yet, so their answer arrives by phone or in person.
    The record says exactly that - who was told what, on what day, by which member of
    staff - and never that the member confirmed something on the site, because they
    did not. It does not write the gender either: it settles or blocks the row the
    same way the member's own confirmation does, and a change still goes through the
    correction route with a trail.
    """
    role = require_admin(request)
    actor = _control_actor(request, role)
    d = payload or {}
    clean_id = str(tsap_id or "").strip().upper()
    user = _find_user(clean_id)
    if not user:
        raise HTTPException(404, f"Profile {clean_id} not found")
    value = _normalise_gender_word(d.get("gender"))
    channel = str(d.get("channel") or "").strip().lower()
    if channel not in GENDER_CONFIRMATION_CHANNELS:
        raise HTTPException(400, {
            "reason": "CHANNEL_REQUIRED",
            "message_en": "Say how the answer reached us: " + ", ".join(GENDER_CONFIRMATION_CHANNELS) + ".",
            "channels": list(GENDER_CONFIRMATION_CHANNELS),
        })
    said_on = str(d.get("said_on") or "").strip()
    if not said_on:
        raise HTTPException(400, {
            "reason": "DATE_REQUIRED",
            "message_en": "Say when the member said it. A recorded answer without a date cannot be checked later.",
        })
    try:
        said_date = datetime.strptime(said_on, "%Y-%m-%d").date().isoformat()
    except ValueError:
        raise HTTPException(400, {
            "reason": "DATE_INVALID",
            "message_en": "The date must be written as YYYY-MM-DD.",
        })

    snapshot = copy.deepcopy(user)
    review = _gender_review(user)
    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    review.update({"state": "staff_recorded", "recorded_gender": value, "recorded_by": actor,
                   "recorded_at": now_iso, "channel": channel, "said_on": said_date,
                   "note": str(d.get("note") or "").strip()[:200]})
    user["gender_review"] = review

    if not _persist_core_state():
        user.clear()
        user.update(snapshot)
        raise HTTPException(503, "The recorded answer could not be saved safely. Nothing was changed.")
    try:
        PROFILE_HISTORY.record_update(clean_id, snapshot, user, actor=actor, source="admin",
                                      event="gender_recorded_by_staff", fields=["gender_review"])
    except Exception:
        logging.getLogger("tsap").warning("gender staff-recording trail row failed for %s", clean_id)

    sentence = (f"Staff recorded: the member said {value} on {said_date} "
                f"({channel}), recorded by {actor}.")
    return {"success": True, "tsap_id": clean_id, "record_gender": user.get("gender"),
            "recorded_gender": value, "channel": channel, "said_on": said_date,
            "matches_record": value == str(user.get("gender") or ""),
            "blocked": _gender_review_block(user), "actor": actor, "recorded_as": sentence}


@app.post("/api/admin/profile/{tsap_id}/correction")
def api_admin_profile_correction(payload: dict, request: Request, tsap_id: str):
    """Staff-only correction of a field a member cannot change themselves.

    Every correction writes an admin_correction row through the same trail the
    member's own edits use, naming the actor, so a record can always say who changed
    it and when. Partner preferences are derived from gender, so they are
    regenerated - but only where the member never set them: a member's own numbers
    are theirs and a correction must leave them exactly as they were.
    """
    role = require_admin(request)
    session_item = CONTROL_AUTH.session(request) or {}
    actor = "control:" + str(session_item.get("username") or role)

    field = str((payload or {}).get("field") or "").strip()
    if field not in ADMIN_CORRECTABLE_FIELDS:
        raise HTTPException(400, {
            "reason": "FIELD_NOT_CORRECTABLE",
            "message_en": "That field cannot be corrected here.",
            "message_te": "ఈ ఫీల్డ్ ఇక్కడ సరిచేయలేరు.",
            "correctable": sorted(ADMIN_CORRECTABLE_FIELDS),
        })

    clean_id = str(tsap_id or "").strip().upper()
    user = _find_user(clean_id)
    if not user:
        raise HTTPException(404, f"Profile {clean_id} not found")

    value = _normalise_gender_word((payload or {}).get("value"))
    before_value = str(user.get(field) or "")
    if before_value == value:
        return {"success": True, "changed": False, "tsap_id": clean_id, "field": field,
                "from": before_value, "to": value, "preferences": "unchanged"}

    snapshot = copy.deepcopy(user)
    user[field] = value
    preferences = "kept_member_choice"
    if not str((user.get("partner_preferences") or {}).get("saved_at") or "").strip():
        user["partner_preferences"] = _generate_default_preferences(user)
        preferences = "regenerated"

    if not _persist_core_state():
        user.clear()
        user.update(snapshot)
        raise HTTPException(503, "The correction could not be saved safely. Nothing was changed.")

    # A correction that lands on the gender the member confirmed resolves the row;
    # anything else leaves the hold in place rather than assuming it is settled.
    if field == "gender":
        review = _gender_review(user)
        if str(review.get("confirmed_gender") or review.get("recorded_gender") or "") == value:
            review.update({"state": "cleared", "cleared_by": actor,
                           "cleared_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat()})
            user["gender_review"] = review
            if not _persist_core_state():
                user.clear()
                user.update(snapshot)
                raise HTTPException(503, "The correction could not be saved safely. Nothing was changed.")

    try:
        PROFILE_HISTORY.record_update(clean_id, snapshot, user, actor=actor, source="admin",
                                      event="admin_correction", fields=[field, "partner_preferences"])
    except Exception:
        logging.getLogger("tsap").warning("admin correction trail row failed for %s", clean_id)

    return {"success": True, "changed": True, "tsap_id": clean_id, "field": field,
            "from": before_value, "to": value, "preferences": preferences, "actor": actor}


@app.get("/api/admin/profile-history/{tsap_id}")
def api_admin_profile_history(request: Request, tsap_id: str, limit: int = 100):
    """Who changed which field on this profile, and when.

    Read-only. Enumeration fields carry their before and after values; contact and
    free-text fields are recorded as changed and never quoted, because a phone
    number copied into a trail outlives every reason it was written.
    """
    require_admin(request)
    return {"success": True, **PROFILE_HISTORY.summary(tsap_id, limit)}


@app.get("/api/control/member-audit/{tsap_id}")
def control_member_audit(request: Request, tsap_id: str, limit: int = 100):
    """What happened to this member account, who did it and when. Read-only."""
    if not (is_admin(request) or is_automation(request)):
        CONTROL_AUTH.require(request)
    rows = MEMBER_AUDIT.trail(tsap_id, limit=limit)
    labels = {"hide": "hidden", "delete": "removed", "restore": "restored", "erase": "erased"}
    for row in rows:
        row["label"] = labels.get(str(row.get("action") or ""), str(row.get("action") or ""))
    removal = next((r for r in rows if str(r.get("action")) in MEMBER_AUDIT.REMOVALS), None)
    restored = next((r for r in rows if str(r.get("action")) == "restore"), None)

    def _who(row):
        return "%s %s" % (str(row.get("actor_kind") or ""), str(row.get("actor_id") or "")) if row else ""

    if removal and restored and str(restored.get("at")) >= str(removal.get("at")):
        current = "restored"
    elif removal:
        current = "removed"
    else:
        current = "active"
    summary = {
        "current_state": current,
        "removed_at": str((removal or {}).get("at") or ""),
        "removed_by": _who(removal),
        "restored_at": str((restored or {}).get("at") or ""),
        "restored_by": _who(restored),
    }
    return {"success": True, "tsap_id": str(tsap_id or "").strip().upper(),
            "count": len(rows), "summary": summary, "rows": rows}


@app.get("/api/pay/config")
def api_pay_config():
    """Public: Razorpay key_id (publishable) + plans + active offers. Secret NEVER."""
    return {"success": True, **PP.pay_config(), "plans": plan_list_with_free(),
            "offers": PP.active_offers()}


@app.post("/api/pay/order")
def api_pay_order(payload: dict, request: Request):
    """Create pay order — amount SERVER computes (client amount trust cheyyam)."""
    d = payload or {}
    tsap = str(d.get("tsap_id", "")).upper()
    require_owner(request, tsap)  # 🛡️ WAVE 25: vere vaalla peruna orders vaddu
    _pay_user = _find_user(tsap)
    if not _pay_user:  # 🌊 WAVE 34: fail fast — user lekapothe dangling paid order vaddu
        raise HTTPException(404, "⚠️ User దొరకలేదు — ముందు register చెయ్యండి")
    _require_verified_email(_pay_user)
    res = PP.create_pay_order(tsap, str(d.get("purpose", "credits")),
                              str(d.get("ref", "")), str(d.get("offer_code", "") or ""),
                              device_hash=device_hash_from_headers(request.headers))
    if not res.get("success"):
        raise HTTPException(400, res.get("message_telugu"))
    return res


@app.post("/api/pay/verify")
def api_pay_verify(payload: dict, request: Request):
    """Razorpay verify → signature OK అయితే ONLY fulfill. Idempotent."""
    d = payload or {}
    oid = str(d.get("order_id", "") or d.get("pay_order_id", ""))
    po = PP.get_pay_order(oid)
    if po:
        require_owner(request, po.get("tsap_id", ""))  # 🛡️ WAVE 25: mee order ke verify
    res = PP.verify_payment(oid,
                            str(d.get("razorpay_order_id", "")), str(d.get("razorpay_payment_id", "")),
                            str(d.get("razorpay_signature", "")))
    if not res.get("success"):
        raise HTTPException(400, res.get("message_telugu"))
    if not res.get("duplicate"):
        _rc = res.get("receipt", {}) or {}
        MAUD.audit("pay_verified", str(_rc.get("tsap_id", "") or (po.get("tsap_id", "") if po else "")),
                   {"order_id": oid, "payment_id": _rc.get("payment_id", ""), "amount": _rc.get("amount")})
        _persist_core_state()
    return res


@app.get("/api/pay/status/{order_id}")
def api_pay_status(order_id: str, request: Request):
    po = PP.get_pay_order(order_id)
    if not po:
        raise HTTPException(404, "Order dorakaledu")
    require_owner(request, po.get("tsap_id", ""))  # 🛡️ WAVE 25: order enum + UTR scrape ban
    safe = {k: v for k, v in po.items() if k not in ("signature", "payment_id", "device_hash")}
    return {"success": True, "order": safe}


@app.post("/api/pay/claim")
def api_pay_claim(payload: dict, request: Request):
    """🌊 WAVE 25 — USER submits UTR in-app (claim ≠ confirm — admin verifies statement)."""
    d = payload or {}
    oid = str(d.get("order_id", "") or d.get("pay_order_id", ""))
    po = PP.get_pay_order(oid)
    if not po:
        raise HTTPException(404, "Order dorakaledu")
    require_owner(request, po.get("tsap_id", ""))
    # NOT behind the verified-email gate, deliberately: an order can only exist because order
    # creation (/api/pay/order) passed the gate, or it predates the gate. Either way the member
    # may already have paid by UPI, and claim_utr is how they report it, so blocking it could
    # leave a paid member without fulfilment. /api/pay/verify and the webhook are the same.
    res = PP.claim_utr(oid, po.get("tsap_id", ""), str(d.get("utr", "") or ""))
    if not res.get("success"):
        raise HTTPException(400, res.get("message_telugu"))
    return res


@app.post("/api/pay/webhook")
async def api_pay_webhook(request: Request):
    """🌊 WAVE 25 — Razorpay webhook: HMAC verify → auto-fulfill (signature = auth)."""
    raw = await request.body()
    sig = request.headers.get("X-Razorpay-Signature", "")
    if not PP.verify_webhook_signature(raw, sig):
        raise HTTPException(401, "Bad webhook signature")
    try:
        event = json.loads(raw.decode("utf-8") or "{}")
    except Exception:
        raise HTTPException(400, "Bad webhook body")
    res = PP.handle_razorpay_webhook(event)
    # v2.3 step 7a: the referral pipeline rides the same verified webhook
    # (enqueue + consume against the live stores). It NEVER affects
    # fulfillment: failures are audited and retried on the next delivery
    # because the inbox cursor holds. Inert until RAZORPAY_WEBHOOK_SECRET
    # is configured; payouts stay OFF regardless.
    try:
        import referral_bind as RB
        _rb = RB.wire_webhook(raw, sig, request.headers.get("X-Razorpay-Event-Id", ""),
                              users=DB_USERS, orders=PP.PAY_ORDERS, payouts=REFERRAL.PAYOUTS)
        if not _rb.get("ok"):
            MAUD.audit("referral_webhook_deferred", "razorpay",
                       {"stage": str(_rb.get("stage", "")), "error": str(_rb.get("error", ""))})
    except Exception as _e:
        MAUD.audit("referral_webhook_deferred", "razorpay",
                   {"stage": "route", "error": str(_e)[:120]})
    if res.get("ok") and not res.get("duplicate") and not res.get("ignored"):
        _rc = res.get("receipt", {}) or {}
        MAUD.audit("webhook_fulfilled", "razorpay", {"order_id": _rc.get("pay_order_id", ""),
                                                     "payment_id": _rc.get("payment_id", ""),
                                                     "amount": _rc.get("amount")})
        _persist_core_state()
    return {"success": bool(res.get("ok")), **res}


@app.post("/api/pay/webhook/phonepe", include_in_schema=False)
async def api_pay_webhook_phonepe(request: Request):
    """PhonePe webhook receiver (TEST MODE PREP, flag OFF): verify the webhook
    signature/authorization, record the event for reconciliation. Never
    fulfills, credits or refunds. 404 while PAY_GATEWAY_WEBHOOKS_ENABLED is off."""
    if not PP.gateway_webhooks_enabled():
        raise HTTPException(404, "Not found")
    raw = await request.body()
    auth = request.headers.get("Authorization", "")
    xverify = request.headers.get("X-VERIFY", "")
    if not (PP.verify_phonepe_authorization(auth) or PP.verify_phonepe_xverify(raw, xverify)):
        raise HTTPException(401, "Bad webhook signature")
    try:
        body = json.loads(raw.decode("utf-8") or "{}")
    except Exception:
        raise HTTPException(400, "Bad webhook body")
    if not isinstance(body, dict):
        raise HTTPException(400, "Bad webhook body")
    res = PP.handle_phonepe_webhook(body)
    MAUD.audit("gateway_webhook", "phonepe", {"event": res.get("event", ""), "state": res.get("state", "")})
    return {"success": bool(res.get("ok")), **res}


@app.post("/api/pay/webhook/ccavenue", include_in_schema=False)
async def api_pay_webhook_ccavenue(request: Request):
    """CCAvenue response/webhook receiver (TEST MODE PREP, flag OFF): decrypt
    encResp with the working key (authenticity = correct decryption), record
    the event. Never fulfills, credits or refunds. 404 while the flag is off."""
    if not PP.gateway_webhooks_enabled():
        raise HTTPException(404, "Not found")
    form = await request.form()
    enc_resp = str(form.get("encResp", "") or "")
    try:
        res = PP.handle_ccavenue_webhook(enc_resp)
    except ValueError:
        raise HTTPException(401, "Bad webhook signature")
    if res.get("reason") == "order_id_missing":
        raise HTTPException(400, "order_id missing in webhook")
    if res.get("reason") == "content_mismatch":
        raise HTTPException(401, "Bad webhook content")
    MAUD.audit("gateway_webhook", "ccavenue", {"order_id": res.get("order_id", ""),
                                               "order_status": res.get("order_status", "")})
    return {"success": bool(res.get("ok")), **res}


@app.get("/api/admin/payments")
def api_admin_payments(request: Request, status: str = ""):
    require_admin(request)
    items = [o for o in PP.PAY_ORDERS if not status or o.get("status") == status]
    # device_hash is fraud-gate material, never API output (Arena PR #269 round 1).
    items = [{k: v for k, v in o.items() if k != "device_hash"} for o in items]
    return {"success": True, "count": len(items), "orders": list(reversed(items)),
            "stats": PP.pay_stats()}


@app.post("/api/admin/payments/{order_id}/confirm")
def api_admin_pay_confirm(order_id: str, payload: dict, request: Request):
    """Manual-UPI fallback: admin UTR verify చేసి confirm → fulfill."""
    require_admin(request)
    res = PP.confirm_manual(order_id, str((payload or {}).get("utr", "")))
    if not res.get("success"):
        raise HTTPException(400, res.get("message_telugu"))
    if not res.get("duplicate"):
        _rc = res.get("receipt", {}) or {}
        MAUD.audit("pay_confirmed", "admin", {"order_id": order_id, "utr": _rc.get("utr", ""),
                                              "amount": _rc.get("amount"), "tsap_id": _rc.get("tsap_id", "")})
        _persist_core_state()
    return res


@app.post("/api/admin/payments/{order_id}/refund")
def api_admin_pay_refund(order_id: str, payload: dict, request: Request):
    """WAVE 34 PREMIUM - REAL refund: Razorpay API (auto) leda manual-UPI (note+proof).
    Money back + benefits reverse (credits/boost/campaign/assist) + commission clawback."""
    require_admin(request)
    d = payload or {}
    res = PP.refund_order(order_id, str(d.get("reason", "") or ""), str(d.get("note", "") or ""))
    if not res.get("success"):
        raise HTTPException(400, res.get("message_telugu"))
    if not res.get("duplicate"):
        MAUD.audit("pay_refunded", "admin", {"order_id": order_id, "refund_id": res.get("refund_id", ""),
                                             "via": res.get("via", ""), "reversed": res.get("reversed", [])})
        _persist_core_state()
    return res


# ============================================================================
# WAVE 35 - ADMIN OPS (profiles queue + ban + stories queue)
# ============================================================================
def _queue_status(user: Dict[str, Any]) -> str:
    """The status the staff queue should read for one record.

    A record with no `status` is the normal shape in this store, not an anomaly: the backfill
    found 20 of the 21 live records that way, and the approved one was approved by the flag
    alone. So a missing status is derived from `is_approved` instead of defaulting to
    "pending". Defaulting would show an approved member to a moderator as awaiting review, and
    the moderator would then re-approve or reject somebody who is already live - worse than the
    status-blind queue this filter replaced.
    """
    current = str(user.get("status") or "").strip().lower()
    if current:
        return current
    return "approved" if user.get("is_approved") else "pending"


@app.get("/api/admin/profiles")
def api_admin_profiles(
    request: Request,
    status: str = "pending",
    q: str = "",
    paid_status: str = "all",
    date_filter: str = "all",
    start_date: str = "",
    end_date: str = "",
    limit: int = 30,
    offset: int = 0,
):
    """Profile review queue with role-scoped contact handling.

    Staff can review a profile but must never receive a raw phone number,
    recipient URL, or message body. Owner-only operational actions should use a
    server-side audited queue rather than copy/paste links.
    """
    role = require_admin(request, staff_ok=True)
    status = (status or "pending").strip().lower()
    if status not in ("pending", "approved", "banned", "all"):
        raise HTTPException(400, "status: pending/approved/banned/all")
    limit = clamp_int(limit, "limit", 1, 100, 30)
    offset = clamp_int(offset, "offset", 0, 100000, 0)
    items = list(DB_USERS)

    # Filter on the record's status, the way the control console queue does. The old test
    # here was `not is_approved and not is_banned`, which is status-blind: a member who had
    # deleted their account appeared in this queue as a row a moderator could act on.
    if status == "pending":
        items = [u for u in items if _queue_status(u) == "pending" and not is_banned_member(u)]
    elif status == "approved":
        items = [u for u in items if _queue_status(u) == "approved" and not is_banned_member(u)]
    elif status == "banned":
        items = [u for u in items if is_banned_member(u)]
    elif status == "all":
        # Every record staff can act on. A member who has left is not one of them: the
        # approve and reject buttons on this row act on an account that no longer exists,
        # and one click brings a deleted member back. A banned member stays here, because
        # a ban can be appealed and lifted, and that is a decision staff make in this view.
        items = [u for u in items if not is_departed_member(u)]

    # Paid vs Unpaid filter
    paid_status = (paid_status or "all").strip().lower()
    if paid_status == "paid":
        items = [u for u in items if str(u.get("plan", "FREE")).upper() not in ("FREE", "") or int(u.get("credits", 0) or 0) > 3]
    elif paid_status == "unpaid":
        items = [u for u in items if str(u.get("plan", "FREE")).upper() in ("FREE", "") and int(u.get("credits", 0) or 0) <= 3]

    # Date Filtering (Today / Yesterday / 7 Days / Custom Range)
    now_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    today_ist = now_ist.strftime("%Y-%m-%d")
    today_utc = datetime.utcnow().strftime("%Y-%m-%d")
    yesterday_ist = (now_ist - timedelta(days=1)).strftime("%Y-%m-%d")
    week_ago_ist = (now_ist - timedelta(days=7)).strftime("%Y-%m-%d")

    date_filter = (date_filter or "all").strip().lower()
    if date_filter == "today":
        items = [u for u in items if str(u.get("created_at", ""))[:10] in (today_ist, today_utc)]
    elif date_filter == "yesterday":
        items = [u for u in items if str(u.get("created_at", ""))[:10] == yesterday_ist]
    elif date_filter == "7d":
        items = [u for u in items if str(u.get("created_at", ""))[:10] >= week_ago_ist]
    elif date_filter == "range" and (start_date or end_date):
        if start_date:
            items = [u for u in items if str(u.get("created_at", ""))[:10] >= start_date[:10]]
        if end_date:
            items = [u for u in items if str(u.get("created_at", ""))[:10] <= end_date[:10]]

    if q.strip():
        ql = q.strip().lower()
        items = [u for u in items if ql in str(u.get("tsap_id", "")).lower() or ql in str(u.get("full_name", "")).lower()
                 or ql in str(u.get("phone", "")) or ql in str(u.get("caste", "")).lower()
                 or ql in str(u.get("district", "")).lower()]

    items.sort(key=lambda u: str(u.get("created_at", "")), reverse=(status != "pending"))
    total = len(items)
    rows = []
    for u in items[offset:offset + limit]:
        ph = u.get("phone", "")
        fn = u.get("full_name", "గారు")
        plan_name = u.get("plan", "FREE")
        is_paid = str(plan_name).upper() not in ("FREE", "") or int(u.get("credits", 0) or 0) > 3
        
        # Never serialize a recipient URL/message body into a list response.
        # Staff receives only a masked phone; an owner-only action endpoint can
        # queue a consent-checked message server-side when that feature is enabled.
        rows.append({"tsap_id": u.get("tsap_id"), "full_name": u.get("full_name"), "gender": u.get("gender"),
                     "age": u.get("age"), "caste": u.get("caste"), "district": u.get("district"), "state": u.get("state"),
                     "phone": ph if role == "owner" else "",
                     "phone_masked": mask_phone(ph),
                     "phone_access": "owner_only" if role == "owner" else "masked_staff",
                     "phone_verified": bool(u.get("phone_verified")),
                     "photo_verified": bool(u.get("selfie_verified") or u.get("photo_status") == "approved"),
                     "verification_level": safety.verification_badge(u)["level"],
                     "is_verified": safety.has_verification_evidence(u), "id_verified": bool(u.get("id_verified")),
                     "id_verification_method": u.get("id_verification_method", ""),
                     "id_verified_at": u.get("id_verified_at", ""), "is_approved": bool(u.get("is_approved")),
                     "is_banned": bool(u.get("is_banned")), "member_state": member_state(u),
                     "warnings": int(u.get("warnings", 0) or 0),
                     "credits": u.get("credits", 0), "plan": plan_name, "is_paid_member": is_paid,
                     "has_photo": bool(u.get("photo_urls")), "photo_status": u.get("photo_status", "none"),
                     "created_at": u.get("created_at", ""), "card_url": u.get("card_url", ""),
                     "wa_followup_url": "",
                     "wa_followup_available": bool(role == "owner" and ph),
                     "message_body": ""})

    return {"success": True, "status": status, "total": total, "count": len(rows), "offset": offset, "limit": limit,
            "paid_status": paid_status, "date_filter": date_filter,
            "profiles": rows,
            "message_telugu": "👥 %d profiles (%s • %s)" % (total, status, paid_status)}


@app.post("/api/admin/manual-plan-activate")
def api_admin_manual_plan_activate_body(payload: dict, request: Request):
    """ADMIN - Manual plan activation alias with payload body."""
    data = payload or {}
    tsap_id = str(data.get("tsap_id") or data.get("id") or "").strip()
    if not tsap_id:
        raise HTTPException(400, "tsap_id is required in payload")
    return api_admin_activate_plan(tsap_id, data, request)


@app.post("/api/admin/profiles/{tsap_id}/activate-plan")
def api_admin_activate_plan(tsap_id: str, payload: dict, request: Request):
    """Compatibility alias for the audited current-plan grant workflow.

    The old endpoint accepted arbitrary plan IDs, client-chosen credits, and a
    missing payment proof. Keep the URL for existing operators, but route it
    through the same bounded accounting path as the control portal.
    """
    require_admin(request, staff_ok=False)
    data = payload or {}
    legacy_map = {
        "SAMBANDHAM_99": "S_99",
        "VIP_199": "S_199",
        "PREMIUM_499": "S_499",
    }
    requested_plan = str(data.get("plan_id") or data.get("plan") or "").strip().upper()
    plan_code = legacy_map.get(requested_plan, requested_plan)
    if plan_code not in {"S_99", "S_199", "S_299", "S_499"}:
        raise HTTPException(400, "This legacy URL supports only the current paid consumer plans")
    forwarded = dict(data)
    forwarded.update({
        "tsap_id": tsap_id,
        "plan": plan_code,
        "method": data.get("method") or data.get("payment_method") or data.get("payment_mode"),
        "notes": data.get("notes") or data.get("note") or "",
        "utr": data.get("utr") or data.get("payment_proof") or "",
    })
    # api_admin_grant_plan performs the recognized-mode, proof/reason, fixed
    # amount/credit, duplicate-reference, and rollback checks.
    return api_admin_grant_plan(forwarded, request)


@app.post("/api/admin/profiles/{tsap_id}/id-verification")
def api_admin_id_verification(tsap_id: str, payload: dict, request: Request):
    """Manual government-ID review. Stores only the decision metadata, never the ID number/image."""
    require_admin(request, staff_ok=True)
    user = _find_user(str(tsap_id or "").upper())
    if not user:
        raise HTTPException(404, "Profile dorakaledu")
    data = payload or {}
    verified = bool(data.get("verified", True))
    method = str(data.get("method", "government_id") or "government_id").strip().lower()
    if method not in ("government_id", "aadhaar_offline", "passport", "driving_licence", "voter_id", "manual_review"):
        raise HTTPException(400, "Unsupported verification method")
    note = clean(str(data.get("note", "") or ""), 160)
    now = datetime.utcnow().isoformat()
    user["id_verified"] = verified
    user["id_verification_method"] = method if verified else ""
    user["id_verified_at"] = now if verified else ""
    user["id_verified_by"] = "admin" if verified else ""
    # No document identifiers or images are persisted by this action.
    MAUD.audit("id_verified" if verified else "id_verification_revoked", "admin",
               {"tsap_id": user.get("tsap_id"), "method": method, "note": note})
    DBSTORE.save(DBSTORE.snapshot(DB_USERS, DB_INTERESTS, DB_PAYMENTS, DB_OTPS,
                                  VERIFIED_PHONES, DB_VIEWS, DB_SAVES, DB_DIGEST, DB_REPORTS, DB_BLOCKS), force=True)
    return {"success": True, "tsap_id": user.get("tsap_id"), "id_verified": verified,
            "method": user.get("id_verification_method", ""), "verified_at": user.get("id_verified_at", ""),
            "message_telugu": ("🪪 Government ID review status recorded; other profile details are not verified by this check." if verified
                                else "Government ID review status revoked")}


@app.post("/api/admin/profiles/{tsap_id}/ban")
def api_admin_ban(tsap_id: str, payload: dict, request: Request):
    """ADMIN - profile ban (search/matches/channels నుంచి పోతుంది) + audit."""
    require_admin(request, staff_ok=True)
    u = _find_user(tsap_id.upper())
    if not u:
        raise HTTPException(404, "Profile dorakaledu")
    user_before = copy.deepcopy(u)
    _write_ban_fields(u, True)
    u["is_approved"] = False
    u["banned_at"] = datetime.utcnow().isoformat()
    u["banned_reason"] = str((payload or {}).get("reason", "") or "")[:200]
    if not _persist_core_state():
        u.clear()
        u.update(user_before)
        _reindex_users()
        raise HTTPException(503, "Profile ban could not be saved safely. Please retry.")
    # A ban must not return success while the indexed member-search still has the
    # previous approved row. The state save normally rebuilds this projection; make
    # the required refresh explicit here because its other refreshes are best-effort.
    try:
        ESQL.rebuild_search_projection(DB_USERS, ECOSYSTEM3.parse_salary_bounds_inr)
    except Exception as exc:
        u.clear()
        u.update(user_before)
        _reindex_users()
        _persist_core_state()
        raise HTTPException(503, "Profile ban and search refresh could not be saved safely. Please retry.") from exc
    MAUD.audit("profile_ban", "admin", {"tsap_id": u["tsap_id"], "reason": u["banned_reason"]})
    return {"success": True, "tsap_id": u["tsap_id"], "banned": True,
            "message_telugu": "\u26D4 %s ban - search/matches/channels నుంచి పోతుంది" % u["tsap_id"]}


@app.post("/api/admin/profiles/{tsap_id}/unban")
def api_admin_unban(tsap_id: str, request: Request):
    """ADMIN - unban + approve (malli live) + audit."""
    require_admin(request, staff_ok=True)
    u = _find_user(tsap_id.upper())
    if not u:
        raise HTTPException(404, "Profile dorakaledu")
    prior = str(u.get("status_before_ban") or "").strip().lower()
    if prior in {"deleted", "married_fixed"}:
        # Unban re-approves. It must not bring back a member whose record was closed before
        # the ban, because that would undo an erasure through an unrelated staff action.
        raise HTTPException(409, {
            "reason": "MEMBER_CLOSED",
            "message_en": "This member was closed (deleted or married) before the ban. Unbanning would bring a closed record back; restore the record deliberately if that is intended.",
            "message_te": "ఈ సభ్యుడు బాన్‌కు ముందే మూసివేయబడ్డారు (తొలగించబడింది లేదా వివాహం అయింది). అన్‌బాన్ చేస్తే మూసివేసిన రికార్డు తిరిగి వస్తుంది; అది కావాలంటే రికార్డును ఉద్దేశపూర్వకంగా పునరుద్ధరించండి.",
        })
    user_before = copy.deepcopy(u)
    u["is_approved"] = True
    _write_ban_fields(u, False)
    u["unbanned_at"] = datetime.utcnow().isoformat()
    if not _persist_core_state():
        u.clear()
        u.update(user_before)
        _reindex_users()
        raise HTTPException(503, "Profile unban could not be saved safely. Please retry.")
    try:
        ESQL.rebuild_search_projection(DB_USERS, ECOSYSTEM3.parse_salary_bounds_inr)
    except Exception as exc:
        u.clear()
        u.update(user_before)
        _reindex_users()
        _persist_core_state()
        raise HTTPException(503, "Profile unban and search refresh could not be saved safely. Please retry.") from exc
    MAUD.audit("profile_unban", "admin", {"tsap_id": u["tsap_id"]})
    return {"success": True, "tsap_id": u["tsap_id"], "banned": False,
            "message_telugu": "\u2705 %s unban + approve - malli live" % u["tsap_id"]}


@app.get("/api/admin/stories")
def api_admin_stories(request: Request, status: str = "pending", limit: int = 50):
    """ADMIN - user success stories queue (approve -> /stories page + channels)."""
    require_admin(request)
    status = (status or "").strip().lower()
    if status and status not in ("pending", "approved", "rejected"):
        raise HTTPException(400, "status: pending/approved/rejected (khali = anni)")
    limit = clamp_int(limit, "limit", 1, 200, 50)
    items = [s for s in A11.STORIES if not status or s.get("status") == status]
    items = list(reversed(items[-limit:]))
    return {"success": True, "status": status or "all", "count": len(items), "stories": items,
            "message_telugu": "\U0001F491 %d stories (%s)" % (len(items), status or "all")}


# ============================================================================
# WAVE 38 — OWNER DASHBOARD (business numbers: revenue + funnel + system)
# ============================================================================
@app.get("/api/owner/summary")
def api_owner_summary(request: Request):
    """👑 Owner business summary — ADMIN KEY ONLY (revenue/funnel/system).
    Prathi section defensive (okati fail ayina migathavi vastayi — never 500)."""
    require_admin(request)
    out: dict = {"success": True, "at": datetime.utcnow().isoformat()}
    try:
        ps = PP.pay_stats()
        paid = [o for o in PP.PAY_ORDERS if o.get("status") == "paid"]
        by_mode: dict = {}
        for o in paid:
            m = str(o.get("mode", "manual_upi") or "manual_upi")
            by_mode[m] = by_mode.get(m, 0) + int(o.get("final_amount", 0) or 0)
        days: dict = {}
        for o in paid:
            d = str(o.get("paid_at", "") or "")[:10] or "unknown"
            days[d] = days.get(d, 0) + int(o.get("final_amount", 0) or 0)
        series = [{"date": k, "collected": v} for k, v in sorted(days.items())[-7:]]
        out["revenue"] = {"orders": ps.get("orders", 0), "paid": ps.get("paid", 0),
                          "pending": ps.get("pending", 0), "refunded": ps.get("refunded", 0),
                          "collected": ps.get("collected", 0), "by_mode": by_mode,
                          "series_7d": series, "offers_live": ps.get("offers_live", 0),
                          "pay_mode": PP.pay_config().get("mode", "")}
    except Exception:
        out["revenue"] = {"orders": 0, "paid": 0, "error": True}
    try:
        users = list(DB_USERS)
        out["users"] = {"total": len(users),
                        "approved": len([u for u in users if u.get("is_approved") and not u.get("is_banned")]),
                        "pending": len([u for u in users if not u.get("is_approved") and not u.get("is_banned")]),
                        "banned": len([u for u in users if u.get("is_banned")]),
                        "brides": len([u for u in users if u.get("gender") == "Bride"]),
                        "grooms": len([u for u in users if u.get("gender") == "Groom"]),
                        "recorded_checks": len([u for u in users if safety.has_verification_evidence(u)]),
                        "nri": len([u for u in users if _is_nri(u)]),
                        "with_photo": len([u for u in users if u.get("photo_urls")]),
                        "with_voice": len([u for u in users if u.get("voice_url")]),
                        "boosted": len([u for u in users if A11.is_boosted(u)]),
                        "credits_out": sum(int(u.get("credits", 0) or 0) for u in users),
                        "wallet_out": sum(int(u.get("wallet", 0) or 0) for u in users)}
    except Exception:
        out["users"] = {"total": 0, "error": True}
    try:
        ins = list(DB_INTERESTS)
        by_st: dict = {}
        for r in ins:
            s = str(r.get("status", "?"))
            by_st[s] = by_st.get(s, 0) + 1
        unlocks = sum(len(v) for v in (S12.UNLOCKS or {}).values()) if isinstance(S12.UNLOCKS, dict) else 0
        out["funnel"] = {"interests": len(ins), "by_status": by_st,
                         "accept_rate": round(100 * by_st.get("accepted", 0) / max(1, len(ins))),
                         "unlocks": unlocks}
    except Exception:
        out["funnel"] = {"interests": 0, "error": True}
    try:
        subs = list(A11.PUSH_SUBS or [])
        streakers = [u for u in DB_USERS if int(u.get("streak_count", 0) or 0) > 0]
        out["engagement"] = {"push_subs": len(subs), "push_queued": len(A11.PUSH_QUEUE or []),
                             "streak_users": len(streakers),
                             "jathakam_pending": len([j for j in (AST.JATHAKAMS or []) if j.get("status") == "pending"])}
    except Exception:
        out["engagement"] = {"push_subs": 0, "error": True}
    try:
        cov = CHAN.coverage()
        out["channels"] = {"by_tier": cov.get("by_tier", {}), "gaps": cov.get("critical_gaps", [])[:8]}
    except Exception:
        out["channels"] = {"by_tier": {}, "error": True}
    try:
        out["referral"] = {"paid_referrals": sum(int((u.get("referral_stats") or {}).get("paid_count", 0) or 0) for u in DB_USERS),
                           "referrers": len([u for u in DB_USERS if int((u.get("referral_stats") or {}).get("paid_count", 0) or 0) > 0])}
    except Exception:
        out["referral"] = {"paid_referrals": 0, "error": True}
    try:
        out["system"] = {"wa_queue": len(WA_QUEUE or []), "dead_letters": len(WA_DEAD or []),
                         "worker": bool(worker_running()),
                         "pay_mode": PP.pay_config().get("mode", ""),
                         "vapid_ready": A11.vapid_delivery_ready(),
                         "telegram_routing_eligible": publish_status().get("telegram", {}).get("routing_eligible_count", 0),
                         "telegram_external_status_checked": False}
    except Exception:
        out["system"] = {"error": True}
    return out


@app.get("/api/pay/qr/{order_id}.png")
def api_pay_qr_png(order_id: str, token: str = ""):
    """Generate a QR only with the per-order capability returned to its owner.

    An order ID is not a secret: it can appear in support messages, browser
    history, or logs. Requiring the high-entropy token prevents unauthenticated
    enumeration of merchant UPI destinations and exact payment amounts.
    """
    import io
    from urllib.parse import urlencode
    import qrcode
    from fastapi.responses import Response

    po = PP.get_pay_order(order_id)
    if not po:
        raise HTTPException(404, "Payment order not found")
    expected_token = str(po.get("qr_token", "") or "")
    if not expected_token or not token or not hmac.compare_digest(token, expected_token):
        raise HTTPException(403, "A valid payment-order QR token is required")
    cfg = PP.pay_config()
    if po.get("mode") != "manual_upi" or not cfg.get("upi_id"):
        raise HTTPException(409, "UPI QR is unavailable for this payment order")
    upi_uri = "upi://pay?" + urlencode({
        "pa": cfg["upi_id"],
        "pn": "Mana Vivaha",
        "am": str(int(po["final_amount"])),
        "cu": "INR",
        "tn": f"ManaVivaha {order_id}",
    })
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(upi_uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#7A0C2E", back_color="#FFFDF7")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png")


@app.get("/api/legal/acceptance")
def api_legal_acceptance():
    """Retired: this service does not publish an evidence-backed acceptance certificate."""
    raise HTTPException(
        status_code=410,
        detail="No evidence-backed owner acceptance record is published by this service.",
    )


@app.get("/api/admin/backup/export")
def api_admin_backup_export(request: Request):
    """💾 WAVE 39 — anni data files ZIP download (ADMIN KEY ONLY)."""
    require_admin(request)
    import backup39
    from fastapi.responses import Response
    try:
        # API-served archive: device_hash is fraud-gate material and never
        # leaves in an HTTP response, so the route serves the redacted
        # variant; internal snapshots keep full fidelity (Arena PR #269).
        blob, name = backup39.export_zip_api()
    except backup39.RedactionRefused as exc:
        raise HTTPException(503, "backup export refused: the core database could not be redacted safely; no archive was served") from exc
    except (OSError, RuntimeError) as exc:
        raise HTTPException(503, "complete backup unavailable; the configured core database could not be read") from exc
    return Response(content=blob, media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="%s"' % name})


def _rebind_core_from_store() -> bool:
    """Rebuild the in-memory core lists from the store, atomically w.r.t. registrations.

    Called by the admin restore route after the zip has been applied. The store read and the
    rebind both happen under _REGISTER_LOCK so a registration's append-and-save cannot land
    between them; without the lock a member registered during a restore disappeared from
    memory and the next flush wrote the member-less list over the store.
    """
    with _REGISTER_LOCK:
        _snap = DBSTORE.load()
        if not (isinstance(_snap, dict) and _snap.get("users") is not None):
            return False
        DB_USERS.clear()
        DB_USERS.extend(_snap.get("users", []))
        DB_INTERESTS.clear()
        DB_INTERESTS.extend(_snap.get("interests", []))
        DB_PAYMENTS.clear()
        DB_PAYMENTS.extend(_snap.get("payments", []))
        DB_OTPS.clear()
        DB_OTPS.update(_snap.get("otps", {}))
        VERIFIED_PHONES.clear()
        for _ph in _snap.get("verified_phones", []) or []:
            VERIFIED_PHONES.add(_ph)
        DB_VIEWS.clear()
        DB_VIEWS.extend(_snap.get("views", []))
        DB_SAVES.clear()
        DB_SAVES.extend(_snap.get("saves", []))
        DB_DIGEST.clear()
        DB_DIGEST.extend(_snap.get("digest", []))
        DB_REPORTS.clear()
        DB_REPORTS.extend(_snap.get("reports", []) or [])
        DB_BLOCKS.clear()
        DB_BLOCKS.extend(_snap.get("blocks", []) or [])
        # The id and phone indexes are built from these lists and were left pointing at
        # the pre-restore objects: the restore reported success, the files on disk were
        # right, and every lookup kept serving a world that no longer existed until the
        # next restart. Rebuilt here, inside the same lock, so the index and the lists
        # can never disagree.
        _reindex_users()
    return True


@app.get("/api/admin/store/reload")
async def api_admin_store_reload_status(request: Request):
    """Answer whether the POST on this path would be allowed. Changes nothing.

    A flip kills the old colour before it asks the POST, so a refusal there arrives after the
    point of no return. This answers the same question at the preflight stage, while the old
    colour is still serving. It is sufficient rather than advisory: nothing can set the flag
    between this answer and the POST, because Caddy does not point at the new colour until the
    reload has happened and the new colour's port is loopback-only.
    """
    require_admin(request)
    served = bool(_MEMBER_TRAFFIC["served"])
    return {"success": True, "would_reload": not served, "member_requests_served": served}


@app.post("/api/admin/store/reload")
async def api_admin_store_reload(request: Request):
    """Re-read the member store into this process. Called by a deploy, not by a person.

    WHY THIS EXISTS. A flip boots the new colour before the old one stops, because the boot peak
    has to be paid off-traffic. The old colour's shutdown flush is then the last write to the
    store, so the new colour's memory predates it and has to be re-read. Doing that by restarting
    costs the whole cold start - 13,091 ms measured on 2026-12-24 - inside Caddy's 15 s
    lb_try_duration, leaving 1.9 s of margin. This route costs one store read instead (median
    4.9 ms on the same box) and no restart.

    IT IS NOT A SECOND RELOAD PATH. It calls _rebind_core_from_store(), the function the restore
    route already uses, so it takes the same _REGISTER_LOCK and a registration cannot land
    between the read and the rebind.

    THE GUARD. A reload discards in-memory state, which is only safe for a process that has not
    answered a member. It refuses with 409 once one has. During a flip the new colour is
    off-traffic and has answered only anonymous renders and probe-tagged requests, so the guard
    passes exactly when the route is wanted - the guard is per-process, not a statement about
    site traffic. A 409 is meant to be FATAL for the flip rather than a fallback: it means a
    member-authenticated request reached a colour the flip believed was idle, so the flip's own
    assumption is broken and the deploy should stop rather than pay the cold start quietly. Only
    503 (reload_failed) is a fall-back-to-restart case.

    THE RESPONSES, because the caller branches on the status and a refusal must be readable in a
    log rather than looking like a failure:
      200  {"reloaded": true, "file_mtime": <float>, "counts": {...}, "erasure_replay": {...}}
      409  {"code": "reload_refused_member_served", ...}
      503  {"code": "reload_failed", "error": ...}
    A test for this route must assert the refusal's CODE, not merely that it refused: 409 and 503
    both stop the flip from using the route, and only one of them means the guard worked.
    """
    require_admin(request)
    if _MEMBER_TRAFFIC["served"]:
        raise HTTPException(409, {
            "code": "reload_refused_member_served",
            "message_en": ("This process has already answered a member, so its memory may be newer "
                           "than the store and a reload would discard that. Restart the backend "
                           "instead, or call this before the colour serves traffic."),
            "message_te": ("ఈ ప్రాసెస్ ఇప్పటికే సభ్యుడికి సమాధానం ఇచ్చింది — మెమరీ స్టోర్ కంటే కొత్తదిగా ఉండవచ్చు. రీలోడ్ దాన్ని పోగొడుతుంది. బ్యాకెండ్ రీస్టార్ట్ చేయండి."),
        })
    try:
        reloaded = await asyncio.to_thread(_rebind_core_from_store)
    except Exception as exc:  # the read or the rebind failed: say so, do not pretend
        raise HTTPException(503, {"code": "reload_failed", "error": type(exc).__name__}) from exc
    if not reloaded:
        raise HTTPException(503, {"code": "reload_failed", "error": "store_unreadable"})
    # The ledger is replayed for the same reason the boot path and the restore route replay it: a
    # store written before an erasure would otherwise bring that member back as a live profile. The
    # flip's ordering makes that impossible today - the row is blanked in memory before the ledger
    # line is written, and the old colour's shutdown flush writes that memory - but that is an
    # argument about the erasure routine's current order, and this call returns immediately when
    # the ledger is empty. Outside _REGISTER_LOCK, matching the restore route: _rebind_core_from_store
    # has already taken and released that lock.
    try:
        replay = await asyncio.to_thread(
            ERASURE_LEDGER.replay, DB_USERS, _erase_account_now, source="reload")
    except Exception as exc:
        raise HTTPException(503, {"code": "reload_failed",
                                  "error": "erasure_replay_" + type(exc).__name__}) from exc
    try:
        file_mtime = os.stat(DBSTORE.DB_FILE).st_mtime
    except OSError:
        file_mtime = None
    return {
        "success": True,
        "reloaded": True,
        "file_mtime": file_mtime,
        "counts": {
            "users": len(DB_USERS), "interests": len(DB_INTERESTS), "payments": len(DB_PAYMENTS),
            "views": len(DB_VIEWS), "otps": len(DB_OTPS), "saves": len(DB_SAVES),
            "blocks": len(DB_BLOCKS),
        },
        "erasure_replay": {"ledger_entries": replay.get("ledger_entries"),
                           "replayed": len(replay.get("replayed") or [])},
        "note": ("reload is not a restart: the wa/push satellites keep the state they booted with, "
                 "and only the core store collections are rebuilt"),
    }


@app.post("/api/admin/backup/import")
async def api_admin_backup_import(request: Request):
    """💾 WAVE 39 — admin ZIP restore; any reduction in core records needs a second confirmation."""
    require_admin(request)
    import backup39
    data = await request.body()
    if not data:
        raise HTTPException(400, "empty body — zip bytes required")
    allow_destructive = request.headers.get("x-confirm-destructive-restore", "").strip().lower() in {
        "1", "true", "yes", "confirm"
    }
    current_counts = {
        "users": len(DB_USERS), "interests": len(DB_INTERESTS), "payments": len(DB_PAYMENTS),
        "otps": len(DB_OTPS), "verified_phones": len(VERIFIED_PHONES), "views": len(DB_VIEWS),
        "saves": len(DB_SAVES), "digest": len(DB_DIGEST),
    }
    try:
        res = backup39.import_zip(
            data, allow_destructive=allow_destructive, current_counts=current_counts
        )
    except backup39.DestructiveRestoreRequired as e:
        detail = {
            "code": "restore_requires_confirmation",
            "message": str(e),
            "decreases": e.decreases,
        }
        if getattr(e, "device_hash_redacted", False):
            # Dedicated flag, not a fake decreases record (Arena PR #269
            # round 6): clients get a machine-readable reason and a message
            # that states the clearing.
            detail["device_hash_redacted"] = True
        raise HTTPException(409, detail)
    except backup39.MoneyDbBusy as e:
        # Locked by another writer: transient, retry; never treated as
        # damage or as a confirmation case (Arena #294 round 3).
        raise HTTPException(409, {
            "code": "money_db_busy",
            "message": "the referral ledger is busy with another write; retry the restore in a few seconds",
        }) from e
    except ValueError as e:
        raise HTTPException(400, "backup reject: %s" % e)
    except (OSError, RuntimeError) as e:
        raise HTTPException(503, "restore stopped because the pre-restore backup or durable write failed; inspect storage before retry") from e
    # The reload below used to clear and extend nine module-level lists in place with no
    # lock, so a registration committing in that window was wiped from memory and then from
    # disk by the next flush (measured: 45 of 102 registrations dropped during a restore
    # loop). It now runs under the same lock registrations commit under, and off the event
    # loop, because the store read is blocking file I/O.
    try:
        core = await asyncio.to_thread(_rebind_core_from_store)
    except Exception:
        core = False
    res["core_reloaded"] = core
    res["note"] = ("core reload ayindi; wa/push satellites kosam restart best"
                   if core else "files restore ayayi — backend restart cheyandi")
    # The restore just put a snapshot back in place; replay the ledger now so an
    # account erased after that snapshot was taken does not come back as a member
    # between this response and the next restart. Kept at the end of the handler
    # and away from the index rebuild above, so the two changes stay independent.
    try:
        _replay = ERASURE_LEDGER.replay(DB_USERS, _erase_account_now, source="restore")
        res["erasure_replay"] = {"ledger_entries": _replay["ledger_entries"],
                                 "replayed": len(_replay["replayed"]),
                                 "conflicts": len(_replay["conflicts"]),
                                 "failed": len(_replay["failed"])}
    except Exception as _exc:
        res["erasure_replay"] = {"error": str(_exc)[:120]}
    return {"success": True, **res}


async def _shutdown_flush_db():
    """🛡️ R9 — docker restart / SIGTERM mundu DB force-flush (5s debounce window lo unna
    registrations/payments silent ga povatam block — matrimony data ante life data)."""
    try:
        ok = DBSTORE.save(DBSTORE.snapshot(DB_USERS, DB_INTERESTS, DB_PAYMENTS, DB_OTPS,
                                           VERIFIED_PHONES, DB_VIEWS, DB_SAVES, DB_DIGEST, DB_REPORTS, DB_BLOCKS), force=True)
        print("[DB] shutdown flush:", "saved" if ok else "skip")
    except Exception as e:
        print("[DB] shutdown flush fail:", str(e)[:120])


# Seconds to let the first requests through before spending CPU on the snapshot.
_STARTUP_SNAPSHOT_DELAY_S = 2.0


def _write_startup_snapshot() -> str:
    import backup39
    return backup39.auto_snapshot("startup")


async def _startup_backup39():
    """Rolling boot snapshot, taken after the server is answering.

    What it is for: a local, last-10-kept copy of the state files for a manual
    restore (backup39.auto_snapshot). Nothing reads it during boot, so nothing
    requires it to finish before the first request - and making it finish first
    is what put a 502 in front of every restart. Measured on the production
    host 2026-12-16: 27 ms for the then-current 15 MB state, and it grows with
    the data, so it must not sit in the boot path at all.
    """
    try:
        await asyncio.sleep(_STARTUP_SNAPSHOT_DELAY_S)
        _t0 = time.monotonic()
        _p = await asyncio.to_thread(_write_startup_snapshot)
        print("[BACKUP39] startup snapshot:", _p)
        print("[BACKUP39] startup snapshot took %.2fs, after the port opened"
              % (time.monotonic() - _t0))
    except asyncio.CancelledError:
        raise
    except Exception as _e:
        print("[BACKUP39] snapshot skip:", _e)


# One line a day about the two human queues. The only watcher today is a person
# who happens to open the dashboard, which is exactly the person who is not
# opening it, so the same numbers also go to the log where an outside watcher
# sees them without a new dashboard and without a new dependency.
_QUEUE_REPORT_INTERVAL_S = 24 * 3600


async def _queue_age_reporter():
    while True:
        try:
            print(queue_age.log_line(queue_age.snapshot(DB_USERS)))
        except asyncio.CancelledError:
            raise
        except Exception as _e:
            print("[QUEUE] report skip:", _e)
        await asyncio.sleep(_QUEUE_REPORT_INTERVAL_S)


@app.get("/api/offers/active")
def api_offers_active():
    """Public: live festival offers (homepage banner కి)."""
    offers = PP.active_offers()
    return {"success": True, "offers": offers,
            "message_telugu": f"🎉 {len(offers)} festival offers live!"}


@app.post("/api/admin/offers")
def api_admin_offer_create(payload: dict, request: Request):
    require_admin(request)
    d = payload or {}
    # Every offer carries an explicit validity window; window-less offers
    # (the pre-hardening pattern) can no longer be created.
    if not str(d.get("valid_from", "") or "").strip() or not str(d.get("valid_to", "") or "").strip():
        raise HTTPException(400, "Both valid_from and valid_to dates are required (YYYY-MM-DD). Every offer must have an explicit validity window.")
    applies = d.get("applies_to") or ["credits"]
    if isinstance(applies, str):
        applies = [a.strip() for a in applies.split(",") if a.strip()]
    try:
        pct_off = int(d.get("pct_off", 0) or 0)
        flat_off = int(d.get("flat_off", 0) or 0)
        max_uses = int(d.get("max_uses", 100) or 100)
        min_amount = int(d.get("min_amount", 0) or 0)
    except (TypeError, ValueError):
        raise HTTPException(400, "Discount, max uses, and minimum amount must be numbers")
    res = PP.create_offer(str(d.get("code", "")), str(d.get("title", "")),
                          pct_off=pct_off, flat_off=flat_off,
                          applies_to=applies, valid_from=str(d.get("valid_from", "") or ""),
                          valid_to=str(d.get("valid_to", "") or ""),
                          max_uses=max_uses, min_amount=min_amount,
                          festival=str(d.get("festival", "") or ""))
    if not res.get("success"):
        raise HTTPException(400, res.get("message_telugu"))
    return res


@app.post("/api/admin/offers/seed")
def api_admin_offers_seed(payload: dict, request: Request):
    require_admin(request)
    d = payload or {}
    try:
        seed_max_uses = int(d.get("max_uses", 1000) or 1000)
    except (TypeError, ValueError):
        raise HTTPException(400, "Max uses must be a number")
    res = PP.seed_festivals(str(d.get("valid_from", "") or ""), str(d.get("valid_to", "") or ""),
                            seed_max_uses)
    if not res.get("success"):
        raise HTTPException(400, res.get("message_telugu"))
    return res


@app.get("/api/promo/apply")
def api_promo_apply(request: Request, code: str = "", purpose: str = "credits", plan: str = "S_99", user: str = ""):
    """🎟️ Promo preview — pay కి ముందు discount chudu (public, no charge)."""
    limited = rate_limit_hit(request, extra_key="promo-preview")
    if limited:
        raise HTTPException(429, limited.get("message_telugu"), headers={"Retry-After": str(limited.get("retry_after", 60))})
    from interest import get_plan
    try:
        amount = int(get_plan(plan).get("price", 0))
    except Exception:
        amount = 0
    if amount <= 0:
        raise HTTPException(400, "Plan sari ledhu")
    # Never trust a caller-supplied member ID for one-use eligibility. A
    # signed member token may identify its own account; anonymous previews do
    # not get to probe another account's usage history.
    identity = token_from_request(request)
    preview_user = str((identity or {}).get("tsap_id", "")).strip() if identity else ""
    res = PP.validate_offer((code or "").strip(), purpose.strip().lower() or "credits", amount, preview_user)
    if not res.get("ok"):
        raise HTTPException(400, res.get("message_telugu"))
    return {"success": True, **res, "plan": plan, "amount": amount,
            "message_telugu": f"🎉 {res.get('code')}: ₹{amount} → ₹{res['final_amount']} (−₹{res['discount']})"}


@app.put("/api/admin/offers/{code}")
def api_admin_offer_update(code: str, payload: dict, request: Request):
    """🎟️ ADMIN — edit an existing offer (dates, discount, uses, active)."""
    require_admin(request)
    res = PP.update_offer(code, payload or {})
    if not res.get("success"):
        raise HTTPException(404 if "దొరకలేదు" in str(res.get("message_telugu", "")) else 400,
                            res.get("message_telugu"))
    return res


@app.delete("/api/admin/offers/{code}")
def api_admin_offer_delete(code: str, request: Request):
    """🎟️ ADMIN — promo/offer delete."""
    require_admin(request)
    res = PP.delete_offer(code)
    if not res.get("success"):
        raise HTTPException(404, res.get("message_telugu"))
    return res


@app.post("/api/admin/offers/{code}/toggle")
def api_admin_offer_toggle(code: str, request: Request):
    require_admin(request)
    o = PP.get_offer(code)
    if not o:
        raise HTTPException(404, "Offer dorakaledu")
    previous = copy.deepcopy(o)
    o["active"] = not o.get("active", True)
    if not PP._persist():
        o.clear()
        o.update(previous)
        raise HTTPException(503, "Offer status could not be saved safely. Please try again.")
    return {"success": True, "offer": o,
            "message_telugu": f"✅ {o['code']} {'ON' if o['active'] else 'OFF'}"}


@app.post("/api/admin/ads/{cid}/update")
def api_admin_ads_update(cid: str, payload: dict, request: Request):
    """ADMIN: campaign dates/districts/days/content edit."""
    require_admin(request)
    res = ADS.update_campaign(cid, payload or {})
    if not res.get("success"):
        raise HTTPException(400, res.get("message_telugu"))
    return res


# ============================================================================
#  🌊 WAVE 14 — BOT /matches (personal top-3, Telugu text + structured)
# ============================================================================
@app.get("/api/bot/matches")
def api_bot_matches(tsap_id: str, limit: int = 3, request: Request = None):
    """Telegram /matches command: owner-authenticated, approved profiles, newest first."""
    normalized_id = str(tsap_id or "").strip().upper()
    require_owner(request, normalized_id)
    me = _find_user(normalized_id)
    if not _is_approved_profile(me):
        raise _approved_profile_404()
    pool = [u for u in DB_USERS if _is_approved_profile(u)
            and str(u.get("tsap_id", "")).upper() != normalized_id
            and not safety.is_blocked(normalized_id, u.get("tsap_id", ""), DB_BLOCKS)]
    try:
        max_rows = max(1, min(int(limit or 3), 5))
    except (TypeError, ValueError, OverflowError):
        max_rows = 3
    rows = topmatch.find_top_matches_v2(me, pool, limit=10)[:max_rows]
    lines = [f"💘 <b>{len(rows)} profiles to review</b> (newest first; no compatibility score)"]
    cards = []
    for i, r in enumerate(rows, 1):
        prof = r.get("profile", {})
        full_name = str(prof.get("full_name") or "").strip()
        name_parts = full_name.split()
        nm = name_parts[0] if name_parts else str(prof.get("tsap_id") or "Profile")
        job = _prof_label(prof)
        _bot_age = interest_rules.member_age(prof)
        details = [f"{_bot_age}y" for _ in [0] if _bot_age]
        details.extend(str(prof[key]) for key in ("caste", "district") if prof.get(key))
        if _is_nri(prof):
            details.append("NRI (from listed location)")
        lines.append(f"{i}. <b>{nm}</b>" + (f" • {' • '.join(details)}" if details else ""))
        if job:
            lines.append(f"   Profession listed: {job}")
        if r.get("observations"):
            lines.append("   Shared listed details: " + "; ".join(r["observations"][:2]))
        lines.append(f"   /view {prof.get('tsap_id', '')}")
        cards.append({"tsap_id": prof.get("tsap_id"), "name": nm, "age": _bot_age,
                      "caste": prof.get("caste"), "district": prof.get("district"),
                      "profession": job, "is_nri": _is_nri(prof),
                      "observations": r.get("observations", []), "phone_hidden": True})
    lines.append("📞 Contact details are not public; owner acceptance grants access in accepted-request account views. Paid credits do not bypass consent; notification delivery is not guaranteed.")
    return {"success": True, "for": tsap_id.upper(), "count": len(cards),
            "text": "\n".join(sanitize_public_text(line) for line in lines),
            "matches": sanitize_public_payload(cards),
            "ranking_basis": "creation_time_descending",
            "message_telugu": f"{len(cards)} profiles — profile details రివ్యూ చెయ్యండి; compatibility score ఇవ్వలేదు."}


@app.get("/api/admin/offers")
def api_admin_offers_list(request: Request):
    require_admin(request)
    return {"success": True, "count": len(PP.OFFERS), "offers": list(reversed(PP.OFFERS))}


# ============================================================================
#  📝 WAVE 15 — CMS (public read + admin CRUD)
# ============================================================================
@app.get("/api/cms/pages")
def api_cms_pages():
    return {"success": True, "pages": CMS.list_pages(True)}


@app.get("/api/cms/pages/{slug}")
def api_cms_page(slug: str):
    p = CMS.get_page(slug)
    if not p or not p.get("published"):
        raise HTTPException(404, "Page dorakaledu")
    return {"success": True, "page": p}


@app.get("/api/cms/stories")
def api_cms_stories(tag: str = "", limit: int = 20):
    return {"success": True, "stories": CMS.list_stories(tag, True, limit),
            "tags": CMS.all_tags()}


@app.get("/api/cms/banners")
def api_cms_banners(page: str = ""):
    return {"success": True, "banners": CMS.list_banners(page, False)}


@app.get("/api/cms/tags")
def api_cms_tags():
    return {"success": True, "tags": CMS.all_tags()}


@app.get("/api/admin/cms")
def api_admin_cms(request: Request):
    require_admin(request)
    return {"success": True, "stats": CMS.cms_stats(),
            "pages": CMS.list_pages(False), "stories": CMS.list_stories("", False, 100),
            "banners": CMS.list_banners("", True)}


@app.post("/api/admin/cms/pages")
def api_admin_cms_page(payload: dict, request: Request):
    require_admin(request)
    d = payload or {}
    res = CMS.upsert_page(str(d.get("slug", "")), str(d.get("title_en", "")), str(d.get("title_te", "")),
                          str(d.get("body_en", "") or ""), str(d.get("body_te", "") or ""),
                          d.get("photos"), d.get("tags"), d.get("published", False),
                          int(d.get("order", 0) or 0))
    if not res.get("success"):
        raise HTTPException(503 if res.get("reason") == "persistence_failed" else 400,
                            res.get("message_telugu"))
    return res


@app.post("/api/admin/cms/stories")
def api_admin_cms_story(payload: dict, request: Request):
    require_admin(request)
    d = payload or {}
    res = CMS.upsert_story(str(d.get("id", "") or ""), str(d.get("groom", "")), str(d.get("bride", "")),
                           str(d.get("photo", "") or ""), str(d.get("story_en", "") or ""),
                           str(d.get("story_te", "") or ""), str(d.get("district", "") or ""),
                           str(d.get("wedding_date", "") or ""), d.get("tags"),
                           d.get("published", False))
    if not res.get("success"):
        raise HTTPException(503 if res.get("reason") == "persistence_failed" else 400,
                            res.get("message_telugu"))
    return res


@app.post("/api/admin/cms/banners")
def api_admin_cms_banner(payload: dict, request: Request):
    require_admin(request)
    d = payload or {}
    res = CMS.upsert_banner(str(d.get("id", "") or ""), str(d.get("text_en", "")), str(d.get("text_te", "") or ""),
                            str(d.get("link", "") or ""), d.get("pages", "all"),
                            d.get("active", False), int(d.get("order", 0) or 0))
    if not res.get("success"):
        raise HTTPException(503 if res.get("reason") == "persistence_failed" else 400,
                            res.get("message_telugu"))
    return res


@app.post("/api/admin/cms/delete")
def api_admin_cms_delete(payload: dict, request: Request):
    require_admin(request)
    d = payload or {}
    res = CMS.delete_item(str(d.get("kind", "")), str(d.get("id", "") or d.get("slug", "")))
    if not res.get("success"):
        raise HTTPException(503 if res.get("reason") == "persistence_failed" else 400,
                            res.get("message_telugu"))
    return res


@app.post("/api/admin/cms/seed")
def api_admin_cms_seed_retired(request: Request):
    require_admin(request)
    raise HTTPException(410, "CMS demo seeding is retired; publish only member-approved or editor-created content.")


# ============================================================================
#  📡 WAVE 15 — CHANNEL MAPPER + SMART POSTER
# ============================================================================
@app.get("/api/channels/join")
def api_channels_join():
    """Public directory URLs for visible listings; external availability is unchecked."""
    links = _public_channel_links()
    return {"success": True, "links": links, "external_status_checked": False}


@app.get("/api/admin/channels/map")
def api_admin_chan_map(request: Request, tier: str = "", q: str = ""):
    require_admin(request)
    items = CHAN.effective()
    if tier:
        items = [e for e in items if e.get("tier") == tier]
    if q:
        ql = q.lower()
        items = [e for e in items if ql in e.get("key", "").lower() or ql in e.get("name", "").lower()]
    return {"success": True, "count": len(items), "channels": items}


@app.post("/api/admin/channels/link")
def api_admin_chan_link(payload: dict, request: Request):
    require_admin(request)
    d = payload or {}
    res = CHAN.set_link(str(d.get("key", "")), str(d.get("telegram", "") or ""),
                        str(d.get("whatsapp", "") or ""), d.get("active", True),
                        str(d.get("note", "") or ""))
    if not res.get("success"):
        raise HTTPException(503 if res.get("reason") == "persistence_failed" else 400,
                            res.get("message_telugu"))
    return res


@app.post("/api/admin/channels/import")
def api_admin_chan_import(payload: dict, request: Request):
    """Bulk paste (`Label | tg-link | wa-link`) → fuzzy match → apply."""
    require_admin(request)
    d = payload or {}
    res = CHAN.import_bulk(str(d.get("text", "") or ""), bool(d.get("auto_apply", False)))
    if not res.get("success"):
        raise HTTPException(503 if res.get("reason") == "persistence_failed" else 400,
                            res.get("message_telugu"))
    return res


@app.get("/api/admin/channels/coverage")
def api_admin_chan_coverage(request: Request):
    require_admin(request)
    return CHAN.coverage()


@app.get("/api/admin/poster")
def api_admin_poster(request: Request):
    """Smart poster: queue + random-gap config + pause state (1 screen)."""
    _admin_guard(request)
    st = wa_queue_stats()
    cfg = dict(WA_ENGINE.cfg())
    return JSONResponse(content={"success": True,
            "paused": bool(WA_ENGINE.state.get("paused", False)),
            "queue": st.get("queue", st),
            "antiban": st.get("antiban", {}),
            "gaps": {"min_gap": cfg.get("min_gap"), "max_gap": cfg.get("max_gap"),
                     "min_gap_interest": cfg.get("min_gap_interest"),
                     "max_gap_interest": cfg.get("max_gap_interest"),
                     "min_gap_otp": cfg.get("min_gap_otp", 25),
                     "max_gap_otp": cfg.get("max_gap_otp", 60)},
            "message_telugu": "📮 Smart poster — prati message కి random gap + jitter + coffee-breaks"},
                        headers={"Cache-Control": "no-store"})


@app.post("/api/admin/poster/gaps")
def api_admin_poster_gaps(payload: dict, request: Request):
    """Jitter range tune (seconds). Safe bounds enforce."""
    owner = _admin_guard(request, write=True)
    d = payload or {}
    try:
        mn = max(30, min(int(d.get("min_gap", 120)), 600))
        mx = max(mn + 10, min(int(d.get("max_gap", 170)), 1800))
    except (ValueError, TypeError):
        raise HTTPException(400, "⚠️ gaps numbers ఇవ్వండి (seconds)")
    os.environ["WA_MIN_GAP"] = str(mn)
    os.environ["WA_MAX_GAP"] = str(mx)
    CONTROL_AUTH.audit("wa_gap_configuration_changed", _wa_actor(request, owner), request, min_gap=mn, max_gap=mx)
    return {"success": True, "gaps": {"min_gap": mn, "max_gap": mx},
            "message_telugu": f"✅ Random gap {mn}–{mx} sec set అయ్యింది (server restart వరకు; permanent కి env లో పెట్టండి)",
            "message_en": f"Random posting gaps set to {mn}–{mx} seconds for this server process; configure environment values to persist across restarts."}


# ============================================================================
# 🌐 PUBLIC UTILITY & HELPER ENDPOINTS (Zero 404s for frontend widgets)
# ============================================================================

TS_DISTRICTS_LIST = CANONICAL_TS_DISTRICTS
AP_DISTRICTS_LIST = CANONICAL_AP_DISTRICTS
HINDU_COMMUNITY_OPTIONS = MP.castes_for("Hindu")["castes"]


@app.get("/api/districts")
@app.get("/api/districts/stats")
def api_districts_stats():
    """Returns active district breakdown across Telangana and Andhra Pradesh."""
    counts: dict = {}
    for u in DB_USERS:
        if not _is_approved_profile(u):
            continue
        state = str(u.get("state") or "").strip()
        d = canonicalize_district(state, str(u.get("district") or ""))
        if d:
            counts[d] = counts.get(d, 0) + 1
    return {
        "success": True,
        "total_districts": len(TS_DISTRICTS_LIST) + len(AP_DISTRICTS_LIST),
        "telangana": [{"district": d, "count": counts.get(d, 0)} for d in TS_DISTRICTS_LIST],
        "andhra_pradesh": [{"district": d, "count": counts.get(d, 0)} for d in AP_DISTRICTS_LIST],
        "counts": counts,
        "message_telugu": "🏛️ TS & AP జిల్లాల మ్యాట్రిమోనీ నెట్‌వర్క్",
    }


@app.get("/api/castes")
def api_castes_list():
    """Return alphabetized Hindu community labels with member-entered counts.

    DELIBERATELY HINDU-ONLY AT THIS ENDPOINT, and the reason is a privacy rule rather
    than an oversight. On this site religion is classified with phone and email as an
    attribute a public response must not carry: backend/test_privacy_contacts.py lists
    it in CONTACT_KEYS, and a per-religion breakdown of member counts is a disclosure
    about members rather than about the product. The multi-faith directory does not
    need this endpoint - it renders REGISTRATION_COMMUNITIES from telugu-data.ts on the
    client - so nothing is lost by keeping the response as it was.
    """
    counts: dict = {}
    for u in DB_USERS:
        if not _is_approved_profile(u):
            continue
        c = str(u.get("caste") or "").strip()
        if c:
            counts[c] = counts.get(c, 0) + 1
    options = [{"caste": c, "count": counts.get(c, 0)} for c in HINDU_COMMUNITY_OPTIONS]
    return {
        "success": True,
        "total_castes": len(HINDU_COMMUNITY_OPTIONS),
        "total_communities": len(HINDU_COMMUNITY_OPTIONS),
        "castes": options,
        "communities": options,
        "counts": counts,
        "allow_custom": True,
        "is_exhaustive": False,
        "note": "Community labels are optional aids, not an official exhaustive classification. Self-described names are accepted.",
        "message_telugu": "💍 ఎంపిక చేసిన సమాజాల జాబితా • మీ పేరును స్వయంగా నమోదు చేయవచ్చు",
    }


def real_platform_stats() -> dict:
    """🛡️ HONEST STATS — single source of truth for every public number.

    ⚠️ Why this changed (deploy-hardening round):
    This endpoint used to return `max(10000, len(DB_USERS) + 9940)` with a
    hard-coded `verified_percentage: 98.4` and `daily_matches_generated: 1450`.
    On a LIVE, paid site that is a fabricated commercial claim: the frontend
    repeated "10,000+ verified profiles / families" in the hero, the trust band
    and the referral share templates while the real inventory was a few hundred
    profiles. That is exactly what the Consumer Protection Act 2019 (misleading
    advertisements), ASCI code and a payment-gateway/bank KYC review look for —
    and it also destroys the one asset a matrimony brand has (trust).

    Now every public number is derived from the actual DB:
      • profiles_count   → approved/live profiles really in the system
      • verification metrics → separate phone OTP/photo/ID review records, never an identity guarantee
      • districts/castes → coverage we genuinely serve (these were already real)
      • featured_profiles_today → admin-curated featured profile count, else 0
    Nothing is padded, and `stats_are_live: true` lets the UI/tests prove the
    number came from data instead of a marketing constant.
    """
    approved = [u for u in DB_USERS if _is_approved_profile(u)]
    total = len(approved)
    with_recorded_check = sum(1 for u in approved if safety.has_verification_evidence(u))
    phone_otp_count = sum(1 for u in approved if u.get("phone_verified"))
    photo_review_count = sum(1 for u in approved if u.get("selfie_verified") or u.get("photo_status") == "approved")
    id_review_count = sum(1 for u in approved if u.get("id_verified"))
    brides = sum(1 for u in approved if str(u.get("gender", "")).lower() in ("bride", "female", "f"))
    grooms = sum(1 for u in approved if str(u.get("gender", "")).lower() in ("groom", "male", "m"))
    districts = {canonicalize_district(str(u.get("state") or ""), str(u.get("district") or "")) for u in approved if str(u.get("district") or "").strip()}
    castes = {str(u.get("caste") or "").strip() for u in approved if str(u.get("caste") or "").strip()}
    # This is an admin-curated featured-profile count, not generated matches.
    try:
        _today = datetime.utcnow().strftime("%Y-%m-%d")
        _featured_ids = _load_daily().get(_today, []) or []
        featured_profiles_today = sum(1 for _id in _featured_ids if _is_approved_profile(_find_user(_id)))
    except Exception:
        featured_profiles_today = 0
    helpline = os.getenv("SUPPORT_PHONE", "").strip()
    if helpline and not helpline.startswith("+"):
        helpline = "+" + helpline
    return {
        "success": True,
        "stats_are_live": True,
        "profiles_count": total,
        "profiles_total": total,
        "brides_count": brides,
        "grooms_count": grooms,
        "profiles_with_recorded_check": with_recorded_check,
        "profiles_with_phone_otp": phone_otp_count,
        "profiles_with_photo_review": photo_review_count,
        "profiles_with_id_review": id_review_count,
        "districts_count": len(TS_DISTRICTS_LIST) + len(AP_DISTRICTS_LIST),
        "districts_with_profiles": len(districts),
        "castes_count": len(HINDU_COMMUNITY_OPTIONS),
        "communities_count": len(HINDU_COMMUNITY_OPTIONS),
        "castes_with_profiles": len(castes),
        "recorded_check_percentage": round((with_recorded_check / total) * 100, 1) if total else 0.0,
        "verification_scope": "Phone OTP, photo review, or manual ID review evidence; no identity guarantee.",
        "featured_profiles_today": featured_profiles_today,
        "interests_sent": len(DB_INTERESTS or []),
        "helpline": helpline,
        "message_telugu": f"{total} తెలుగు ప్రొఫైల్స్ • {len(castes)} సమాజ పేర్లు • {len(districts)} ప్రాంతాలు",
    }


@app.get("/api/stats")
@app.get("/api/platform/stats")
def api_platform_stats():
    """Return current public platform counts for homepage summaries.

    Numbers come from `real_platform_stats`; they are not inflated.
    """
    return real_platform_stats()


@app.get("/api/second-marriage/profiles")
@app.get("/api/remarriage/profiles")
def api_second_marriage_profiles(gender: str = "", limit: int = 20, offset: int = 0, request: Request = None):
    """Return only active, approved member-submitted remarriage-related profiles."""
    limit = clamp_int(limit, "limit", 1, 100, 20)
    offset = clamp_int(offset, "offset", 0, 100000, 0)
    non_unmarried = ["divorced", "widow", "widower", "awaiting divorce", "separated", "vidakuulu"]
    items = [u for u in DB_USERS if _is_approved_profile(u)
             and str(u.get("marital_status", "")).strip().lower() in non_unmarried]
    if gender:
        items = [u for u in items if str(u.get("gender", "")).lower() == gender.lower()]
    # Remarriage status is sensitive personal data; anonymous callers get teasers only.
    _viewer = _member_viewer(request)
    _viewer_id = str((_viewer or {}).get("tsap_id") or "").strip().upper()
    if _viewer_id:
        # Same block rule as every other member list; anonymous callers have no
        # block relationship to consult, so their branch is untouched.
        items = [u for u in items
                 if not safety.is_blocked(_viewer_id, str(u.get("tsap_id") or "").strip().upper(), DB_BLOCKS)]
    _row_builder = safe_user if _viewer else _public_teaser
    safe = [_row_builder(u) for u in items[offset:offset + limit]]
    return {
        "success": True,
        "total": len(items),
        "count": len(safe),
        "profiles": safe,
        "message_telugu": "💍 పునర్వివాహం మరియు రెండో పెళ్లి సంబంధాలు",
    }


@app.get("/api/astro/muhurtham")
def api_astro_muhurtham():
    """Returns auspicious marriage muhurtham timings."""
    return {
        "success": True,
        "year": "2026-2027",
        "muhurthams": [
            {"date": "2026-10-14", "thithi": "Dasami", "star": "Anuradha", "lagna": "Dhanus"},
            {"date": "2026-10-28", "thithi": "Chaturdasi", "star": "Rohini", "lagna": "Vrishabha"},
            {"date": "2026-11-12", "thithi": "Panchami", "star": "Uttara", "lagna": "Kanya"},
            {"date": "2026-12-05", "thithi": "Ekadasi", "star": "Swathi", "lagna": "Makara"},
        ],
        "source_status": "reference_only_not_independently_validated",
        "note_en": "Reference dates only; panchangam data has not been independently validated. Confirm locally before relying on it.",
        "note_telugu": "సూచిక తేదీలు మాత్రమే; పంచాంగ వివరాలను స్వతంత్రంగా నిర్ధారించలేదు. ఉపయోగించే ముందు స్థానికంగా నిర్ధారించండి.",
        "message_telugu": "🌸 సూచిక ముహూర్త తేదీలు — booking ముందు స్థానికంగా నిర్ధారించండి",
    }


@app.get("/api/blog")
def api_blog_posts():
    """Returns blog articles and matrimony safety advice."""
    return {
        "success": True,
        "posts": [
            {"slug": "telugu-matrimony-profile-ela-create-cheyali", "title": "తెలుగు మ్యాట్రిమోనీ ప్రొఫైల్ ఎలా క్రియేట్ చేయాలి?", "read_time": "3 min"},
            {"slug": "online-matrimony-safety-telugu", "title": "ఆన్‌లైన్ పెళ్లి మార్గదర్శకాలు & గోప్యతా చిట్కాలు", "read_time": "4 min"},
            {"slug": "telugu-pelli-sambandham-checklist", "legacy_slugs": ["telugu-pelli-guide-checklist"], "title": "తెలుగు పెళ్లి పూర్తి చెక్‌లిస్ట్", "read_time": "5 min"},
        ],
    }


@app.get("/api/featured/caste-showcase")
@app.get("/api/showcase/caste")
def api_featured_caste_showcase():
    """Alias for weekly showcase."""
    return showcase_public()


@app.get("/api/pay/qr/{order_id}")
def api_pay_qr_alias(order_id: str, token: str = ""):
    """Alias for /api/pay/qr/{order_id}.png"""
    return api_pay_qr_png(order_id, token=token)


@app.get("/api/og/profile/{tsap_id}")
def api_og_profile_alias(tsap_id: str, request: Request = None):
    """Alias for /api/og/profile/{tsap_id}.png: the site image, never member data."""
    return api_og_profile(tsap_id, request=request)


@app.get("/api/og/porutham/{pair_slug}")
def api_og_porutham_slug(pair_slug: str):
    """Handles porutham slug preview e.g. /api/og/porutham/TSAP-F-1042_TSAP-M-2042"""
    parts = pair_slug.replace(".png", "").split("_")
    if len(parts) == 2:
        return api_og_porutham(parts[0], parts[1])
    return api_og_site()


@app.get("/api/og/site")
def api_og_site_alias():
    """Alias for /api/og/site.png"""
    return api_og_site()


@app.get("/api/admin/export/users")
def api_admin_export_users_alias(request: Request):
    require_admin(request)
    return admin_export_users(request)


@app.get("/api/admin/export/payments")
def api_admin_export_payments_alias(request: Request):
    require_admin(request)
    return admin_export_payments(request)


@app.get("/api/admin/export/leads")
def api_admin_export_leads_alias(request: Request):
    require_admin(request)
    return admin_export_leads(request)


@app.get("/api/admin/referrals/partners")
def api_admin_referrals_partners_alias(request: Request):
    require_admin(request)
    return admin_referrals_csv(request)


@app.get("/api/referral/{tsap_id}/poster")
def api_referral_poster_alias(tsap_id: str, style: str = "square", request: Request = None):
    return referral_poster(tsap_id, style, request=request)


@app.get("/api/vendors/{vendor_id}/poster")
def vendor_poster_alias(vendor_id: str, style: str = "square"):
    return vendor_poster_png(vendor_id, style)


@app.get("/api/astro/chart")
def api_astro_chart_default(tsap_id: str = "", request: Request = None):
    if not tsap_id.strip():
        raise HTTPException(400, "A profile ID is required to build a chart")
    return api_astro_chart(tsap_id, request=request)


@app.get("/api/top-matches")
def api_top_matches_default(tsap_id: str = "", limit: int = 10, min_score: int = 60,
                           request: Request = None):
    if not tsap_id.strip():
        raise HTTPException(400, "A signed-in profile ID is required for personalized matches")
    return api_top_matches(tsap_id, limit, min_score, request=request)


@app.post("/api/matches/compare-profiles")
def api_compare_profiles(payload: dict, request: Request = None):
    """Compare only existing, available member profiles; never synthesize missing cards."""
    identity = token_from_request(request)
    if auth_enforced() and not identity:
        raise HTTPException(401, "Sign in to compare member profiles")
    viewer_id = str((identity or {}).get("tsap_id", ""))
    viewer = next((u for u in DB_USERS if str(u.get("tsap_id", "")).upper() == viewer_id.upper()), None) if viewer_id else None
    if auth_enforced() and (not viewer or viewer.get("is_banned")):
        raise HTTPException(401, "Sign in with an active member account")

    ids = (payload or {}).get("profile_ids")
    if not isinstance(ids, list) or len(ids) not in (2, 3):
        raise HTTPException(400, "Provide two or three profile IDs")
    normalized = [str(pid).strip().upper() for pid in ids]
    if any(not re.fullmatch(r"[A-Z0-9-]{3,32}", pid) for pid in normalized):
        raise HTTPException(400, "Profile IDs may contain letters, numbers, and hyphens only")
    if len(set(normalized)) != len(normalized):
        raise HTTPException(400, "Profile IDs must be different")

    found_profiles = []
    raw_profiles = []
    for profile_id in normalized:
        matched = next((u for u in DB_USERS
                        if str(u.get("tsap_id", "")).strip().upper() == profile_id), None)
        is_synthetic = _is_synthetic_profile(matched)
        if not _is_approved_profile(matched) or is_synthetic:
            raise HTTPException(404, "One or more approved member profiles are unavailable")
        if viewer_id and safety.is_blocked(viewer_id, profile_id, DB_BLOCKS):
            raise HTTPException(404, "One or more approved member profiles are unavailable")
        raw_profiles.append(matched)
        found_profiles.append(safe_user(matched))

    # Explainable side-by-side help, never a compatibility score: the same
    # member-entered facts and saved expectations used on the profile page.
    comparisons: Dict[str, Any] = {}
    if viewer:
        for raw in raw_profiles:
            pid = str(raw.get("tsap_id", "")).strip().upper()
            if not pid or pid == str(viewer.get("tsap_id", "")).strip().upper():
                continue
            # Scored against the record this viewer may see. Scoring the raw record put a
            # withheld star back into the note ("Profiles list different birth star values:
            # X and Y") while the profile payload withheld the same value - the 19:45
            # finding. Same rule as the matches list above, for the same reason.
            scored = raw
            if not PROFILE_GRANTS.birth_public_visible(
                    pid, str(viewer.get("tsap_id", "")).strip().upper()):
                scored = {key: value for key, value in raw.items()
                          if key not in ("star", "rasi", "gothram", "dosham")}
            result = topmatch.score_match_v2(viewer, scored)
            comparisons[pid] = {
                "preference_checks": result.get("preferences", []),
                "field_checks": result.get("breakdown", []),
                "observations": result.get("observations", []),
                "notice": result.get("notice", ""),
                "notice_telugu": result.get("notice_telugu", ""),
            }

    return {
        "success": True,
        "count": len(found_profiles),
        "profiles": found_profiles,
        "comparisons": comparisons,
        "has_saved_expectations": any(
            bool((row or {}).get("preference_checks")) for row in comparisons.values()
        ),
        "message_telugu": f"✅ {len(found_profiles)} member profiles పోలికకు సిద్ధంగా ఉన్నాయి",
    }


if __name__ == "__main__":
    import sys
    import uvicorn
    _port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    uvicorn.run(app, host="0.0.0.0", port=_port)



# 🔑 PASSKEY AUTHENTICATION (WAVE 22)
_PASSKEY_CHALLENGES = {}  # challenge_id -> {"challenge": bytes, "tsap_id": str (optional)}
import os
PASSKEY_RP_ID = os.environ.get("PASSKEY_RP_ID", "localhost")
PASSKEY_ALLOWED_ORIGINS = [o.strip() for o in os.environ.get("PASSKEY_ALLOWED_ORIGINS", "http://localhost").split(",") if o.strip()]

def _verify_passkey_password(user: dict, password: str) -> None:
    if not password:
        raise HTTPException(400, "Password required to register a passkey")
    if not user.get("password_hash") or not _check_password_blocking(password, user["password_hash"]):
        raise HTTPException(401, "❌ పాస్‌వర్డ్ తప్పు (Wrong password)")



@app.post("/api/auth/passkey/register/begin")
def passkey_register_begin(payload: dict, request: Request):
    tsap_id = str(payload.get("tsap_id", "")).strip().upper()
    password = str(payload.get("password", ""))
    if not tsap_id:
        raise HTTPException(400, "Missing tsap_id")
    require_owner(request, tsap_id)
    user = next((u for u in DB_USERS if u["tsap_id"] == tsap_id), None)
    if not user:
        raise HTTPException(404, "User not found")
    _verify_passkey_password(user, password)
    
    options = generate_registration_options(
        rp_id=PASSKEY_RP_ID,
        rp_name="Mana Vivaha",
        user_id=tsap_id.encode("utf-8"),
        user_name=user.get("phone") or user.get("email") or tsap_id,
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.REQUIRED,
            user_verification=UserVerificationRequirement.REQUIRED,
        ),
        exclude_credentials=[
            PublicKeyCredentialDescriptor(id=base64url_to_bytes(pk["credential_id"]))
            for pk in user.get("passkeys", [])
        ]
    )
    
    challenge_id = secrets.token_urlsafe(32)
    now = time.time()
    _PASSKEY_CHALLENGES[challenge_id] = {"challenge": options.challenge, "tsap_id": tsap_id, "time": now}
    
    # opportunistic sweep
    for k in list(_PASSKEY_CHALLENGES.keys()):
        if now - _PASSKEY_CHALLENGES.get(k, {}).get("time", now) > 600:
            _PASSKEY_CHALLENGES.pop(k, None)
    
    return {"success": True, "options": json.loads(options_to_json(options)), "challenge_id": challenge_id}

@app.post("/api/auth/passkey/register/finish")
def passkey_register_finish(payload: dict, request: Request):
    tsap_id = str(payload.get("tsap_id", "")).strip().upper()
    password = str(payload.get("password", ""))
    if not tsap_id:
        raise HTTPException(400, "Missing tsap_id")
    require_owner(request, tsap_id)
    user = next((u for u in DB_USERS if u["tsap_id"] == tsap_id), None)
    if not user:
        raise HTTPException(404, "User not found")
    _verify_passkey_password(user, password)
    
    challenge_id = payload.get("challenge_id")
    credential_response = payload.get("response")
    
    session = _PASSKEY_CHALLENGES.pop(challenge_id, None)
    if not session or session.get("tsap_id") != user["tsap_id"]:
        raise HTTPException(400, "Invalid or expired session")
    if time.time() - session.get("time", 0) > 600:
        raise HTTPException(400, "Challenge expired")
        
    try:
        verification = verify_registration_response(
            credential=credential_response,
            expected_challenge=session["challenge"],
            expected_rp_id=PASSKEY_RP_ID,
            expected_origin=PASSKEY_ALLOWED_ORIGINS,
            require_user_verification=True,
        )
    except Exception as e:
        raise HTTPException(400, f"Registration failed: {str(e)}")
        
    cred_id_b64 = bytes_to_base64url(verification.credential_id)
    # Check uniqueness across all users
    for u in DB_USERS:
        for pk in u.get("passkeys", []):
            if pk["credential_id"] == cred_id_b64:
                raise HTTPException(409, "Passkey already registered to another account")

    passkey = {
        "credential_id": cred_id_b64,
        "public_key": bytes_to_base64url(verification.credential_public_key),
        "sign_count": verification.sign_count,
    }
    
    user.setdefault("passkeys", []).append(passkey)
    DBSTORE.save(DBSTORE.snapshot(DB_USERS, DB_INTERESTS, DB_PAYMENTS, DB_OTPS, VERIFIED_PHONES, DB_VIEWS, DB_SAVES, DB_DIGEST, DB_REPORTS, DB_BLOCKS), force=True)
    
    return {"success": True, "message_telugu": "✅ పాస్‌కీ విజయవంతంగా సెటప్ చేయబడింది"}

@app.post("/api/auth/passkey/login/begin")
def passkey_login_begin(request: Request):
    options = generate_authentication_options(
        rp_id=PASSKEY_RP_ID,
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    challenge_id = secrets.token_urlsafe(32)
    now = time.time()
    _PASSKEY_CHALLENGES[challenge_id] = {"challenge": options.challenge, "time": now}
    
    # opportunistic sweep
    for k in list(_PASSKEY_CHALLENGES.keys()):
        if now - _PASSKEY_CHALLENGES.get(k, {}).get("time", now) > 600:
            _PASSKEY_CHALLENGES.pop(k, None)
            
    return {"success": True, "options": json.loads(options_to_json(options)), "challenge_id": challenge_id}

@app.post("/api/auth/passkey/login/finish")
def passkey_login_finish(payload: dict, request: Request, response: Response):
    challenge_id = payload.get("challenge_id")
    credential_response = payload.get("response")
    
    session = _PASSKEY_CHALLENGES.pop(challenge_id, None)
    if not session:
        raise HTTPException(400, "Invalid or expired session")
    if time.time() - session.get("time", 0) > 600:
        raise HTTPException(400, "Challenge expired")
        
    cred_id_b64 = credential_response.get("id")
    
    # Find user with this credential
    target_user = None
    target_passkey = None
    for u in DB_USERS:
        for pk in u.get("passkeys", []):
            if pk["credential_id"] == cred_id_b64:
                target_user = u
                target_passkey = pk
                break
        if target_user:
            break
            
    if not target_user or not target_passkey:
        raise HTTPException(404, "Passkey not recognized")
        
    try:
        verification = verify_authentication_response(
            credential=credential_response,
            expected_challenge=session["challenge"],
            expected_rp_id=PASSKEY_RP_ID,
            expected_origin=PASSKEY_ALLOWED_ORIGINS,
            credential_public_key=base64url_to_bytes(target_passkey["public_key"]),
            credential_current_sign_count=target_passkey["sign_count"],
            require_user_verification=True,
        )
    except Exception as e:
        raise HTTPException(400, f"Authentication failed: {str(e)}")
        
    # Update sign count
    target_passkey["sign_count"] = verification.new_sign_count
    DBSTORE.save(DBSTORE.snapshot(DB_USERS, DB_INTERESTS, DB_PAYMENTS, DB_OTPS, VERIFIED_PHONES, DB_VIEWS, DB_SAVES, DB_DIGEST, DB_REPORTS, DB_BLOCKS), force=True)
    
    # Authenticate user
    auth_token = sign_token(target_user["tsap_id"])
    _set_member_session_cookie(response, auth_token)
    return {
        "success": True, 
        "tsap_id": target_user["tsap_id"], 
        "auth_token": _browser_auth_token(auth_token),
        "has_account": True, 
        "profile": safe_user(target_user),
        "message_telugu": "✅ లాగిన్ విజయవంతమైంది"
    }


# ============================================================================
# MODULAR ROUTERS — Ecosystem 3.0 + Phase 2 (Identity SQL, Bureau Tenants,
# Elder Review Links, Saved-Search Opt-In Digest & Matchmaker Appointments)
# ============================================================================
def _router_runtime_state():
    paypro_orders = []
    try:
        paypro_orders = (
            list((PP.STATE.get("orders") or {}).values())
            if isinstance(PP.STATE.get("orders"), dict)
            else list(PP.STATE.get("orders") or [])
        )
    except Exception:
        paypro_orders = []
    return {
        "users": DB_USERS,
        "interests": DB_INTERESTS,
        "payments": DB_PAYMENTS,
        "blocks": DB_BLOCKS,
        "saved_searches": QUALITY.SAVED_SEARCHES,
        "consent_ledger": CONSENT_LEDGER,
        "paypro_orders": paypro_orders,
        "vendors": getattr(VENDOR_STORE, "VENDORS", []),
        "vendor_leads": getattr(VENDOR_STORE, "LEADS", []),
    }


_MODULAR_ROUTER_CTX = {
    "clean": clean,
    "find_user": _find_user,
    "require_owner": require_owner,
    "require_admin": require_admin,
    "control_owner_session_guard": _control_owner_session_guard,
    "is_admin": is_admin,
    "token_from_request": token_from_request,
    "persist_core_state": _persist_core_state,
    "core_save_lock": DBSTORE._SAVE_LOCK,
    "log_consent": log_consent,
    "media_filename": _media_filename,
    "is_approved_profile": _is_approved_profile,
    "safe_user": safe_user,
    "is_synthetic_profile": _is_synthetic_profile,
    "vendor_is_active_listing": vendor_is_active_listing,
    "get_state": _router_runtime_state,
    "require_session_before_lookup": _require_session_before_lookup,
    "token_version": token_version,
    "revoke_all_tokens": revoke_all_tokens,
    "sign_token": sign_token,
    "token_ttl_seconds": TOKEN_TTL_SECONDS,
    "member_session_cookie": MEMBER_SESSION_COOKIE,
    "member_csrf_cookie": MEMBER_CSRF_COOKIE,
    "production": _is_production_environment(),
}

app.include_router(build_ecosystem_router(_MODULAR_ROUTER_CTX))
app.include_router(build_phase2_router(_MODULAR_ROUTER_CTX))
app.include_router(build_enterprise_router(_MODULAR_ROUTER_CTX))
app.include_router(build_support_bot_router(_MODULAR_ROUTER_CTX))
app.include_router(build_profile_grants_router(_MODULAR_ROUTER_CTX))
