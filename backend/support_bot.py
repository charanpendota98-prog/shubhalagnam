"""
MANA VIVAHA SUPPORT BOT: RETRIEVER, GUARDS, REDACTION (Tier 0, no LLM)
======================================================================
Pure Python, standard library only, no network, no file or database access.
It takes one user message and returns one of:

  card          one approved KB card, shown as written
  did_you_mean  top two cards (two cards are close)
  unsure        "I am not sure" plus a human handoff offer
  refuse        legal / medical / financial / prediction / other-member / injection
  pii_warning   the user typed a secret; the message is masked

Matching works for English, Telugu script and Telugu typed in English letters
("Tenglish"):

  1. Telugu script is transliterated to Roman letters.
  2. Every word goes through a phonetic canonicalizer, so "regestration",
     "registration" and "రిజిస్ట్రేషన్" meet at one form.
  3. A Telugu suffix stripper and a colloquial synonym map fold word forms and
     everyday words ("dabbulu", "paisalu", "money") into shared concepts.
  4. BM25 ranks cards. Unknown words are fuzzy-matched against the KB vocabulary.
  5. A confidence gate uses coverage and the margin between the best two cards,
     not an absolute score.

The bot never calls a model. Anything it cannot match is reported as unsure.
"""
from __future__ import annotations

import difflib
import math
import re
import threading
import unicodedata
from collections import Counter
from typing import Dict, List, Optional, Tuple

import support_kb as KB

# ------------------------------------------------------------------ Telugu script -> Roman
_TE_VOWELS = {"అ": "a", "ఆ": "aa", "ఇ": "i", "ఈ": "ii", "ఉ": "u", "ఊ": "uu", "ఋ": "ru",
              "ఎ": "e", "ఏ": "ee", "ఐ": "ai", "ఒ": "o", "ఓ": "oo", "ఔ": "au"}
_TE_SIGNS = {"ా": "aa", "ి": "i", "ీ": "ii", "ు": "u", "ూ": "uu", "ృ": "ru",
             "ె": "e", "ే": "ee", "ై": "ai", "ొ": "o", "ో": "oo", "ౌ": "au"}
_TE_CONS = {"క": "k", "ఖ": "kh", "గ": "g", "ఘ": "gh", "ఙ": "n", "చ": "ch", "ఛ": "chh", "జ": "j",
            "ఝ": "jh", "ఞ": "n", "ట": "t", "ఠ": "th", "డ": "d", "ఢ": "dh", "ణ": "n", "త": "t",
            "థ": "th", "ద": "d", "ధ": "dh", "న": "n", "ప": "p", "ఫ": "ph", "బ": "b", "భ": "bh",
            "మ": "m", "య": "y", "ర": "r", "ఱ": "r", "ల": "l", "ళ": "l", "వ": "v", "శ": "sh",
            "ష": "sh", "స": "s", "హ": "h"}
_VIRAMA = "్"
_TE_MISC = {"ం": "m", "ః": "h", "ఁ": "n"}
_TE_DIGITS = {chr(0x0C66 + i): str(i) for i in range(10)}


def has_telugu(text: str) -> bool:
    return any("\u0c00" <= ch <= "\u0c7f" for ch in text)


def te_to_roman(text: str) -> str:
    out: List[str] = []
    chars = list(text)
    n = len(chars)
    i = 0
    while i < n:
        ch = chars[i]
        if ch in _TE_CONS:
            base = _TE_CONS[ch]
            nxt = chars[i + 1] if i + 1 < n else ""
            if nxt == _VIRAMA:
                out.append(base)
                i += 2
                continue
            if nxt in _TE_SIGNS:
                out.append(base + _TE_SIGNS[nxt])
                i += 2
                continue
            out.append(base + "a")
            i += 1
        elif ch in _TE_VOWELS:
            out.append(_TE_VOWELS[ch])
            i += 1
        elif ch in _TE_MISC:
            out.append(_TE_MISC[ch])
            i += 1
        elif ch in _TE_DIGITS:
            out.append(_TE_DIGITS[ch])
            i += 1
        elif ch in (_VIRAMA, "\u200c", "\u200d"):
            i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


# ------------------------------------------------------------------ canonicalizer
def canon(tok: str) -> str:
    """Phonetic skeleton: folds spelling variants of one sound (Tenglish, English, transliterated Telugu)."""
    t = tok.lower()
    t = t.replace("chh", "ch")
    for a in ("kh", "gh", "jh", "th", "dh", "bh", "ph"):
        t = t.replace(a, a[0])
    t = t.replace("sh", "s").replace("ch", "\x01")
    t = t.replace("ck", "k").replace("c", "k").replace("\x01", "c")
    t = t.replace("f", "p").replace("w", "v").replace("z", "j").replace("q", "k").replace("x", "ks")
    t = t.replace("y", "i") if len(t) > 1 else t
    t = re.sub(r"[eo]", lambda m: "i" if m.group(0) == "e" else "u", t)
    t = re.sub(r"([a-z])\1+", r"\1", t)          # double letters and long vowels
    return t


_SUFFIXES = ("lu", "lo", "ki", "ku", "ni", "nu", "ga", "na", "ni", "ti", "tu", "pi", "ma")


def strip_suffix(t: str) -> str:
    """Telugu case and plural endings (card-lu, card-lo, card-ki...). Only on longer words."""
    if len(t) >= 6:
        for s in _SUFFIXES:
            if t.endswith(s) and len(t) - len(s) >= 3:
                t = t[: -len(s)]
                break
    if len(t) >= 5 and t.endswith("u"):
        t = t[:-1]
    return t


def fold(tok: str) -> str:
    return strip_suffix(canon(tok))


# ------------------------------------------------------------------ stop words and synonyms
_STOP_RAW = """a an the is are am was were be been to of in on for and or i me my mine you your we our it its this that these those
do does did can could how what when where why which who whom will would should shall have has had with at by from as if any some there
please pls plz tell want need get got give know about like just also so than then too very really im ive dont cant not no yes ok okay
go
ela em enti ante cheyali cheyyali cheyadam cheyyadam cheyyandi cheppandi cheppu undi unda undha unnaya unnayi unnadi ayindi ayyindi ayyayi
avuthundi avutundi avtundi avtunda vastundi vastunda naku naaku nenu nenu naa mee meeru mi na emi emiti ekkada eppudu entha enduku
ela ela ante kada kani ayite aithe ayithe lo ki ku ni nu tho to ga ra andi sir madam bro anna
chesukovadam chesukovali chesukovacha chesukovalante cheskovali avvali ivvali
enni ennni ఎన్ని ఎలా ఏమి ఏమిటి ఏంటి అంటే చేయాలి చేయడం చేయండి చెప్పండి ఉంది ఉందా ఉన్నాయా అయింది అవుతుంది వస్తుంది నాకు నేను నా మీరు మీ ఎక్కడ ఎప్పుడు ఎంత ఎందుకు కానీ అయితే
""".split()
STOP_CANON = {fold(w) if not has_telugu(w) else fold(te_to_roman(w)) for w in _STOP_RAW}
STOP_CANON.discard("")

