"""Live-store binding for the referral webhook pipeline (plan v2.3, step 7a).

Wires the signature-verified webhook inbox (referral_webhook) and the
eligibility + hard fraud gate (referral_attribute) to the live file-backed
stores: paypro orders, the main user list, the referral payout queue, and
the append-only referral ledger. The /api/pay/webhook route calls
wire_webhook() AFTER fulfillment; referral accounting never blocks or
breaks fulfillment - every failure is contained, reported, and retried on
the next event (the inbox cursor holds).

Inert until checkout is configured: receive_razorpay verifies against
RAZORPAY_WEBHOOK_SECRET, so with no secret set nothing enters the inbox.
Payouts stay OFF regardless (referral.payouts_enabled()); this step only
mints ledger entitlements. Amounts are integer paise where money appears.
"""
from __future__ import annotations

import os
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Optional

import referral_attribute as RA
import referral_ledger as RL
import referral_webhook as RW
from referral import find_referrer

STAFF_PHONES_ENV = "MANA_VIVAHA_STAFF_PHONES"


class LiveStore:
    """AttributionStore over the live stores.

    Reads only; minting happens in the ledger consumer. Missing data never
    convicts and a store never guesses: an inconsistency raises, the
    consumer treats it as transient, and the cursor holds for a retry.
    """

    def __init__(self, users: List[Dict], orders: List[Dict],
                 payouts: List[Dict], ledger_path: Optional[str] = None):
        self._users = users
        self._orders = orders
        self._payouts = payouts
        self._ledger_path = ledger_path

    @staticmethod
    def _paise(rupees) -> int:
        # Exact decimal conversion at this one seam (never binary float: a
        # boundary amount must not change eligibility). An unparseable
        # legacy amount maps to 0 - the gate blocks it as amount_too_small,
        # so missing data never convicts and the queue is never poisoned.
        try:
            return int(Decimal(str(rupees if rupees not in (None, "") else 0)) * 100)
        except (InvalidOperation, ValueError, OverflowError):
            return 0

    def order_for_payment(self, payment_id: str) -> Optional[Dict]:
        pid = str(payment_id or "").strip()
        if not pid:
            return None
        for po in self._orders:
            if pid not in (str(po.get("payment_id") or ""), str(po.get("utr") or "")):
                continue
            return {
                "status": po.get("status"),
                "purpose": po.get("purpose"),
                "plan_code": po.get("ref"),
                "final_amount_paise": self._paise(po.get("final_amount")),
                "member": po.get("tsap_id"),
                "discounted": bool(po.get("discount") or po.get("offer_code")),
                "reward_funded": bool(po.get("reward_funded")),
            }
        return None

    def member(self, member_id: str) -> Optional[Dict]:
        mid = str(member_id or "").strip()
        if not mid:
            return None
        for u in self._users:
            if mid in (str(u.get("tsap_id") or ""), str(u.get("partner_id") or "")):
                # The raw record: the gate reads phone/email/dob/age/status/
                # phone_verified/referred_by/referral_code/device_hash as-is.
                return u
        return None

    def member_by_referral_code(self, code: str) -> Optional[Dict]:
        # Code / alias / tsap_id / phone resolution matches registration-time
        # attachment semantics exactly (one resolver for both).
        return find_referrer(code, self._users)

    def payout_destinations(self, member_id: str) -> List[str]:
        mid = str(member_id or "").strip()
        out: List[str] = []
        if not mid:
            return out
        for p in self._payouts:
            if mid not in (str(p.get("tsap_id") or ""), str(p.get("partner_id") or "")):
                continue
            upi = str(p.get("upi_id") or "").strip()
            if upi:
                out.append(upi)
            account = str((p.get("bank") or {}).get("account_no") or "").strip()
            if account:
                out.append(account)
        return out

    def has_prior_commission(self, referred_id: str) -> bool:
        rid = str(referred_id or "").strip()
        if not rid:
            return False
        conn = RL.connect(self._ledger_path)
        try:
            row = conn.execute(
                "SELECT 1 FROM entitlements WHERE referred=? LIMIT 1", (rid,)).fetchone()
            return row is not None
        finally:
            conn.close()

    def ban_matches(self, *, members=(), phones=(), devices=(),
                    instruments=(), destinations=()):
        """Active cluster bans touching any of these identifiers (step 9).
        Read failures PROPAGATE (transient retry), never a 'not banned'
        guess."""
        import referral_admin as RAdmin
        conn = RL.connect(self._ledger_path)
        try:
            return RAdmin.ban_matches(
                conn, members=members, phones=phones, devices=devices,
                instruments=instruments, destinations=destinations)
        finally:
            conn.close()

    def is_test_or_staff_phone(self, phone) -> bool:
        n = RA.norm_phone(phone)
        if not n:
            return False
        extra = os.environ.get(STAFF_PHONES_ENV, "")
        return n in {RA.norm_phone(p) for p in extra.split(",") if p.strip()}


def wire_webhook(raw_body: bytes, signature: str, event_id: str, *,
                 users: List[Dict], orders: List[Dict], payouts: List[Dict],
                 ledger_path: Optional[str] = None, now=None) -> Dict:
    """Enqueue + drain the referral pipeline for one webhook delivery.

    Never raises: referral accounting must not affect fulfillment. A
    contained failure returns ok=False with the stage; the enqueued event
    stays pending and the next delivery's consume retries it.

    The rewards kill switch stays the live guard (v2.3 step 7b, plan owner
    call): with MANA_VIVAHA_REFERRAL_REWARDS_ENABLED off the delivery is
    still enqueued (nothing lost) but the drain is skipped, so nothing
    mints until the flag is on AND the signature verifies. Clawbacks are
    never flag-gated: refund reversals still post while the switch is off.
    """
    try:
        conn = RL.connect(ledger_path)
    except Exception as exc:
        return {"ok": False, "stage": "connect", "error": str(exc)[:120]}
    try:
        received = RW.receive_razorpay(conn, raw_body=raw_body, signature=signature,
                                       event_id=str(event_id or ""), now=now)
        if not received.get("accepted") or received.get("ignored"):
            return {"ok": True, "received": received, "consumed": None}
        import referral as _R
        import referral_admin as RAdmin
        try:
            killed = RAdmin.rewards_killed(conn)
        except Exception:
            killed = True   # fail closed: mints pause, reversals still post
        if not _R.rewards_enabled() or killed:
            reversals = RW.post_pending_reversals(conn, now=now)
            return {"ok": True, "received": received, "consumed": None,
                    "drained": "killed_admin" if (_R.rewards_enabled() and killed)
                    else "rewards_disabled",
                    "reversals": reversals}
        store = LiveStore(users, orders, payouts, ledger_path=ledger_path)
        consumed = RW.consume_pending(
            conn, attribute_fn=RA.make_attribute_fn(store, now=now), now=now)
        return {"ok": True, "received": received, "consumed": consumed}
    except Exception as exc:
        return {"ok": False, "stage": "consume", "error": str(exc)[:120]}
    finally:
        conn.close()
