"""Tests for the response-boundary timestamp normaliser.

The three negatives are the point: this middleware must not touch a string that
already carries a zone, must not touch a plain date, and must not touch arbitrary
text. A guard that rewrites too much is worse than the bug it fixes.
"""
import json
import asyncio

import timestamp_boundary as TB


def test_appends_offset_to_naive_timestamps():
    assert TB.normalise({"at": "2026-12-21T07:20:27"}) == {"at": "2026-12-21T07:20:27+00:00"}
    assert TB.normalise({"at": "2026-12-21T07:20:27.123456"}) == {"at": "2026-12-21T07:20:27.123456+00:00"}


def test_leaves_a_string_that_already_has_a_zone_alone():
    for value in ("2026-12-21T07:20:27+00:00", "2026-12-21T07:20:27Z", "2026-12-21T12:50:27+05:30"):
        assert TB.normalise({"at": value}) == {"at": value}


def test_leaves_a_plain_date_and_arbitrary_text_alone():
    for value in ("2026-11-21", "2026-11-21T07:20", "not a date", "", "07:20:27", "2026-12-21 07:20:27"):
        assert TB.normalise({"v": value}) == {"v": value}


def test_walks_nested_structures():
    payload = {"member": {"created_at": "2026-11-21T10:00:00"},
               "rows": [{"sent_at": "2026-11-21T10:00:00"}, {"sent_at": "2026-11-21T10:00:00Z"}],
               "count": 3, "ok": True, "none": None}
    out = TB.normalise(payload)
    assert out["member"]["created_at"].endswith("+00:00")
    assert out["rows"][0]["sent_at"].endswith("+00:00")
    assert out["rows"][1]["sent_at"] == "2026-11-21T10:00:00Z"
    assert out["count"] == 3 and out["ok"] is True and out["none"] is None


def test_non_json_body_is_untouched():
    assert TB.normalise_body(b"<html>2026-12-21T07:20:27</html>") == b"<html>2026-12-21T07:20:27</html>"
    assert TB.normalise_body(b"") == b""


def test_middleware_rewrites_a_json_response_and_fixes_length():
    async def app(scope, receive, send):
        body = json.dumps({"at": "2026-12-21T07:20:27", "date": "2026-11-21"}).encode()
        await send({"type": "http.response.start", "status": 200,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body, "more_body": False})

    sent = []

    async def send(message):
        sent.append(message)

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    asyncio.run(TB.TimestampBoundaryMiddleware(app)({"type": "http", "method": "GET", "path": "/x"}, receive, send))
    start = [m for m in sent if m["type"] == "http.response.start"][0]
    body = [m for m in sent if m["type"] == "http.response.body"][0]["body"]
    payload = json.loads(body)
    assert payload["at"] == "2026-12-21T07:20:27+00:00"
    assert payload["date"] == "2026-11-21"
    length = [v for k, v in start["headers"] if k.lower() == b"content-length"][0]
    assert int(length) == len(body)


def test_a_non_json_body_streams_through_untouched():
    """A photo must not be buffered and re-emitted by a JSON rewriter."""
    png = b"\x89PNG\r\n\x1a\n2026-12-21T07:20:27"

    async def app(scope, receive, send):
        await send({"type": "http.response.start", "status": 200,
                    "headers": [(b"content-type", b"image/png"), (b"content-length", str(len(png)).encode())]})
        await send({"type": "http.response.body", "body": png[:8], "more_body": True})
        await send({"type": "http.response.body", "body": png[8:], "more_body": False})

    sent = []

    async def send(message):
        sent.append(message)

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    asyncio.run(TB.TimestampBoundaryMiddleware(app)({"type": "http", "method": "GET", "path": "/photos/x.png"}, receive, send))
    assert [m["type"] for m in sent] == ["http.response.start", "http.response.body", "http.response.body"]
    assert sent[1]["body"] + sent[2]["body"] == png
    assert sent[1].get("more_body") is True and sent[2].get("more_body") is False


def test_member_authored_text_containing_a_timestamp_is_untouched():
    """The middleware must never edit a member's own words.

    Keying off the value's shape would rewrite this note on the way out. The
    key is not a timestamp, so the value is returned byte-identical.
    """
    note = "the error happened at 2026-12-21T09:15:00 and again at 2026-12-21T09:16:30"
    payload = {"note": note, "message": "2026-12-21T09:15:00", "body": {"text": "2026-12-21T09:15:00"}}
    assert TB.normalise(payload) == payload
    # And a genuinely timestamp-named field beside it is still rewritten.
    mixed = {"note": note, "created_at": "2026-12-21T09:15:00"}
    out = TB.normalise(mixed)
    assert out["note"] == note
    assert out["created_at"] == "2026-12-21T09:15:00+00:00"


def test_timestamps_nested_in_lists_inherit_the_timestamp_key():
    # A list under a timestamp-named key inherits it; a list under any other
    # key is member data and stays as written.
    assert TB.normalise({"checked_at": ["2026-12-21T09:15:00"]}) == {"checked_at": ["2026-12-21T09:15:00+00:00"]}
    assert TB.normalise({"history": ["2026-12-21T09:15:00"]}) == {"history": ["2026-12-21T09:15:00"]}
    assert TB.normalise({"records": [{"at": "2026-12-21T09:15:00"}, {"note": "2026-12-21T09:15:00"}]}) == {
        "records": [{"at": "2026-12-21T09:15:00+00:00"}, {"note": "2026-12-21T09:15:00"}]
    }


def test_a_body_over_the_cap_is_passed_through_and_logged():
    """The cap must be loud: unchanged body AND a warning naming the size."""
    import logging

    big = {"rows": [{"created_at": "2026-12-21T07:20:27", "pad": "x" * 200} for _ in range(3000)]}
    body = json.dumps(big).encode()
    assert len(body) > TB.MAX_REWRITE_BYTES, "test body must exceed the cap"

    records = []

    class Capture(logging.Handler):
        def emit(self, record):
            records.append(record)

    handler = Capture()
    TB.logger.addHandler(handler)
    try:
        out = TB.normalise_body(body, "/api/matches/TSAP-M-2026-0001")
    finally:
        TB.logger.removeHandler(handler)

    assert out == body, "a body over the cap must come back byte-identical"
    assert records, "the cap must log; a silent cap becomes the normal path"
    message = records[0].getMessage()
    assert "/api/matches/TSAP-M-2026-0001" in message and str(len(body)) in message


def _run_all():
    """Run every test_ function in this file and say how many ran.

    The gate runs each backend/test_*.py with `python`, not pytest, so a file
    that defines its tests and calls none of them prints nothing and proves
    nothing. The count is printed with the result because "0 failed" says
    nothing without the number it is out of, and a guard that examined nothing
    must not be able to look like a guard that found nothing.
    """
    import traceback

    tests = [(name, obj) for name, obj in sorted(globals().items())
             if name.startswith("test_") and callable(obj)]
    if not tests:
        print("REFUSED: this file defines no test functions, so it examined nothing")
        return 1
    failures = []
    for name, fn in tests:
        try:
            fn()
        except Exception:
            failures.append(name)
            print("FAIL %s" % name)
            traceback.print_exc()
        else:
            print("PASS %s" % name)
    print("RESULT: %d passed / %d failed (%d test functions examined)"
          % (len(tests) - len(failures), len(failures), len(tests)))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(_run_all())
