"""How long the two human queues have been waiting.

A queue with no age is a queue that sits. The count alone says how much is
waiting, never for how long, so a number that stays at nineteen looks the same
on the first day and on the tenth. This module turns the pending photo records
and the pending profile records into the two things a person can act on - how
many, and how long the oldest has waited - plus one line for the log.

Counts and ages only. No name, phone, member id or photo path leaves this
module, because the line is written to a log an outside watcher reads.

Two queues, two clocks. Approving a photo does not approve a profile, so the
same member can wait twice, on two different screens, and each wait needs its
own age or the second one is invisible.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

# A photo's own upload time is the honest clock for the photo queue: a profile
# approved months ago can still have replaced its photo yesterday. created_at is
# the fallback for a record written before that field existed.
PHOTO_CLOCK = ("photo_uploaded_at", "created_at")
PROFILE_CLOCK = ("created_at",)


def _hours_since(value: Any, now: datetime) -> Optional[float]:
    """Age in hours, or None when the timestamp is missing or unreadable."""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        then = datetime.fromisoformat(text.replace("Z", ""))
    except (TypeError, ValueError):
        return None
    if then.tzinfo is not None:
        then = then.astimezone(timezone.utc).replace(tzinfo=None)
    return max(0.0, (now - then).total_seconds() / 3600.0)


def _oldest(records: Iterable[Any], clock: Tuple[str, ...], now: datetime) -> Tuple[int, Optional[float]]:
    """How many records carry a usable timestamp, and the oldest age among them."""
    dated = 0
    oldest: Optional[float] = None
    for record in records:
        if not isinstance(record, dict):
            continue
        age: Optional[float] = None
        for key in clock:
            age = _hours_since(record.get(key), now)
            if age is not None:
                break
        if age is None:
            continue
        dated += 1
        if oldest is None or age > oldest:
            oldest = age
    return dated, (round(oldest, 1) if oldest is not None else None)


def snapshot(users: Iterable[Any], now: Optional[datetime] = None) -> Dict[str, Any]:
    """Counts and oldest age for the photo queue and the profile-approval queue.

    Never raises. A malformed record is still counted as pending and is simply
    left out of the age, so one bad timestamp can neither hide the queue's age
    nor invent one.
    """
    reference = now or datetime.utcnow()
    photos: List[Any] = []
    profiles: List[Any] = []
    for user in users or []:
        if not isinstance(user, dict):
            continue
        if str(user.get("photo_status", "none")).strip().lower() == "pending":
            photos.append(user)
        if str(user.get("status", "pending")).strip().lower() == "pending":
            profiles.append(user)
    photo_dated, photo_oldest = _oldest(photos, PHOTO_CLOCK, reference)
    profile_dated, profile_oldest = _oldest(profiles, PROFILE_CLOCK, reference)
    return {
        "photos_pending": len(photos),
        "photos_pending_dated": photo_dated,
        "oldest_photo_hours": photo_oldest,
        "profiles_pending": len(profiles),
        "profiles_pending_dated": profile_dated,
        "oldest_profile_hours": profile_oldest,
    }


def log_line(snap: Dict[str, Any]) -> str:
    """One line for the log: a stable prefix, counts and ages, nothing else."""
    return ("[QUEUE] photos_pending=%s oldest_photo_h=%s profiles_pending=%s oldest_profile_h=%s"
            % (snap.get("photos_pending"), snap.get("oldest_photo_hours"),
               snap.get("profiles_pending"), snap.get("oldest_profile_hours")))
