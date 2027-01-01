"""New profile IDs are random, and the old ones still work.

The ID used to be the next number in sequence (MV1001, MV1002, ...). /api/search/{id} answers a teaser
for an approved ID and an identical 404 otherwise, so anyone could walk the numbers and learn which IDs
belong to real members — a slow but complete roster of the membership.

These tests pin the two halves of the fix: a new ID cannot be predicted from the previous one, and every
ID already stored (MV####, TSAP-####, the older three-letter caste codes) keeps resolving, because no
migration happened and none is needed.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("profile-id-minting")
os.environ["APP_ENV"] = "test"

import pytest  # noqa: E402

import card_generator  # noqa: E402
import main  # noqa: E402

SHAPE = re.compile(r"^MV\d{6}$")


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    before = list(main.DB_USERS)
    reserved = set(main._MINTED_IDS)   # IDs the minter has handed out in this process
    main._MINTED_IDS.clear()           # each test starts minting like a fresh process
    yield
    main.DB_USERS[:] = before
    main._MINTED_IDS.clear()
    main._MINTED_IDS.update(reserved)


def _mint(n=200):
    return [main.unique_tsap_id("") for _ in range(n)]


def test_new_ids_are_six_random_digits():
    ids = _mint()
    assert all(SHAPE.match(i) for i in ids), [i for i in ids if not SHAPE.match(i)][:5]
    assert len(set(ids)) == len(ids)


def test_new_ids_are_not_walkable():
    """A walker enumerating consecutive numbers must not land on the members we just created."""
    ids = _mint(200)
    numbers = sorted(int(i[2:]) for i in ids)
    span = numbers[-1] - numbers[0]
    assert span > 20_000, span                      # 200 ids cannot sit in a short run
    consecutive = sum(1 for a, b in zip(numbers, numbers[1:]) if b == a + 1)
    assert consecutive <= 2, consecutive            # and are not a sequence with a random start


def test_a_minted_id_is_not_predictable_from_the_last_one():
    first, second = _mint(2)
    assert int(second[2:]) - int(first[2:]) != 1


def test_a_collision_is_retried_against_the_member_table(monkeypatch):
    main.DB_USERS.append({"tsap_id": "MV100001"})
    handed_out = iter(["MV100001", "MV900001"])
    monkeypatch.setattr(main, "generate_profile_id", lambda caste, seq: next(handed_out))
    assert main.unique_tsap_id("") == "MV900001"


def test_legacy_ids_still_resolve_and_block_collisions(monkeypatch):
    legacy = ["MV1001", "TSAP-1042", "RED1234"]
    for tid in legacy:
        main.DB_USERS.append({"tsap_id": tid, "full_name": "Legacy " + tid, "status": "approved", "public_preview_consent": True})
    for tid in legacy:
        assert main._find_user(tid) is not None, tid
    monkeypatch.setattr(main, "generate_profile_id", lambda caste, seq: "MV1001")
    with pytest.raises(Exception):
        main.unique_tsap_id("")                      # every attempt collides, so it refuses to mint


def test_the_card_helper_no_longer_derives_the_id_from_the_sequence():
    assert card_generator.generate_profile_id("RED", 5) != "MV1005"
    assert SHAPE.match(card_generator.generate_profile_id("RED", 5))
    assert card_generator.generate_profile_id("RED", 5) != card_generator.generate_profile_id("RED", 6)


def test_registration_and_the_admin_path_share_one_minter():
    import inspect
    source = inspect.getsource(main)
    assert "seq = len(DB_USERS) + 1" not in source   # the admin path's own sequential mint is gone
    assert source.count("tsap_id = unique_tsap_id(") == 2


def test_two_mints_in_one_process_cannot_share_an_id(monkeypatch):
    """Two registrations handled in the same second can both mint before either is written.

    The table check cannot see the other one yet, so the minter also has to remember what it has already
    handed out in this process. Forced deterministically: the source offers the same candidate twice, then
    a fresh one. Without the in-process check the second call hands back the duplicate.
    """
    handed_out = iter(["MV424242", "MV424242", "MV515151"])
    monkeypatch.setattr(main, "generate_profile_id", lambda caste, seq: next(handed_out))
    first = main.unique_tsap_id("")
    second = main.unique_tsap_id("")
    assert first == "MV424242"
    assert second != first
    assert second == "MV515151"
