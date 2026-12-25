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


# ---------------------------------------------------------------------------
# Every T(telugu, english) pair on the register page, not only the option table.
#
# The occupation test above grew out of a census that read only plain
# double-quoted pairs, so every pair whose Telugu half is a template literal or a
# JSX fragment was invisible to it: the caste/community message, the community
# group sentence and the credits line were never counted, and the count of
# "35 pairs" that the census reported was a count of what its own regex could
# see. The scan below reads the source with a small lexer instead, so a pair is a
# pair whether its halves are strings, template literals or JSX, and a comma
# inside `${...}` no longer splits a half in two.
#
# THE RULE, in one sentence: in a T(telugu, english) pair the Telugu half carries
# no English prose - a Latin word may stand there only when the Latin IS the
# value, which on this page means a name or an identifier written with a capital
# (WhatsApp, Telegram) or in capitals (TSAP, OTP, QR, HD, JPG, NRI, TCS), and
# never a lower-case English word or a bracket around English.
#
# That is a category and not a list, which is the point: no word is named for the
# guard to pass, so a new brand or a new acronym passes on its shape and a new
# gloss fails on its shape. The mechanical test the category encodes is the one
# the ruling gave: if removing the Latin would change what the member is told to
# type or name, the Latin is a value; if removing it only removes a translation,
# it is a gloss. A translation is written in lower case English; a value is a
# name or an identifier, and names and identifiers are capitalised.
#
# What this does NOT catch, on purpose: tier 1's shape, a warning that quotes a
# label. That one is fixed by construction now - the sentence and the option read
# HOMEMAKER_LABEL, so they cannot drift - and a rule that looked for quoted
# English would fail on the brand names the page is allowed to keep.
#
# WHAT A GREEN RUN MEANS, so nobody reads it as more: no pair on these pages
# duplicates its own English half. It does not mean the Telugu copy is easy to
# read. Which English words the Telugu copy keeps, and whether a kept word is
# written in Latin letters or in Telugu script, is a different rule with a
# different home - docs/telugu-vocabulary.json, enforced by
# scripts/telugu-vocabulary.test.mjs. A page can pass this guard and still be too
# deep, and it can fail this guard while every word in it is the settled one.
#
# THIS FILE MUST STAY IN backend/ AND NOT MOVE INTO backend/tests/: ci.yml runs
# backend/test_*.py as scripts (scripts/run-backend-scripts.sh, which fails on a
# file that exits non-zero, reports zero tests or prints nothing) and runs
# backend/tests/test_*.py under pytest, so a tidy-up into tests/ would turn a
# guard that runs into a file that defines its tests and calls none of them.
# ---------------------------------------------------------------------------

T_CALL = re.compile(r"(?<![A-Za-z0-9_$.])T\(")
LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z0-9'\u2019\-]*")
TELUGU = re.compile(r"[\u0C00-\u0C7F]")


def _call_arguments(source: str, open_paren: int) -> list[str]:
    """The source text of each argument of the call whose '(' is at open_paren.

    A lexer rather than a regex, because the halves this page actually writes are
    template literals with `${...}` inside them, JSX fragments with commas in
    their text, and calls with a trailing comma. Each of those broke a regex.
    """
    i, n = open_paren + 1, len(source)
    depth = 0
    stack: list[tuple[str, int]] = []  # ("tmpl"|"interp", depth when it opened)
    args: list[str] = []
    start = i
    while i < n:
        c = source[i]
        if stack and stack[-1][0] == "tmpl":
            if c == "\\":
                i += 2
                continue
            if c == "`":
                stack.pop()
                i += 1
                continue
            if c == "$" and source[i + 1:i + 2] == "{":
                stack.append(("interp", depth))
                depth += 1
                i += 2
                continue
            i += 1
            continue
        if c in "\"'":
            quote = c
            i += 1
            while i < n:
                if source[i] == "\\":
                    i += 2
                    continue
                if source[i] == quote:
                    i += 1
                    break
                i += 1
            continue
        if c == "`":
            stack.append(("tmpl", depth))
            i += 1
            continue
        if c in "([{":
            depth += 1
            i += 1
            continue
        if c in ")]}":
            if stack and stack[-1][0] == "interp" and depth == stack[-1][1] + 1:
                depth -= 1
                stack.pop()
                i += 1
                continue
            if depth == 0 and c == ")":
                args.append(source[start:i])
                return args
            depth -= 1
            i += 1
            continue
        if c == "," and depth == 0:
            args.append(source[start:i])
            start = i + 1
            i += 1
            continue
        i += 1
    return args


def _without_dynamic(text: str) -> str:
    """Drop `${...}` interpolations, JSX `{...}` expressions, tags and entities.

    None of them is copy: they are the values the copy interpolates, and reading
    them as English is what made the census count `${community.noun}` as a gloss.
    """
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        if text[i] == "$" and text[i + 1:i + 2] == "{":
            depth, i = 1, i + 2
            while i < n and depth:
                if text[i] == "{":
                    depth += 1
                elif text[i] == "}":
                    depth -= 1
                i += 1
            out.append(" ")
            continue
        if text[i] == "{":
            depth, i = 1, i + 1
            while i < n and depth:
                if text[i] == "{":
                    depth += 1
                elif text[i] == "}":
                    depth -= 1
                i += 1
            out.append(" ")
            continue
        out.append(text[i])
        i += 1
    joined = "".join(out)
    joined = re.sub(r"<[^>]*>", " ", joined)
    return re.sub(r"&[a-zA-Z]+;", " ", joined)


