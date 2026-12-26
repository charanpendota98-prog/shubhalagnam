#!/usr/bin/env python3
"""A member who answered two requests is told they answered two, not none.

`member_activity` computed `responded` and `response_rate_percent` as
`len(accepted) + len(declined)` over the requests the member SENT, and `received` had only
total/pending/accepted. So a member who received two requests and answered both was shown
"responded: 0, 0%" on the page about their own behaviour, and a declined request disappeared
from their own view entirely.

Both halves are asserted here, because they are two populations and the defect was reading one
as the other: the received side counts what the member answered, and the sent side keeps its
own number under a name that says which side it measures.

THE FAILING DIRECTION IS THE POINT. This test was run against the OLD computation - responded
and response_rate_percent taken over the sent list, no received.declined, no
responded_to_received - and fails there. A test that only passes on the new code would have
passed on the old one too, which is the shape this whole day has been about.

Run with ``python tests/test_member_activity_answered_received.py`` or under pytest.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("member-activity-answered-received")

import member_intel  # noqa: E402

RECEIVER = "MV-INTEL-RECEIVER"
SENDER_A = "MV-INTEL-SENDER-A"
SENDER_B = "MV-INTEL-SENDER-B"


def member(tsap_id, name):
    return {"tsap_id": tsap_id, "full_name": name, "gender": "Bride", "phone": "98765%s" % tsap_id[-1],
            "credits": 3, "plan": "FREE", "status": "approved", "is_approved": True}


def interest(from_id, to_id, status, created_at="2026-12-20T10:00:00", status_at="2026-12-20T12:00:00"):
    return {"from_id": from_id, "to_id": to_id, "status": status,
            "created_at": created_at, "status_at": status_at}


class MemberActivityAnsweredReceived(unittest.TestCase):
    def setUp(self):
        self.users = [member(RECEIVER, "Receiver"), member(SENDER_A, "Sender A"), member(SENDER_B, "Sender B")]
        # The receiver answered BOTH requests it received: one declined, one accepted. Neither
        # sender has sent anything else, so the receiver's SENT list is empty - which is exactly
        # the state that used to produce "responded 0, 0%".
        self.interests = [
            interest(SENDER_A, RECEIVER, "declined"),
            interest(SENDER_B, RECEIVER, "accepted"),
        ]

    def activity(self, tsap_id):
        user = next(u for u in self.users if u["tsap_id"] == tsap_id)
        return member_intel.member_activity(user, self.interests)

    def test_the_receiver_is_counted_for_what_they_answered(self):
        got = self.activity(RECEIVER)
        self.assertEqual(got["received"]["total"], 2, got["received"])
        # .get() rather than [] on the fields this fix adds, so the failure against the old
        # computation reads as a wrong number rather than as a KeyError: "None != 1" says the
        # counter was never there, which is the defect, and a traceback does not.
        self.assertEqual(got["received"].get("declined"), 1,
                         "a declined request must appear in the member's own view: %r" % (got["received"],))
        self.assertEqual(got["received"]["accepted"], 1, got["received"])
        self.assertEqual(got.get("responded_to_received"), 2,
                         "both requests were answered, so the received side counts two: %r" % (got,))
        self.assertEqual(got.get("responded_to_received_rate_percent"), 100.0, got)

    def test_the_sent_side_keeps_its_own_number_and_says_which_side_it_is(self):
        got = self.activity(RECEIVER)
        # The receiver sent nothing, so the SENT-side number is correctly zero. The old defect
        # was that this zero was the only number on the page.
        self.assertEqual(got["sent"]["total"], 0, got["sent"])
        self.assertEqual(got["sent_answered"], 0, got)
        self.assertEqual(got["responded"], 0,
                         "the legacy field still measures the SENT side, so it stays 0 here")
        self.assertTrue(str(got.get("sent_answered_label_en") or "").strip(),
                        "the sent-side number must be labelled, or a reader cannot tell the sides apart")
        self.assertTrue(str(got.get("responded_to_received_label_en") or "").strip())
        # Both labels in both languages. The English half was already asserted here; the Telugu
        # half was asserted only by the older backend/test_member_activity_received.py, which this
        # branch deletes, so the assertion moves here rather than leaving the label unguarded.
        self.assertTrue(str(got.get("sent_answered_label_te") or "").strip(),
                        "the sent-side number needs its Telugu label too: %r"
                        % (got.get("sent_answered_label_te"),))
        self.assertTrue(str(got.get("responded_to_received_label_te") or "").strip(),
                        "the received-side number needs its Telugu label too: %r"
                        % (got.get("responded_to_received_label_te"),))

    def test_a_sender_is_counted_on_the_sent_side_only(self):
        got = self.activity(SENDER_A)
        self.assertEqual(got["sent"]["total"], 1, got["sent"])
        self.assertEqual(got["sent"]["declined"], 1, got["sent"])
        self.assertEqual(got["sent_answered"], 1, got)
        self.assertEqual(got["sent_answered_rate_percent"], 100.0, got)
        self.assertEqual(got.get("responded_to_received"), 0,
                         "a sender has answered nothing, and the received side must not borrow "
                         "the sent side's count: %r" % (got,))


if __name__ == "__main__":
    unittest.main(verbosity=2)
