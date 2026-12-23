#!/usr/bin/env python3
"""The three match facts the account page asks for are stored, and junk is refused.

Marital status is a hard gate, so an empty one means nobody can be matched to that member.
Mother tongue and family type are ranking keys with the same gap. The account page asks for
the three that are missing; this pins the endpoint it writes to.

The other direction matters as much: these are preference keys, so a value outside the
vocabulary the form offers would sit in the record looking like an answer while matching
nothing. That is refused rather than stored.

SHAPE NOTE. These are methods on a unittest.TestCase, not module-level functions with a
unittest.main() entry point. The earlier version of this file defined four module-level
test_* functions and ended in unittest.main(), which collects none of them: running the file
as a script printed "Ran 0 tests ... OK" and exited 0, so it reported success by running
nothing. The gate runs backend tests as scripts, so the class is what makes the script form
and the pytest form agree.
"""
import os
import sys
import unittest

os.environ['TSAP_AUTH_MODE'] = 'enforce'
os.environ.setdefault('SECRET_KEY', 'dev-secret-key-match-facts')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores
isolate_test_stores('profile-match-facts')
from fastapi.testclient import TestClient
import main as M

client = TestClient(M.app, raise_server_exceptions=False)


class ProfileMatchFactsAsk(unittest.TestCase):
    def member(self, **extra):
        u = {'tsap_id': 'FACTS-1', 'full_name': 'Synthetic Facts', 'gender': 'Bride',
             'phone': '9900000001', 'photo_status': 'approved', 'status': 'approved'}
        u.update(extra)
        M.DB_USERS[:] = [u]
        M._reindex_users()
        return u, {'X-Tsap-Token': M.sign_token('FACTS-1')}

    def test_the_three_asked_fields_are_stored(self):
        u, h = self.member()
        r = client.post('/api/profile/update', headers=h, json={
            'tsap_id': 'FACTS-1', 'marital_status': 'Pelli Kaledu',
            'mother_tongue': 'Telugu', 'family_type': 'Nuclear'})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(u['marital_status'], 'Pelli Kaledu')
        self.assertEqual(u['mother_tongue'], 'Telugu')
        self.assertEqual(u['family_type'], 'Nuclear')

    def test_a_value_outside_the_vocabulary_is_refused_and_stores_nothing(self):
        u, h = self.member()
        before = dict(u)
        for field, junk in (('marital_status', 'Complicated'), ('mother_tongue', 'Klingon'),
                            ('family_type', 'Extended clan')):
            r = client.post('/api/profile/update', headers=h, json={'tsap_id': 'FACTS-1', field: junk})
            self.assertEqual(r.status_code, 400, (field, r.status_code, r.text))
        self.assertEqual(u, before, 'a refused value must not be stored')

    def test_an_empty_value_is_allowed_because_the_form_starts_empty(self):
        u, h = self.member(marital_status='')
        r = client.post('/api/profile/update', headers=h, json={'tsap_id': 'FACTS-1', 'marital_status': ''})
        self.assertEqual(r.status_code, 200, r.text)

    def test_the_suite_still_has_five_tests(self):
        # The count is the assertion. A suite that can report OK while running nothing is
        # the defect this file was fixed for, so losing a test must fail here rather than
        # silently shrink what "OK" covers. Four behaviour tests plus this one.
        names = [n for n in dir(type(self)) if n.startswith("test_")]
        self.assertEqual(len(names), 5, "a test disappeared from this suite: %r" % names)

    def test_one_member_cannot_set_another_members_facts(self):
        u, _ = self.member()
        M.DB_USERS.append({'tsap_id': 'FACTS-2', 'full_name': 'Other', 'phone': '9900000002'})
        M._reindex_users()
        other_h = {'X-Tsap-Token': M.sign_token('FACTS-2')}
        r = client.post('/api/profile/update', headers=other_h, json={
            'tsap_id': 'FACTS-1', 'marital_status': 'Divorced'})
        self.assertIn(r.status_code, (401, 403), r.text)
        self.assertEqual(u.get('marital_status', ''), '')


if __name__ == '__main__':
    unittest.main()