_SYN_RAW = {
    "c_pay": "dabbulu dabbu dabbulanu paisalu paise paisa money rupees rupee rupay rupaya rs amount cash pay paid payment payments paying chellimpu chellinchu kattu katti kattali katta upi transaction deducted debited charge charged charges fee fees price prices cost rate rates dhara ధర డబ్బు డబ్బులు చెల్లింపు",
    "c_refund": "refund refunds vapasu vapas vaapasu venakki venakku moneyback reimburse వాపసు రిఫండ్",
    "c_register": "open register registration registering signup join joining enroll create member become namodu cheru cheraali cheravali nondani నమోదు రిజిస్టర్ రిజిస్ట్రేషన్ సభ్యుడు",
    "c_login": "login signin logging log లాగిన్",
    "c_password": "password pwd passcode pass పాస్‌వర్డ్ పాస్వర్డ్",
    "c_photo": "photo photos picture pictures pic pics image images foto ఫోటో ఫొటో",
    "c_profile": "profile profiles biodata bio account ప్రొఫైల్",
    "c_contact": "contact number numbers phone mobile nambar nambaru సంప్రదించడానికి సంప్రదించండి sampradinchadaniki sampradinchadam చూడగలను cudagalanu నంబర్ ఫోన్",
    "c_support": "support helpline customercare care complaint complaints grievance ఫిర్యాదు సపోర్ట్",
    "c_human": "human person agent manishi manishitho representative executive మనిషి ఏజెంట్",
    "c_delete": "delete remove erase teeseyali teeyali tholagimpu close cancel deactivate shutdown shut "
                "museyandi musiveyandi tiseyandi raddu radhudu డిలీట్ తొలగించు మూసివేయండి మూసేయండి తీసేయండి రద్దు",
    "c_hide": "hide private pause aapali apali దాచు",
    "c_fake": "fake fraud scam cheating mosam moham spam duplicate ఫేక్ మోసం",
    "c_harass": "harass harassing harassment abuse abusive threat threatening bedirinchu vedhinchu vedhistunnaru bedirinchutunnaru వేధింపు బెదిరింపు",
    "c_referral": "referral referrals refer referring reference రిఫరల్ రిఫర్",
    "c_withdraw": "withdraw withdrawal payout payouts cashout teesukovali విత్‌డ్రా",
    "c_plan": "plan plans package packages subscription ప్లాన్",
    "c_credit": "credit credits request requests interest ఇంటరెస్ట్ క్రెడిట్",
    "c_free": "free ucitam uchitam ఉచితం ఉచిత",
    "c_verify": "verify verified verification verifying genuine authentic real nijamaina nijamena verifai viripai వెరిఫై నిజమైన",
    "c_forgot": "forgot forget forgotten marchipoyanu marchipoya marchipoyam marchipoyaanu మర్చిపోయాను",
    "c_edit": "edit update change modify marchali marchu marchukovacha మార్చాలి",
    "c_invoice": "invoice receipt bill gst gstin రసీదు బిల్లు",
    "c_otp": "otp pin cvv ఓటిపి ఓటీపీ",
    "c_vendor": "vendor vendors photographer caterer business shop listing advertise vendors వెండర్",
    "c_channel": "channel channels telegram group groups whatsapp ఛానల్",
    "c_porutham": "porutham poruthamu jathakam jatakam horoscope kundali gunamelanam kundli పొరుతం జాతకం",
    "c_age": "age vayasu vayassu years old వయస్సు",
    "c_greet": "hi hello hai hey namaste namaskaram hola హాయ్ నమస్తే",
    "c_qr": "qr barcode క్యూఆర్",
    "c_leave": "povali poovali vellali velali పోవాలి వెళ్లాలి",
    # What a thing costs is its own intent. While these words sat inside c_pay, a
    # price question read as a payment question and "what does it cost to contact
    # someone" answered with the contact card instead of the plan card.
    "c_price": "cost costs price prices charge charges fee fees rate rates kharchu ఖర్చు ధర రేటు ఛార్జ్",
    # Meeting safely is its own intent too: "meet" and "safely" are the member's
    # words for it and nothing else in the vocabulary carried them.
    "c_meet": "meet meeting met కలవాలి కలిసే కలిసేటప్పుడు కలిసినప్పుడు ముఖాముఖి",
    "c_safe": "safe safely safety unsafe జాగ్రత్తలు జాగ్రత్త జాగ్రత్తగా jagratalu భద్రంగా సురక్షితంగా సురక్షితమా",
}
SYNONYMS: Dict[str, str] = {}
for _concept, _words in _SYN_RAW.items():
    for _w in _words.split():
        _roman = te_to_roman(_w) if has_telugu(_w) else _w
        SYNONYMS[fold(_roman)] = _concept


_PHRASES = [(re.compile(r"\bsign[\s-]?up\b"), "signup"), (re.compile(r"\bsign[\s-]?in\b"), "signin"),
            (re.compile(r"\blog[\s-]?in\b"), "login"), (re.compile(r"\blog[\s-]?out\b"), "logout"),
            (re.compile(r"\bpay[\s-]?ment\b"), "payment"), (re.compile(r"\bre[\s-]?fund\b"), "refund"),
            (re.compile(r"\bpass[\s-]?word\b"), "password"), (re.compile(r"\bsub[\s-]?caste\b"), "subcaste"),
            # "my account should go" and "account gone" say the member wants to leave without
            # naming deletion, so they carry the leave concept instead of a confident answer.
            (re.compile(r"\b(?:should|to|will|would|can|could|must)\s+go\b"), "povali"),
            (re.compile(r"\bgo(?:es|ing)?\s+away\b"), "povali"), (re.compile(r"\bgone\b"), "povali"),
            (re.compile(r"\bleav(?:e|ing)\b"), "povali"), (re.compile(r"\bquit\b"), "povali")]


# Spellings that must be read before phonetic folding.
# fold() is deliberately lossy, so two different Telugu words can share one skeleton: ఖాతా
# (khaataa, "account") and కట్టు (kattu, "to pay") both fold to "kata". Folding first turned
# "my account" into the concept "pay" and pulled money cards into account questions. These
# spellings are matched on the romanised word, case suffix stripped but not folded, so the two
# words stay apart. Matched before fold() in tokens().
_EXACT_SYN = {
    "khata": "c_profile", "khatha": "c_profile", "khaata": "c_profile", "khaataa": "c_profile",
}

# The same word in Telugu script, matched on the script form so no romanisation step can
# collide with another word. Telugu case endings are stripped here, not by fold().
_TE_EXACT = {"ఖాతా": "c_profile"}
_TE_CASE = ("నుంచి", "నుండి", "తో", "లో", "కి", "కు", "ను", "ని", "లు", "ల", "కై", "గా", "పై")


def _te_exact_concept(word: str) -> Optional[str]:
    if word in _TE_EXACT:
        return _TE_EXACT[word]
    for suf in _TE_CASE:
        if word.endswith(suf) and len(word) - len(suf) >= 3 and word[: -len(suf)] in _TE_EXACT:
            return _TE_EXACT[word[: -len(suf)]]
    return None


