"""The occupation select on the Telugu registration page prints Telugu, not English.

Nine options sat under a Telugu label with English text, so the Telugu page offered an English
dropdown under a Telugu heading. The Telugu half is the everyday word a Telangana speaker writes:
the loanwords (ఇంజనీర్, బ్యాంక్, డాక్టర్, టీచర్, ప్రైవేట్) are what people say, where the correct
form words (వైద్యుడు, ఉపాధ్యాయుడు, వ్యవసాయదారుడు) are what a government form prints. The English
half stays Latin on all nine, because the slash exists so a slow reader can lean on the English and
it stops working the moment the English half becomes Telugu.

ప్రభుత్వ ఉద్యోగం was chosen over the more colloquial సర్కారు ఉద్యోగం, and the reason is worth keeping
where the next editor will read it: a form option is read before it is said, and ప్రభుత్వ ఉద్యోగం is
unambiguous to every Telugu reader including one who has never seen the English. సర్కారు ఉద్యోగం is the
spoken form and it was the alternative, not a mistake; do not "improve" this without that reason.

The option VALUE is not touched by any of this. It stays the canonical English string the backend
stores, which is the same split the homemaker option on this select already uses.

Two code points decide whether a reviewer is reading the string that was agreed:
డాక్టర్ opens with U+0C21 (డ) while ఉద్యోగం and విద్యార్థి carry U+0C26 (ద); and సాఫ్ట్వేర్ opens
with U+0C38 (స) while ఇంజనీర్ carries U+0C28 (న). Those pairs are a pixel apart on some fonts, so
this test reads code points rather than trusting the glyphs in a screenshot. It also fails if a
zero-width non-joiner appears in any of the nine: an invisible character inside a dropdown option is
a matching hazard, and the strings render correctly without one.

Run: python backend/test_register_occupation_labels.py
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
REGISTER = BACKEND_DIR.parent / "frontend" / "src" / "app" / "(telugu)" / "register" / "page-client.tsx"

#: canonical value the backend stores -> (Telugu half, English half). The Telugu half is what the
#: option prints before the slash; the English half is what follows it.
LABELS = {
    "Software Engineer": ("సాఫ్ట్వేర్ ఇంజనీర్", "IT"),
    "Govt Employee (Central / State)": ("ప్రభుత్వ ఉద్యోగం", "PSU"),
    "Bank Officer / PO / Manager": ("బ్యాంక్ ఉద్యోగం", "Finance"),
    "Doctor / Physician": ("డాక్టర్", "Healthcare"),
    "Teacher / School Faculty": ("టీచర్", "Professor"),
    "Business Owner / Entrepreneur": ("వ్యాపారం", "Self Employed"),
    "Farmer / Farm Owner": ("రైతు", "Agriculture"),
    "Private Sector": ("ప్రైవేట్ ఉద్యోగం", "Private Sector"),
    "Not Working / Student": ("విద్యార్థి", "Looking for Job"),
}

#: The Quick job picks row, one screen below the select: stored value -> (chip text in Telugu, today's
#: English). A chip is a tap target rather than a label with a second half, so these carry no slash.
CHIPS = {
    "Software Engineer": ("సాఫ్ట్వేర్ ఇంజనీర్", "Software Engineer"),
    "Govt Employee (Central / State)": ("ప్రభుత్వ ఉద్యోగం", "Govt Employee"),
    "Doctor / Physician": ("డాక్టర్", "Doctor"),
    "Teacher / School Faculty": ("టీచర్", "Teacher / Faculty"),
    "Business Owner / Entrepreneur": ("వ్యాపారం", "Business Owner"),
    "Farmer / Farm Owner": ("రైతు", "Farmer / Agri"),
    "Private Sector Professional": ("ప్రైవేట్ ఉద్యోగం", "Private Job"),
}

TELUGU = re.compile(r"[\u0C00-\u0C7F]")

# The pair the option renders, so the assertions read the source and not this file's table.
PAIR = re.compile(r'^\{T\(\s*"((?:[^"\\]|\\.)*)"\s*,\s*"((?:[^"\\]|\\.)*)"\s*\)\}$')
LATIN_RUN = re.compile(r"[A-Za-z]{2,}")


class RegisterOccupationLabels(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source = REGISTER.read_text(encoding="utf-8")

    def _option(self, value: str) -> str | None:
        match = re.search(
            r'<option value="%s">(.*?)</option>' % re.escape(value), self.source, re.S)
        return match.group(1).strip() if match else None

    def test_each_of_the_nine_options_prints_telugu_through_the_copy_helper(self) -> None:
        missing, english_only, wrong = [], [], []
        for value, (te, en) in LABELS.items():
            body = self._option(value)
            if body is None:
                missing.append(value)
                continue
            if not body.startswith("{T("):
                english_only.append(value)
                continue
            if not (te in body and en in body):
                wrong.append((value, body))
        self.assertEqual(missing, [], "option values the select no longer carries: %s" % missing)
        self.assertEqual(english_only, [],
                         "options still printing one English string: %s" % english_only)
        self.assertEqual(wrong, [], "options whose text is not the agreed pair: %s" % wrong)

    def test_the_option_values_are_the_canonical_english_the_backend_stores(self) -> None:
        """The visible text changes; the stored value must not."""
        for value in LABELS:
            self.assertIsNotNone(self._option(value),
                                 "the canonical value %r is gone from the select" % value)

    def test_the_telugu_half_carries_no_latin_and_the_english_half_stays_latin(self) -> None:
        """The Telugu page reads Telugu, the English page reads English.

        This used to require a " / " separator carrying an English gloss inside the Telugu
        half. The gloss was never house style - it was a convenience that lived inside one
        string, and i18n-money-copy is right to refuse it: a Telugu visitor reading
        "ప్రైవేట్ ఉద్యోగం / Private Sector" is being told the site assumes they cannot read
        the Telugu it just wrote. T() already gives an English visitor the English string in
        Latin script.

        So the assertion is the stronger one that guard wants, and it is made against the
        source rather than against this file's own table: the Telugu half is Telugu script
        with no Latin run at all, and the English half is Latin.
        """
        for value in LABELS:
            body = self._option(value) or ""
            pair = PAIR.match(body)
            self.assertIsNotNone(pair, "%r is not a T(telugu, english) pair: %s" % (value, body))
            te, en = pair.group(1), pair.group(2)
            self.assertIsNotNone(TELUGU.search(te),
                                 "the first half of %r is not Telugu: %s" % (value, te))
            self.assertIsNone(LATIN_RUN.search(te),
                              "the Telugu half of %r carries a Latin run, which is the gloss "
                              "this test refuses: %s" % (value, te))
            self.assertIsNone(TELUGU.search(en),
                              "the English half of %r became Telugu: %s" % (value, en))

    def test_the_two_pairs_that_get_misread_are_the_code_points_we_agreed(self) -> None:
        self.assertEqual(LABELS["Doctor / Physician"][0][0], "\u0C21",
                         "డాక్టర్ no longer opens with U+0C21")
        for value in ("Govt Employee (Central / State)", "Not Working / Student"):
            self.assertIn("\u0C26", LABELS[value][0],
                          "%r should carry ద as U+0C26" % value)
        self.assertEqual(LABELS["Software Engineer"][0][0], "\u0C38",
                         "సాఫ్ట్వేర్ no longer opens with U+0C38")
        self.assertIn("\u0C28", LABELS["Software Engineer"][0],
                      "ఇంజనీర్ should carry న as U+0C28")
        for value, (te, _) in LABELS.items():
            self.assertNotIn("\u200C", te,
                             "%r carries a zero-width non-joiner; nothing invisible goes in a select" % value)


class QuickJobPickChips(unittest.TestCase):
    """The chips under the occupation field are the same defect as the select, one screen lower.

    A chip has no room for a slash and no second half, so each carries one Telugu phrase and the
    English it replaces stays only as the branch a non-Telugu reader would never see on this route.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = REGISTER.read_text(encoding="utf-8")

    def _chip(self, value: str) -> str | None:
        match = re.search(r'\{\s*l:\s*([^{}]+?)\s*,\s*v:\s*"%s"\s*\}' % re.escape(value), self.source)
        return match.group(1).strip() if match else None

    def test_every_chip_prints_telugu_with_the_english_kept_as_the_other_branch(self) -> None:
        missing, plain, wrong = [], [], []
        for value, (te, en) in CHIPS.items():
            body = self._chip(value)
            if body is None:
                missing.append(value)
                continue
            if not body.startswith("te ?"):
                plain.append(value)
                continue
            if te not in body or en not in body:
                wrong.append((value, body))
        self.assertEqual(missing, [], "chips whose stored value is gone: %s" % missing)
        self.assertEqual(plain, [], "chips still printing one English label: %s" % plain)
        self.assertEqual(wrong, [], "chips whose text is not the agreed pair: %s" % wrong)

    def test_a_chip_carries_no_slash(self) -> None:
        """A chip is a tap target, not a label with a second half."""
        for value, (te, _) in CHIPS.items():
            self.assertNotIn("/", te, "the chip for %r grew a slash: %s" % (value, te))

    def test_the_chips_carry_the_same_code_points_as_the_select(self) -> None:
        self.assertEqual(CHIPS["Doctor / Physician"][0][0], "\u0C21",
                         "డాక్టర్ no longer opens with U+0C21 on the chip")
        self.assertIn("\u0C26", CHIPS["Govt Employee (Central / State)"][0])
        self.assertEqual(CHIPS["Software Engineer"][0][0], "\u0C38")
        self.assertIn("\u0C28", CHIPS["Software Engineer"][0])
        for value, (te, _) in CHIPS.items():
            self.assertNotIn("\u200C", te, "chip %r carries a zero-width non-joiner" % value)


