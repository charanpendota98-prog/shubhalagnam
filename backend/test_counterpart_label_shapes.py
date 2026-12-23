"""Two labels and no more: erased says so, every other reason shares one shape.

Main's composition rule, 2026-12-23. Erased is checked first and always takes
"Removed member", because erasure is a state the member chose and it is permanent.
Every other reason - staff-hidden, blocked, unapproved, masked, or anything added
later - takes "Unavailable member", because a stranger must never be able to tell a
moderation action from a member's own privacy choice. Within each label the shape is
identical, and the reason never appears in the response.

The both-at-once case is the one that matters: it is where the order in the predicate
is the only thing standing between a hidden-and-erased member and the wrong label.
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("MEMBER_COOKIE_SESSIONS", "0")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import interest as INTEREST  # noqa: E402

VIEWER = {"tsap_id": "MV-VIEWER", "status": "approved", "is_active": True,
          "full_name": "Viewer", "phone": "9000000001"}


def member(tsap_id, **extra):
    row = {"tsap_id": tsap_id, "status": "approved", "is_active": True,
           "full_name": "Member " + tsap_id, "phone": "9000000002", "district": "X",
           "caste": "Y"}
    row.update(extra)
    return row


def request_row(tsap_id, status="pending"):
    return {"request_id": "R-" + tsap_id, "from_id": tsap_id, "to_id": VIEWER["tsap_id"],
            "from_name": "Member " + tsap_id, "status": status, "created_at": "2026-12-01",
            "note": "a private note", "note_en": "a private note"}


def view_of(users, tsap_id):
    inbox = INTEREST.inbox_for(VIEWER, users, [request_row(tsap_id)])
    return inbox["received"][0]


def shape(row):
    """The member-facing shape, with the label kept separate so the two can be compared."""
    return {key: row.get(key) for key in
            ("requester", "counterpart_unavailable", "note", "note_en",
             "requester_phone", "actions")}


failures = []


def check(condition, message):
    if not condition:
        failures.append(message)


hidden = member("MV-HIDDEN", status="hidden")
erased = member("MV-ERASED", status="deleted", erasure_state="erased")
both = member("MV-BOTH", status="hidden", erasure_state="erased")
plain = member("MV-PLAIN")
users = [hidden, erased, both, plain]

# 1. hidden only -> the shared label
row_hidden = view_of(users, "MV-HIDDEN")
check(row_hidden["from_name"] == INTEREST.UNAVAILABLE_MEMBER,
      "a staff-hidden member must take the shared label, got %r" % row_hidden.get("from_name"))
check(row_hidden["requester"] == {} and row_hidden["counterpart_unavailable"] is True,
      "a hidden member must be withheld with counterpart_unavailable set")
check(row_hidden["note"] == "" and row_hidden["note_en"] == "",
      "a hidden member's note must be withdrawn")

# 2. erased only -> the erased label
row_erased = view_of(users, "MV-ERASED")
check(row_erased["from_name"] == INTEREST.REMOVED_MEMBER,
      "an erased member must say so, got %r" % row_erased.get("from_name"))

# 3. both at once -> erased wins, because the order is the only thing deciding it
row_both = view_of(users, "MV-BOTH")
check(row_both["from_name"] == INTEREST.REMOVED_MEMBER,
      "a member both hidden and erased must take the erased label, got %r"
      % row_both.get("from_name"))

# 4. neither -> a real view
row_plain = view_of(users, "MV-PLAIN")
check(row_plain["from_name"] == "Member MV-PLAIN",
      "a listed member must be shown by name, got %r" % row_plain.get("from_name"))
check(row_plain["requester"] != {} and not row_plain.get("counterpart_unavailable"),
      "a listed member must produce a real view")

# 5. the two labels, byte for byte within themselves
check(shape(row_erased) == shape(row_both),
      "erased-only and both-at-once must produce the same shape: %r vs %r"
      % (shape(row_erased), shape(row_both)))

# 6. every other reason shares one label and one shape, so "Unavailable" cannot
#    quietly become a synonym for "moderated" the next time someone adds a reason.
blocked = view_of(users, "MV-HIDDEN")  # same row, kept for symmetry
via_fn = INTEREST.inbox_for(VIEWER, users, [request_row("MV-PLAIN")],
                            member_visible_fn=lambda u: False)["received"][0]
check(via_fn["from_name"] == INTEREST.UNAVAILABLE_MEMBER,
      "an unapproved or blocked member must take the same shared label, got %r"
      % via_fn.get("from_name"))
check(shape(via_fn) == shape(row_hidden),
      "staff-hidden and unapproved must produce the same shape: %r vs %r"
      % (shape(via_fn), shape(row_hidden)))

# 7. the reason never reaches the response
for row in (row_hidden, row_erased, row_both, via_fn):
    check(not any(key in row for key in ("hidden_by", "hidden_reason", "hidden_at", "erasure_state")),
          "the response must not name the reason: %r" % sorted(row))

print("checked %d assertions" % 7)
if failures:
    for f in failures:
        print("FAIL", f)
    raise SystemExit(1)
print("OK - two labels, one shape each, erased first")
