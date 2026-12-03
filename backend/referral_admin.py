"""Cluster bans + admin adjust + review queue (plan v2.3, build step 9).

Plan section 6: bans follow phone, payout instrument and payer instrument
to new accounts - a ban is recorded against an IDENTIFIER, and every
evaluation resolves the member's current identifiers fresh, so a new
account sharing one is banned the moment it is evaluated. A banned
cluster earns nothing and counts nowhere (hard BLOCK reason
"banned_cluster" in referral_attribute), exactly like the other gates.

  BAN KINDS
    member              tsap id / partner id
    phone               normalized via referral_attribute.norm_phone
    device_hash         lowercase hex/opaque device fingerprint
    payer_instrument    'upi:'/'card:'-prefixed or bare fingerprint
    payout_destination  VPA / bank account fingerprint (bare or prefixed)

  Instrument/destination matching is prefix-tolerant BOTH ways: a ban on
  bare 'user@okhdfc' matches instrument 'upi:user@okhdfc', and a ban on
  'upi:user@okhdfc' matches bare destination 'user@okhdfc' (the gate's
  payer_matches_destination uses the same convention).

  ADMIN ADJUST
  A signed paise correction, type 'admin_adjust', key
  admin_adjust:{adjust_id} (idempotent by adjust_id). The ledger fold
  applies it to AVAILABLE immediately and signed (referral_ledger.balance
  _paise), so a negative adjust can drive the wallet negative, where the
  engine's blocked_recovery gate stops new credits until recovered
  (plan section 4). Admin authority is the trust gate: adjustments are
  NOT blocked by freezes, bans or the recovery gate, and every row
  carries the admin username + reason in meta.

  REVIEW QUEUE + FLAGS
  The engine owns flag SETTING (refund-rate freeze, early-cohort review);
  the admin owns CLEARING (parent design call, Dec 2 12:10): flags never
  auto-clear; admin_clear_flag releases them and the engine re-arms on
  the next threshold crossing.

  KILL SWITCH
  admin_settings['rewards_killed'] pauses MINTS only; clawbacks are never
  flag-gated (referral_bind.wire_webhook). The env flag
  MANA_VIVAHA_REFERRAL_REWARDS_ENABLED stays the master: the admin switch
  can only pause, never enable. A settings-read failure fails CLOSED
  (mints pause, reversals still post).

Nothing here pays out; the payout path stays OFF until gateway approval,
CA sign-off and the owner's explicit go. Amounts are integer paise.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

import referral_ledger as RL
import referral_attribute as RA
import referral_milestones as RM
import referral_rules as RR

BAN_KINDS = ("member", "phone", "device_hash", "payer_instrument",
             "payout_destination")
BLOCK_REASON_BANNED = "banned_cluster"

REWARDS_KILL_KEY = "rewards_killed"


# ------------------------------------------------------------------ normalize

def _norm_ban_value(kind: str, value) -> str:
    kind = RL._check_text(kind, "kind")
    if kind not in BAN_KINDS:
        raise RL.LedgerError("bad_ban_kind")
    raw = RL._check_text(value, "value")
    if kind == "member":
        return raw
    if kind == "phone":
        n = RA.norm_phone(raw)
        if len(n) != 10:
            raise RL.LedgerError("bad_phone")
        return n
    if kind == "device_hash":
        return raw.lower()
    # payer_instrument / payout_destination: whitespace-free lowercase,
    # same convention as the attribute gate's instrument matching.
    return RA.norm_instrument(raw)


def _identifier_candidates(kind: str, value: str) -> List[str]:
    """Equivalent stored forms for one identifier, both directions of the
    instrument prefix convention."""
    if kind not in ("payer_instrument", "payout_destination"):
        return [value]
    out = [value]
    for prefix in ("upi:", "card:"):
        if value.startswith(prefix):
            out.append(value[len(prefix):])
        else:
            out.append(prefix + value)
    return out


# ------------------------------------------------------------------ bans

def ban_cluster(conn, *, kind: str, value: str, reason: str, admin: str,
                now: Optional[datetime] = None,
                ban_id: Optional[str] = None) -> Dict:
    """Ban one identifier. Idempotent on an ACTIVE ban of the same
    (kind, normalized value): returns created=False with the live row."""
    norm = _norm_ban_value(kind, value)
    kind = RL._check_text(kind, "kind")
    reason = RL._check_text(reason, "reason")
    admin = RL._check_text(admin, "admin")
    at = RL._now_iso(now)
    with RL.writer(conn):
        try:
            live = conn.execute(
                "SELECT * FROM cluster_bans WHERE kind=? AND value=?"
                " AND lifted_at IS NULL", (kind, norm)).fetchone()
            if live is not None:
                conn.execute("COMMIT")
                return {"created": False, "reason": "already_banned",
                        "ban": dict(live)}
            bid = ban_id or "ban_%s_%s" % (
                datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S"),
                uuid.uuid4().hex[:8])
            conn.execute(
                "INSERT INTO cluster_bans (ban_id,kind,value,reason,banned_by,created_at)"
                " VALUES (?,?,?,?,?,?)", (bid, kind, norm, reason, admin, at))
            conn.execute("COMMIT")
            row = conn.execute(
                "SELECT * FROM cluster_bans WHERE ban_id=?", (bid,)).fetchone()
            return {"created": True, "reason": None, "ban": dict(row)}
        except Exception:
            conn.execute("ROLLBACK")
            raise


def lift_ban(conn, *, ban_id: str, admin: str, reason: str,
             now: Optional[datetime] = None) -> Dict:
    """Lift an active ban. Idempotent: lifting twice returns lifted=False."""
    ban_id = RL._check_text(ban_id, "ban_id")
    admin = RL._check_text(admin, "admin")
    reason = RL._check_text(reason, "reason")
    at = RL._now_iso(now)
    with RL.writer(conn):
        try:
            row = conn.execute(
                "SELECT * FROM cluster_bans WHERE ban_id=?", (ban_id,)).fetchone()
            if row is None:
                raise RL.LedgerError("ban_not_found")
            if row["lifted_at"] is not None:
                conn.execute("COMMIT")
                return {"lifted": False, "reason": "already_lifted",
                        "ban": dict(row)}
            conn.execute(
                "UPDATE cluster_bans SET lifted_at=?, lifted_by=?, lift_reason=?"
                " WHERE ban_id=?", (at, admin, reason, ban_id))
            conn.execute("COMMIT")
            row = conn.execute(
                "SELECT * FROM cluster_bans WHERE ban_id=?", (ban_id,)).fetchone()
            return {"lifted": True, "reason": None, "ban": dict(row)}
        except Exception:
            conn.execute("ROLLBACK")
            raise


def list_bans(conn, *, active_only: bool = False) -> List[Dict]:
    sql = "SELECT * FROM cluster_bans"
    if active_only:
        sql += " WHERE lifted_at IS NULL"
    return [dict(r) for r in conn.execute(
        sql + " ORDER BY created_at DESC, ban_id").fetchall()]


def ban_matches(conn, *, members=(), phones=(), devices=(),
                instruments=(), destinations=()) -> List[Dict]:
    """Active bans touching ANY of these identifiers (already-raw values;
    normalized here). Empty list = not banned. Propagation is automatic:
    the caller passes the member's CURRENT identifiers at evaluation time,
    so a ban follows the identifier to any new account that shares it."""
    candidates = []
    for m in members:
        m = str(m or "").strip()
        if m:
            candidates.append(("member", m))
    for p in phones:
        n = RA.norm_phone(p)
        if len(n) == 10:
            candidates.append(("phone", n))
    for d in devices:
        d = str(d or "").strip().lower()
        if d:
            candidates.append(("device_hash", d))
    for v in instruments:
        n = RA.norm_instrument(v)
        if n:
            candidates.append(("payer_instrument", n))
    for v in destinations:
        n = RA.norm_instrument(v)
        if n:
            candidates.append(("payout_destination", n))
    hits: Dict[str, Dict] = {}
    for kind, value in candidates:
        # Instruments and destinations are ONE matching family (the gate's
        # payer_matches_destination uses the same convention): a ban on
        # either kind matches identifiers of both.
        kinds = ("payer_instrument", "payout_destination") \
            if kind in ("payer_instrument", "payout_destination") else (kind,)
        for k in kinds:
            for form in _identifier_candidates(k, value):
                rows = conn.execute(
                    "SELECT * FROM cluster_bans WHERE kind=? AND value=?"
                    " AND lifted_at IS NULL", (k, form)).fetchall()
                for r in rows:
                    hits[r["ban_id"]] = dict(r)
    return sorted(hits.values(), key=lambda r: r["ban_id"])


# ------------------------------------------------------------------ admin adjust

def post_admin_adjust(conn, *, member: str, amount_paise: int, reason: str,
                      admin: str, adjust_id: Optional[str] = None,
                      now: Optional[datetime] = None) -> Dict:
    """Post a signed admin adjustment (paise; nonzero; positive credits,
    negative debits). Idempotent on admin_adjust:{adjust_id}; the fold
    applies it to available immediately (referral_ledger.balance_paise).
    """
    member = RL._check_text(member, "member")
    amount_paise = RL._check_paise(amount_paise)   # rejects zero and non-int
    reason = RL._check_text(reason, "reason")
    admin = RL._check_text(admin, "admin")
    at = RL._now_iso(now)
    adjust_id = adjust_id or "adj_%s_%s" % (
        datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S"),
        uuid.uuid4().hex[:8])
    key = RL.admin_adjust_key(adjust_id)
    meta = json.dumps({"admin": admin, "reason": reason})
    with RL.writer(conn):
        try:
            existing = RL.get_by_key(conn, key)
            if existing is not None:
                conn.execute("COMMIT")
                return {"created": False, "key": key, "reason": "duplicate",
                        "row": existing}
            conn.execute(
                "INSERT INTO entries (key,type,member,counterparty,amount_paise,"
                "provider,created_at,meta) VALUES (?,?,?,?,?,?,?,?)",
                (key, "admin_adjust", member, admin, amount_paise,
                 "manual", at, meta))
            conn.execute("COMMIT")
            return {"created": True, "key": key, "reason": None,
                    "adjust_id": adjust_id}
        except RL.LedgerError:
            conn.execute("ROLLBACK")
            raise
        except Exception as exc:
            conn.execute("ROLLBACK")
            # Unique-key race: the other writer won; report the live row.
            if "UNIQUE" in str(exc).upper():
                return {"created": False, "key": key, "reason": "duplicate",
                        "row": RL.get_by_key(conn, key)}
            raise


# ------------------------------------------------------------------ review queue + flags

def review_queue(conn, *, now: Optional[datetime] = None) -> Dict:
    """Members with an ACTIVE engine flag (refund-rate freeze,
    early-cohort review), each with balance + qualifying count. The
    admin's clear_flag surface (parent design call, Dec 2 12:10)."""
    flags = conn.execute(
        "SELECT * FROM member_flags WHERE cleared_at IS NULL"
        " ORDER BY created_at, member").fetchall()
    members: Dict[str, List[Dict]] = {}
    for f in flags:
        members.setdefault(f["member"], []).append(dict(f))
    out = []
    for m, fl in members.items():
        out.append({
            "member": m,
            "flags": fl,
            "balance": RL.balance_paise(conn, m, now=now),
            "count": RL.count_qualifying(conn, m),
        })
    return {"flagged": out, "count": len(out)}