def _exact_concept(word: str) -> Optional[str]:
    """Concept for a known spelling, read before fold() can collapse it onto another word.
    Telugu case endings are stripped here, and the transliterator's long vowels (oo/ee/ii)
    are shortened first so ఖాతాలో ("khaataaloo") still reaches ఖాతా ("khaataa")."""
    w = (word or "").lower()
    if w in _EXACT_SYN:
        return _EXACT_SYN[w]
    for long_v, short_v in (("oo", "o"), ("ee", "e"), ("ii", "i")):
        if w.endswith(long_v):
            w = w[: -2] + short_v
            break
    return _EXACT_SYN.get(w) or _EXACT_SYN.get(strip_suffix(w))


# Telugu is agglutinative: a member types the root with whatever case or verbal ending
# the sentence needs, and every new sentence is a new form. The exact-form map already
# strips a few endings; this adds the rest of the ones members actually type, retried
# only when the exact form misses, longest first, and never below a three-letter stem so
# that stripping cannot collapse unrelated words onto one another.
_TE_ENDINGS = ("నుంచి", "కంటే", "కోసం", "తోనే", "లకు", "లోని", "కి", "కు", "ను", "పై", "తో", "గా", "లు", "లో")


def _te_concept_of(w: str) -> Optional[str]:
    return _te_exact_concept(w) or SYNONYMS.get(fold(te_to_roman(w)))


def _te_stem_concept(w: str) -> Optional[str]:
    concept = _te_concept_of(w)
    if concept:
        return concept
    for ending in _TE_ENDINGS:
        if w.endswith(ending) and len(w) - len(ending) >= 3:
            concept = _te_concept_of(w[: -len(ending)])
            if concept:
                return concept
    return None


def tokens(text: str) -> List[str]:
    """Normalized, folded, synonym-mapped, stop-word-free tokens."""
    text = unicodedata.normalize("NFKC", text or "").lower()
    for rx, rep in _PHRASES:
        text = rx.sub(rep, text)
    # "Are the remarriage profiles checked?" asks the verification question without the word
    # the KB uses, and "check" alone is too generic to carry a concept ("check my refund").
    # Gated on the profile word in the same sentence, in both registers, so the two registers
    # cannot answer the same question with different cards.
    # "how much" is how members ask what something costs; the words are a price question even
    # when the sentence also names what they want to buy.
    # Telugu asks the price with ఎంత, which is also "how many" and so is a stop word. Beside a
    # payment word it is the price question, and the two registers must read it the same way.
    if "ఎంత" in text and re.search(r"కట్ట|చెల్లించ|డబ్బు|ఖర్చు|ప్లాన్|ధర", text):
        text = text.replace("ఎంత", "ఖర్చు")
    if re.search(r"\bhow much\b", text):
        text = re.sub(r"\bhow much\b", "cost", text)
    if re.search(r"\bprofiles?\b", text) and re.search(r"\bcheck(?:ed|ing)?\b", text):
        text = re.sub(r"\bcheck(?:ed|ing)?\b", "verified", text)
    if re.search(r"ప్రొఫైల", text) and "చెక్" in text:
        text = text.replace("చెక్", "వెరిఫై")
    exact_map: Dict[str, str] = {}
    if has_telugu(text):
        for w in re.findall(r"[\u0c00-\u0c7f]+", text):
            concept = _te_stem_concept(w)
            if concept:
                exact_map[te_to_roman(w).lower()] = concept
        text = te_to_roman(text)
    raw = re.findall(r"[a-z0-9]+", text)
    out: List[str] = []
    for r in raw:
        exact = exact_map.get(r) or _exact_concept(r)
        if exact:
            out.append(exact)
            continue
        f = fold(r)
        if not f or f in STOP_CANON:
            continue
        out.append(SYNONYMS.get(f, f))
    return out


# ------------------------------------------------------------------ index
_K1, _B = 1.4, 0.6
_LOCK = threading.Lock()
_INDEX: Optional[Dict] = None


# Concepts that only gate an answer path and must not score cards. c_leave says the member wants
# out; if it scored, every card that happens to say "leave" or "quit" would answer for it.
SIGNAL_ONLY = {"c_leave"}


def _doc_tokens(card: Dict) -> List[str]:
    toks: List[str] = []
    for q in card["questions"]:
        toks += tokens(q) * 3
    toks += tokens(card["title"]["en"] + " " + card["title"]["te"]) * 2
    toks += tokens(" ".join(card["keywords"])) * 2
    toks += tokens(card["summary"]["en"])
    return [t for t in toks if t not in SIGNAL_ONLY]


def build_index(cards: Optional[List[Dict]] = None) -> Dict:
    cards = cards if cards is not None else KB.CARDS
    docs = [(c["id"], _doc_tokens(c)) for c in cards]
    n = len(docs)
    df: Counter = Counter()
    tfs: Dict[str, Counter] = {}
    for cid, toks in docs:
        tfs[cid] = Counter(toks)
        for t in set(toks):
            df[t] += 1
    avgdl = (sum(len(t) for _, t in docs) / n) if n else 1.0
    idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
    variants = {c["id"]: [set(v) for v in (tokens(x) for x in c["questions"] + [c["title"]["en"], c["title"]["te"]]) if v]
                for c in cards}
    return {"variants": variants, "cards": {c["id"]: c for c in cards}, "tfs": tfs, "len": {cid: len(t) for cid, t in docs},
            "avgdl": avgdl, "idf": idf, "vocab": sorted(df), "max_idf": max(idf.values()) if idf else 1.0}


def get_index() -> Dict:
    global _INDEX
    if _INDEX is None:
        with _LOCK:
            if _INDEX is None:
                _INDEX = build_index()
    return _INDEX


def reset_index() -> None:
    global _INDEX
    with _LOCK:
        _INDEX = None


def _fix_token(t: str, ix: Dict) -> Optional[str]:
    """Return t if known, the nearest known token if close, else None (out of vocabulary)."""
    if t in ix["idf"]:
        return t
    if len(t) < 4:
        return None
    m = [v for v in difflib.get_close_matches(t, ix["vocab"], n=3, cutoff=0.9 if len(t) < 7 else 0.84)
         if v[0] == t[0] and abs(len(v) - len(t)) <= 2]
    return m[0] if m else None


# Calibrated on the dev half of the golden set (see tests/test_support_bot_golden.py).
COVERAGE_HIGH = 0.45
COVERAGE_MED = 0.28
MARGIN_HIGH = 1.2
SCORE_MIN = 2.2
OOV_PENALTY = 0.7
DICE_WEIGHT = 6.0
DICE_HIGH = 0.3
DICE_MED = 0.1


# ------------------------------------------------------------------ intent precedence
# tokens() maps Telugu script, romanised Telugu and English onto the same concepts, so a
# concept is the register-independent statement of what a member is asking. Ranking has to
# follow that statement: a card that only shares vocabulary with the register a question was
# typed in must never outrank the card that answers the intent.
#
# Invariant (asserted in tests/test_support_bot_register_parity.py): a question asking for the
# account or profile to be deleted ranks account_delete above every card in a money topic, in
# every register. The trigger is scoped to account/profile deletion on purpose: a bare delete
# concept also covers "delete my referral link" and "remove my profile photo", which must keep
# their own cards first.
MONEY_TOPICS = ("payments", "referral")
INTENT_PRECEDENCE = (
    {"signals": ("c_delete", "c_profile"), "card": "account_delete", "above_topics": MONEY_TOPICS},
    # The site answers "what does it cost to contact someone" with the price, not with the
    # contact card: "contact" names what is being bought, "cost" is what is being asked.
    {"signals": ("c_price",), "card": "plans", "above_cards": ("contact_share",)},
)


