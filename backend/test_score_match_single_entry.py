"""One public entry point for the comparison, and the birth row never leaks raw.

Two things are asserted here, and they fail in different ways on purpose.

1. STRUCTURE. Every comparison in the product goes through `score_match_v2`,
   which resolves birth visibility itself. The raw scorer is private, and this
   test enumerates the backend's source and fails if any module outside
   topmatch.py reaches it. A guard that only holds by convention is not a guard:
   the next route someone writes would call the raw function and reopen the
   prose oracle, and the oracle is the defect this exists to close.

2. BEHAVIOUR, on the two surfaces that carried the leak. The assertions are on
   the SENTENCE and the RESPONSE BODY, not on the payload's star key, because
   the payload key was already correctly gated on all four leaking surfaces -
   `star` was None while `differences` still read "Profiles list different birth
   star (optional) values: VIEWER-STAR and SENTINEL-STAR". A test asserting on
   the key passes on every one of those leaks.

   The stored interest record is asserted separately from the response body
   because they can disagree, and on this route they did: the observations
   stored on the record were clean while the response carried `comparison`.

Run: python3 test_score_match_single_entry.py
"""
from __future__ import annotations

import asyncio
import json
import pathlib
import sys
from types import SimpleNamespace

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

RAW_NAME = "_score_match_v2" + "_raw"
SENTINEL = "SENTINEL-STAR"
VIEWER_STAR = "VIEWER-STAR"

FILLED = {"star": SENTINEL, "rasi": "SENTINEL-RASI", "gothram": "SENTINEL-GOTHRAM"}


def _member(tid, birth, gender, mode):
    row = {
        "tsap_id": tid, "full_name": "Fixture " + tid, "gender": gender,
        "district": "Hyderabad", "state": "TS", "age": 27, "photo_status": "none",
        "birth_details_visibility": mode, "is_approved": True, "is_banned": False,
        "community": "Kamma", "credits": 5, "email": "fixture@example.com",
    }
    row.update(birth)
    return row


class _Headers(dict):
    def get(self, key, default=None):
        return dict.get(self, key, default)


class _Request:
    headers = _Headers()
    cookies = {}
    client = None
    method = "GET"
    query_params = {}
    state = None

    def __init__(self, path):
        self.url = SimpleNamespace(path=path)


def test_only_one_public_entry():
    root = pathlib.Path(__file__).resolve().parent
    offenders = []
    for path in root.rglob("*.py"):
        if path.name == "topmatch.py":
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if RAW_NAME in text:
            for number, line in enumerate(text.splitlines(), 1):
                if RAW_NAME in line:
                    offenders.append(f"{path.relative_to(root)}:{number}: {line.strip()[:90]}")
    assert not offenders, (
        "the raw scorer is private and only topmatch.score_match_v2 may call it; "
        "these reach past the visibility resolution:\n  " + "\n  ".join(offenders)
    )


def _wire(granted=False):
    """Import main with fixtures in place. Returns (main, ids, request factory)."""
    import main
    import profile_grants as grants
    import safety

    sender = _member("MV-SENDER", {"star": VIEWER_STAR}, "Groom", "public")
    private_sender = _member("MV-SENDER-PRIVATE", {"star": "PRIVATE-STAR"}, "Groom", "per_viewer")
    filled = _member("MV-FILLED", FILLED, "Bride", "per_viewer")
    blank = _member("MV-BLANK", {}, "Bride", "per_viewer")
    by_id = {row["tsap_id"]: row for row in (sender, private_sender, filled, blank)}
    if not any(str(u.get("tsap_id", "")).startswith("MV-") for u in main.DB_USERS):
        main.DB_USERS.extend([sender, private_sender, filled, blank])

    main._find_user = lambda tid: by_id.get(str(tid).strip().upper())
    main._is_approved_profile = lambda user: True
    main._is_synthetic_profile = lambda user: False
    main._require_verified_email = lambda user: None
    main.require_owner = lambda request, tid: None
    safety.is_blocked = lambda a, b, store=None: False

    # The grant store: per-viewer for the filled member, and a live grant only
    # when this test asks for one. Everything else resolves as the product does.
    grants.setting = lambda owner, field: "per_viewer" if owner in ("MV-FILLED", "MV-SENDER-PRIVATE") else "default"
    grants.active_grant = (
        (lambda owner, viewer, field: {"days": 30}) if granted
        else (lambda owner, viewer, field: None)
    )
    grants._blocked_pair = lambda owner, viewer: False
    grants._log_view = lambda *a, **k: None
    grants.current_viewer = lambda: "MV-SENDER"
    return main, by_id


def _radar(main, viewer, target):
    return main.api_compatibility_radar(viewer, target, _Request("/api/matches/compatibility-radar"))


