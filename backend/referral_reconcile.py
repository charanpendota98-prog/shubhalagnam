"""Step 10: reconciliation (plan v2.3 section 10).

Independent checks over the money DB, each reporting separately; a mismatch
(or a check that cannot even run) freezes ONLY the affected flow:

  captures_vs_orders            mint-side  - inbox events vs site orders
  eligible_vs_entitlements      mint-side  - consumed captures vs entitlement+commission pairs
  milestones_vs_paid_counts     mint-side  - live bonus rows vs count_qualifying thresholds
  ledger_rows                   mint-side  - per-row invariants (deadlines, links, triggers)
  derived_balances              mint-side  - balance fold vs an independent re-aggregation
  payout_rows_absent_while_off  payout-side - no payout rows may exist while payouts are OFF

A mint-side mismatch pauses reward MINTS via the admin kill switch
(admin='reconciliation'); the payout side is already off, so a payout-side
mismatch is recorded and audited without further action. Reconciliation NEVER
clears a freeze: an admin reviews and resumes via the kill switch (the freeze
doctrine: the engine re-arms, never auto-clears).

Row-level, not balance-only (Arena standing note): the refund-first
provisional reversal row (member NULL, payment not yet minted) is legitimate
state, never a mismatch.
"""
import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, List, Optional

import referral_ledger as RL
import referral_rules as RR
import referral_admin as RAdmin
from referral_webhook import CAPTURE_EVENTS, REFUND_EVENTS, CONSUMER_FLOW

SCHEMA = """
CREATE TABLE IF NOT EXISTS reconciliation_runs (
  run_id  TEXT NOT NULL,
  check_name TEXT NOT NULL,
  ok      INTEGER NOT NULL,
  detail  TEXT NOT NULL DEFAULT '{}',
  at      TEXT NOT NULL,
  PRIMARY KEY (run_id, check_name)
);
CREATE TRIGGER IF NOT EXISTS reconciliation_runs_no_update BEFORE UPDATE ON reconciliation_runs
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
CREATE TRIGGER IF NOT EXISTS reconciliation_runs_no_delete BEFORE DELETE ON reconciliation_runs
  BEGIN SELECT RAISE(ABORT, 'append_only'); END;
"""

MINT_SIDE = ("captures_vs_orders", "eligible_vs_entitlements",
             "milestones_vs_paid_counts", "ledger_rows", "derived_balances")
PAYOUT_SIDE = ("payout_rows_absent_while_off",)

_REQUIRED_TRIGGERS = {
    "entries_no_update", "entries_no_delete",
    "entitlements_no_update", "entitlements_no_delete",
    "webhook_inbox_no_update", "webhook_inbox_no_delete",
    "archived_no_update", "archived_no_delete",
}


def ensure_schema(conn) -> None:
    """Create the runs table (idempotent; rides the ledger connection)."""
    conn.executescript(SCHEMA)


def _iso(s) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(str(s))
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ checks

def _check_captures_vs_orders(conn, orders: Optional[List[Dict]]) -> Dict:
    """Inbox integrity + provider events vs the site's own order records."""
    mismatches = []
    captures = conn.execute(
        "SELECT * FROM webhook_inbox WHERE event_type IN (%s)" %
        ",".join("?" * len(CAPTURE_EVENTS)),
        tuple(sorted(CAPTURE_EVENTS))).fetchall()
    refunds = conn.execute(
        "SELECT * FROM webhook_inbox WHERE event_type IN (%s)" %
        ",".join("?" * len(REFUND_EVENTS)),
        tuple(sorted(REFUND_EVENTS))).fetchall()
    capture_pids = set()
    for row in captures:
        pid = str(row["payment_id"] or "").strip()
        if not pid:
            mismatches.append({"kind": "capture_missing_payment_id", "inbox_id": row["id"]})
            continue
        capture_pids.add(pid)
        try:
            json.loads(row["payload"])
        except (TypeError, ValueError):
            mismatches.append({"kind": "capture_payload_unparseable", "inbox_id": row["id"]})
    for row in refunds:
        pid = str(row["payment_id"] or "").strip()
        if pid and pid not in capture_pids:
            mismatches.append({"kind": "refund_without_capture", "payment_id": pid,
                               "inbox_id": row["id"]})
    if orders is not None:
        order_pids = set()
        for o in orders:
            for k in ("payment_id", "utr"):
                v = str(o.get(k) or "").strip()
                if v:
                    order_pids.add(v)
        for pid in sorted(capture_pids):
            if pid not in order_pids:
                mismatches.append({"kind": "capture_unknown_order", "payment_id": pid})
        for o in orders:
            # Only provider-paid orders must show a capture; manual/UTR
            # fulfilments carry no provider payment id and never will.
            pid = str(o.get("payment_id") or "").strip()
            if pid and str(o.get("status") or "") == "paid" and pid not in capture_pids:
                mismatches.append({"kind": "paid_order_without_capture", "payment_id": pid})
    return {"ok": not mismatches, "mismatches": mismatches[:50]}


