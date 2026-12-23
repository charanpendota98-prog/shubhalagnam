#!/usr/bin/env python3
"""The three match facts the account page asks for are stored, and junk is refused.

Marital status is a hard gate, so an empty one means nobody can be matched to that member.
Mother tongue and family type are ranking keys with the same gap. The account page asks for
the three that are missing; this pins the endpoint it writes to.

The other direction matters as much: these are preference keys, so a value outside the
vocabulary the form offers would sit in the record looking like an answer while matching
nothing. That is refused rather than stored.
"""
import os
import sys

os.environ['TSAP_AUTH_MODE'] = 'enforce'
os.environ.setdefault('SECRET_KEY', 'dev-secret-key-match-facts')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores
isolate_test_stores('profile-match-facts')
from fastapi.testclient import TestClient
import main as M

client = TestClient(M.app, raise_server_exceptions=False)


def member(**extra):
    u = {'tsap_id': 'FACTS-1', 'full_name': 'Synthetic Facts', 'gender': 'Bride',
         'phone': '9900000001', 'photo_status': 'approved', 'status': 'approved'}
    u.update(extra)
    M.DB_USERS[:] = [u]
    M._reindex_users()
    return u, {'X-Tsap-Token': M.sign_token('FACTS-1')}


def test_the_three_asked_fields_are_stored():
    u, h = member()
    r = client.post('/api/profile/update', headers=h, json={
        'tsap_id': 'FACTS-1', 'marital_status': 'Pelli Kaledu',
        'mother_tongue': 'Telugu', 'family_type': 'Nuclear'})
    assert r.status_code == 200, r.text
    assert u['marital_status'] == 'Pelli Kaledu'
    assert u['mother_tongue'] == 'Telugu'
    assert u['family_type'] == 'Nuclear'


def test_a_value_outside_the_vocabulary_is_refused_and_stores_nothing():
    u, h = member()
    before = dict(u)
    for field, junk in (('marital_status', 'Complicated'), ('mother_tongue', 'Klingon'),
                        ('family_type', 'Extended clan')):
        r = client.post('/api/profile/update', headers=h, json={'tsap_id': 'FACTS-1', field: junk})
        assert r.status_code == 400, (field, r.status_code, r.text)
    assert u == before, 'a refused value must not be stored'


def test_an_empty_value_is_allowed_because_the_form_starts_empty():
    u, h = member(marital_status='')
    r = client.post('/api/profile/update', headers=h, json={'tsap_id': 'FACTS-1', 'marital_status': ''})
    assert r.status_code == 200, r.text


def test_one_member_cannot_set_another_members_facts():
    u, _ = member()
    M.DB_USERS.append({'tsap_id': 'FACTS-2', 'full_name': 'Other', 'phone': '9900000002'})
    M._reindex_users()
    other_h = {'X-Tsap-Token': M.sign_token('FACTS-2')}
    r = client.post('/api/profile/update', headers=other_h, json={
        'tsap_id': 'FACTS-1', 'marital_status': 'Divorced'})
    assert r.status_code in (401, 403), r.text
    assert u.get('marital_status', '') == ''


if __name__ == '__main__':
    import unittest
    unittest.main()
