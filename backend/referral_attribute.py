"""Eligibility + hard fraud gate for referral mints (plan v2.3, build step 6).

This is the production attribute_fn seam for the webhook consumer
(referral_webhook.consume_pending): given a signature-verified capture
event, decide whether the payment is an eligible qualifying referral sale,
and if so who the referrer and referred members are. Every plan-section-6
rule is a HARD gate: a blocked payment earns nothing and counts nowhere.
Soft "flag but still credit" is gone (the legacy soft flags in referral.py
are removed in the same PR).

BLOCK reasons (no commission, no count):
  not_a_qualifying_payment   unknown payment / unpaid order / wrong purpose
  ineligible_plan            not a consumer S_99/S_199/S_299/S_499 plan
  amount_too_small           final amount below the Rs.99 qualifying floor
  discounted_purchase        reward-funded or discounted orders never count
  not_referred               payer has no referred_by attachment
  self_referral              referred_by resolves to the payer themself
  referrer_not_found         attachment points at no live member
  test_phone                 test/staff phone on either side
  referred_not_verified      referred profile is not phone-verified
  referred_underage          referred profile is not 18+ (fail closed)
  referred_inactive          referred profile deleted/inactive/banned
  same_phone                 payer phone == referrer phone
  same_email_root            payer email root == referrer email root
  same_device                payer device hash == referrer device hash
  payer_matches_destination  payer VPA/card fingerprint == a referrer
                             payout destination (fuzzy-normalized)
  banned_cluster             any identifier in the payment cluster
                             (referrer/referred member id, phone, device
                             hash, referrer payout destination, payer
                             instrument) has an active admin ban (step 9);
                             bans follow identifiers to new accounts
  repeat_commission          referred member already earned a referral
                             commission (ONE_COMMISSION_PER_REFERRED_MEMBER)

Missing data never convicts: a member without a device hash or a payment
without an instrument fingerprint cannot match on that axis. Store
failures PROPAGATE (the consumer treats them as transient and retries);
only eligibility outcomes become decisions.

Nothing here is wired to live stores yet; the consumer binding is the
cutover step (7+). Amounts are integer paise where money appears.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from typing import Dict, List, Optional, Protocol, Tuple

QUALIFYING_PLAN_CODES = frozenset({"S_99", "S_199", "S_299", "S_499"})
MIN_QUALIFYING_AMOUNT_PAISE = 9900          # Rs.99 (plan section 4 floor)
PLAN_LIST_PRICE_PAISE = {"S_99": 9900, "S_199": 19900, "S_299": 29900, "S_499": 49900}

# Order statuses where payment fulfillment can still land (paypro.py:
# created -> paid/expired; claimed is the manual-UTR review state).
# Anything else non-paid is terminal.
ORDER_PENDING_STATUSES = frozenset({"created", "claimed"})

TEST_PHONE_PREFIXES = ("000", "111")        # legacy test ranges; staff list comes from the store

BLOCK_REASONS = (
    "not_a_qualifying_payment", "ineligible_plan", "amount_too_small",
    "discounted_purchase", "not_referred", "self_referral",
    "referrer_not_found", "test_phone", "referred_not_verified",
    "referred_underage", "referred_inactive", "same_phone",
    "same_email_root", "same_device", "payer_matches_destination",
    "banned_cluster", "repeat_commission",
)


class AttributionStore(Protocol):
    """Read-only seam over the live stores. Implementations must raise on
    transient failure (the consumer retries), never return a guess."""

    def order_for_payment(self, payment_id: str) -> Optional[Dict]:
        """The order owning this provider payment id, of ANY status, or
        None. Keys: member (tsap id), plan_code, purpose,
        final_amount_paise, status, reward_funded (bool), discounted
        (bool). An existing-but-unpaid order is a TRANSIENT state (the
        checkout verify path marks it paid), never a skip reason."""
        ...

    def member(self, member_id: str) -> Optional[Dict]:
        """Member by tsap id: phone, email, dob (YYYY-MM-DD), age,
        phone_verified, deleted/status, referred_by, referral_code,
        device_hash. None when unknown."""
        ...

    def member_by_referral_code(self, code: str) -> Optional[Dict]:
        """The member owning a referral code (the referrer), or None."""
        ...

    def payout_destinations(self, member_id: str) -> List[str]:
        """The referrer's known payout destinations (VPAs / bank
        fingerprints), normalized lowercase. Empty when none."""
        ...

    def has_prior_commission(self, referred_id: str) -> bool:
        """True when this referred member already earned a referral
        commission. referral_rules.ONE_COMMISSION_PER_REFERRED_MEMBER:
        a paid referral is a member's FIRST qualifying plan payment, so a
        second qualifying purchase by the same member mints nothing."""
        ...

    def ban_matches(self, *, members=(), phones=(), devices=(),
                    instruments=(), destinations=()) -> List[Dict]:
        """Active cluster bans touching any of these identifiers (step 9).
        Empty list means not banned; a store failure RAISES (the consumer
        retries), it never guesses 'not banned'."""
        ...

    def is_test_or_staff_phone(self, phone: str) -> bool:
        """True for test ranges and staff phones."""
        ...


# ------------------------------------------------------------------ normalizers

def norm_phone(phone) -> str:
    """Digits only, last 10 (country-code tolerant). Unicode decimal
    digits (e.g. full-width U+FF10-FF19) are folded to their ASCII value
    first: Python's default \D treats them as digits but leaves them
    unconverted, so two spellings of one real number would fail to match
    and bypass the same_phone / test_phone gates (Arena PR #268 round 1).
    """
    digits = "".join(str(unicodedata.decimal(ch))
                     for ch in str(phone or "") if ch.isdecimal())
    return digits[-10:] if len(digits) >= 10 else digits


def norm_email_root(email) -> str:
    """Lowercased local-part root: plus-tag stripped; dots stripped for
    Gmail (gmail/googlemail dot-insensitivity), kept otherwise."""
    e = str(email or "").strip().lower()
    if "@" not in e:
        return e
    local, domain = e.split("@", 1)
    local = local.split("+", 1)[0]
    if domain in ("gmail.com", "googlemail.com"):
        local = local.replace(".", "")
        domain = "gmail.com"   # googlemail is the same mailbox
    return "%s@%s" % (local, domain)


def norm_instrument(value) -> str:
    """VPA / card fingerprint normalized for comparison."""
    return re.sub(r"\s+", "", str(value or "")).lower()


def payer_instrument(payload: Dict) -> Optional[str]:
    """The payer's instrument fingerprint from a Razorpay payment entity:
    UPI VPA, else card id, else None (unknown cannot match)."""
    try:
        entity = payload["payload"]["payment"]["entity"]
    except (KeyError, TypeError):
        return None
    method = str(entity.get("method") or "")
    if method == "upi":
        vpa = norm_instrument(entity.get("vpa"))
        return ("upi:" + vpa) if vpa else None
    if method == "card":
        card_id = norm_instrument(entity.get("card_id"))
        return ("card:" + card_id) if card_id else None
    return None


def _age_at(dob: str, at: datetime) -> Optional[int]:
    """Whole years at ``at``; None when the DOB is missing/unparseable."""
    try:
        born = datetime.strptime(str(dob or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        return None
    today = at.date()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def _captured_at(payload: Dict, fallback: datetime) -> datetime:
    try:
        ts = int(payload["payload"]["payment"]["entity"]["captured_at"])
        return datetime.fromtimestamp(ts, tz=timezone.utc)
    except (KeyError, TypeError, ValueError, OSError, OverflowError):
        return fallback


# ------------------------------------------------------------------ decision core

def evaluate(event: Dict, store: AttributionStore,
             now: Optional[datetime] = None) -> Tuple[Optional[Dict], str]:
    """Decide one capture event. Returns (attribution, "ok") or
    (None, reason). Store exceptions propagate (transient retry)."""
    at = now or datetime.now(tz=timezone.utc)
    if at.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    payment_id = str(event.get("payment_id") or "").strip()
    payload = event.get("payload") or {}
    if not payment_id:
        return None, "not_a_qualifying_payment"

    order = store.order_for_payment(payment_id)
    if order is None:
        return None, "not_a_qualifying_payment"
    if str(order.get("status") or "") != "paid":
        if str(order.get("status") or "") in ORDER_PENDING_STATUSES:
            # Transient (Arena #293 R4): the capture beat the fulfillment.
            # The consumer HOLDS the cursor on this reason; recording a
            # skip would hide a lost mint once the order turns paid.
            return None, "order_not_paid"
        # Terminal non-paid (expired/refunded/...): definitive.
        return None, "not_a_qualifying_payment"
    plan_code = str(order.get("plan_code") or "").strip().upper()
    if str(order.get("purpose") or "") != "credits" or plan_code not in QUALIFYING_PLAN_CODES:
        return None, "ineligible_plan"
    final_amount = int(order.get("final_amount_paise") or 0)
    if final_amount < MIN_QUALIFYING_AMOUNT_PAISE:
        return None, "amount_too_small"
    if order.get("reward_funded") or order.get("discounted"):
        return None, "discounted_purchase"

    referred = store.member(str(order.get("member") or ""))
    if not referred:
        return None, "not_a_qualifying_payment"
    code = str(referred.get("referred_by") or "").strip()
    if not code:
        return None, "not_referred"
    own_code = str(referred.get("referral_code") or "").strip()
    if own_code and code.upper() == own_code.upper():
        return None, "self_referral"

    referrer = store.member_by_referral_code(code)
    if not referrer:
        return None, "referrer_not_found"
    if str(referrer.get("tsap_id") or "") == str(referred.get("tsap_id") or ""):
        return None, "self_referral"

    if store.is_test_or_staff_phone(referred.get("phone")) or \
            store.is_test_or_staff_phone(referrer.get("phone")) or \
            norm_phone(referred.get("phone")).startswith(TEST_PHONE_PREFIXES) or \
            norm_phone(referrer.get("phone")).startswith(TEST_PHONE_PREFIXES):
        return None, "test_phone"

    if not referred.get("phone_verified"):
        return None, "referred_not_verified"
    age = _age_at(referred.get("dob"), at)
    if age is None:
        raw_age = referred.get("age")
        age = raw_age if isinstance(raw_age, int) and not isinstance(raw_age, bool) else None
    if age is None or age < 18:
        return None, "referred_underage"
    status = str(referred.get("status") or "").lower()
    if referred.get("deleted") or referred.get("is_deleted") or \
            status in ("deleted", "inactive", "banned") or referred.get("active") is False:
        return None, "referred_inactive"

    if norm_phone(referred.get("phone")) and \
            norm_phone(referred.get("phone")) == norm_phone(referrer.get("phone")):
        return None, "same_phone"
    ref_email = norm_email_root(referred.get("email"))
    if ref_email and ref_email == norm_email_root(referrer.get("email")):
        return None, "same_email_root"
    dev = str(referred.get("device_hash") or "").strip()
    if dev and dev == str(referrer.get("device_hash") or "").strip():
        return None, "same_device"

    instrument = payer_instrument(payload)
    destinations_list = store.payout_destinations(str(referrer.get("tsap_id") or ""))
    if instrument:
        destinations = {norm_instrument(d) for d in destinations_list}
        kind, _, value = instrument.partition(":")
        prefixed = {"upi:" + d for d in destinations} | {"card:" + d for d in destinations}
        if instrument in prefixed or value in destinations:
            return None, "payer_matches_destination"

    # Step 9: an active admin ban on ANY identifier in this payment's
    # cluster blocks the mint (plan section 6: bans follow phone, payout
    # instrument and payer instrument to new accounts). Evaluated on every
    # drain attempt, so a ban landing while an event is held by the budget
    # still blocks before the mint.
    if store.ban_matches(
            members=[str(referrer.get("tsap_id") or ""),
                     str(referred.get("tsap_id") or "")],
            phones=[referrer.get("phone"), referred.get("phone")],
            devices=[referrer.get("device_hash"), referred.get("device_hash")],
            instruments=[instrument] if instrument else [],
            destinations=destinations_list):
        return None, "banned_cluster"

    if store.has_prior_commission(str(referred.get("tsap_id") or "")):
        return None, "repeat_commission"

    return {
        "referrer": str(referrer["tsap_id"]),
        "referred": str(referred["tsap_id"]),
        "settled_at": _captured_at(payload, at).isoformat(timespec="seconds"),
    }, "ok"


def make_attribute_fn(store: AttributionStore,
                      now: Optional[datetime] = None):
    """The consumer seam: evaluate()'s (attr, reason) pair, reason preserved
    (Arena #293 R3: the consumer persists designed-skip reasons, and
    reconciliation reads them). Eligibility outcomes have attr None (skip,
    cursor advances); store exceptions propagate (transient, cursor holds) -
    exactly the contract consume_pending expects."""
    def attribute_fn(event: Dict):
        return evaluate(event, store, now=now)
    return attribute_fn
