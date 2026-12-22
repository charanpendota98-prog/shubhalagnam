"""A record of every photo attempt and what happened to it, so a refusal can be counted.

Until this existed, a refusal left no trace anywhere. Nobody could say how many members
had been turned away, for which reason, or whether a rule was refusing the photographs
the site actually wants. The FLAT false refusal - a sharp portrait against a plain wall
refused as blank - survived a month of a photo-quality lane because the only evidence of
it was a member's word.

Refusals alone are a numerator with no denominator. "412 refusals this week" cannot say
whether that is a bad week or a week with twice the signups, so an ACCEPTED photo is
recorded too, with the same restraint: it is the denominator, and without it nothing
added later can be turned into a rate.

Three stores, on purpose:

  photo_reject_log.jsonl        every attempt, one line, capped at 8 MB. The detail.
  photo_reject_log_daily.jsonl  one row per day: attempts, refusals, top reasons, kept
                                for eight weeks. Numbers only, no member identifiers, so
                                it survives the cap and it is the thing a rate is read from.

What is recorded: the outcome, the reason code when refused, the numeric checks that
produced it, the surface the upload came from, a truncated SHA-256 of the upload so
repeat attempts can be counted, and the member id when the caller already has one.
What is NOT recorded: the image bytes, the filename (a filename carries a person's
name), a phone number, or an email. The log has to be safe for anyone who can read the
staff queue, and it has to be useless to anyone who gets a copy of it.

Every function here is best-effort. A refusal must never become a 500 because a disk
was full, so failures are swallowed after one line to stderr.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

MAX_BYTES = 8 * 1024 * 1024  # the detail file stops growing here; the daily rollup survives it
KEEP_DAYS = 56               # eight weeks of daily rows
DEFAULT_PATH = Path(__file__).with_name("photo_reject_log.jsonl")

# The numeric checks worth keeping. Everything here is a measurement, never text from
# the upload, so nothing a member typed can reach the log through a check name.
_KEPT_CHECKS = (
    "bytes", "format", "w", "h", "kb", "brightness", "contrast_std",
    "subject_contrast_std", "glare_pct", "frame_top", "frame_bottom", "center",
    "blur_score", "jpeg_density", "reject_cause", "subject_brightness",
    "frame_brightness", "subject_glare_pct", "face_frac", "face_sharp", "blur_review",
    "edge_width_px", "edge_width_edges", "edge_width_state", "focus_decision",
    "measure_w", "measure_h",
)

FIELDS = ("ts", "outcome", "reason", "surface", "stage", "member", "photo", "checks")


def log_path(path=None) -> Path:
    if path is not None:
        return Path(path)
    override = os.environ.get("PHOTO_REJECT_LOG")
    return Path(override) if override else DEFAULT_PATH


def daily_path(path=None) -> Path:
    target = log_path(path)
    return target.with_name(target.stem + "_daily" + target.suffix)


def _digest(photo_bytes) -> str | None:
    if not photo_bytes:
        return None
    try:
        return hashlib.sha256(bytes(photo_bytes)).hexdigest()[:16]
    except Exception:
        return None


def record(reason: str | None = None, checks: dict | None = None, *, surface: str = "unknown",
           stage: str | None = None, member_id: str | None = None, photo_bytes=None,
           outcome: str | None = None, path=None) -> dict | None:
    """Append one attempt. Returns the record written, or None if it could not be.

    `outcome` is "accepted" or "refused". When it is not given it is inferred from the
    reason: "OK" is accepted, anything else is refused, which keeps the older call
    shape working without letting a caller accidentally record a refusal as a pass.
    """
    checks = checks or {}
    reason = str(reason or "OK")
    if outcome is None:
        outcome = "accepted" if reason == "OK" else "refused"
    outcome = "accepted" if outcome == "accepted" else "refused"
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "outcome": outcome,
        "reason": None if outcome == "accepted" else reason,
        "surface": str(surface or "unknown"),
        "stage": str(stage) if stage else None,
        "member": str(member_id) if member_id else None,
        "photo": _digest(photo_bytes),
        "checks": {k: checks[k] for k in _KEPT_CHECKS if k in checks},
    }
    target = log_path(path)
    try:
        if not (target.exists() and target.stat().st_size >= MAX_BYTES):
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    except Exception as exc:  # never let a refusal turn into a server error
        print("photo_reject_log: could not write %s: %s" % (target, exc), file=sys.stderr)
        return None
    _roll_up(entry, path)
    return entry


def _roll_up(entry: dict, path=None) -> None:
    """Keep one row per day beside the detail file, so a rate survives the cap."""
    target = daily_path(path)
    day = entry["ts"][:10]
    try:
        rows = _read_rows(target)
        row = next((r for r in rows if r.get("date") == day), None)
        if row is None:
            row = {"date": day, "attempts": 0, "accepted": 0, "refused": 0, "reasons": {}}
            rows.append(row)
        row["attempts"] += 1
        if entry["outcome"] == "accepted":
            row["accepted"] += 1
        else:
            row["refused"] += 1
            reason = entry["reason"] or "UNKNOWN"
            row["reasons"][reason] = row["reasons"].get(reason, 0) + 1
        rows = sorted(rows, key=lambda r: r.get("date", ""))[-KEEP_DAYS:]
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(target.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8") as handle:
            for item in rows:
                handle.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n")
        os.replace(tmp, target)
    except Exception as exc:
        print("photo_reject_log: could not roll up %s: %s" % (target, exc), file=sys.stderr)


def _read_rows(target: Path) -> list[dict]:
    rows = []
    if not target.exists():
        return rows
    with open(target, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
    return rows


def read(path=None) -> list[dict]:
    try:
        return _read_rows(log_path(path))
    except Exception as exc:
        print("photo_reject_log: could not read %s: %s" % (log_path(path), exc), file=sys.stderr)
        return []


def daily(path=None) -> list[dict]:
    try:
        return _read_rows(daily_path(path))
    except Exception as exc:
        print("photo_reject_log: could not read %s: %s" % (daily_path(path), exc), file=sys.stderr)
        return []


def summary(path=None) -> dict:
    """What the record can answer, and what it cannot.

    It can answer: how many attempts, how many were refused, the refusal rate, the
    reasons in order, and how many distinct members were refused. It cannot answer
    anything about photos the record never saw - the file starts the day this shipped,
    so a defect that was already refusing members before it landed has no history here
    and no number can be recovered for it. It also cannot answer "unusual": that needs
    a series, which is what `daily()` is for, and the two together are the honest read.
    """
    entries = read(path)
    by_reason: dict = {}
    members = set()
    accepted = refused = 0
    for entry in entries:
        if entry.get("outcome") == "accepted":
            accepted += 1
            continue
        refused += 1
        reason = entry.get("reason") or "UNKNOWN"
        by_reason[reason] = by_reason.get(reason, 0) + 1
        if entry.get("member"):
            members.add(entry["member"])
    attempts = accepted + refused
    return {
        "attempts": attempts,
        "accepted": accepted,
        "refused": refused,
        "refusal_rate": round(refused / attempts, 4) if attempts else None,
        "by_reason": dict(sorted(by_reason.items(), key=lambda kv: -kv[1])),
        "distinct_members_refused": len(members),
        "first": entries[0]["ts"] if entries else None,
        "last": entries[-1]["ts"] if entries else None,
        "can_answer": ["attempts", "refusals", "refusal_rate", "reasons", "members_refused"],
        "cannot_answer": [
            "any photo this record never saw - it starts the day it shipped",
            "whether a rate is unusual without daily(): a single total is not a series",
        ],
    }