def admin_clear_flag(conn, *, member: str, flag: str, admin: str,
                     reason: str, now: Optional[datetime] = None) -> Dict:
    """Admin clears one engine flag (freeze release / early-cohort clear).
    The engine re-arms on the next qualifying threshold crossing; the
    admin identity + reason ride the control-route audit log."""
    member = RL._check_text(member, "member")
    flag = RL._check_text(flag, "flag")
    RL._check_text(admin, "admin")
    RL._check_text(reason, "reason")
    if flag not in (RM.FLAG_FREEZE_REFUND_RATE, RM.FLAG_REVIEW_EARLY_COHORT):
        raise RL.LedgerError("bad_flag")
    with RL.writer(conn):
        try:
            row = conn.execute(
                "SELECT * FROM member_flags WHERE member=? AND flag=?",
                (member, flag)).fetchone()
            active = row is not None and row["cleared_at"] is None
            RM.clear_flag(conn, member, flag, now=now)
            conn.execute("COMMIT")
            return {"cleared": bool(active), "member": member, "flag": flag}
        except Exception:
            conn.execute("ROLLBACK")
            raise


# ------------------------------------------------------------------ kill switch

def rewards_killed(conn) -> bool:
    row = conn.execute(
        "SELECT value FROM admin_settings WHERE key=?",
        (REWARDS_KILL_KEY,)).fetchone()
    return bool(row and row["value"] == "1")


