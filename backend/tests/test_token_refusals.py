"""A member token that was tampered with, revoked or expired must never verify.

Every member gate downstream calls verify_token. The suite had plenty of tests
that sign a valid token and use it, and none that presented one whose signature
had been changed: removing the comparison left 115 tests green.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores('token-refusals')

import hardening as H  # noqa: E402


def test_a_tampered_signature_is_refused():
    payload, signature = H.sign_token('MV-TOKEN-1').split('.', 1)
    flipped = ('A' if signature[0] != 'A' else 'B') + signature[1:]
    assert H.verify_token(payload + '.' + flipped) is None


def test_a_payload_swapped_under_another_token_signature_is_refused():
    victim_payload = H.sign_token('MV-TOKEN-2').split('.', 1)[0]
    other_signature = H.sign_token('MV-TOKEN-3').split('.', 1)[1]
    assert H.verify_token(victim_payload + '.' + other_signature) is None


def test_a_token_revoked_by_logout_everywhere_is_refused():
    token = H.sign_token('MV-TOKEN-4')
    assert H.verify_token(token) is not None
    H.revoke_all_tokens('MV-TOKEN-4')
    assert H.verify_token(token) is None


def test_an_expired_token_is_refused():
    assert H.verify_token(H.sign_token('MV-TOKEN-5', ttl_seconds=-1)) is None