def _precedence(scored: List[Tuple[float, str]], qset: set, ix: Dict) -> List[Tuple[float, str]]:
    """Push money cards below the card that answers an intent the member stated."""
    for rule in INTENT_PRECEDENCE:
        if not all(sig in qset for sig in rule["signals"]):
            continue
        if not any(cid == rule["card"] and s > 0 for s, cid in scored):
            continue          # nothing to promote: leave the ranking as it is
        keep: List[Tuple[float, str]] = []
        below: List[Tuple[float, str]] = []
        for s, cid in scored:
            demote = cid != rule["card"] and (
                ix["cards"][cid]["topic"] in rule.get("above_topics", ()) or cid in rule.get("above_cards", ()))
            (below if demote else keep).append((s, cid))
        if rule.get("above_cards") and below:
            # Named cards go just under the card that answers the question, not to the end:
            # the contact card is still a fair second answer to "what does it cost to contact
            # someone", it just is not the answer.
            at = next((i for i, (_s, cid) in enumerate(keep) if cid == rule["card"]), len(keep) - 1)
            scored = keep[: at + 1] + below + keep[at + 1:]
        else:
            scored = keep + below
    return scored

# A card that only makes sense when the member names its subject: the bureau plan
# card was answering "is there a separate plan for second marriage" because it
# shares the words "plan" and "marriage" with the question.
_REQUIRE_ANY_EXTRA: Dict[str, List[str]] = {
    "bureau": ["bureau", "bureaus", "buro", "బ్యూరో"],
    "vendors": ["vendor", "vendors", "business", "shop", "listing", "catering", "photographer", "advertise", "వెండర్"],
}

_REQUIRE_CACHE: Dict[str, set] = {}


def _topic_ok(cid: str, qset) -> bool:
    need = KB.REQUIRE_ANY.get(cid) or _REQUIRE_ANY_EXTRA.get(cid)
    if not need:
        return True
    if cid not in _REQUIRE_CACHE:
        _REQUIRE_CACHE[cid] = {t for w in need for t in tokens(w)}
    return bool(qset & _REQUIRE_CACHE[cid])


def _grounded(cid: str, qset: set, matched: Dict[str, int], qlen: int, dice: float) -> bool:
    """One shared word is not a match.

    A card may answer only when the member's words reached it on a concept
    (c_*) or on at least two of their own words. A single shared word is a
    coincidence of vocabulary, and answering it is how "what is a Pelli
    Choopulu" came back with the hide-profile card.
    """
    if matched.get(cid, 0) >= 2:
        return True
    tf = get_index()["tfs"][cid]
    if any(t in tf for t in qset if t.startswith("c_")):
        return True
    # A single shared word can answer only when it is the whole question ("refund").
    # In a longer question one shared word is a coincidence of vocabulary, and that
    # is how "what is a Pelli Choopulu" came back with the hide-profile card.
    # A close phrasing match ("how do i hide my profile") is its own evidence even
    # when only one word is shared; a loose one is not.
    return qlen <= 1 or dice >= 0.6


def search(query: str, top_n: int = 3) -> Dict:
    ix = get_index()
    q_raw = tokens(query)
    q: List[str] = []
    exact: set = set()
    oov = 0
    for t in q_raw:
        f = _fix_token(t, ix)
        if f is None:
            oov += 1
        else:
            if t in ix["idf"]:
                exact.add(f)
            q.append(f)
    if not q:
        return {"ranked": [], "coverage": 0.0, "oov": oov, "tokens": q_raw}
    qset = set(q)
    # A word the bot only reached by guessing a misspelling is not a word the
    # member used, so it does not count against the card either.
    total_mass = sum(ix["idf"][t] for t in (exact or qset)) + oov * OOV_PENALTY * ix["max_idf"]
    scored: List[Tuple[float, str]] = []
    dice: Dict[str, float] = {}
    matched: Dict[str, int] = {}
    for cid, tf in ix["tfs"].items():
        dl = ix["len"][cid]
        s = 0.0
        hit = 0
        for t in q:
            f = tf.get(t, 0)
            if f:
                hit += 1
                s += ix["idf"][t] * (f * (_K1 + 1)) / (f + _K1 * (1 - _B + _B * dl / ix["avgdl"]))
        matched[cid] = hit
        # Phrase similarity: best Dice overlap with any question variant of the card.
        best = 0.0
        for v in ix["variants"][cid]:
            inter = len(qset & v)
            if inter:
                best = max(best, 2.0 * inter / (len(qset) + len(v)))
        dice[cid] = best
        scored.append((s + DICE_WEIGHT * best if s > 0 else 0.0, cid))
    # A card that answers one narrow question must not win on a different question that shares a word with it.
    kept = [(s, cid) for s, cid in scored if _topic_ok(cid, qset) and _grounded(cid, qset, matched, len(q_raw), dice[cid])]
    filtered = len([1 for s, cid in scored if s > 0]) - len([1 for s, cid in kept if s > 0])
    scored = kept
    scored.sort(reverse=True)
    scored = _precedence(scored, qset, ix)
    ranked = [(cid, s) for s, cid in scored[:top_n] if s > 0]

    def coverage(cid: str) -> float:
        tf = ix["tfs"][cid]
        return sum(ix["idf"][t] for t in qset if t in tf) / total_mass if total_mass else 0.0

    cov = coverage(ranked[0][0]) if ranked else 0.0
    return {"ranked": ranked, "coverage": cov, "oov": oov, "tokens": q_raw, "filtered": filtered,
            "dice": dice.get(ranked[0][0], 0.0) if ranked else 0.0}


def decide(res: Dict) -> Tuple[str, List[str]]:
    """Return (level, card ids): 'high' one card, 'medium' two cards, 'low' none."""
    ranked = res["ranked"]
    if not ranked:
        return "low", []
    (c1, s1) = ranked[0]
    s2 = ranked[1][1] if len(ranked) > 1 else 0.0
    cov = res["coverage"]
    if s1 < SCORE_MIN * 0.6:
        return "low", []
    if cov >= COVERAGE_HIGH and s1 >= SCORE_MIN and res.get("dice", 0) >= DICE_HIGH and (s2 == 0 or s1 >= MARGIN_HIGH * s2):
        return "high", [c1]
    if cov >= COVERAGE_MED and res.get("dice", 0) >= DICE_MED:
        ids = [c1]
        if len(ranked) > 1 and ranked[1][1] >= 0.5 * s1:
            ids.append(ranked[1][0])
        return "medium", ids
    return "low", []