def set_rewards_kill(conn, *, killed: bool, admin: str,
                     now: Optional[datetime] = None) -> Dict:
    """Pause (True) or resume (False) minting. Never gates reversals; the
    env master flag still wins: killed=False cannot enable mints while
    MANA_VIVAHA_REFERRAL_REWARDS_ENABLED is off."""
    admin = RL._check_text(admin, "admin")
    at = RL._now_iso(now)
    with RL.writer(conn):
        try:
            conn.execute(
                "INSERT INTO admin_settings (key,value,set_by,set_at)"
                " VALUES (?,?,?,?)"
                " ON CONFLICT(key) DO UPDATE SET value=excluded.value,"
                " set_by=excluded.set_by, set_at=excluded.set_at",
                (REWARDS_KILL_KEY, "1" if killed else "0", admin, at))
            conn.execute("COMMIT")
            return {"killed": bool(killed), "set_by": admin, "set_at": at}
        except Exception:
            conn.execute("ROLLBACK")
            raise


# ------------------------------------------------------------------ amount config (step 9b)

def _config_caps() -> Dict[str, int]:
    caps = {"commission_paise": RR.COMMISSION_HARD_CAP_PAISE}
    for n, cap in RR.ACHIEVEMENT_HARD_CAPS_PAISE.items():
        caps["achievement:%d" % n] = cap
    return caps


