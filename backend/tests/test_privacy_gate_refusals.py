"""Under per-viewer, a member's photo and birth details are refused without a grant.

No test file mentioned per_viewer at all: the gates could be replaced with
`return True` and the suite stayed green, which is the one thing Cherry asked for
by name - a member's data does not leak.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores('privacy-gate-refusals')

import profile_grants as G  # noqa: E402


def test_photo_is_refused_without_a_grant_under_per_viewer():
    owner = 'MV-PHOTO-OWNER'
    G.set_setting(owner, G.FIELD_PHOTO, G.MODE_PER_VIEWER)
    assert G.photo_view_allowed([owner], 'MV-PHOTO-STRANGER') is False


def test_photo_is_allowed_with_a_grant_under_per_viewer():
    owner = 'MV-PHOTO-GRANTED'
    G.set_setting(owner, G.FIELD_PHOTO, G.MODE_PER_VIEWER)
    G.grant(owner, 'MV-PHOTO-VIEWER', G.FIELD_PHOTO, days=1)
    assert G.photo_view_allowed([owner], 'MV-PHOTO-VIEWER') is True


def test_birth_details_are_refused_without_a_grant_under_per_viewer():
    owner = 'MV-BIRTH-OWNER'
    G.set_setting(owner, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
    assert G.birth_public_visible(owner, 'MV-BIRTH-STRANGER') is False


def test_birth_details_are_refused_to_an_anonymous_caller_under_per_viewer():
    owner = 'MV-BIRTH-ANON'
    G.set_setting(owner, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
    assert G.birth_public_visible(owner, '') is False


def test_birth_details_are_allowed_with_a_grant_under_per_viewer():
    owner = 'MV-BIRTH-GRANTED'
    G.set_setting(owner, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
    G.grant(owner, 'MV-BIRTH-VIEWER', G.FIELD_BIRTH, days=1)
    assert G.birth_public_visible(owner, 'MV-BIRTH-VIEWER') is True