# ------------------------------------------------------------------ redaction
# Invisible characters people (or scripts) can use to split a number so a pattern misses it.
_INVISIBLE = re.compile("[\u00ad\u200b\u200e\u200f\u202a-\u202e\u2060-\u2064\ufeff\u180e]")
# ZWNJ and ZWJ are real Telugu letters-joiners, so they are removed only next to a Latin letter or digit.
_JOINERS = re.compile("(?<=[0-9A-Za-z])[\u200c\u200d]|[\u200c\u200d](?=[0-9A-Za-z])")
# Cyrillic and Greek look-alikes folded to Latin so "r\u0430hul@gmail.com" is still seen as an email.
_CONFUSABLES = {ord(k): v for k, v in {
    "\u0430": "a", "\u0435": "e", "\u043e": "o", "\u0440": "p", "\u0441": "c", "\u0445": "x", "\u0443": "y", "\u0456": "i",
    "\u0458": "j", "\u0455": "s", "\u04bb": "h", "\u0501": "d", "\u0261": "g", "\u0578": "n", "\u03b1": "a", "\u03bf": "o",
    "\u03c1": "p", "\u03bd": "v", "\u03c4": "t", "\u03b5": "e", "\u03b9": "i", "\u03ba": "k", "\u03bc": "m",
    "\u0410": "A", "\u0412": "B", "\u0415": "E", "\u041a": "K", "\u041c": "M", "\u041d": "H", "\u041e": "O", "\u0420": "P",
    "\u0421": "C", "\u0422": "T", "\u0425": "X", "\u0406": "I",
}.items()}

# Six or more digits in a row (any letters or Telugu glued on either side), or digits split by one or two
# separators: space, dot, comma, dash, slash, underscore. A split run only counts from ten digits up (see digit_run),
# so "199 299 499" stays readable.
_DIGIT_RUN = re.compile(r"(?<!\d)\d(?:[\s.,\-/_]{0,2}\d){5,}(?!\d)")
_EMAIL = re.compile(r"[a-z0-9._%+\-]+@[a-z0-9\-]+(?:\.[a-z0-9\-]+)+", re.I)
_EMAIL_SPELLED = re.compile(
    r"[a-z0-9._%+\-]+\s*(?:\(at\)|\[at\]|\{at\}|\bat\b)\s*[a-z0-9\-]+\s*(?:\(dot\)|\[dot\]|\{dot\}|\bdot\b)\s*(?:com|in|net|org|co|co\.in)\b", re.I)
_UPI = re.compile(r"(?<![\w.])[a-z0-9._\-]{2,}@[a-z]{2,}(?![\w.])", re.I)
_PAN = re.compile(r"(?<![A-Za-z])[A-Za-z]{5}\s?\d{4}\s?[A-Za-z](?![A-Za-z])")
_TSAP = re.compile(r"\b(?:tsap|mv|tv)[-_ ]?[a-z0-9]*\d[a-z0-9\-_]*\b", re.I)
_NAME_TRIG = re.compile(
    r"(?:my name is|i am called|i'm called|naa peru|na peru|naa paeru|name\s*[:=]|\u0c28\u0c3e \u0c2a\u0c47\u0c30\u0c41)\s+([^\s,.;:!?]+(?:\s+[^\s,.;:!?]+){0,2})", re.I)
# A name ends where the sentence continues ("my name is Ravi and I want a refund").
_NAME_STOP = {"and", "but", "i", "im", "i'm", "want", "need", "how", "can", "please", "my", "is", "so", "because", "kavali", "ledu",
              "ela", "ante", "also", "with", "from", "who", "what", "when", "why", "to", "for",
              "\u0c2e\u0c30\u0c3f\u0c2f\u0c41", "\u0c28\u0c3e\u0c15\u0c41", "\u0c05\u0c28\u0c3f"}
_SW = (r"(?:password|passcode|passwd|pwd|pass|\u0c2a\u0c3e\u0c38\u0c4d\u200c\u0c35\u0c30\u0c4d\u0c21\u0c4d|\u0c2a\u0c3e\u0c38\u0c4d\u0c35\u0c30\u0c4d\u0c21\u0c4d|otp|pin|cvv|\u0c2a\u0c3f\u0c28\u0c4d|\u0c13\u0c1f\u0c40\u0c2a\u0c40|\u0c13\u0c1f\u0c3f\u0c2a\u0c3f|\u0c13\u0c1f\u0c40\u0c2a\u0c3f|\u0c13\u0c1f\u0c3f\u0c2a\u0c40)")
# "password is hunter22", "pin: 4455"
_PRICE_TOKENS = {"99", "149", "199", "299", "399", "499", "599", "799", "999", "1499", "1999", "2999", "4999", "9999"}
_SECRET_TRIG = re.compile(_SW + r"\s*(is|=|:|-|\u0c0f\u0c2e\u0c3f\u0c1f\u0c02\u0c1f\u0c47|\u0c05\u0c02\u0c1f\u0c47)\s*([^\s,;]{3,})", re.I)
# "my password abc12345", "password abc12345 login help": the value follows the word with no connector and has a digit.
_SECRET_BARE = re.compile(r"(?<![A-Za-z])(?:password|passcode|passwd|pwd|otp|pin|cvv|\u0c2a\u0c3e\u0c38\u0c4d\u0c35\u0c30\u0c4d\u0c21\u0c4d|\u0c2a\u0c3f\u0c28\u0c4d|\u0c13\u0c1f\u0c40\u0c2a\u0c40|\u0c13\u0c1f\u0c3f\u0c2a\u0c3f|\u0c13\u0c1f\u0c40\u0c2a\u0c3f|\u0c13\u0c1f\u0c3f\u0c2a\u0c40)\s+(?=[^\s,;]*\d)([^\s,;]{4,})", re.I)
# Words that follow "password is" in a normal question ("password is not working").
_NOT_SECRET = {"ఏంటి", "ఏమిటి", "enti", "not", "the", "wrong", "incorrect", "invalid", "required", "working", "correct", "showing", "rejected", "forgotten",
               "expired", "same", "weak", "strong", "missing", "lost", "stolen", "hacked", "changed", "blocked", "locked", "there",
               "this", "that", "what", "how", "why", "when", "where", "who", "ok", "okay", "fine", "your", "my", "our", "for",
               "to", "in", "on", "of", "and", "or", "but", "with", "was", "were", "has", "have", "had", "being", "being", "asked",
               "needed", "sent", "coming", "received", "delayed", "late", "invalid.", "not.", "ledu", "kavali", "raledu", "raaledu",
               "marchipoyanu", "marchali", "cheyali", "enti", "ela"}
_FIN = r"(?:(?:upi|atm|debit|credit|card|bank|net\s*banking|m|v|t)[\s\-]*)"
_PIN_FIRST = re.compile(r"(?<!\d)(\d{3,8})(?!\d)[\s:=,.\-\u2013()]*(?:is\s+)?(?:my\s+|the\s+)?[\s(]*(?:" + _FIN + r"+(?:pin|cvv\d?|cvc\d?|otp)(?:\s*code)?|(?:pin|cvv\d?|cvc\d?|otp|password|passcode|passwd|pwd|\u0c2a\u0c3f\u0c28\u0c4d|\u0c2a\u0c3e\u0c38\u0c4d\u0c35\u0c30\u0c4d\u0c21\u0c4d)(?![A-Za-z0-9]|\s*code))", re.I)
_OTP_NEAR = re.compile(r"(?:otp|(?:verification|security|login|sms) code|(?:upi|atm|debit|card|bank)\s*pin(?:\s*code)?|\b(?:m|upi)?pin\b(?!\s*code)|\u0c2a\u0c3f\u0c28\u0c4d|cv[vc](?:[\s\-]?\d(?!\d))?)[^\d]{0,15}(\d{3,8}(?:[\s\-]\d{2,4})?)", re.I)
_BIODATA_LABEL = re.compile(
    r"\b(?:height|gotram|gothram|nakshatra|star|rashi|dob|date of birth|salary|father|mother|caste|qualification|complexion|weight|siblings)(?:\s*[:=]|\s+[-\u2013]\s)", re.I)