class TheRestOfTheEnglishSurfacesOnThisPage(unittest.TestCase):
    """Four surfaces were English-only on a Telugu page, and four were Telugu-only on an English one.

    Three of the four English ones were already solved in this codebase: EDUCATION_TELUGU and
    SALARY_TELUGU existed in telugu-data.ts, were imported at the top of this page and were unused,
    while the matches page read them. That is a wiring gap rather than a translation gap, which is
    why these assertions are about which map a select reads rather than about new strings.

    The reverse rule is the mirror of the one the select test holds: an English half that contains
    Telugu is the same defect facing the other way, and it fails here.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = REGISTER.read_text(encoding="utf-8")
        cls.data = (BACKEND_DIR.parent / "frontend" / "src" / "lib" / "telugu-data.ts").read_text(encoding="utf-8")

    def test_both_education_selects_read_the_telugu_map(self) -> None:
        self.assertEqual(self.source.count("{te ? (EDUCATION_TELUGU[e] || e) : e}"), 2,
                         "an education select is still printing raw English degree names")

    def test_every_education_value_the_select_offers_has_a_telugu_entry(self) -> None:
        """The map is derived from the categories rather than hand-listed, and every item has a te.

        EDUCATION_TELUGU looks like a short list of abbreviations until you read the loop under it:
        it folds EDUCATION_CATEGORIES in, so all 39 values the select offers are covered. This test
        holds the derivation and the coverage, because a hand-written map would drift the first time
        a degree was added and the loop is the only reason it does not.
        """
        categories = self.data[self.data.index("EDUCATION_CATEGORIES"):self.data.index("export const EDUCATIONS")]
        pairs = re.findall(r'en:\s*"([^"]+)",\s*te:\s*"([^"]*)"', categories)
        self.assertGreaterEqual(len(pairs), 30, "the education categories stopped carrying Telugu")
        empty = [en for en, te in pairs if not te.strip()]
        self.assertEqual(empty, [], "education values with an empty Telugu entry: %s" % empty)
        self.assertIn("map[item.en] = item.te", self.data,
                      "EDUCATION_TELUGU no longer derives its entries from EDUCATION_CATEGORIES")

    def test_the_salary_select_reads_the_telugu_map(self) -> None:
        self.assertIn("{te ? (SALARY_TELUGU[s] || s) : s}", self.source,
                      "the salary select is still printing raw English ranges")

    def test_a_height_is_read_in_telugu_units(self) -> None:
        """A height is the one field a member reads to check a number, so the unit words matter."""
        self.assertRegex(self.data, r"export function heightLabel\(h: string, te",
                         "heightLabel takes no language argument, so every page gets English units")
        self.assertIn("అడుగులు", self.data, "heightLabel has no Telugu unit words")
        self.assertIn("అంగుళాలు", self.data)
        self.assertIn("సెం.మీ", self.data)
        self.assertEqual(self.source.count("heightLabel(h, te)"), 2,
                         "a height select on the register page does not pass the language")

    def test_the_referral_input_has_a_telugu_accessible_name(self) -> None:
        self.assertNotIn('aria-label="Referral code"', self.source,
                         "the referral input still names itself in English to a screen reader")
        self.assertIn('aria-label={te ? "రెఫరల్ కోడ్" : "Referral code"}', self.source)

    def test_the_placeholders_go_through_the_copy_helper_without_telugu_in_the_english_half(self) -> None:
        """The mirror rule: English mode must not show Telugu, just as Telugu mode must not show English."""
        for te in ("మీరు ఉపయోగించే పేరు నమోదు చేయండి", "వర్తిస్తే మీ స్వంత వివరణ నమోదు చేయండి", "జిల్లా ఎంచుకోండి…"):
            self.assertNotIn('placeholder="%s"' % te, self.source,
                             "a placeholder is still a bare Telugu string, so English mode shows Telugu")
        for match in re.finditer(r'placeholder=\{T\("([^"]*)",\s*"([^"]*)"\)\}', self.source):
            self.assertIsNone(TELUGU.search(match.group(2)),
                              "the English half of a placeholder contains Telugu: %r" % (match.group(2),))


if __name__ == "__main__":
    unittest.main(verbosity=2)
