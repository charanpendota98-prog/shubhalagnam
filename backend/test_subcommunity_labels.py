"""Every sub-community the catalogue offers has exactly one row in the Telugu map.

The defect this guards is not a wrong name, it is a missing one: a sub-community can
be added to community_catalog.json in English and nothing anywhere says its Telugu
form was never written, so the card prints English beside a Telugu caste for years
and no one notices. Counting is what found the three duplicate caste keys, and
counting is what has to run on every change, because the next one will not be found
by reading.

The map is keyed by parent as well as value because three values appear under two
parents (Koppula Velama, Raju (Any), Velama (Any)). Keying on the value alone drops
one of them silently, which is the same class of defect as a duplicate key.

Run: python backend/test_subcommunity_labels.py
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import unittest
from collections import Counter
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

import subcommunity_labels as L  # noqa: E402
import subcommunity_sources as SRC  # noqa: E402

CATALOGUE = BACKEND_DIR / "community_catalog.json"
MAP_SOURCE = (BACKEND_DIR / "subcommunity_labels.py").read_text(encoding="utf-8")
FRONTEND_MAP = BACKEND_DIR.parent / "frontend" / "src" / "lib" / "subcommunity-labels.ts"
TELUGU = re.compile(r"[\u0C00-\u0C7F]")

#: The register, as signed off. The map is data and a name may change, but only by
#: someone editing the values below in the same commit, which is the deliberate edit
#: this guard asks for. A name edited in place, in one copy or in both, fails here.
#: Moved again on 23 Dec 2026: the nine composed rows went back to English (153/39/0),
#: on the rule that a joined string is a guess with better manners.
#: Earlier, 22 Dec 2026: three rows were sourced (Lingadhari Balija, Muria,
#: Koitur), 161 -> 164; Telaganya went back to English on the composed rule, 164 -> 163;
#: and Padma Velama went back, 163 -> 162, because nothing attests పద్మ for that
#: community - the Velama page prints పద్మనాయక, which is a different compound.
NAMES_FINGERPRINT = "4ab98854036bb17a5a1c49835963301cabc6e7416fc8ede76eef918a9d8d1a99"
MAP_ROWS = 192
NAMED_ROWS = 157

#: How many rows a native Telugu speaker has read. Zero on 23 December 2026: the map
#: is complete and unreviewed, and that is the number to quote, not NAMED_ROWS.
NATIVE_READ_ROWS = 0

#: The source id beside each row, as signed off. A row may change its id, but only in a
#: commit that moves this hash too, which is what makes the change visible in review.
SOURCE_ID_FINGERPRINT = "6c7ee3dad60936bb84784803597d83fe3a4033c2cf7822882ac9096de79514d1"
ENGLISH_ROWS = (
    "Bant", "Dhanujaya", "Dhobi", "Gampa Kamma", "Ganjam Reddy", "Godachati Kamma",
    "Gopala", "Gudati Reddy", "Hatagar", "Illuvellani Kamma", "Kabbili", "Madiga Dasari",
    "Mala Ayawaru", "Namdev Darji", "Padma Velama", "Pakanati Reddy", "Pandava Kalinga",
    "Pedakanti Reddy", "Penta Telaga", "Pokanati Reddy", "Raju Balija", "Renati Reddy",
    "Sadar", "Sadhu Balija", "Samban", "Sarindla", "Shimpi", "Silavanth", "Sistla",
    "Vaidiki Brahmin (Mulakanadu)", "Vaidiki Brahmin (Telaganya)", "Vaidiki Brahmin (Venginadu)",
    "Vaniyan", "Vanniyar Raju", "Velnati Reddy",
)


def names_fingerprint() -> str:
    """One hash over every (parent, value, printed name) in the map, order-independent."""
    rows = sorted((parent, value, L.telugu_for(parent, value)) for parent, value in L.ALL_VALUES)
    return hashlib.sha256("\n".join("\t".join(row) for row in rows).encode("utf-8")).hexdigest()



def catalogue_pairs():
    """(parent, value) for every Hindu sub-community the catalogue offers."""
    data = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    return [
        (parent, value)
        for parent, values in (data.get("hindu_subcastes") or {}).items()
        for value in values
    ]


def map_body() -> str:
    start = MAP_SOURCE.index("SUBCASTE_TELUGU: Dict[str, Dict[str, str]] = {")
    return MAP_SOURCE[start:].split("\n}\n", 1)[0]


def declared_pairs():
    """(parent, value) as written in the source, so a duplicate is still visible."""
    pairs, parent = [], None
    for line in map_body().splitlines():
        stripped = line.strip()
        if re.fullmatch(r'"[^"]+": \{', stripped):
            parent = stripped.split('":')[0].strip('"')
        elif re.fullmatch(r'"[^"]+": "[^"]*",.*', stripped) and parent:
            pairs.append((parent, stripped.split('"')[1]))
    return pairs


class SubCommunityLabelTests(unittest.TestCase):
    def test_every_catalogue_value_has_a_row_and_every_row_is_a_catalogue_value(self) -> None:
        expected = {pair for pair in catalogue_pairs() if pair[1] not in L.PREFERENCE_LABELS}
        actual = set(declared_pairs())
        self.assertEqual(sorted(expected - actual), [], "catalogue values with no Telugu row")
        self.assertEqual(sorted(actual - expected), [], "map rows that are not catalogue values")

    def test_no_value_is_declared_twice(self) -> None:
        duplicates = sorted(p for p, n in Counter(declared_pairs()).items() if n > 1)
        self.assertEqual(duplicates, [], "declared more than once in SUBCASTE_TELUGU: %s" % duplicates)

    def test_the_catalogue_itself_declares_no_value_twice(self) -> None:
        """JSON.parse keeps the last duplicate silently, so read the raw text, not the dict."""
        raw = CATALOGUE.read_text(encoding="utf-8")
        start = raw.index('"hindu_subcastes"')
        body = raw[start:].split("\n  }", 1)[0]
        pairs, parent = [], None
        for line in body.splitlines():
            stripped = line.strip()
            if re.fullmatch(r'"[^"]+": \[', stripped):
                parent = stripped.split('":')[0].strip('"')
                continue
            if stripped.startswith("]"):
                parent = None
                continue
            if parent and re.fullmatch(r'"[^"]+",?', stripped):
                pairs.append((parent, stripped.strip(",").strip('"')))
        # A value may legitimately sit under two parents (Koppula Velama, Raju (Any),
        # Velama (Any)); what must never happen is the same value twice under one parent.
        duplicates = sorted(p for p, n in Counter(pairs).items() if n > 1)
        self.assertEqual(duplicates, [], "declared twice under one parent in hindu_subcastes: %s" % duplicates)

    def test_every_row_prints_something_and_telugu_rows_are_telugu(self) -> None:
        for parent, subcaste in sorted(L.ALL_VALUES):
            printed = L.telugu_for(parent, subcaste)
            self.assertTrue(printed.strip(), "%s / %s prints nothing" % (parent, subcaste))
            if printed != subcaste:
                self.assertTrue(
                    TELUGU.search(printed),
                    "%s / %s maps to a non-Telugu value: %r" % (parent, subcaste, printed),
                )

    def test_unsourced_is_exactly_the_rows_still_in_english(self) -> None:
        english = {(p, s) for p, s in L.ALL_VALUES if L.telugu_for(p, s) == s}
        self.assertEqual(sorted(L.UNSOURCED), sorted(english))

    def test_preference_labels_are_catalogue_values_and_are_not_in_the_map(self) -> None:
        catalogue_values = {v for _, v in catalogue_pairs()}
        self.assertEqual(sorted(L.PREFERENCE_LABELS - catalogue_values), [],
                         "PREFERENCE_LABELS names a value the catalogue does not carry")
        mapped = {s for _, s in L.ALL_VALUES}
        self.assertEqual(sorted(L.PREFERENCE_LABELS & mapped), [],
                         "a preference label is also a mapped community name")

    def test_no_two_communities_share_a_telugu_name_by_accident(self) -> None:
        """One Telugu name for two communities is a silent merge.

        The map is keyed by (parent, value), so a row copied from its neighbour and left
        behind would name one community with another's word, and every count would stay
        the same. Three pairs share a name because they are one name spelled two ways,
        or two labels for one idea; SHARED_NAMES declares them, and anything else that
        shares a name is a defect rather than a decision.

        Unsourced rows are excluded because they print their own English value.
        """
        by_name: dict[str, set[str]] = {}
        for parent, value in sorted(L.ALL_VALUES):
            printed = L.telugu_for(parent, value)
            if printed == value:
                continue
            by_name.setdefault(printed, set()).add(value)

        shared = {name: tuple(sorted(values)) for name, values in by_name.items() if len(values) > 1}
        self.assertEqual(shared, dict(L.SHARED_NAMES),
                         "a Telugu name is shared by communities that are not declared as one name")

    def test_the_frontend_copy_is_the_same_map(self) -> None:
        """The card is rendered by the frontend, so there are two copies.

        Two copies is how the backend and frontend caste maps came to disagree in ten
        places. This one cannot: the frontend file is compared to this map row by row,
        and a row edited on one side alone fails here.
        """
        source = FRONTEND_MAP.read_text(encoding="utf-8")
        start = source.index("SUBCOMMUNITY_TELUGU: Record<string, Record<string, string>> = {")
        body = source[start:].split("\n};", 1)[0]
        pairs, parent = {}, None
        for line in body.splitlines():
            stripped = line.strip()
            match = re.fullmatch(r'"([^"]+)": \{', stripped)
            if match:
                parent = match.group(1)
                continue
            match = re.fullmatch(r'"([^"]+)": "([^"]*)",', stripped)
            if parent and match:
                pairs[(parent, match.group(1))] = match.group(2)
        backend_pairs = {(p, s): L.telugu_for(p, s) for p, s in L.ALL_VALUES}
        missing = sorted(set(backend_pairs) - set(pairs))
        extra = sorted(set(pairs) - set(backend_pairs))
        self.assertEqual(missing, [], "rows the frontend map is missing: %s" % missing)
        self.assertEqual(extra, [], "rows only the frontend map has: %s" % extra)
        differing = sorted(
            (key, backend_pairs[key], pairs[key])
            for key in backend_pairs
            if pairs.get(key) != backend_pairs[key]
        )
        self.assertEqual(differing, [], "rows the two maps disagree on: %s" % differing)

    def test_the_counts_are_the_ones_the_register_records(self) -> None:
        """The count is the guard the row-by-row checks cannot be.

        Set equality against the catalogue catches a row added or removed on one side
        only. A row removed from both the map and the catalogue passes that check and
        quietly shrinks what the site offers, so the register pins the numbers the names
        were signed off at, and the list of rows that still print English, which is the
        gap a member sees on the card. Filling one in is a deliberate edit here too.
        """
        self.assertEqual(len(L.ALL_VALUES), MAP_ROWS,
                         "the map no longer carries the number of rows it was signed off with")
        named = [(p, s) for p, s in L.ALL_VALUES if L.telugu_for(p, s) != s]
        english = sorted(s for p, s in L.ALL_VALUES if L.telugu_for(p, s) == s)
        self.assertEqual(len(named), NAMED_ROWS, "the number of rows printing Telugu changed")
        self.assertEqual(len(english), len(ENGLISH_ROWS), "the number of rows printing English changed")
        self.assertEqual(english, list(ENGLISH_ROWS),
                         "the set of rows still printing English changed")

    def test_every_telugu_row_says_whether_a_native_speaker_read_it(self) -> None:
        """The review is data, not a comment, so it cannot drift away from the names.

        A missing entry is not the same as an empty one: an empty value says nobody has
        read the name, and a missing key would read as fine to anyone counting the ones
        that are there. Adding a Telugu row without deciding fails here, and a date that
        is not a date fails here too, so the reviewed count can be quoted safely.
        """
        telugu = {(p, s) for p, s in L.ALL_VALUES if L.telugu_for(p, s) != s}
        self.assertEqual(sorted(telugu - set(L.NATIVE_READ)), [],
                         "Telugu rows with no native-read entry: the flag is missing, not false")
        self.assertEqual(sorted(set(L.NATIVE_READ) - telugu), [],
                         "NATIVE_READ names a row that does not print Telugu")
        bad = sorted(key for key, value in L.NATIVE_READ.items()
                     if value and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value))
        self.assertEqual(bad, [], "a native-read date is not an ISO date: %s" % bad)

    def test_the_reviewed_count_is_the_one_this_test_records(self) -> None:
        read = sum(1 for value in L.NATIVE_READ.values() if value)
        self.assertEqual(read, NATIVE_READ_ROWS,
                         "the number of rows a native speaker has read changed")

    def test_a_name_cannot_change_without_editing_this_test(self) -> None:
        """A changed name is a public statement about people's identity.

        Every other check here compares the map to something that moves with it: the
        catalogue, the frontend copy, the row count. A name edited in place satisfies all
        of them, and a wrong community name is invisible on the card. This pins the whole
        map to one hash, so a name can only change in a commit that also updates
        NAMES_FINGERPRINT, where the change is in the diff for someone to read.
        """
        self.assertEqual(names_fingerprint(), NAMES_FINGERPRINT,
                         "a sub-community name changed; if that was deliberate, update NAMES_FINGERPRINT")
    def test_every_telugu_row_cites_its_source(self) -> None:
        """A source that lives only in a register is a source the next person will not check.

        Until 22 December the register carried the attribution for most rows and the map
        carried it for 32, so a reader opening the map alone could verify one row in five.
        Every Telugu row now names its source id in the comment beside it, and this fails
        if a row loses it, which is what happens when a row is edited in a hurry.
        """
        cited = set(re.findall(r'^\s*"([^"]+)": "[^"]*",\s*#\s*S\d+', MAP_SOURCE, flags=re.MULTILINE))
        uncited = sorted(value for parent, value in L.ALL_VALUES
                         if L.telugu_for(parent, value) != value and value not in cited)
        self.assertEqual(uncited, [], "Telugu rows with no source id in their comment: %s" % uncited)
    def _cited(self):
        return re.findall(r'^\s*"([^"]+)": "[^"]*",\s*#\s*(S\d+)', MAP_SOURCE, flags=re.MULTILINE)

    def test_every_cited_source_id_exists_in_the_register(self) -> None:
        """A citation is only worth having if it resolves.

        This is the guard that was missing until 22 December: the map cited ids, the ids
        lived only in a delivered table, and nothing compared the two. A typo or a made-up
        id passed every test. Now a row may not cite an id the register does not carry.
        """
        unknown = sorted({sid for _, sid in self._cited()} - set(SRC.SOURCES))
        self.assertEqual(unknown, [], "source ids cited in the map but missing from the register: %s" % unknown)

    def test_no_register_entry_goes_uncited(self) -> None:
        """The other direction: a source nobody cites is a source nobody can check.

        An entry left here after its last row moved is how a register turns into a list of
        things we once read. It goes when its last row goes.
        """
        cited = {sid for _, sid in self._cited()}
        uncited = sorted(set(SRC.SOURCES) - cited - SRC.UNCITED_OK)
        self.assertEqual(uncited, [], "register entries that no row cites: %s" % uncited)
        stale = sorted(cited & SRC.UNCITED_OK)
        self.assertEqual(stale, [], "entries excused as uncited that a row now cites: %s" % stale)

    def test_each_row_cites_the_same_source_it_did_before(self) -> None:
        """Changing S39 to S12 leaves both ids real and the citation wrong.

        The existence check cannot catch that, and neither can any count: the row still
        cites a source, the source still exists, and the name is now attributed to the
        wrong page. This pins the row -> id pairs, so an id can only move in a commit that
        moves the hash, where the change is in the diff for someone to read.
        """
        pairs = sorted(self._cited())
        digest = hashlib.sha256("\n".join("%s\t%s" % pair for pair in pairs).encode("utf-8")).hexdigest()
        self.assertEqual(digest, SOURCE_ID_FINGERPRINT,
                         "a row changed which source it cites; if that was deliberate, update SOURCE_ID_FINGERPRINT")
    def test_rows_whose_name_is_not_telugu_print_english(self) -> None:
        """A Kannada, Tamil or Marathi name is correct in English.

        "No Telugu source" and "not a Telugu name" are different facts, and only the first
        is a gap. The rows in NOT_TELUGU are named in another language, so a Telugu
        spelling of them would be our transliteration rather than anyone's name. This test
        holds them in English and holds the set to rows that exist, so nobody reopens them
        as missing and nobody quietly makes one Telugu.

        Membership claims the other language is established, so a row whose language is
        unestablished is not in the set (Silavanth). Its display is still pinned - every
        English row is in ENGLISH_ROWS above - which is the right split: the display is a
        decision we have made, the language is a fact we have not established.
        """
        printed = {value: L.telugu_for(parent, value) for parent, value in L.ALL_VALUES
                   if value in L.NOT_TELUGU}
        missing = sorted(value for value in L.NOT_TELUGU if value not in printed)
        self.assertEqual(missing, [], "NOT_TELUGU names rows the map does not carry: %s" % missing)
        made_telugu = sorted(value for value, out in printed.items() if out != value)
        self.assertEqual(made_telugu, [], "rows whose name is not Telugu that now print Telugu: %s" % made_telugu)

if __name__ == "__main__":
    unittest.main(verbosity=2)