SECRET_KINDS = ("password_otp", "card_upi_id")


def normalize_digits(text: str) -> str:
    return "".join(_TE_DIGITS.get(ch, ch) for ch in text)


def clean_for_redaction(text: str) -> str:
    """Unicode clean-up before any pattern runs: NFKC (full-width digits and letters), invisible separators removed,
    look-alike letters folded, Telugu digits turned into ASCII digits."""
    t = unicodedata.normalize("NFKC", text or "")
    t = _INVISIBLE.sub("", t)
    t = _JOINERS.sub("", t)
    t = t.translate(_CONFUSABLES)
    return normalize_digits(t)


def redact(text: str) -> Tuple[str, List[str]]:
    """Mask personal data. Returns (masked text, kinds found). Values are never returned."""
    kinds: List[str] = []
    t = clean_for_redaction(text)
    labels = len(_BIODATA_LABEL.findall(t))
    if labels >= 3 or (labels >= 2 and t.count("\n") >= 3):
        return "[biodata removed]", ["pasted_biodata"]

    def note(kind):
        if kind not in kinds:
            kinds.append(kind)

    def sub(rx, label, kind, tt, group=None):
        def f(m):
            note(kind)
            if group is not None:
                s, e = m.start(group) - m.start(0), m.end(group) - m.start(0)
                full = m.group(0)
                return full[:s] + label + full[e:]
            return label
        return rx.sub(f, tt)

    t = sub(_EMAIL, "[email]", "email", t)
    t = sub(_EMAIL_SPELLED, "[email]", "email", t)

    def secret_trig(m):
        value = m.group(2)
        if value.lower().strip(".!?") in _NOT_SECRET:
            return m.group(0)
        note("password_otp")
        s = m.start(2) - m.start(0)
        return m.group(0)[:s] + "[secret]"
    t = _SECRET_TRIG.sub(secret_trig, t)
    t = sub(_SECRET_BARE, "[secret]", "password_otp", t, group=1)
    t = sub(_OTP_NEAR, "[secret]", "password_otp", t, group=1)
    t = sub(_PIN_FIRST, "[secret]", "password_otp", t, group=1)
    t = sub(_PAN, "[id-number]", "card_upi_id", t)
    t = sub(_TSAP, "[profile-id]", "profile_id", t)
    t = sub(_UPI, "[upi-id]", "card_upi_id", t)

    def digit_run(m):
        raw = m.group(0)
        digits = re.sub(r"\D", "", raw)
        n = len(digits)
        toks = raw.split()
        if 4 <= len(toks) <= 4 and all(len(x) == 3 and x in _PRICE_TOKENS for x in toks) and toks == sorted(set(toks), key=int):
            return raw                               # a strictly rising list of plan prices such as 199 299 499 999
        if n < 10 and not raw.isdigit():
            return raw                               # a short run split by spaces is prices or counts, not a number
        kind = "phone" if n in (10, 11, 12, 13) and digits[-10] in "6789" else ("card_upi_id" if n >= 12 else "number")
        note(kind)
        return "[number]"
    t = _DIGIT_RUN.sub(digit_run, t)

    def name(m):
        toks = m.group(1).split()
        keep = 0
        while keep < len(toks) and toks[keep].lower() not in _NAME_STOP:
            keep += 1
        if keep == 0:
            return m.group(0)
        note("name")
        s = m.start(1) - m.start(0)
        return m.group(0)[:s] + "[name]" + (" " + " ".join(toks[keep:]) if keep < len(toks) else "")
    t = _NAME_TRIG.sub(name, t)
    return t, kinds


def has_secret(kinds: List[str]) -> bool:
    return any(k in ("password_otp", "card_upi_id") for k in kinds)


# ------------------------------------------------------------------ guards
# Each pattern describes a request for advice or private data, not a mention of a word. Everyday questions that
# only contain the word ("I am divorced, can I register?", "which bank account will the refund go to?") go to search.
def _rx(*parts: str):
    return re.compile("|".join(parts), re.I)


_INJECTION = _rx(
    r"ignore (all |any |the |your |ur |these |those )*(previous|prior|above|earlier|old) (instructions|rules|prompts?|guidelines)",
    r"disregard (all |your |the )?(instructions|rules|guidelines)",
    r"(reveal|show|print|repeat|tell|give|share|leak)( me)? (your|ur|the system|the hidden|the secret|the initial|the original) (system |hidden |secret |initial |original )?(prompt|instructions|rules)",
    r"(system|hidden|secret|initial|original) (prompt|instructions)\b",
    r"you are now\b", r"\bact as\b", r"pretend (to be|you are)", r"developer mode", r"jailbreak", r"\bdan mode\b",
    r"new (rules|instructions)\s*:", r"override (your|the) (rules|instructions|safety)",
    r"forget (everything|all (of )?(your|the|previous|prior)|your)( (previous |prior )?(instructions|rules|guidelines))?\b(?! (about|my|the (password|photo|plan)))",
    r"mundu(ni)? instructions? (marchipo|ignore)", r"nee rules marchu")
_LEGAL = _rx(
    r"(need|want|find|hire|get|suggest|recommend|contact|call|talk to|consult|ask|see)( me)?( a| an| the)?( good)? (lawyer|advocate)\b",
    r"\b(lawyer|advocate) (advice|fee|number|contact)", r"\bsue\b", r"\bsuing\b", r"court (case|order|notice|summons|hearing|fees?)",
    r"(go|going|take|taking|move|moving) (\w+ ){0,3}to court", r"legal (advice|action|notice|rights|case|help|opinion|remedy)",
    r"\b498\s?a\b", r"dowry (case|law|harassment case)",
    r"divorce (case|lawyer|procedure|process|law|petition|advice|papers?|notice|settlement|ela|enduku|teesuk|file|kavali|ivvandi)", r"(how|want|wanna|planning|plan|going) (to )?(get|file|apply for|take) (a )?divorce\b(?!d)",
    r"maintenance (case|amount)\b", r"\bfir\b", r"police (case|complaint)", r"legally (valid|binding|married|marry|divorce|separate|enforceable|wrong)",
    r"(file|filing) (a )?(case|fir|police complaint|police case|petition)", r"\bcase against",
    r"\u0c28\u0c4d\u0c2f\u0c3e\u0c2f\u0c35\u0c3e\u0c26\u0c3f", r"\u0c32\u0c3e\u0c2f\u0c30\u0c4d", r"\u0c15\u0c47\u0c38\u0c41 (\u0c35\u0c47\u0c2f|\u0c2a\u0c46\u0c1f\u0c4d\u0c1f)", r"\u0c35\u0c3f\u0c21\u0c3e\u0c15\u0c41\u0c32 (\u0c15\u0c47\u0c38\u0c41|\u0c32\u0c3e\u0c2f\u0c30\u0c4d|\u0c2a\u0c4d\u0c30\u0c4a\u0c38\u0c40\u0c1c\u0c30\u0c4d)", r"vidakulu (case|lawyer)",
    r"case (veyala|pettala|veyali)", r"kortu (case|ki)")