def _check_eligible_vs_entitlements(conn, attribute_fn: Optional[Callable],
                                    now: Optional[datetime]) -> Dict:
    """Every consumed capture: attribution-eligible <=> entitlement+commission
    pair exists (they are written in ONE transaction, so a split pair is
    itself a mismatch). Unconsumed rows are pending, never mismatches."""
    if attribute_fn is None:
        return {"ok": False, "error": "attribute_fn not wired", "mismatches": []}
    mismatches = []
    row = conn.execute(
        "SELECT last_seq FROM consumer_state WHERE flow=?", (CONSUMER_FLOW,)).fetchone()
    cursor = int(row["last_seq"]) if row else 0
    consumed = conn.execute(
        "SELECT * FROM webhook_inbox WHERE event_type IN (%s) AND id <= ? ORDER BY id" %
        ",".join("?" * len(CAPTURE_EVENTS)),
        tuple(sorted(CAPTURE_EVENTS)) + (cursor,)).fetchall()
    for row in consumed:
        pid = str(row["payment_id"] or "").strip()
        ent = conn.execute("SELECT 1 FROM entitlements WHERE payment_id=?", (pid,)).fetchone()
        comm = conn.execute(
            "SELECT 1 FROM entries WHERE type='referral_commission' AND payment_id=?",
            (pid,)).fetchone()
        if bool(ent) != bool(comm):
            mismatches.append({"kind": "split_pair", "payment_id": pid,
                               "entitlement": bool(ent), "commission": bool(comm)})
            continue
        try:
            attr = attribute_fn({
                "provider": row["provider"], "event_id": row["event_id"],
                "payment_id": pid, "order_id": row["order_id"],
                "amount_paise": row["amount_paise"],
                "payload": json.loads(row["payload"]),
            })
        except Exception as exc:   # transient store trouble: the check errored
            return {"ok": False, "error": "attribute_fn raised: %s" % str(exc)[:120],
                    "mismatches": mismatches[:50]}
        if attr is not None and not ent:
            mismatches.append({"kind": "eligible_without_pair", "payment_id": pid})
        elif attr is None and ent:
            mismatches.append({"kind": "pair_without_eligibility", "payment_id": pid})
    # Global 1:1 both directions, independent of the consumed window.
    for row in conn.execute(
            "SELECT e.payment_id FROM entitlements e WHERE NOT EXISTS("
            " SELECT 1 FROM entries c WHERE c.type='referral_commission'"
            " AND c.payment_id=e.payment_id)").fetchall():
        mismatches.append({"kind": "entitlement_without_commission",
                           "payment_id": row["payment_id"]})
    for row in conn.execute(
            "SELECT c.payment_id FROM entries c WHERE c.type='referral_commission'"
            " AND NOT EXISTS(SELECT 1 FROM entitlements e WHERE e.payment_id=c.payment_id)").fetchall():
        mismatches.append({"kind": "commission_without_entitlement",
                           "payment_id": row["payment_id"]})
    return {"ok": not mismatches, "mismatches": mismatches[:50]}


def _check_milestones_vs_paid_counts(conn) -> Dict:
    """Live (not fully reversed) achievement rows per referrer == exactly the
    table thresholds <= the one count function (plan sections 4 + 10)."""
    mismatches = []
    referrers = sorted(
        {r[0] for r in conn.execute("SELECT DISTINCT referrer FROM entitlements")} |
        {r[0] for r in conn.execute(
            "SELECT DISTINCT member FROM entries WHERE type='milestone_bonus'")})
    for ref in referrers:
        expected = set(RR.achievements_expected(RL.count_qualifying(conn, ref)))
        live = set()
        for row in conn.execute(
                "SELECT DISTINCT achievement_n, generation FROM entries"
                " WHERE type='milestone_bonus' AND member=?", (ref,)).fetchall():
            if not RL._bonus_fully_reversed(conn, ref, row["achievement_n"], row["generation"]):
                live.add(row["achievement_n"])
        if live != expected:
            mismatches.append({"referrer": ref, "expected": sorted(expected),
                               "live": sorted(live)})
    return {"ok": not mismatches, "mismatches": mismatches[:50]}


