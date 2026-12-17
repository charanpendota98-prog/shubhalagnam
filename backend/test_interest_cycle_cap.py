"""The request-credit loop is closed: send, withdraw, send again, past the daily cap.

A send costs one request credit and a withdrawal returns it, which is the published
promise and stays that way. The hole was elsewhere: a withdrawn row dropped out of
daily_sent_count and existing_request only blocked pending or accepted rows, so a
member could send, withdraw, send again, and MAX_PER_DAY never applied. Each send was
refunded on the withdraw and each withdraw un-counted the row, so the paid credit
system could be used without spending anything.

This drives the loop rather than the individual guards: send and withdraw MAX_PER_DAY
times, confirm the same member cannot be asked again after a withdrawal, then ask for
one more and expect the daily cap to refuse it, with the count still equal to every
send made. Temporary stores, no external connections.
"""
import os
import socket
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.update(TSAP_AUTH_MODE='dev', WHATSAPP_MODE='off', WA_TEST_FAST='1')
from test_storage import isolate_test_stores
isolate_test_stores('interest-cycle-cap')


# An import or a test must never send to an outside service.
def deny_connect(*args, **kwargs):
    raise AssertionError('Network connections forbidden in the interest cycle test')


socket.socket.connect = deny_connect

from fastapi.testclient import TestClient  # noqa: E402
import main as M  # noqa: E402
import interest as I  # noqa: E402


class InterestCycleCap(unittest.TestCase):
    def setUp(self):
        cap = I.MAX_PER_DAY
        self.starting_credits = cap + 5
        self.sender = dict(tsap_id='CYCLE-A', phone='9000033333', full_name='Cycle Sender',
                           gender='Groom', credits=self.starting_credits, status='approved',
                           is_approved=True, is_active=True)
        self.targets = [dict(tsap_id='CYCLE-T%02d' % i, phone='900004%04d' % i,
                             full_name='Cycle Target %d' % i, gender='Bride', credits=3,
                             status='approved', is_approved=True, is_active=True)
                        for i in range(cap + 1)]
        self.users = [self.sender] + self.targets
        self.records = []
        self.patches = [
            patch.object(M, 'DB_USERS', self.users),
            patch.object(M, 'DB_INTERESTS', self.records),
            patch.object(M, 'DB_BLOCKS', []),
            patch.object(M, 'enqueue_whatsapp', return_value={'queued': False}),
            patch.object(M, 'start_wa_worker'),
            patch.object(M, 'log_consent'),
            patch.object(M, 'save_consent_ledger', return_value=True),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)
        M._reindex_users()
        E = M.ECOSYSTEM3
        with E._LOCK:
            state = E._ensure_loaded()
            state['credit_buckets'].clear()
            state['credit_events'].clear()
            E.save_state()
        E.sync_member_credits(self.sender)
        self.client = TestClient(M.app, raise_server_exceptions=False)
        self.addCleanup(self.client.close)

    def send(self, to_id):
        return self.client.post('/api/interest/send',
                                json={'from_id': 'CYCLE-A', 'to_id': to_id, 'note': 'cycle'})

    def withdraw(self, request_id):
        return self.client.post('/api/interest/respond',
                                json={'tsap_id': 'CYCLE-A', 'request_id': request_id, 'action': 'withdraw'})

    def test_the_loop_is_refused_at_the_daily_cap(self):
        cap = I.MAX_PER_DAY
        with patch.object(M, '_persist_core_state', return_value=True):
            for i in range(cap):
                target = self.targets[i]['tsap_id']
                sent = self.send(target)
                self.assertEqual(sent.status_code, 200, sent.text)
                self.assertEqual(len(self.records), i + 1)
                withdrawn = self.withdraw(self.records[-1]['request_id'])
                self.assertEqual(withdrawn.status_code, 200, withdrawn.text)
                self.assertEqual(self.records[-1]['status'], 'withdrawn')

                # The same member cannot be asked again: a withdrawal is not an undo.
                again = self.send(target)
                self.assertEqual(again.status_code, 400, again.text)
                self.assertIn('withdraw', again.text)

            # Every send counted, including the withdrawn ones.
            self.assertEqual(I.daily_sent_count(self.records, 'CYCLE-A'), cap)

            # And the cap itself now refuses the next send.
            over = self.send(self.targets[cap]['tsap_id'])
            self.assertEqual(over.status_code, 400, over.text)
            self.assertIn('Rojuki', over.text)
            self.assertEqual(I.daily_sent_count(self.records, 'CYCLE-A'), cap)

            # The refund on withdraw is deliberate and still happens, every time.
            self.assertEqual(self.sender['credits'], self.starting_credits)
            self.assertEqual(M.ECOSYSTEM3.sync_member_credits(self.sender), self.starting_credits)


if __name__ == '__main__':
    unittest.main(verbosity=2)