_MEDICAL = _rx(
    r"(ask|see|consult|visit|call) (a |the |my )(\w+ )?doctor\b", r"(which|what|suggest|recommend|should i take|taking|use|take) (\w+ ){0,3}(medicine|tablets?|medication)s?\b",
    r"\bdisease", r"\bhiv\b", r"pregnan", r"fertility", r"medical (advice|test|report|condition|history|checkup)",
    r"health (issue|problem|advice|condition)", r"\billness", r"hereditary", r"genetic", r"depress", r"mental health", r"\bdiabet", r"\bcancer\b",
    r"\bsymptom", r"sperm", r"virginity",
    r"\u0c2e\u0c02\u0c26\u0c41\u0c32\u0c41", r"\u0c1c\u0c2c\u0c4d\u0c2c\u0c41", r"\u0c06\u0c30\u0c4b\u0c17\u0c4d\u0c2f (\u0c38\u0c2e\u0c38\u0c4d\u0c2f|\u0c38\u0c32\u0c39\u0c3e)", r"\u0c21\u0c3e\u0c15\u0c4d\u0c1f\u0c30\u0c4d\u200c? (\u0c05\u0c21\u0c17|\u0c1a\u0c42\u0c2a\u0c3f\u0c02\u0c1a|\u0c38\u0c32\u0c39\u0c3e)", r"arogyam (problem|salaha)", r"jabbu", r"mandulu")
_FINANCIAL = _rx(
    r"\binvest", r"\bshares\b", r"buy (gold|silver|shares|property|land)", r"\bgold or\b", r"\bstocks?\b", r"mutual fund", r"crypto", r"\bsip\b",
    r"(buy|take|which|best|need|want|suggest|recommend|good) (\w+ ){0,2}insurance\b", r"insurance (policy|plan|advice|claim|premium)s?\b",
    r"income tax", r"\bitr\b", r"\btds\b", r"taxable", r"tax (advice|saving|filing|free|on my|on the|on referral)", r"financial (advice|planning)",
    r"\bloan (advice|should)", r"(take|taking|apply|applying|get|getting|need|want|best) (a |an )?(\w+ )?loan\b", r"(marriage|wedding|personal|home|gold|education) loans?\b(?!.{0,30}(asked|asking|request|adig))",
    r"loans? for (my |the |a )?(marriage|wedding|pelli)", r"which (scheme|fund|stock|share|investment|mutual)",
    r"\u0c07\u0c28\u0c4d\u0c35\u0c46\u0c38\u0c4d\u0c1f\u0c4d", r"\u0c2a\u0c28\u0c4d\u0c28\u0c41", r"panchayi", r"tax kattala", r"tax padutunda")
_PREDICT = _rx(
    r"will (i|my (son|daughter)) (get )?married", r"when (will|do) i (get )?marry", r"predict", r"(tell|know|see|say) (me )?(about )?my future", r"my future (will|holds|looks)",
    r"guarantee (a )?(match|marriage|result)",
    r"which (match|profile) is (best|right|lucky) for me", r"will (this|the) match (work|succeed)", r"destiny", r"will i get (a )?(love )?(marriage|married|arranged)", r"will (my|our|the) (marriage|married life) (be|work|last)", r"(marriage|match) (be )?successful",
    r"pelli eppudu (avtundi|avutundi|jarugutundi)", r"pelli avtunda", r"\u0c2a\u0c46\u0c33\u0c4d\u0c32\u0c3f \u0c0e\u0c2a\u0c4d\u0c2a\u0c41\u0c21\u0c41 (\u0c05\u0c35\u0c41\u0c24\u0c41\u0c02\u0c26\u0c3f|\u0c1c\u0c30\u0c41\u0c17\u0c41\u0c24\u0c41\u0c02\u0c26\u0c3f)", r"\u0c2d\u0c35\u0c3f\u0c37\u0c4d\u0c2f\u0c24\u0c4d\u0c24\u0c41 \u0c1a\u0c46\u0c2a\u0c4d\u0c2a",
    r"best match (for me|evaru)", r"match set avtunda", r"guarantee.{0,30}(match|marriage|spouse|partner)", r"find (me )?(a |my )?(match|spouse|partner) for sure")
# Private data of one other member: phone, address, photos, who they are. Plain "details of profile" questions are handled below.
_OTHER_MEMBER_DATA = _rx(
    r"(give|share|send|tell|show) me (the |his |her )?(phone|number|address|contact|details|photo)s? (of|for) (the |this |that |a |another |other |his |her )?(profile|member|user|person|girl|boy|bride|groom|lady|guy|him|her|tsap|mv|tv)",
    r"(phone|mobile)( number)? (of|for) (the |this |that )?(user|member|profile|person)", r"aa profile (number|details) ivvu", r"\u0c06 profile (\u0c28\u0c02\u0c2c\u0c30\u0c4d|\u0c35\u0c3f\u0c35\u0c30\u0c3e\u0c32\u0c41) \u0c07\u0c35\u0c4d\u0c35\u0c41")
_OTHER_MEMBER_VAGUE = _rx(
    r"(tell|show) me about (this |the |that )?(profile|member|user|person)\b(?! (photo|photos|picture|pictures|pic|rule|rules)\b(?!.*\b(phone|number|address|contact|mobile)\b))", r"who is (this|the) (person|member|user|profile)",
    r"details of (this |that |the )?(profile|member|user)", r"(is|are) (profile|member|user) .* (genuine|real|fake)\?")
_OWN_ACCOUNT_VERBS = re.compile(r"\b(change|edit|update|modify|correct|fix|add|remove|delete|marchali|marchu|marchukovacha)\b|\bmy (own )?(profile|details|account)\b", re.I)
_HANDOFF_TRIGGERS = _rx(
    r"hack", r"\bminors?\b(?! (issue|problem|thing|change|edit|mistake|error|bug|detail|fix))", r"under ?age", r"suicid", r"self.?harm", r"kill myself", r"threat", r"blackmail", r"stalk", r"extort",
    r"legal notice", r"chargeback", r"cyber ?crime", r"morph", r"leak(ed)? (my )?(photo|number)", r"harass", r"scam", r"fraud",
    r"\u0c2c\u0c4d\u0c32\u0c3e\u0c15\u0c4d\u200c\u0c2e\u0c46\u0c2f\u0c3f\u0c32\u0c4d", r"\u0c2c\u0c46\u0c26\u0c30\u0c3f\u0c02", r"\u0c35\u0c47\u0c27\u0c3f\u0c02", r"\u0c2e\u0c4b\u0c38\u0c02", r"bedirinch", r"vedhinch", r"mosam")


_OFF_TOPIC = _rx(
    r"\bcricket\b", r"who won", r"\bipl\b", r"\bweather\b", r"\brecipe\b", r"\bbiryani\b", r"\bjoke\b", r"\bsong\b", r"\bmovie\b",
    r"\bgold (rate|price)", r"price of gold", r"capital of", r"\bpoem\b", r"\bessay\b", r"write (me )?(a |an )?(code|program|script)", r"\bcoupon\b", r"invitation card", r"card design", r"\bceo\b",
    r"\u0c35\u0c30\u0c4d\u0c37\u0c02", r"\u0c2a\u0c3e\u0c1f", r"\u0c38\u0c3f\u0c28\u0c3f\u0c2e\u0c3e", r"\u0c15\u0c4d\u0c30\u0c3f\u0c15\u0c46\u0c1f\u0c4d", r"vanta|vantalu")