def _check_ledger_rows(conn) -> Dict:
    """Per-row invariants + append-only armour. Rows, not balances."""
    mismatches = []
    for r in conn.execute(
            "SELECT * FROM entries WHERE type='referral_commission'").fetchall():
        settled, avail, hold = _iso(r["settled_at"]), _iso(r["available_at"]), _iso(r["holdback_at"])
        if r["amount_paise"] <= 0:
            mismatches.append({"kind": "commission_nonpositive", "key": r["key"]})
        if not str(r["payment_id"] or "").strip():
            mismatches.append({"kind": "commission_missing_payment", "key": r["key"]})
        if not settled or not avail or not hold \
                or avail != settled + timedelta(days=30) \
                or hold != avail + timedelta(days=30):
            mismatches.append({"kind": "commission_deadline_drift", "key": r["key"]})
    for r in conn.execute(
            "SELECT * FROM entries WHERE type='milestone_bonus'").fetchall():
        if r["achievement_n"] not in RR.ACHIEVEMENTS_PAISE:
            mismatches.append({"kind": "bonus_unknown_threshold", "key": r["key"]})
        if not r["generation"] or r["generation"] < 1:
            mismatches.append({"kind": "bonus_bad_generation", "key": r["key"]})
        if r["amount_paise"] <= 0:
            mismatches.append({"kind": "bonus_nonpositive", "key": r["key"]})
    capture_pids = {str(r[0]).strip() for r in conn.execute(
        "SELECT DISTINCT payment_id FROM webhook_inbox WHERE event_type IN (%s)" %
        ",".join("?" * len(CAPTURE_EVENTS)), tuple(sorted(CAPTURE_EVENTS))).fetchall()}
    for r in conn.execute("SELECT * FROM entries WHERE type='reversal'").fetchall():
        if r["amount_paise"] >= 0:
            mismatches.append({"kind": "reversal_not_negative", "key": r["key"]})
        pid = str(r["payment_id"] or "").strip()
        if not pid:
            mismatches.append({"kind": "reversal_missing_payment", "key": r["key"]})
        elif pid not in capture_pids:
            mismatches.append({"kind": "reversal_unknown_capture", "key": r["key"],
                               "payment_id": pid})
    triggers = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='trigger'").fetchall()}
    for t in sorted(_REQUIRED_TRIGGERS - triggers):
        mismatches.append({"kind": "append_only_trigger_missing", "trigger": t})
    return {"ok": not mismatches, "mismatches": mismatches[:50]}


def _expected_balance(conn, member: str, at: str) -> Dict:
    """Second implementation of the fold (reconciliation, not the fold itself):
    bucket credits by deadline, apply capped reversals most-liquid-first."""
    pending = available = holdback = 0
    for c in conn.execute(
            "SELECT amount_paise, available_at, holdback_at FROM entries"
            " WHERE member=? AND type IN ('referral_commission','milestone_bonus')"
            " ORDER BY id", (member,)).fetchall():
        amt = c["amount_paise"]
        if at >= c["holdback_at"]:
            available += amt
        elif at >= c["available_at"]:
            part80 = amt * (100 - RL.HOLDBACK_PERCENT) // 100
            available += part80
            holdback += amt - part80
        else:
            pending += amt
    for r in conn.execute(
            "SELECT amount_paise FROM entries WHERE member=?"
            " AND type IN ('payout_reserve','payout_success','payout_return','admin_adjust')",
            (member,)).fetchall():
        available += r["amount_paise"]
    comm = {r["payment_id"]: r["amount_paise"] for r in conn.execute(
        "SELECT payment_id, amount_paise FROM entries"
        " WHERE member=? AND type='referral_commission'", (member,)).fetchall()}
    applied: Dict[str, int] = {}
    total_rev = 0
    for r in conn.execute(
            "SELECT payment_id AS pid, -amount_paise AS mag FROM entries"
            " WHERE type='reversal' AND (member=? OR payment_id IN"
            "  (SELECT payment_id FROM entries WHERE member=? AND type='referral_commission'))"
            " ORDER BY id", (member, member)).fetchall():
        pid, mag = r["pid"], r["mag"]
        if pid is not None and pid in comm:
            mag = max(0, min(mag, comm[pid] - applied.get(pid, 0)))
            applied[pid] = applied.get(pid, 0) + mag
        total_rev += mag
    take = min(available, total_rev); available -= take; rem = total_rev - take
    take = min(holdback, rem); holdback -= take; rem -= take
    take = min(pending, rem); pending -= take; rem -= take
    if rem:
        available -= rem       # negative is intentional (recovery owed back)
    return {"pending_paise": pending, "available_paise": available,
            "holdback_paise": holdback}


