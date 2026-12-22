"""Make every timestamp that leaves the process carry a timezone.

The stores keep naive UTC strings (`datetime.utcnow().isoformat()`), and every
internal comparison reads them back naive. That is fine inside the process and
broken the moment it reaches a browser: `new Date("2026-12-21T07:20:27")` is read
as LOCAL time, so in IST every such instant displays 5h30m early - an interest
sent at 03:00 renders as 21:30 the day before, and a paid kit expiry shows up
early enough to be acted on.

So the offset is added at the response boundary and nowhere else. Nothing inside
the process changes: no store format, no `fromisoformat` caller, no comparison
between two naive values. Only the bytes that leave get `+00:00`.

Deliberately strict: a string is rewritten only when it is exactly a naive ISO
date-time - YYYY-MM-DDTHH:MM:SS with optional fractional seconds and nothing
else. A plain date ("2026-11-21"), a string that already carries a zone, an
empty string and any other text are left untouched.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

logger = logging.getLogger("manavivaha.timestamp_boundary")

# The rewrite parses, walks and re-serialises the body: about 30 us per KB, so
# ~15 ms at half a megabyte and a second copy of the body in memory while it is
# rewritten. Above this the cost stops being free on a small box, so the body is
# passed through UNCHANGED and a warning names the route - a loud limit, not a
# silent one, because the alternative is a timestamp five and a half hours wrong
# with nothing in the log to say why.
MAX_REWRITE_BYTES = 512 * 1024

# date T time, optional fraction, and NOTHING after it (no Z, no +05:30).
_NAIVE_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?$")


# A field is a timestamp by CONSTRUCTION only when its name says so. Keying off
# the value's shape would also rewrite member-authored text that happens to
# contain a date - a support message, a report body, a profile note - and
# altering a member's own words on the way out is the one thing this must not do.
_TIMESTAMP_KEYS = {"at", "timestamp", "time", "date", "server_time", "checked_at"}
_TIMESTAMP_SUFFIXES = ("_at", "_time")


def is_timestamp_key(key: Any) -> bool:
    if not isinstance(key, str):
        return False
    lowered = key.lower()
    return lowered in _TIMESTAMP_KEYS or lowered.endswith(_TIMESTAMP_SUFFIXES)


def normalise(value: Any, key: Any = None) -> Any:
    """Append +00:00 to naive timestamps under timestamp-named keys only.

    A string is rewritten when its own key names a timestamp AND the value is
    exactly a naive ISO date-time. Values inside a list inherit the key of the
    list, so ``{"records": [{"at": ...}]}`` and ``{"history": ["...T..."]}``
    both work, and free text under any other key is never touched.
    """
    if isinstance(value, dict):
        return {k: normalise(v, k) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [normalise(v, key) for v in value]
    if isinstance(value, str) and is_timestamp_key(key) and _NAIVE_ISO.match(value):
        return value + "+00:00"
    return value


def normalise_body(body: bytes, path: str = "") -> bytes:
    """Rewrite a JSON body; anything that is not JSON comes back unchanged."""
    if not body:
        return body
    if len(body) > MAX_REWRITE_BYTES:
        logger.warning(
            "timestamp boundary skipped: %s returned %d bytes, over the %d byte cap; "
            "timestamps in this response are NOT normalised", path or "response",
            len(body), MAX_REWRITE_BYTES)
        return body
    try:
        payload = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        return body
    rewritten = normalise(payload)
    if rewritten == payload:
        return body
    return json.dumps(rewritten, ensure_ascii=False, default=str).encode("utf-8")


class TimestampBoundaryMiddleware:
    """Pure ASGI. Buffers only JSON responses; everything else streams through.

    Media, downloads and any non-JSON body must not be buffered - a photo
    response replayed from a list of chunks is a memory cost and a latency cost
    for a body this middleware could never change.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        state: dict = {"json": False, "start": None, "headers": [], "chunks": []}

        async def flush():
            body = normalise_body(b"".join(state["chunks"]), scope.get("path", ""))
            headers = [(k, v) for (k, v) in state["headers"] if k.lower() != b"content-length"]
            headers.append((b"content-length", str(len(body)).encode("ascii")))
            await send({"type": "http.response.start", "status": state["start"].get("status", 200),
                        "headers": headers})
            await send({"type": "http.response.body", "body": body, "more_body": False})

        async def relay(message):
            if message["type"] == "http.response.start":
                headers = message.get("headers") or []
                content_type = ""
                for key, value in headers:
                    if key.lower() == b"content-type":
                        content_type = value.decode("latin-1").lower()
                if "application/json" in content_type:
                    state["json"] = True
                    state["start"] = message
                    state["headers"] = headers
                    return
                await send(message)
                return
            if message["type"] == "http.response.body" and state["json"]:
                state["chunks"].append(message.get("body", b""))
                if message.get("more_body"):
                    return
                await flush()
                return
            await send(message)

        await self.app(scope, receive, relay)