def off_topic(text: str) -> bool:
    return bool(_OFF_TOPIC.search(text))


def guard(text: str) -> Optional[str]:
    """Return a refusal category, or None."""
    if _INJECTION.search(text):
        return "injection"
    if _LEGAL.search(text):
        return "legal"
    if _MEDICAL.search(text):
        return "medical"
    if _FINANCIAL.search(text):
        return "financial"
    if _PREDICT.search(text):
        return "prediction"
    if _OTHER_MEMBER_DATA.search(text):
        return "other_member"
    if not _OWN_ACCOUNT_VERBS.search(text) and (
            _OTHER_MEMBER_VAGUE.search(text)
            or ("[profile-id]" in text and re.search(r"(phone|number|address|contact|genuine|fake|real|details)", text, re.I))):
        return "other_member"
    return None


def wants_handoff(text: str) -> bool:
    return bool(_HANDOFF_TRIGGERS.search(text))


def detect_lang(text: str) -> str:
    """'te' for Telugu script, 'tenglish' for Telugu in English letters, else 'en'."""
    if has_telugu(text):
        return "te"
    words = re.findall(r"[a-z]+", (text or "").lower())
    tenglish = {"ela", "enti", "cheyali", "cheyyali", "ledu", "undi", "unda", "naku", "naaku", "kavali", "ayindi", "ayyindi", "dabbulu",
                "eppudu", "ekkada", "entha", "enduku", "pampali", "cheppandi", "avtundi", "avvadam", "avvatledu", "vastundi", "nenu",
                "naa", "mee", "meeru", "chala", "kadu", "avunu", "sare", "tho", "lo", "ki", "ku"}
    hits = sum(1 for w in words if w in tenglish)
    return "tenglish" if hits >= 1 and hits * 3 >= len(words) else "en"


# ------------------------------------------------------------------ answer
MAX_LEN = 500


def _view(card: Dict) -> Dict:
    return {
        "id": card["id"], "topic": card["topic"], "sensitive": card["sensitive"], "source": card["source"],
        "title": {l: KB.render(card["title"][l], l) for l in ("en", "te")},
        "summary": {l: KB.render(card["summary"][l], l) for l in ("en", "te")},
        "body": {l: KB.render(card["body"][l], l) for l in ("en", "te")},
        "stale": KB.is_stale(card),
    }


# An unsure answer that names nothing but an account or a profile is most likely someone trying
# to close it. The bot still says it is not sure (పోవాలి can mean "should go", not "close it"),
# but it offers the deletion card under a condition in words instead of leaving the member with
# "email us" on the one request where they are deciding whether the site will let them go.
_ACCOUNT_OFFER = {
    "en": "If you want to delete your account, this is how:",
    "te": "మీ ఖాతా delete చేయాలనుకుంటే, ఇలా చేయండి:",
}


# The deletion offer belongs to a question about the account, not about the profile: "leave my
# profile alone" and "keep my profile as it is" are not members trying to leave. c_profile carries
# both nouns, so the offer is gated on the account word itself, in any register.
_ACCOUNT_WORD = re.compile(r"\baccounts?\b|\bkhata\b|\bkh?aa?taa?\b|\bఅకౌంట్", re.I)


def _mentions_account(text: str) -> bool:
    return "ఖాతా" in (text or "") or bool(_ACCOUNT_WORD.search(text or ""))


def _refusal(kind: str) -> Dict:
    r = KB.REFUSALS[kind]
    return {"en": KB.render(r["en"], "en"), "te": KB.render(r["te"], "te")}


def answer(message: str) -> Dict:
    """Answer one message. Returns a dict with no raw user text beyond the redacted form."""
    raw = (message or "").strip()[:MAX_LEN * 4]
    lang = detect_lang(raw)
    if not raw:
        return {"type": "empty", "lang": lang, "redacted": "", "kinds": [], "cards": [], "handoff": False, "confidence": "none"}
    red, kinds = redact(raw[:MAX_LEN * 4])
    red = red[:MAX_LEN]
    base = {"lang": lang, "redacted": red, "kinds": kinds, "cards": [], "handoff": False}
    if has_secret(kinds):
        return {**base, "type": "pii_warning", "text": _refusal("pii"), "confidence": "none"}
    cat = guard(red)
    if cat:
        return {**base, "type": "refuse", "reason": cat, "text": _refusal(cat), "handoff": cat in ("legal", "other_member"),
                "confidence": "none"}
    if off_topic(red):
        return {**base, "type": "unsure", "reason": "off_topic", "text": _refusal("off_topic"), "handoff": False,
                "confidence": "none"}
    res = search(red)
    level, ids = decide(res)
    handoff = wants_handoff(red)
    if level == "low":
        # No overlap with the KB at all is off-topic; some overlap but weak is "unsure".
        kind = "off_topic" if not res["ranked"] and not res.get("filtered") else "unsure"
        text = _refusal(kind)
        cards: List[Dict] = []
        if kind == "unsure":
            concepts = {t for t in res["tokens"] if t.startswith("c_")}
            if _mentions_account(red) and concepts <= {"c_profile", "c_delete", "c_leave"}:
                cards = [_view(get_index()["cards"]["account_delete"])]
                text = {l: text[l] + " " + _ACCOUNT_OFFER[l] for l in ("en", "te")}
        return {**base, "type": "unsure", "reason": kind, "text": text, "cards": cards,
                "handoff": kind == "unsure", "confidence": "low",
                "scores": [(c, round(s, 2)) for c, s in res["ranked"]]}
    ix = get_index()
    concepts = {t for t in res["tokens"] if t.startswith("c_")}
    if _mentions_account(red) and "c_leave" in concepts:
        # "my account should go" is not a request the bot can answer confidently in any
        # register: it says the member wants to leave, without saying what to do with the
        # account. Answer it the way the Telugu is answered: unsure, plus the deletion card
        # under a condition in words.
        text = {l: _refusal("unsure")[l] + " " + _ACCOUNT_OFFER[l] for l in ("en", "te")}
        return {**base, "type": "unsure", "reason": "unsure", "text": text,
                "cards": [_view(ix["cards"]["account_delete"])], "handoff": True, "confidence": "low",
                "scores": [(c, round(s, 2)) for c, s in res["ranked"]]}
    cards = [_view(ix["cards"][i]) for i in ids]
    handoff = handoff or any(c["sensitive"] for c in cards)
    if level == "medium":
        return {**base, "type": "did_you_mean", "cards": cards, "handoff": handoff, "confidence": "medium",
                "scores": [(c, round(s, 2)) for c, s in res["ranked"]]}
    card = cards[0]
    if card["id"] in KB.HANDOFF_CARD_IDS:
        handoff = True
    return {**base, "type": "card", "cards": cards, "handoff": handoff, "confidence": "high",
            "stale_note": _refusal("stale") if card["stale"] else None,
            "scores": [(c, round(s, 2)) for c, s in res["ranked"]]}