def test_radar_quotes_no_withheld_star():
    main, _ = _wire(granted=False)
    leaked = json.dumps(_radar(main, "MV-SENDER", "MV-FILLED"), default=str)
    assert SENTINEL not in leaked, "radar quoted a per-viewer member's star to a viewer with no grant: " + leaked[:300]
    assert VIEWER_STAR not in leaked, "radar quoted the viewer's own star back into a shared sentence"
    # Same payload for the member who never filled hers: that indistinguishability
    # is the property, not a side effect.
    blank = _radar(main, "MV-SENDER", "MV-BLANK")
    filled = _radar(main, "MV-SENDER", "MV-FILLED")
    assert filled["differences"] == blank["differences"], (
        "a withheld member and a never-filled member must produce the same differences: "
        f"{filled['differences']} vs {blank['differences']}"
    )


def test_radar_still_quotes_a_granted_star():
    main, _ = _wire(granted=True)
    body = json.dumps(_radar(main, "MV-SENDER", "MV-FILLED"), default=str)
    assert SENTINEL in body, "a live grant must still show the star; the gate closed too far: " + body[:300]


def test_interest_send_response_carries_no_withheld_star():
    main, _ = _wire(granted=False)
    main.can_send_interest = lambda frm, to, store: (True, "")
    main._persist_core_state = lambda: True          # nothing is written to disk
    main.deduct_credit = lambda frm: {"success": True}
    main._attach_message_signals = lambda *a, **k: None
    main.abuse_log = lambda *a, **k: None
    main.abuse_count = lambda *a, **k: None
    main.clean = lambda text, limit, field, **k: text or ""
    main._expire_interest_state = lambda: None
    main.quality_templates = lambda: []
    captured = {}

    def fake_create(frm, to, note=None, observations=None, channel=None):
        captured["observations"] = observations
        return {"id": "fixture", "request_id": "req-fixture", "status": "pending",
                "created_at": "2026-12-25T00:00:00", "from": frm.get("tsap_id"),
                "to": to.get("tsap_id"), "note": note, "observations": observations}

    main.create_interest = fake_create
    main.DB_INTERESTS[:] = []
    response = asyncio.run(main.interest_send(
        {"from_id": "MV-SENDER-PRIVATE", "to_id": "MV-FILLED", "note": "hello"},
        _Request("/api/interest/send"),
    ))
    body = response if isinstance(response, dict) else json.loads(response.body)
    wire = json.dumps(body, default=str)
    assert SENTINEL not in wire, "interest_send returned the member's star to a sender with no grant: " + wire[:400]
    assert SENTINEL not in json.dumps(captured.get("observations"), default=str), (
        "the observations stored on the interest record carry the star"
    )
    # The sender restricted HER OWN birth details to named viewers, so the owner's
    # WhatsApp card must not quote them. This is the sender's setting, resolved the
    # same way the scorer resolves the other direction.
    assert "PRIVATE-STAR" not in wire, (
        "interest_send quoted a per-viewer sender's star in the owner's card: " + wire[:400]
    )


def test_interest_send_still_quotes_a_public_sender():
    main, _ = _wire(granted=False)
    main.can_send_interest = lambda frm, to, store: (True, "")
    main._persist_core_state = lambda: True
    main.deduct_credit = lambda frm: {"success": True}
    main._attach_message_signals = lambda *a, **k: None
    main.abuse_log = lambda *a, **k: None
    main.abuse_count = lambda *a, **k: None
    main.clean = lambda text, limit, field, **k: text or ""
    main._expire_interest_state = lambda: None
    main.quality_templates = lambda: []
    main.create_interest = lambda frm, to, note=None, observations=None, channel=None: {
        "id": "fixture", "request_id": "req-fixture", "status": "pending",
        "created_at": "2026-12-25T00:00:00", "observations": observations}
    main.DB_INTERESTS[:] = []
    response = asyncio.run(main.interest_send(
        {"from_id": "MV-SENDER", "to_id": "MV-FILLED", "note": "hello"},
        _Request("/api/interest/send"),
    ))
    body = response if isinstance(response, dict) else json.loads(response.body)
    wire = json.dumps(body, default=str)
    assert VIEWER_STAR in wire, (
        "a sender who left her birth details public must still be shown to the owner; "
        "the gate closed too far: " + wire[:400]
    )


def main_():
    failures = 0
    for name, fn in sorted(globals().items()):
        if not name.startswith("test_") or not callable(fn):
            continue
        try:
            fn()
            print(f"PASS {name}")
        except AssertionError as exc:
            failures += 1
            print(f"FAIL {name}: {exc}")
        except Exception as exc:  # noqa: BLE001 - a crash is a failure, and it is named
            failures += 1
            print(f"ERROR {name}: {type(exc).__name__}: {exc}")
    print("---")
    print("all passed" if not failures else f"{failures} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main_())