def set_config(conn, *, key: str, value_paise: int, reason: str, admin: str,
               now: Optional[datetime] = None) -> Dict:
    """Schedule a LOWER-ONLY amount override, effective the NEXT UTC day.

    key: 'commission_paise' or 'achievement:{N}' for an existing threshold
    N (thresholds can never be added or raised; the value must be strictly
    lower than what would otherwise be effective that day, which also
    keeps it at/below the code hard cap). Past ledger rows are never
    rewritten - the override only shapes new mints. Re-setting the same
    key for the same effective day replaces that scheduled row (it has
    not taken effect yet).
    """
    key = RL._check_text(key, "key")
    caps = _config_caps()
    if key not in caps:
        raise RL.LedgerError("bad_config_key")
    if isinstance(value_paise, bool) or not isinstance(value_paise, int) \
            or value_paise <= 0:
        raise RL.LedgerError("config_value_must_be_positive_paise")
    reason = RL._check_text(reason, "reason")
    admin = RL._check_text(admin, "admin")
    at = RL._now_iso(now)
    eff_day = (RL._parse_iso(at) + timedelta(days=1)).date().isoformat()
    with RL.writer(conn):
        try:
            # Compare against the BASE value: the latest override effective
            # BEFORE the new row's effective day (the row a same-day re-set
            # replaces does not count against itself), else the code cap.
            row = conn.execute(
                "SELECT value_paise FROM admin_config WHERE key=?"
                " AND effective_day<? ORDER BY effective_day DESC LIMIT 1",
                (key, eff_day)).fetchone()
            cur_val = int(row["value_paise"]) if row is not None else caps[key]
            if value_paise >= cur_val:
                conn.execute("ROLLBACK")
                raise RL.LedgerError("config_must_be_lower_than_current")
            conn.execute(
                "INSERT INTO admin_config (key,value_paise,effective_day,set_by,set_at,reason)"
                " VALUES (?,?,?,?,?,?)"
                " ON CONFLICT(key,effective_day) DO UPDATE SET"
                " value_paise=excluded.value_paise, set_by=excluded.set_by,"
                " set_at=excluded.set_at, reason=excluded.reason",
                (key, value_paise, eff_day, admin, at, reason))
            conn.execute("COMMIT")
            return {"set": True, "key": key, "value_paise": value_paise,
                    "previous_paise": cur_val, "effective_day": eff_day}
        except RL.LedgerError:
            raise
        except Exception:
            conn.execute("ROLLBACK")
            raise


def get_config(conn, *, now: Optional[datetime] = None) -> Dict:
    """Hard caps, amounts effective today, and scheduled future overrides."""
    at = RL._now_iso(now)
    day = RM.day_key(now)
    effective = RM.effective_amounts(conn, RL._parse_iso(at))
    scheduled = [dict(r) for r in conn.execute(
        "SELECT * FROM admin_config WHERE effective_day>?"
        " ORDER BY effective_day, key", (day,)).fetchall()]
    return {
        "as_of": at,
        "hard_caps_paise": _config_caps(),
        "effective_today_paise": {
            "commission_paise": effective["commission_paise"],
            **{"achievement:%d" % n: v
               for n, v in effective["achievements_paise"].items()},
        },
        "scheduled": scheduled,
    }


# ------------------------------------------------------------------ overview

def budget_status(conn, *, now: Optional[datetime] = None) -> Dict:
    """Month + day mint usage against the caps (admin overview)."""
    at = RL._now_iso(now)
    month = RM.month_key(now)
    day = RM.day_key(now)
    month_used = RM.month_usage_paise(conn, month)
    day_used = RM.day_usage_paise(conn, day)
    return {
        "as_of": at,
        "month": month,
        "month_used_paise": month_used,
        "month_cap_paise": RR.MONTHLY_BUDGET_PAISE,
        "month_remaining_paise": RR.MONTHLY_BUDGET_PAISE - month_used,
        "day": day,
        "day_used_paise": day_used,
        "day_cap_paise": RR.DAILY_MINT_CAP_PAISE,
        "day_remaining_paise": RR.DAILY_MINT_CAP_PAISE - day_used,
    }


def pending_summary(conn, *, now: Optional[datetime] = None) -> Dict:
    """Aggregate pending commissions + bonuses (admin overview)."""
    at = RL._now_iso(now)
    rows = conn.execute(
        "SELECT amount_paise, available_at FROM entries"
        " WHERE type IN ('referral_commission','milestone_bonus')").fetchall()
    pending_total = 0
    pending_count = 0
    for r in rows:
        if r["available_at"] is not None and at < r["available_at"]:
            pending_total += r["amount_paise"]
            pending_count += 1
    return {"pending_count": pending_count,
            "pending_paise": pending_total, "as_of": at}