def gloss_problems(telugu_half: str) -> list[str]:
    """Why this Telugu half carries English prose, or [] when it carries none."""
    prose = _without_dynamic(telugu_half)
    problems: list[str] = []
    for word in LATIN_WORD.findall(prose):
        if word.isupper():          # TSAP, OTP, QR, HD, JPG, NRI, TCS
            continue
        if word[0].isupper():       # WhatsApp, Telegram: a name with no Telugu form
            continue
        problems.append("lower-case English word %r" % word)
    for bracket in re.findall(r"\(([^()]*)\)", prose):
        if not re.search(r"[A-Za-z]", bracket):
            continue
        if bracket.strip().isupper():   # an identifier in brackets is still the value
            continue
        problems.append("English in brackets %r" % bracket.strip())
    return problems


def t_pairs(path: Path) -> list[tuple[int, str, str]]:
    """(line, Telugu half, English half, half-is-a-literal) for every T() pair."""
    source = path.read_text(encoding="utf-8")
    pairs = []
    for match in T_CALL.finditer(source):
        args = [a for a in _call_arguments(source, match.end() - 1) if a.strip()]
        if len(args) < 2:
            continue
        half = args[0].strip()
        line = source.count("\n", 0, match.start()) + 1
        # A half that is an expression rather than a literal (T(option.te, option.en))
        # is a value the table already carries, not copy written on this page, so it
        # is counted here and judged nowhere.
        pairs.append((line, half, args[1].strip(), half[:1] in "\"'`<"))
    return pairs


REGISTER_PAGE = BACKEND_DIR.parent / "frontend" / "src" / "app" / "(telugu)" / "register" / "page-client.tsx"
ACCOUNT_PAGE = BACKEND_DIR.parent / "frontend" / "src" / "app" / "(telugu)" / "me" / "page-client.tsx"


class EveryPairOnTheRegisterPage(unittest.TestCase):
    """The gloss class is a page-wide rule, not an option-table rule."""

    def test_the_rule_reads_shape_not_words(self) -> None:
        """The rule itself, held to a gloss, a brand, an acronym and a value."""
        self.assertTrue(gloss_problems("మతం ఎంచుకోండి (Select religion)"),
                        "a parenthetical English gloss must fail")
        self.assertTrue(gloss_problems("నా saved searches"),
                        "a lower-case English phrase inside Telugu must fail")
        self.assertTrue(gloss_problems("కుజ దోషం (సభ్యుడు నమోదు చేసిన reference)"),
                        "a single lower-case English word must fail")
        self.assertTrue(gloss_problems("ఉద్యోగం ఎంచుకోండి (Optional)"),
                        "a bracket around a capitalised English word is still English")
        self.assertEqual(gloss_problems("ఫోన్ OTP వెరిఫై అయింది"), [], "an acronym is the value")
        self.assertEqual(gloss_problems("ఇతర రాష్ట్రం / NRI"), [], "an acronym is the value")
        self.assertEqual(gloss_problems("ఈ సమాజం Telegram / WhatsApp లో ఉన్నాయి"), [],
                         "a name the site cannot write in Telugu is the value")
        self.assertEqual(gloss_problems("ఉదా: TCS, ప్రభుత్వం, వ్యాపారం"), [],
                         "an example the member types is the value")
        self.assertEqual(gloss_problems("మీ ${community.noun} పేరు నమోదు చేయండి"), [],
                         "an interpolation is not copy")

    def test_the_scan_reaches_every_pair_in_the_file(self) -> None:
        """A scan that quietly stopped early would pass on the pairs it never read."""
        for path in (REGISTER_PAGE, ACCOUNT_PAGE):
            source = path.read_text(encoding="utf-8")
            calls = len(T_CALL.findall(source))
            pairs = len(t_pairs(path))
            self.assertEqual(pairs, calls,
                             "%s: the lexer read %d pairs out of %d T() calls"
                             % (path.name, pairs, calls))

    def test_no_pair_on_the_register_page_carries_english_inside_the_telugu_half(self) -> None:
        hits = []
        for line, telugu_half, english_half, literal in t_pairs(REGISTER_PAGE):
            if not literal:
                continue
            problems = gloss_problems(telugu_half)
            if problems:
                hits.append("register/page-client.tsx:%d %s in %s || %s"
                            % (line, "; ".join(problems), telugu_half[:90], english_half[:60]))
        self.assertEqual(hits, [], "the Telugu half carries English prose: write the Telugu half in Telugu; "
                                   "T() already hands an English reader the English half")

    def test_no_pair_on_the_account_page_carries_english_inside_the_telugu_half(self) -> None:
        hits = []
        for line, telugu_half, english_half, literal in t_pairs(ACCOUNT_PAGE):
            if not literal:
                continue
            problems = gloss_problems(telugu_half)
            if problems:
                hits.append("me/page-client.tsx:%d %s in %s || %s"
                            % (line, "; ".join(problems), telugu_half[:90], english_half[:60]))
        self.assertEqual(hits, [], "the Telugu half carries English prose: write the Telugu half in Telugu; "
                                   "T() already hands an English reader the English half")


if __name__ == "__main__":
    unittest.main(verbosity=2)
