"""A process with no signing secret refuses to mint a photo link.

Photo access is the control that stops one member seeing another member's photographs, and the key
that signs a photo link used to fall back to a literal, "mana-vivaha-photo-guard", when both
TSAP_AUTH_SECRET and JWT_SECRET were unset. That literal is in a public repository, so the key
derived from it is a key everyone can read.

The production case was already caught, and it must stay caught by the same guard that catches it
today: hardening.py refuses to start a production process without a secret. This file is about the
case that was NOT caught, and it is why the guard had to move into the signing path - a process
with APP_ENV unset or misspelled and no secret boots clean, serves healthy, and signs with the
public key, with no error and no log.

Two configurations, kept distinct on purpose:
  no secret, no APP_ENV   -> the module still imports (that is the "boots clean" half) and signing
                             refuses (the half this file exists to pin)
  a secret present        -> signs, and with a key that is not the public one

The import below happens with no secret and no APP_ENV on purpose. If a later change makes the
import itself raise, the refusal has moved from the signing path to startup, and this file will
fail on its first check rather than quietly accepting the new place.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault(
    "PHOTO_CHECK_LOCK",
    os.path.join("/tmp", "manavivaha-photo-check-test-%d.lock" % os.getpid()),
)

for _name in ("TSAP_AUTH_SECRET", "JWT_SECRET", "APP_ENV"):
    os.environ.pop(_name, None)

from test_storage import isolate_test_stores

isolate_test_stores('photo-signing-key-fails-closed')

checks = []


def check(label, got, want):
    checks.append((label, got == want, got, want))


import hashlib

import ecosystem3 as E

PUBLIC_LITERAL = b"mana-vivaha-photo-guard"


def fingerprint(key):
    return hashlib.sha256(key).hexdigest()[:16]


def public_key():
    return hashlib.sha256(b"photo-access-v1:" + PUBLIC_LITERAL).digest()


check('the module imports with no secret and no APP_ENV (it boots clean)', 'ecosystem3' in sys.modules, True)

try:
    _key = E._photo_signing_key()
    refusal = None
except RuntimeError as exc:
    _key, refusal = None, str(exc)
check('no secret, no APP_ENV: deriving the photo key raises', refusal is not None, True)
check('the refusal names the secret it requires', 'TSAP_AUTH_SECRET' in (refusal or ''), True)

try:
    E.create_signed_photo_token('a.png', 'SYNKEY1', 'SYNKEY2')
    mint_refusal = None
except RuntimeError as exc:
    mint_refusal = str(exc)
check('no secret, no APP_ENV: minting a photo token raises', mint_refusal is not None, True)

# The verifier swallows its own failures by design, so the assertion is that the token does not
# verify - not that it raises. A missing secret must not let anything through either way.
try:
    _claims = E.signed_photo_token_claims('body.sig', 'a.png', {'SYNKEY2'})
except RuntimeError:
    _claims = None
check('no secret, no APP_ENV: a token does not verify', _claims, None)

os.environ['TSAP_AUTH_SECRET'] = 'test-secret-for-photo-signing-0001'
key = E._photo_signing_key()
check('with a secret the key is a sha256 digest', len(key), 32)
check('with a secret the key is not the public literal key', fingerprint(key) == fingerprint(public_key()), False)
token = E.create_signed_photo_token('a.png', 'SYNKEY1', 'SYNKEY2')
check('with a secret a token is minted', '.' in token, True)
check('with a secret the minted token verifies', E.signed_photo_token_claims(token, 'a.png', {'SYNKEY2'}) is not None, True)
del os.environ['TSAP_AUTH_SECRET']

failures = [row for row in checks if not row[1]]
print(json.dumps({'checks': len(checks), 'passed': len(checks) - len(failures),
                  'failures': [row[0] for row in failures]}, indent=2))
assert not failures
