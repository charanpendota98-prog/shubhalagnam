"""
The member's own activity must count the requests they ANSWERED, not only the ones they sent.

Found by driving the local stack on 20 Dec: MV1004 received two requests, accepted one and
declined the other, and /api/me/MV1004/activity reported `responded: 0` with
`response_rate_percent: 0.0`, because both are computed over the member's SENT requests. The
decline was invisible entirely: `received` carried total, pending and accepted only.

Run:  python3 test_member_activity_received.py   (cwd: backend/)
"""
import sys

import member_intel as MI

MEMBER = {"tsap_id": "MV9001", "credits": 3}
OTHER = {"tsap_id": "MV9002"}

ROWS = [
    {"request_id": "R1", "from_id": "MV9002", "to_id": "MV9001", "status": "accepted",
     "created_at": "2026-12-20T06:00:00+00:00", "status_at": "2026-12-20T07:00:00+00:00"},
    {"request_id": "R2", "from_id": "MV9002", "to_id": "MV9001", "status": "declined",
     "created_at": "2026-12-20T06:05:00+00:00", "status_at": "2026-12-20T07:05:00+00:00"},
]

failures = []


def check(name, ok, detail=""):
    if ok:
        print(f"PASS  {name}")
    else:
        print(f"FAIL  {name}  {detail}")
        failures.append(name)


act = MI.member_activity(MEMBER, ROWS)
received = act.get("received") or {}

check("received counts the decline", received.get("declined") == 1,
      f"received={received}")
check("received accepted and total are unchanged", received.get("accepted") == 1 and received.get("total") == 2,
      f"received={received}")
check("responded_to_received counts both answers", act.get("responded_to_received") == 2,
      f"responded_to_received={act.get('responded_to_received')!r}")
check("responded_to_received_rate_percent is 100 for two of two answered",
      act.get("responded_to_received_rate_percent") == 100.0,
      f"rate={act.get('responded_to_received_rate_percent')!r}")
check("the sender-side number keeps its own value and gains a name that says what it measures",
      act.get("responded") == 0 and act.get("sent_answered") == 0
      and isinstance(act.get("sent_answered_label_en"), str) and act["sent_answered_label_en"],
      f"responded={act.get('responded')!r} sent_answered={act.get('sent_answered')!r}")
check("both labels exist in both languages",
      all(isinstance(act.get(k), str) and act.get(k) for k in
          ("sent_answered_label_en", "sent_answered_label_te",
           "responded_to_received_label_en", "responded_to_received_label_te")),
      "missing label")

print()
if failures:
    print(f"FAILED: {len(failures)} check(s): {', '.join(failures)}")
    sys.exit(1)
print("All member-activity received-side checks passed.")
