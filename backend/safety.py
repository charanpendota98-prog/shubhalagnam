"""
MANA VIVAHA — TRUST & SAFETY ENGINE 🛡️
======================================
Top matrimony sites lo "report / block / verification" undi — manam kooda (inka better ga):

  1. 🚨 REPORT — fake profile, advance money scam, harassment, wrong photo, married, spam
     • 3 valid reports → profile **auto-hide** (admin chudakamunde)
     • severity level batti priority (scam/harassment = high)
  2. 🚫 BLOCK — user ni block (vaallu mee profile chudalenu, interest pampalenru, search lo kanipinchadu)
  3. ✅ VERIFICATION LEVELS — phone ✅ → photo ✅ → ID (KYC) ✅ (badge card lo + search lo)
  4. 👮 MODERATION QUEUE — admin/staff can review and resolve reports
       (warn / hide / ban / dismiss) — identity verification is a separate workflow
  5. 💡 SAFETY TIPS — Telugu lo (scam build-up, public meeting, video call verify)

Ee module pure logic — DB lists main.py nunchi istham (test lo in-memory).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

DB_REPORTS: List[Dict] = []
DB_BLOCKS: List[Dict] = []          # {"owner": tsap, "blocked": tsap, "at": iso, "reason": ""}

# One hidden state, whichever path hides a member: the member's own control, a staff
# decision on a report, or the automatic multi-reporter flag. The read mask in
# interest.py and the restore route in main.py both key on that state, so a second
# shape would be a second definition of "hidden" - masked on one path and neither
# masked nor restorable on another. That is exactly the gap a staff hide left: the
# member kept a live session, was still named in another member's inbox, was never
# told, and had no way back.
HIDDEN_BY_MEMBER = "member"
HIDDEN_BY_STAFF = "staff"
HIDDEN_BY_REPORT_REVIEW = "report_review"
HOLD_BY = frozenset({HIDDEN_BY_STAFF, HIDDEN_BY_REPORT_REVIEW})
_CLOSED_BY_OWNER = frozenset({"deleted", "married_fixed"})


def is_hold(user: Optional[Dict]) -> bool:
    """True when the site team hid this member, not the member themselves.

    A hold is not the member's to lift: the restore route refuses it, and the account page
    reads the same field to offer a support ticket instead of an undo button. One field,
    one answer, so the page cannot promise a control the route will refuse.
    """
    if not isinstance(user, dict):
        return False
    return str(user.get("hidden_by") or "").strip().lower() in HOLD_BY


def hidden_prior_state(user: Optional[Dict]) -> Tuple[str, bool]:
    """The state a hidden record says it came from, and whether that state was listed.

    Written by whichever path hid the member, so every path that takes a record out of the
    hidden state lands on the same answer instead of guessing.
    """
    if not isinstance(user, dict):
        return "", False
    prior_status = str(user.get("hidden_from_status") or "").strip().lower()
    prior_approved = user.get("hidden_from_is_approved")
    prior_approved_flag = user.get("hidden_from_approved")
    lands_listed = (
        prior_status in {"active", "approved"}
        and prior_approved is not False
        and prior_approved_flag is not False
    )
    return prior_status, lands_listed


def clear_hidden_state(user: Optional[Dict]) -> bool:
    """Take a record out of the hidden state and put it where its hide recorded.

    One implementation, because the member's own restore, a staff release of a hold and a
    moderator reinstating an appealed report-review hold must not land in three places.
    Returns whether the record is listed again; a record with no recorded prior state lands
    in the review queue rather than silently returning to public search.
    """
    if not isinstance(user, dict):
        return False
    prior_status, lands_listed = hidden_prior_state(user)
    user["is_active"] = True
    if lands_listed:
        user["status"] = prior_status if prior_status in {"active", "approved"} else "active"
        user["is_approved"] = True
        user["approved"] = True
        user.pop("deleted_at", None)
    else:
        user["status"] = "pending"
        user["is_approved"] = False
        user["approved"] = False
    for key in ("hidden_from_status", "hidden_from_is_approved", "hidden_from_approved",
                "hidden_by", "hidden_at", "hidden_reason"):
        # The reason a member was held is popped with the rest of the hold: a note explaining
        # why someone was hidden, left on a record that says they are not hidden, is a latent
        # answer to a question the record no longer asks.
        user.pop(key, None)
    return lands_listed


def mark_hidden(user: Optional[Dict], by: str, note: str = "") -> bool:
    """Write the shared hidden state, and say who hid the member.

    `status` becomes "hidden" and the state it had before is remembered, because the
    restore route lands on that recorded state and the read mask keys on the status.
    The status is deliberately not "deleted": that word means the member closed their
    own account, and other code reads it that way (the retention job and the admin
    approve guard both treat it as a closed record).

    A record its owner already closed is left alone. Turning a closed record into a
    restorable hide would quietly undo the closure and give a later restore a target
    that was never the member's choice.
    """
    if not isinstance(user, dict):
        return False
    prior = str(user.get("status") or "").strip().lower()
    if prior in _CLOSED_BY_OWNER:
        return False
    if prior != "hidden":
        # Written once, never overwritten by a later hide on an already-hidden record:
        # the second hide would otherwise record "hidden" as the state to restore to.
        recorded = user.get("status")
        if not str(recorded or "").strip():
            # Records created before the status key existed are the normal shape here,
            # and the queue reads them from the approval flag. Restore should land on
            # the same answer rather than sending a live member to review.
            recorded = "approved" if user.get("is_approved") else "pending"
        user["hidden_from_status"] = recorded
        user["hidden_from_is_approved"] = user.get("is_approved")
        user["hidden_from_approved"] = user.get("approved")
    user["status"] = "hidden"
    user["is_approved"] = False
    user["is_active"] = False
    # Zoned, like every other timestamp this tree writes: a naive utcnow() in a stored record
    # cannot be told from a local time by anything that reads it later.
    user["hidden_at"] = datetime.now(timezone.utc).isoformat()
    user["hidden_by"] = by
    if note:
        user["hidden_reason"] = note
    return True

REPORT_CATEGORIES = {
    "fake_profile": {"en": "Fake profile", "te": "నకిలీ ప్రొఫైల్", "severity": "high",
                     "desc": "ఫోటో/పేరు/వివరాలు నిజం కాదు (ఫోటోలు వేరే వాళ్లవి)"},
    "advance_money": {"en": "Advance-money request", "te": "ముందు డబ్బు అడిగారు", "severity": "high",
                      "desc": "Advance/registration/visa కోసం డబ్బు అడిగారు లేదా ఒత్తిడి చేశారు"},
    "harassment": {"en": "Harassment or abusive language", "te": "వేధింపు / అసభ్య మాటలు", "severity": "high",
                   "desc": "అసభ్యంగా మాట్లాడారు, బెదిరించారు, బ్లాక్‌మెయిల్ చేశారు"},
    "wrong_photo": {"en": "Incorrect photo", "te": "ఫోటో మార్చేశారు", "severity": "medium",
                    "desc": "ఫోటో వేరు, అసలు వ్యక్తి వేరు (వీడియో కాల్‌లో తెలిసింది)"},
    "already_married": {"en": "Married status not disclosed", "te": "ఇప్పటికే పెళ్లి అయ్యింది", "severity": "high",
                        "desc": "పెళ్లి అయింది కానీ ప్రొఫైల్‌లో లేదు అని చెప్పలేదు"},
    "spam": {"en": "Spam or advertising", "te": "స్పామ్ / ప్రకటనలు", "severity": "low",
             "desc": "ఆసక్తి కాదు — వ్యాపార లేదా ప్రకటన సందేశాలు పంపిస్తున్నారు"},
    "other": {"en": "Other", "te": "ఇతర", "severity": "medium", "desc": "వేరే సమస్య — వివరాలు రాయండి"},
}
ACTION_RULES = {"warn": "⚠️ Warning recorded for review",
                "hide": "🙈 Profile approval disabled pending review",
                "ban": "⛔ Profile suspended; further review is required",
                "dismiss": "❌ Report closed without further action"}


def submit_report(reporter_id: str, target_id: str, category: str, detail: str = "",
                  reports: Optional[List[Dict]] = None, users: Optional[List[Dict]] = None) -> Tuple[bool, str, Dict]:
    """Report submit + auto-flag (3+ high/valid reports → auto hide)."""
    reports = DB_REPORTS if reports is None else reports
    users = users if users is not None else []
    cat = str(category or "").strip().lower()
    if cat not in REPORT_CATEGORIES:
        return False, "Category tappu — ఇవి మాత్రమే: " + ", ".join(REPORT_CATEGORIES), {}
    if not reporter_id or not target_id:
        return False, "reporter + target TSAP ID కావాలి", {}
    if str(reporter_id) == str(target_id):
        return False, "Meeru meeku report cheyyaleemu", {}
    dup = next((r for r in reports if r["reporter_id"] == reporter_id and r["target_id"] == target_id
                and r["category"] == cat and r["status"] == "open"), None)
    if dup:
        dup["detail"] = detail or dup.get("detail", "")
        dup["updated_at"] = datetime.utcnow().isoformat()
        dup["repeat_count"] = int(dup.get("repeat_count", 1)) + 1
        return True, "report_updated", dup

    rec = {
        "id": "REP-" + datetime.utcnow().strftime("%y%m%d") + "-" + str(len(reports) + 1).zfill(4),
        "reporter_id": reporter_id, "target_id": target_id, "category": cat,
        "category_telugu": REPORT_CATEGORIES[cat]["te"], "category_en": REPORT_CATEGORIES[cat]["en"],
        "severity": REPORT_CATEGORIES[cat]["severity"],
        "detail": str(detail)[:500], "status": "open", "at": datetime.utcnow().isoformat(),
        "action": "", "auto_flagged": False, "repeat_count": 1,
    }
    reports.append(rec)
    # auto-flag rules (MV-003): require multiple DISTINCT reporters so a single
    # malicious account can never auto-hide another member by filing multiple categories.
    open_mine = [r for r in reports if r["target_id"] == target_id and r["status"] == "open"]
    highs = [r for r in open_mine if r["severity"] == "high"]
    distinct_reporters = len({r["reporter_id"] for r in open_mine})
    distinct_high_reporters = len({r["reporter_id"] for r in highs})
    if distinct_high_reporters >= 2 or distinct_reporters >= 3:
        rec["auto_flagged"] = True
        rec["auto_action"] = "profile_hidden_for_review"
        tgt = next((u for u in users if u.get("tsap_id") == target_id), None)
        if tgt is not None:
            mark_hidden(tgt, HIDDEN_BY_REPORT_REVIEW,
                        "auto_flag: %d reports from %d distinct reporters (high: %d)" % (
                            len(open_mine), distinct_reporters, distinct_high_reporters))
    return True, "new_report", rec


def report_stats(reports: Optional[List[Dict]] = None) -> Dict:
    reports = DB_REPORTS if reports is None else reports
    openr = [r for r in reports if r["status"] == "open"]
    by_cat: Dict[str, int] = {}
    for r in reports:
        by_cat[r["category"]] = by_cat.get(r["category"], 0) + 1
    return {"total": len(reports), "open": len(openr),
            "high": len([r for r in openr if r["severity"] == "high"]),
            "auto_flagged": len([r for r in reports if r.get("auto_flagged")]),
            "resolved": len([r for r in reports if r["status"] == "resolved"]),
            "by_category": by_cat,
            "message_telugu": "%d open reports (high priority: %d) — ముందు scam/harassment చూడండి"
                              % (len(openr), len([r for r in openr if r["severity"] == "high"]))}


def block_user(owner_id: str, blocked_id: str, reason: str = "",
               blocks: Optional[List[Dict]] = None) -> Tuple[bool, str, Dict]:
    blocks = DB_BLOCKS if blocks is None else blocks
    if not owner_id or not blocked_id or owner_id == blocked_id:
        return False, "Tappu IDs", {}
    existing = next((b for b in blocks if b["owner"] == owner_id and b["blocked"] == blocked_id), None)
    if existing:
        return True, "already_blocked", existing
    rec = {"owner": owner_id, "blocked": blocked_id, "reason": str(reason)[:200],
           "at": datetime.utcnow().isoformat()}
    blocks.append(rec)
    return True, "blocked", rec


def unblock_user(owner_id: str, blocked_id: str, blocks: Optional[List[Dict]] = None) -> Tuple[bool, str]:
    blocks = DB_BLOCKS if blocks is None else blocks
    before = len(blocks)
    blocks[:] = [b for b in blocks if not (b["owner"] == owner_id and b["blocked"] == blocked_id)]
    return (len(blocks) < before), ("unblocked" if len(blocks) < before else "not_blocked")


def is_blocked(a: str, b: str, blocks: Optional[List[Dict]] = None) -> bool:
    """Either side block చేసిన true (రెండు directions)."""
    blocks = DB_BLOCKS if blocks is None else blocks
    return any((x["owner"] == a and x["blocked"] == b) or (x["owner"] == b and x["blocked"] == a) for x in blocks)


def block_list(owner_id: str, blocks: Optional[List[Dict]] = None) -> List[Dict]:
    blocks = DB_BLOCKS if blocks is None else blocks
    return [b for b in blocks if b["owner"] == owner_id]


# --------------------------------------------------------------- verification
VERIFY_LEVELS = ["none", "phone", "photo", "id"]
VERIFY_TELUGU = {
    "none": "వెరిఫికేషన్ ఇంకా లేదు",
    "phone": "📱 ఫోన్ OTP వెరిఫై అయింది",
    "photo": "📸 ఫోటోను బృందం రివ్యూ చేసి ఆమోదించింది",
    "id": "🪪 ప్రభుత్వ ID ను బృందం మాన్యువల్‌గా రివ్యూ చేసింది",
}
VERIFY_ENGLISH = {
    "none": "No check recorded",
    "phone": "📱 Phone number access confirmed by OTP",
    "photo": "📸 Photo reviewed and approved by staff",
    "id": "🪪 Government ID manually reviewed by staff",
}
VERIFY_NEXT_STEP_ENGLISH = {
    "none": "Upload a photo, live selfie, or credential at /verify (Phone OTP is not required).",
    "phone": "Upload a photo or selfie for review at /verify.",
    "photo": "Submit Government ID, Education, or Employment evidence at /verify.",
    "id": "Manual ID review is complete.",
}


def _verified_level(user: Dict) -> str:
    """Derive the badge only from server/admin evidence, never a requested level."""
    u = user or {}
    if u.get("id_verified"):
        return "id"
    if u.get("selfie_verified") or u.get("photo_status") == "approved":
        return "photo"
    if u.get("phone_verified"):
        return "phone"
    return "none"


def has_verification_evidence(user: Dict) -> bool:
    """True only for OTP or review evidence; ignores legacy plan/approval flags."""
    return _verified_level(user or {}) != "none"


def set_verification(user: Dict, kind: str) -> Tuple[bool, str, Dict]:
    """Refresh a level from evidence already recorded by OTP/admin review."""
    kind = str(kind or "").strip().lower()
    if kind not in ("phone", "photo", "id"):
        return False, "kind: phone | photo | id మాత్రమే", {}
    evidence = {
        "phone": bool((user or {}).get("phone_verified")),
        "photo": bool((user or {}).get("selfie_verified") or (user or {}).get("photo_status") == "approved"),
        "id": bool((user or {}).get("id_verified")),
    }[kind]
    if not evidence:
        return False, "%s verification కి OTP లేదా మాన్యువల్ రివ్యూ evidence అవసరం" % kind, user or {}
    level = _verified_level(user or {})
    (user or {})["verification_level"] = level
    return True, "level_%s" % level, user or {}


def verification_badge(user: Dict) -> Dict:
    """Describe the highest completed check without converting it to a trust score."""
    lvl = _verified_level(user or {})
    next_step = {
        "none": "ఫోటో/సెల్ఫీ రివ్యూ కోసం /verify లో అప్‌లోడ్ చేయండి (ఫోన్ OTP లేకపోయినా నేరుగా /verify వాడవచ్చు)",
        "phone": "ఫోటో/సెల్ఫీ రివ్యూ కోసం /verify లో అప్‌లోడ్ చేయండి",
        "photo": "ప్రభుత్వ ID / విద్య / ఉద్యోగ రివ్యూ కోసం /verify చూడండి",
        "id": "ID మాన్యువల్ రివ్యూ పూర్తయింది",
    }[lvl]
    return {
        "level": lvl,
        "telugu": VERIFY_TELUGU[lvl],
        "english": VERIFY_ENGLISH[lvl],
        "next_step_telugu": next_step,
        "next_step_en": VERIFY_NEXT_STEP_ENGLISH[lvl],
    }


# --------------------------------------------------------------- moderation
def moderation_queue(reports: Optional[List[Dict]] = None, users: Optional[List[Dict]] = None,
                     limit: int = 50, signals: Optional[List[Dict]] = None,
                     member_state=None) -> Dict:
    """Open reports first, then any trust signals handed in by the caller.

    `signals` is the staff review queue built from stored trust signals
    (duplicate person, reused photo, account cluster, scam wording). It is passed
    in rather than imported so this module stays free of main's globals, and it
    rides on this response because this is the queue staff actually open: a
    separate endpoint nobody calls is not detection. Signals are read-only and
    carry no action - a human decides. Report rows keep their exact shape, so the
    resolve endpoint and its callers are untouched.

    `member_state` is main's derived state for one record, passed in for the same
    reason as `signals`: the label belongs on the target row and there must be one
    rule that produces it. A report about a member who has left is still a report
    that has to be closed, so nothing here filters on it - the row says what state
    the target is in and a reviewer decides.
    """
    reports = DB_REPORTS if reports is None else reports
    users = users or []
    order = {"high": 0, "medium": 1, "low": 2}
    openr = [r for r in reports if r["status"] == "open"]
    openr.sort(key=lambda r: (order.get(r["severity"], 3), r["at"]))
    items = []
    for r in openr[:limit]:
        tgt = next((u for u in users if u.get("tsap_id") == r["target_id"]), None)
        same_target = [x for x in openr if x["target_id"] == r["target_id"]]
        items.append({
            "report_id": r["id"], "category": r["category"], "category_telugu": r["category_telugu"],
            "category_en": REPORT_CATEGORIES.get(r["category"], {}).get("en", str(r["category"]).replace("_", " ").title()),
            "severity": r["severity"], "detail": r["detail"], "at": r["at"],
            "reporter_id": r["reporter_id"], "target_id": r["target_id"],
            "reports_on_target": len(same_target),
            "target": ({"tsap_id": tgt.get("tsap_id"), "full_name": tgt.get("full_name"),
                        "phone_last4": tgt.get("phone_last4"), "district": tgt.get("district"),
                        "is_approved": tgt.get("is_approved", True),
                        "status": str(tgt.get("status") or ""),
                        "member_state": (member_state(tgt) if member_state else ""),
                        "verification": verification_badge(tgt)["level"]} if tgt else None),
            "suggested_action": ("ban" if r["severity"] == "high" and len(same_target) >= 2 else
                                 "hide" if r["severity"] == "high" else "warn"),
        })
    signal_items = [dict(sig, source="signal") for sig in (signals or []) if isinstance(sig, dict)]
    signal_items.sort(key=lambda r: -int(r.get("score") or 0))
    return {"open": len(openr), "items": items, "actions": list(ACTION_RULES.keys()),
            "signal_items": signal_items[:limit], "signals": len(signal_items),
            "message_telugu": "High severity reports ముందు చూడండి — scam/harassment కి వెంటనే చర్య తీసుకోండి"}


def resolve_report(report_id: str, action: str, note: str = "",
                   reports: Optional[List[Dict]] = None, users: Optional[List[Dict]] = None) -> Tuple[bool, str, Dict]:
    reports = DB_REPORTS if reports is None else reports
    # 🛡️ Legacy/partial rows must not crash the moderation queue with a 500.
    rec = next((r for r in reports if isinstance(r, dict) and str(r.get("id", "")) == str(report_id)), None)
    if not rec:
        return False, "Report దొరకలేదు: %s" % report_id, {}
    action = str(action or "").strip().lower()
    if action not in ACTION_RULES:
        return False, "action ఇవి మాత్రమే: " + ", ".join(ACTION_RULES), {}
    rec["status"] = "resolved"
    rec["action"] = action
    rec["action_telugu"] = ACTION_RULES[action]
    rec["resolved_at"] = datetime.utcnow().isoformat()
    rec["admin_note"] = str(note)[:300]
    target_id = str(rec.get("target_id", "") or "")
    tgt = next((u for u in (users or []) if target_id and u.get("tsap_id") == target_id), None)
    if tgt is not None:
        if action == "hide":
            # The member's own hide and this one write the same state, so one mask covers
            # both and the member has the same undo. Only the reason and who hid them
            # differ, and the account page reads the category, never this staff note.
            mark_hidden(tgt, HIDDEN_BY_STAFF, "admin: " + note[:120])
        elif action == "ban":
            tgt["is_approved"] = False
            tgt["is_banned"] = True
            tgt["banned_at"] = datetime.utcnow().isoformat()
        elif action == "warn":
            tgt["warnings"] = int(tgt.get("warnings", 0)) + 1
    # same target ki migilina open reports ni kooda close chey (oke action tho)
    for r in reports:
        if not isinstance(r, dict) or not target_id:
            continue
        if str(r.get("target_id", "") or "") == target_id and str(r.get("status", "")) == "open":
            r["status"] = "resolved"
            r["action"] = action
            r["resolved_at"] = datetime.utcnow().isoformat()
            r["admin_note"] = "bulk resolve: " + rec["id"]
    return True, action, rec


# --------------------------------------------------------------- safety tips
def safety_tips() -> List[Dict]:
    """Bilingual safety tips for the public safety page and welcome message."""
    return [
        {"icon": "💰", "title": "అత్యవసర డబ్బు రిక్వెస్ట్‌లపై జాగ్రత్త",
         "title_en": "Be careful with urgent requests for money",
         "telugu": "Registration fee / visa / hospital / train ticket అంటూ వెంటనే డబ్బు అడిగితే, చెల్లించే ముందు కుటుంబంతో స్వతంత్రంగా నిర్ధారించండి. అనుమానం ఉంటే report చేయండి; రివ్యూ సమయం, ఫలితం మారవచ్చు.",
         "en": "If someone asks you for money straight away, for a registration fee, a visa, a hospital bill or a train ticket, check with your family independently before you pay. If something feels wrong, report it; review time and the outcome can vary."},
        {"icon": "📸", "title": "ఫోటోను స్వతంత్రంగా నిర్ధారించండి",
         "title_en": "Check profile photos independently",
         "telugu": "మ్యాట్రిమోనీ ప్రొఫైల్‌లో ఉన్న ఫోటో వేరే వాళ్లది కూడా అయి ఉండవచ్చు. WhatsApp వీడియో కాల్ (2 నిమిషాలు) చేసి ఆ వ్యక్తి గుర్తింపును మీరే నిర్ధారించుకోండి.",
         "en": "The photo on a profile may belong to someone else. Do a WhatsApp video call, two minutes is enough, and check the person's identity yourself. A photo review is not an identity check."},
        {"icon": "🏠", "title": "మొదటి పరిచయానికి బహిరంగ ప్రదేశాన్ని ఎంచుకోండి",
         "title_en": "Meet in a public place",
         "telugu": "మొదటి పరిచయం పెళ్లి చూపులకో, గుడికో, హోటల్ లాబీకో వెళ్లండి — ఇంట్లో కాదు, ఒంటరిగా కాదు. ఇంట్లో పెద్దలను లేదా నమ్మకమైన వ్యక్తిని తీసుకెళ్లండి.",
         "en": "For a first meeting go to a bride-viewing, a temple or a hotel lobby, not to a house, and not alone. Take the elders in your family, or someone you trust, with you."},
        {"icon": "📱", "title": "నంబర్ లేదా OTP ను ఎవరికీ ఇవ్వవద్దు",
         "title_en": "Never share a one-time code",
         "telugu": "మన సైట్‌లో నంబర్, ప్రొఫైల్ యజమాని ఆసక్తి అంగీకరించిన తర్వాత మాత్రమే పంచుకుంటారు. OTP అని ఎవరు అడిగినా ఇవ్వకండి.",
         "en": "On this site a phone number is shared only after the profile owner accepts an interest. Never give a one-time code to anyone who asks for it."},
        {"icon": "📄", "title": "పత్రాలను కుటుంబంతో కలిసి పరిశీలించండి",
         "title_en": "Look at important documents with family",
         "telugu": "వయస్సు, ID, చదువు పత్రాల అసలు కాపీలు చూసి, పెద్దలతో కలిసి మాత్రమే నిర్ణయం తీసుకోండి.",
         "en": "See the original copies of age, ID and education documents, and take the decision together with the elders."},
        {"icon": "🚫", "title": "యాప్‌లో చాట్ లేదు — జాగ్రత్తగా సంప్రదించండి",
         "title_en": "There is no chat on this site",
         "telugu": "మన సైట్‌లో చాట్ లేదు. ఆసక్తి అంగీకరించిన తర్వాత — మీరు నేరుగా మాట్లాడుకోవచ్చు (మేము మధ్యలో ఉండం).",
         "en": "This site has no chat. After an interest is accepted you talk to each other directly, and we are not in the middle."},
    ]


def report_ack_text(target_name: str = "profile") -> str:
    return ("🙏 Report పంపినందుకు ధన్యవాదాలు.\n"
            "ఈ report రివ్యూ కోసం నమోదు చేయబడింది; చర్య సమయం, ఫలితం మారవచ్చు.\n"
            "🔒 Report చేసిన వారి వివరాలు reported profile owner‌కు చూపించము.\n"
            "⚠️ డబ్బు అడిగినట్లయితే screenshots లేదా payment details‌ను భద్రపరచండి.")
