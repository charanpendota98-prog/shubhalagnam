"""Caste matching: cluster identity, not substring containment.

Two live defects, both from one comparison:

  * A community landing page asks the search for its own display label, which the
    frontend derives from the channel title with the "•" separators stripped:
    "Arya Vysya Komati", "Kapu Balija Telaga". The old filter kept a member when
    the request string appeared inside the stored value, so a label that no stored
    value can contain matched nobody and 76 of 76 hubs counted zero.
  * The same one-way test let a shorter community name match a longer one:
    "Brahmin" sits inside "Viswabrahmin", so the Brahmin hub counted Viswabrahmin
    members and would have shown them in its previews.

Matching is now by cluster, both sides through the alias map the channel registry
already owns. A string that maps to no cluster keeps the old substring behaviour,
so a member who chose "Other / self-described" is still findable.
"""
from __future__ import annotations


try:
    from channels_config import CASTE_CLUSTERS, caste_matches, cluster_for_caste
except ModuleNotFoundError:  # pytest imports from the repository root
    from backend.channels_config import CASTE_CLUSTERS, caste_matches, cluster_for_caste


def _member(caste: str = "", sub_caste: str = "") -> tuple[str, str]:
    return (caste, sub_caste)


# --- the two defects -------------------------------------------------------

def test_vysya_hub_finds_the_members_the_old_filter_could_not():
    # The page asks for "Arya Vysya Komati"; the stored values are the aliases.
    for stored in ("Arya Vysya", "Komati", "Komti", "Vaishya"):
        assert caste_matches(_member(stored), ["arya vysya komati"]), stored


def test_brahmin_hub_does_not_count_viswabrahmin():
    assert not caste_matches(_member("Viswabrahmin"), ["brahmin"])
    assert not caste_matches(_member("Viswakarma"), ["brahmin"])
    # The control: real Brahmin members still count.
    assert caste_matches(_member("Vaidiki Brahmin"), ["brahmin"])
    assert caste_matches(_member("Niyogi Brahmin"), ["brahmin"])


def test_kapu_hub_counts_every_member_of_its_cluster():
    for stored in ("Kapu", "Balija", "Telaga", "Ontari", "Turupu Kapu"):
        assert caste_matches(_member(stored), ["kapu balija telaga"]), stored


# --- the fallback ----------------------------------------------------------

def test_self_described_member_is_still_findable():
    # Registration's "Other / self-described" stores the member's own wording.
    assert caste_matches(_member("", "Kamma family, Hyderabad"), ["kamma"])
    assert caste_matches(_member("Arya Vysya Komati family", ""), ["arya vysya komati"])


def test_a_string_that_is_not_a_caste_keeps_the_substring_rule():
    assert caste_matches(_member("Reddy"), ["red"])
    assert not caste_matches(_member("Reddy"), ["kamma"])


# --- the map covers what the pages actually ask for ------------------------

def test_every_landing_page_label_resolves_to_its_cluster():
    """The label the frontend builds is the cluster's en with the separators stripped."""
    for cluster in CASTE_CLUSTERS:
        label = cluster["en"]
        assert cluster_for_caste(label) == cluster["key"], label
        stripped = label.replace("•", " ")
        assert cluster_for_caste(stripped) == cluster["key"], stripped


def test_unknown_values_map_to_nothing():
    assert cluster_for_caste("") == ""
    assert cluster_for_caste("Other / self-described") == ""


def test_st_others_maps_to_the_other_st_cluster():
    """One live record stores "ST Others"; the hub label is "Other ST Communities".

    The label is not inside the stored string, so the fallback cannot find that member
    either. This alias exists because a record holds the value, not because it looked
    plausible: Agnikula Kshatriya and Togata are still unmapped for want of a member.
    """
    assert cluster_for_caste("ST Others") == "others_st"
    assert caste_matches(_member("ST Others", "ST Others (Any)"), ["other st communities"])
