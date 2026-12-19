"""Published moderation service levels, the waiting clock, and the monthly summary.

Two rules decide everything in this module.

1. The published number is the number we can hit, not the number that sounds good.
   A missed published SLA is worse than a modest one, so the report window is
   generous (72 hours) and the appeal window is generous (7 days).

   TWO DIFFERENT CLOCKS LIVE HERE AND THEY ARE NOT THE SAME PROMISE. The
   acknowledgement is the rule's clock - IT Rules 2021 r.3(2)(a)(i) as amended by
   G.S.R. 120(E), in force 20 February 2026: acknowledge a complaint within
   twenty-four hours. The product meets it the moment a report is sent: the
   member is told it is registered and it appears in their own list. The 72-hour
   figure is not that clock - it is how long a person may take to read it, which
   is staffed by hand and must stay the number the queue can hit. Stating the
   acknowledgement as 24 therefore costs nothing operationally; stating the READ
   as 24 would be a promise nobody is rostered to keep.
2. Every number in the monthly summary is counted from stored rows. Nothing here
   accepts a figure from a caller, and nothing is typed by hand.

The clock is the same arithmetic everywhere it appears - the member's own appeal
view, the staff appeal queue and the summary - so a member and a reviewer never
see two different answers about the same wait.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

# Published service levels. Conservative on purpose: see the module docstring.
# The acknowledgement is met by the product at submission; the read window is
# staffed. Only the second one can be missed by a person, so only the second one
# is set by what the queue can actually do.
REPORT_ACK_HOURS = 24          # IT Rules r.3(2)(a)(i): acknowledge within 24 hours
REPORT_FIRST_RESPONSE_HOURS = 72   # a person reads it; staffed, not automated
APPEAL_DECISION_DAYS = 7

SLA_EN = ("We acknowledge every report within %d hours and a person reads it within %d hours. "
          "Every appeal gets a decision within %d days."
          % (REPORT_ACK_HOURS, REPORT_FIRST_RESPONSE_HOURS, APPEAL_DECISION_DAYS))
SLA_TE = ("ప్రతి ఫిర్యాదు అందినట్టు %d గంటల్లో తెలియజేస్తాం, %d గంటల్లో మనిషి చదువుతారు. "
          "ప్రతి అప్పీల్‌పై %d రోజుల్లో నిర్ణయం తెలుస్తుంది."
          % (REPORT_ACK_HOURS, REPORT_FIRST_RESPONSE_HOURS, APPEAL_DECISION_DAYS))

NEXT_STEP_EN = ("A person reads it, not a bot. If it is past the %d-day window you can "
                "write to support and quote the appeal id." % APPEAL_DECISION_DAYS)
NEXT_STEP_TE = ("దీన్ని మనిషి చదువుతారు, బాట్ కాదు. %d రోజుల గడువు దాటితే అప్పీల్ ఐడీతో "
                "సపోర్ట్‌కు రాయండి." % APPEAL_DECISION_DAYS)


def sla() -> Dict[str, Any]:
    """The published numbers, in both languages, from one place."""
    return {
        "report_ack_hours": REPORT_ACK_HOURS,
        "report_first_response_hours": REPORT_FIRST_RESPONSE_HOURS,
        "appeal_decision_days": APPEAL_DECISION_DAYS,
        "message_en": SLA_EN,
        "message_telugu": SLA_TE,
        "appeal_next_step_en": NEXT_STEP_EN,
        "appeal_next_step_telugu": NEXT_STEP_TE,
    }


def _parse(value: Any) -> Optional[datetime]:
    """Accept the ISO strings the app writes, with or without a timezone."""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(tz=None).replace(tzinfo=None)
    return parsed


def parse(value: Any) -> Optional[datetime]:
    """Public form of the ISO reader, for callers that need the same parsing."""
    return _parse(value)


def wait_clock(since: Any, *, limit_hours: Optional[int] = None,
               now: Optional[datetime] = None) -> Dict[str, Any]:
    """How long something has waited, and whether that is past its window.

    Returns an empty clock rather than a guess when the timestamp is unusable:
    "unknown" is honest, a made-up number is not.
    """
    started = _parse(since)
    if started is None:
        return {"known": False, "hours": None, "overdue": False,
                "text_en": "waiting time unknown", "text_te": "వేచి ఉన్న సమయం తెలియదు",
                "due_at": "", "hours_left": None}
    current = now or datetime.utcnow()
    delta = current - started
    hours = max(0.0, delta.total_seconds() / 3600.0)
    days, rest_hours = int(hours // 24), int(round(hours % 24))
    if days:
        text_en = "waiting %d day%s %d hour%s" % (days, "" if days == 1 else "s",
                                                  rest_hours, "" if rest_hours == 1 else "s")
        text_te = "%d రోజుల %d గంటలుగా వేచి ఉంది" % (days, rest_hours)
    else:
        text_en = "waiting %d hour%s" % (rest_hours, "" if rest_hours == 1 else "s")
        text_te = "%d గంటలుగా వేచి ఉంది" % rest_hours
    due_at, hours_left, overdue = "", None, False
    if limit_hours:
        deadline = started + timedelta(hours=limit_hours)
        due_at = deadline.isoformat(timespec="seconds")
        hours_left = round((deadline - current).total_seconds() / 3600.0, 1)
        overdue = hours_left < 0
    return {"known": True, "hours": round(hours, 1), "days": days, "overdue": overdue,
            "text_en": text_en, "text_te": text_te, "due_at": due_at, "hours_left": hours_left}


def _month_bounds(month: str) -> tuple:
    """First and last instant of a YYYY-MM month; the current month when blank."""
    now = datetime.utcnow()
    text = str(month or "").strip()
    if text:
        try:
            start = datetime.strptime(text, "%Y-%m")
        except ValueError:
            start = datetime(now.year, now.month, 1)
    else:
        start = datetime(now.year, now.month, 1)
    end = datetime(start.year + (start.month // 12), (start.month % 12) + 1, 1)
    return start, end


def _median(values: List[float]) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return round(ordered[middle], 1)
    return round((ordered[middle - 1] + ordered[middle]) / 2.0, 1)


def monthly_summary(reports: Optional[List[Dict]] = None, appeals: Optional[List[Dict]] = None,
                    month: str = "", now: Optional[datetime] = None) -> Dict[str, Any]:
    """Counts for one month, computed from the stored rows and nothing else."""
    reports = [r for r in (reports or []) if isinstance(r, dict)]
    appeals = [r for r in (appeals or []) if isinstance(r, dict)]
    start, end = _month_bounds(month)
    current = now or datetime.utcnow()

    def in_month(row: Dict, *keys: str) -> bool:
        for key in keys:
            stamp = _parse(row.get(key))
            if stamp is not None:
                return start <= stamp < end
        return False

    received = [r for r in reports if in_month(r, "at", "created_at")]
    resolved = [r for r in reports if in_month(r, "resolved_at")]
    by_action: Dict[str, int] = {}
    response_hours: List[float] = []
    within = 0
    for row in resolved:
        action = str(row.get("action") or "unknown")
        by_action[action] = by_action.get(action, 0) + 1
        opened, closed = _parse(row.get("at") or row.get("created_at")), _parse(row.get("resolved_at"))
        if opened and closed and closed >= opened:
            hours = (closed - opened).total_seconds() / 3600.0
            response_hours.append(hours)
            if hours <= REPORT_FIRST_RESPONSE_HOURS:
                within += 1

    open_reports = [r for r in reports if str(r.get("status") or "open") == "open"]
    open_ages = [w["hours"] for w in (wait_clock(r.get("at") or r.get("created_at"), now=current)
                                      for r in open_reports) if w.get("hours") is not None]
    overdue_reports = sum(1 for r in open_reports
                          if wait_clock(r.get("at") or r.get("created_at"),
                                        limit_hours=REPORT_FIRST_RESPONSE_HOURS, now=current)["overdue"])

    appeals_in = [a for a in appeals if in_month(a, "created_at")]
    appeals_decided = [a for a in appeals if in_month(a, "resolved_at")]
    outcomes: Dict[str, int] = {}
    appeal_waits: List[float] = []
    for row in appeals_decided:
        outcome = str(row.get("resolution") or row.get("outcome") or "unknown").lower() or "unknown"
        outcomes[outcome] = outcomes.get(outcome, 0) + 1
        opened, closed = _parse(row.get("created_at")), _parse(row.get("resolved_at"))
        if opened and closed and closed >= opened:
            appeal_waits.append((closed - opened).total_seconds() / 86400.0)
    open_appeals = [a for a in appeals if str(a.get("status") or "open") == "open"]
    appeal_ages = [w["hours"] for w in (wait_clock(a.get("created_at"), now=current) for a in open_appeals)
                   if w.get("hours") is not None]
    overdue_appeals = sum(1 for a in open_appeals
                          if wait_clock(a.get("created_at"), limit_hours=APPEAL_DECISION_DAYS * 24,
                                        now=current)["overdue"])

    return {
        "month": start.strftime("%Y-%m"),
        "generated_at": current.isoformat(timespec="seconds"),
        "sla": sla(),
        "reports": {
            "received": len(received),
            "resolved": len(resolved),
            "by_action": by_action,
            "median_first_response_hours": _median(response_hours),
            "within_sla": within,
            "within_sla_percent": (round(100.0 * within / len(resolved), 1) if resolved else None),
            "open_backlog": len(open_reports),
            "open_overdue": overdue_reports,
            "oldest_open_hours": (round(max(open_ages), 1) if open_ages else None),
        },
        "appeals": {
            "received": len(appeals_in),
            "decided": len(appeals_decided),
            "by_outcome": outcomes,
            "average_wait_days": (round(sum(appeal_waits) / len(appeal_waits), 1) if appeal_waits else None),
            "open_backlog": len(open_appeals),
            "open_overdue": overdue_appeals,
            "oldest_open_hours": (round(max(appeal_ages), 1) if appeal_ages else None),
        },
    }