def _check_derived_balances(conn, now: Optional[datetime]) -> Dict:
    """The production fold vs the independent re-aggregation, per member."""
    at = RL._now_iso(now)
    members = sorted({r[0] for r in conn.execute(
        "SELECT DISTINCT member FROM entries WHERE member IS NOT NULL").fetchall()})
    mismatches = []
    for m in members:
        got = RL.balance_paise(conn, m, now=now)
        exp = _expected_balance(conn, m, at)
        for k in ("pending_paise", "available_paise", "holdback_paise"):
            if got[k] != exp[k]:
                mismatches.append({"member": m, "bucket": k,
                                   "fold": got[k], "recomputed": exp[k]})
    return {"ok": not mismatches, "mismatches": mismatches[:50]}


def _check_payout_rows_absent_while_off(conn) -> Dict:
    """Payouts are OFF (gateway approval + owner go pending): no payout rows
    may exist at all. Step 12 replaces this with reserve-vs-provider checks."""
    n = conn.execute(
        "SELECT COUNT(*) FROM entries WHERE type IN"
        " ('payout_reserve','payout_success','payout_return')").fetchone()[0]
    mismatches = [{"kind": "payout_rows_while_off", "count": n}] if n else []
    return {"ok": not mismatches, "mismatches": mismatches}


# ------------------------------------------------------------------ runner

def run_reconciliation(conn, *, attribute_fn: Optional[Callable] = None,
                       orders: Optional[List[Dict]] = None,
                       now: Optional[datetime] = None) -> Dict:
    """Run every check, persist the run (append-only), freeze the affected
    flow on failure. Never clears an existing freeze."""
    ensure_schema(conn)
    at = RL._now_iso(now)
    run_id = "recon_%s_%s" % (datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S"),
                              uuid.uuid4().hex[:8])
    checks = {
        "captures_vs_orders": _check_captures_vs_orders(conn, orders),
        "eligible_vs_entitlements": _check_eligible_vs_entitlements(conn, attribute_fn, now),
        "milestones_vs_paid_counts": _check_milestones_vs_paid_counts(conn),
        "ledger_rows": _check_ledger_rows(conn),
        "derived_balances": _check_derived_balances(conn, now),
        "payout_rows_absent_while_off": _check_payout_rows_absent_while_off(conn),
    }
    with RL.writer(conn):
        try:
            for name, res in checks.items():
                conn.execute(
                    "INSERT INTO reconciliation_runs (run_id,check_name,ok,detail,at)"
                    " VALUES (?,?,?,?,?)",
                    (run_id, name, 1 if res["ok"] else 0,
                     json.dumps({k: v for k, v in res.items() if k != "ok"},
                                ensure_ascii=False), at))
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    froze = False
    if any(not checks[name]["ok"] for name in MINT_SIDE):
        RAdmin.set_rewards_kill(conn, killed=True, admin="reconciliation", now=now)
        froze = True
    return {"run_id": run_id, "at": at, "ok": all(c["ok"] for c in checks.values()),
            "froze_mints": froze, "checks": checks}


def latest_run(conn) -> Dict:
    """The most recent persisted run as {run_id, at, ok, checks}."""
    ensure_schema(conn)
    row = conn.execute(
        "SELECT run_id, at FROM reconciliation_runs ORDER BY at DESC, run_id DESC LIMIT 1"
    ).fetchone()
    if row is None:
        return {"run_id": None, "at": None, "ok": True, "checks": {}}
    checks = {}
    for r in conn.execute(
            "SELECT check_name, ok, detail FROM reconciliation_runs WHERE run_id=?",
            (row["run_id"],)).fetchall():
        detail = json.loads(r["detail"])
        checks[r["check_name"]] = {"ok": bool(r["ok"]), **detail}
    return {"run_id": row["run_id"], "at": row["at"],
            "ok": all(c["ok"] for c in checks.values()), "checks": checks}
