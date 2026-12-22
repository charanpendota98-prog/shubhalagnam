"""
📉 PHOTO REJECT LOG — one row per refusal, so the next one is answerable.

Why: a refused upload is never stored, so an audit of the photo directory can only
ever see survivors. That makes "how often is a good photo refused?" unanswerable
after the fact, and a directory count of zero refusals means nothing at all.

What a row holds, and nothing else: the reason code, the two quality scores that
decide focus and compression, the declared pixel size, and when it happened. No
image bytes, no filename, no member identifier beyond what the audit trail already
carries - a row has to be safe to read in a report.

Reading it later:
    python3 -c "import json,collections; \\
      rows=[json.loads(l) for l in open('photo_rejects.jsonl')]; \\
      print(collections.Counter(r['reason'] for r in rows))"
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional


def log_path() -> str:
    """Where rows go. Read at call time so a test can point it at a scratch file."""
    return os.environ.get("PHOTO_REJECT_LOG", "").strip() or "photo_rejects.jsonl"


def _number(value: Any) -> Optional[float]:
    return round(float(value), 1) if isinstance(value, (int, float)) else None


def log_reject(reason: str, checks: Optional[Dict[str, Any]], stage: str = "validate") -> bool:
    """Append one row. Never raises: a logging failure must not change a member's outcome."""
    checks = checks or {}
    row = {
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "stage": stage,
        "reason": str(reason or ""),
        "blur_score": _number(checks.get("blur_score")),
        "jpeg_density": _number(checks.get("jpeg_density")),
        "w": checks.get("w"),
        "h": checks.get("h"),
        "kb": checks.get("kb"),
        "reject_cause": checks.get("reject_cause"),
    }
    try:
        with open(log_path(), "a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        return True
    except Exception:
        return False
