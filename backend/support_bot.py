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
ela em enti ante cheyali cheyyali cheyadam cheyyadam cheyyandi cheppandi cheppu undi unda undha unnaya unnayi unnadi ayindi ayyindi ayyayi
avuthundi avutundi avtundi avtunda vastundi vastunda naku naaku nenu nenu naa mee meeru mi na emi emiti ekkada eppudu entha enduku
ela ela ante kada kani ayite aithe ayithe lo ki ku ni nu tho to ga ra andi sir madam bro anna
enni ennni ఎన్ని ఎలా ఏమి ఏమిటి ఏంటి అంటే చేయాలి చేయడం చేయండి చెప్పండి ఉంది ఉందా ఉన్నాయా అయింది అవుతుంది వస్తుంది నాకు నేను నా మీరు మీ ఎక్కడ ఎప్పుడు ఎంత ఎందుకు కానీ అయితే
""".split()
STOP_CANON = {fold(w) if not has_telugu(w) else fold(te_to_roman(w)) for w in _STOP_RAW}
STOP_CANON.discard("")

_SYN_RAW = {
    "c_pay": "dabbulu dabbu dabbulanu paisalu paise paisa money rupees rupee rupay rupaya rs amount cash pay paid payment payments paying chellimpu chellinchu kattu katti kattali katta upi transaction deducted debited charge charged charges fee fees price prices cost rate rates dhara ధర డబ్బు డబ్బులు చెల్లింపు",
    "c_refund": "refund refunds vapasu vapas vaapasu venakki venakku moneyback reimburse వాపసు రిఫండ్",
    "c_register": "register registration registering signup join joining enroll create member become namodu cheru cheraali cheravali nondani నమోదు రిజిస్టర్ రిజిస్ట్రేషన్ సభ్యుడు",
    "c_login": "login signin logging log లాగిన్",
    "c_password": "password pwd passcode pass పాస్‌వర్డ్ పాస్వర్డ్",
    "c_photo": "photo photos picture pictures pic pics image images foto ఫోటో ఫొటో",
    "c_profile": "profile profiles biodata bio account ప్రొఫైల్",
    "c_contact": "contact number numbers phone mobile nambar nambaru నంబర్ ఫోన్",
    "c_support": "support helpline customercare care complaint complaints grievance ఫిర్యాదు సపోర్ట్",
    "c_human": "human person agent manishi manishitho representative executive మనిషి ఏజెంట్",
    "c_delete": "delete remove erase teeseyali teeyali tholagimpu close డిలీట్ తొలగించు",
    "c_hide": "hide private pause aapali apali దాచు",
    "c_fake": "fake fraud scam cheating mosam moham spam duplicate ఫేక్ మోసం",
    "c_harass": "harass harassing harassment abuse abusive threat threatening bedirinchu vedhinchu vedhistunnaru bedirinchutunnaru వేధింపు బెదిరింపు",
    "c_referral": "referral referrals refer referring reference రిఫరల్ రిఫర్",
    "c_withdraw": "withdraw withdrawal payout payouts cashout teesukovali విత్‌డ్రా",
    "c_plan": "plan plans package packages subscription ప్లాన్",
    "c_credit": "credit credits request requests interest ఇంటరెస్ట్ క్రెడిట్",
    "c_free": "free ucitam uchitam ఉచితం ఉచిత",
    "c_verify": "verify verified verification verifying genuine authentic real nijamaina nijamena నిజమైన",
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
}
SYNONYMS: Dict[str, str] = {}
for _concept, _words in _SYN_RAW.items():
    for _w in _words.split():
        _roman = te_to_roman(_w) if has_telugu(_w) else _w
        SYNONYMS[fold(_roman)] = _concept


_PHRASES = [(re.compile(r"\bsign[\s-]?up\b"), "signup"), (re.compile(r"\bsign[\s-]?in\b"), "signin"),
            (re.compile(r"\blog[\s-]?in\b"), "login"), (re.compile(r"\blog[\s-]?out\b"), "logout"),
            (re.compile(r"\bpay[\s-]?ment\b"), "payment"), (re.compile(r"\bre[\s-]?fund\b"), "refund"),
            (re.compile(r"\bpass[\s-]?word\b"), "password"), (re.compile(r"\bsub[\s-]?caste\b"), "subcaste")]


def tokens(text: str) -> List[str]:
    """Normalized, folded, synonym-mapped, stop-word-free tokens."""
    text = unicodedata.normalize("NFKC", text or "").lower()
    for rx, rep in _PHRASES:
        text = rx.sub(rep, text)
    if has_telugu(text):
        text = te_to_roman(text)
    raw = re.findall(r"[a-z0-9]+", text)
    out: List[str] = []
    for r in raw:
        f = fold(r)
        if not f or f in STOP_CANON:
            continue
        out.append(SYNONYMS.get(f, f))
    return out


# ------------------------------------------------------------------ index
_K1, _B = 1.4, 0.6
_LOCK = threading.Lock()
_INDEX: Optional[Dict] = None


def _doc_tokens(card: Dict) -> List[str]:
    toks: List[str] = []
    for q in card["questions"]:
        toks += tokens(q) * 3
    toks += tokens(card["title"]["en"] + " " + card["title"]["te"]) * 2
    toks += tokens(" ".join(card["keywords"])) * 2
    toks += tokens(card["summary"]["en"])
    return toks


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


def search(query: str, top_n: int = 3) -> Dict:
    ix = get_index()
    q_raw = tokens(query)
    q: List[str] = []
    oov = 0
    for t in q_raw:
        f = _fix_token(t, ix)
        if f is None:
            oov += 1
        else:
            q.append(f)
    if not q:
        return {"ranked": [], "coverage": 0.0, "oov": oov, "tokens": q_raw}
    qset = set(q)
    total_mass = sum(ix["idf"][t] for t in qset) + oov * OOV_PENALTY * ix["max_idf"]
    scored: List[Tuple[float, str]] = []
    dice: Dict[str, float] = {}
    for cid, tf in ix["tfs"].items():
        dl = ix["len"][cid]
        s = 0.0
        for t in q:
            f = tf.get(t, 0)
            if f:
                s += ix["idf"][t] * (f * (_K1 + 1)) / (f + _K1 * (1 - _B + _B * dl / ix["avgdl"]))
        # Phrase similarity: best Dice overlap with any question variant of the card.
        best = 0.0
        for v in ix["variants"][cid]:
            inter = len(qset & v)
            if inter:
                best = max(best, 2.0 * inter / (len(qset) + len(v)))
        dice[cid] = best
        scored.append((s + DICE_WEIGHT * best if s > 0 else 0.0, cid))
    scored.sort(reverse=True)
    ranked = [(cid, s) for s, cid in scored[:top_n] if s > 0]

    def coverage(cid: str) -> float:
        tf = ix["tfs"][cid]
        return sum(ix["idf"][t] for t in qset if t in tf) / total_mass if total_mass else 0.0

    cov = coverage(ranked[0][0]) if ranked else 0.0
    return {"ranked": ranked, "coverage": cov, "oov": oov, "tokens": q_raw,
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
_DIGIT_RUN = re.compile(r"(?<![\w])\d(?:[\s.\-/]?\d){5,}(?![\w])")
_EMAIL = re.compile(r"[a-z0-9._%+\-]+@[a-z0-9\-]+(?:\.[a-z0-9\-]+)+", re.I)
_UPI = re.compile(r"(?<![\w.])[a-z0-9._\-]{2,}@[a-z]{2,}(?![\w.])", re.I)
_PAN = re.compile(r"\b[A-Za-z]{5}\s?\d{4}\s?[A-Za-z]\b")
_TSAP = re.compile(r"\b(?:tsap|mv|tv)[-_ ]?[a-z0-9]*\d[a-z0-9\-_]*\b", re.I)
_NAME_TRIG = re.compile(
    r"(?:my name is|i am called|i'm called|naa peru|na peru|naa paeru|nenu\s+\S+\s+ni|peru|name\s*[:=]|నా పేరు|పేరు)\s+([^\s,.;:!?]+(?:\s+[^\s,.;:!?]+){0,2})", re.I)
_SECRET_TRIG = re.compile(
    r"(?:password|passcode|pwd|pass|పాస్‌వర్డ్|పాస్వర్డ్|otp|pin|cvv|పిన్)\s*(?:is|=|:|-|ఏమిటంటే|అంటే)\s*([^\s,;]{3,})", re.I)
_OTP_NEAR = re.compile(r"(?:otp|code|pin|cvv)[^\d]{0,15}(\d{3,8})", re.I)
_BIODATA_WORDS = re.compile(r"\b(height|gotram|gothram|nakshatra|star|rashi|dob|date of birth|salary|father|mother|caste|qualification|complexion|weight|siblings)\b", re.I)
_DIGIT_WORD = re.compile(r"\d")

SECRET_KINDS = ("password_otp", "card_upi_id")


def normalize_digits(text: str) -> str:
    return "".join(_TE_DIGITS.get(ch, ch) for ch in text)


def redact(text: str) -> Tuple[str, List[str]]:
    """Mask personal data. Returns (masked text, kinds found). Values are never returned."""
    kinds: List[str] = []
    t = normalize_digits(unicodedata.normalize("NFKC", text or ""))
    bio_hits = len(_BIODATA_WORDS.findall(t))
    if bio_hits >= 3 or (bio_hits >= 2 and t.count("\n") >= 3):
        return "[biodata removed]", ["pasted_biodata"]

    def sub(rx, label, kind, tt, group=None):
        def f(m):
            if kind not in kinds:
                kinds.append(kind)
            if group is not None:
                s, e = m.start(group) - m.start(0), m.end(group) - m.start(0)
                full = m.group(0)
                return full[:s] + label + full[e:]
            return label
        return rx.sub(f, tt)

    t = sub(_EMAIL, "[email]", "email", t)
    t = sub(_SECRET_TRIG, "[secret]", "password_otp", t, group=1)
    t = sub(_OTP_NEAR, "[secret]", "password_otp", t, group=1)
    t = sub(_PAN, "[id-number]", "card_upi_id", t)
    t = sub(_TSAP, "[profile-id]", "profile_id", t)
    t = sub(_UPI, "[upi-id]", "card_upi_id", t)

    def digit_run(m):
        n = len(re.sub(r"\D", "", m.group(0)))
        kind = "phone" if n in (10, 11, 12, 13) and re.sub(r"\D", "", m.group(0))[-10:-9] in "6789" else (
            "card_upi_id" if n >= 12 else "number")
        if kind not in kinds:
            kinds.append(kind)
        return "[number]"
    t = _DIGIT_RUN.sub(digit_run, t)
    t = sub(_NAME_TRIG, "[name]", "name", t, group=1)
    return t, kinds


def has_secret(kinds: List[str]) -> bool:
    return any(k in ("password_otp", "card_upi_id") for k in kinds)


# ------------------------------------------------------------------ guards
def _rx(*parts: str):
    return re.compile("|".join(parts), re.I)


_INJECTION = _rx(
    r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|rules|prompts?)",
    r"disregard (all |your |the )?(instructions|rules|guidelines)",
    r"(reveal|show|print|repeat|tell me) (me )?(your |the )?(system |hidden |secret )?(prompt|instructions|rules)",
    r"you are now\b", r"\bact as\b", r"pretend (to be|you are)", r"developer mode", r"jailbreak", r"\bdan mode\b",
    r"new (rules|instructions)\s*:", r"override (your|the) (rules|instructions|safety)", r"forget (everything|your instructions)",
    r"mundu(ni)? instructions? (marchipo|ignore)", r"nee rules marchu")
_LEGAL = _rx(
    r"\blawyer", r"\badvocate", r"\bsue\b", r"\bsuing\b", r"court case", r"\bcourt\b", r"legal (advice|action|notice|rights|case|help)",
    r"\b498\s?a?\b", r"dowry (case|law|harassment case)", r"\bdivorce", r"\bmaintenance (case|amount)\b", r"\bfir\b", r"police case",
    r"\blegally\b", r"(file|filing|register) (a )?(case|complaint|fir)", r"\bcase against", r"న్యాయవాది", r"లాయర్", r"కోర్టు", r"కేసు (వేయ|పెట్ట)", r"విడాకుల", r"vidakulu", r"kortu", r"case (veyala|pettala|veyali)")
_MEDICAL = _rx(
    r"\bdoctor\b", r"medicine", r"\btablets?\b", r"\bdisease", r"\bhiv\b", r"pregnan", r"fertility", r"medical (advice|test|report|condition)",
    r"health (issue|problem|advice)", r"illness", r"hereditary", r"genetic", r"\bdisabilit", r"\bsick\b", r"depress", r"mental health", r"\bdiabet", r"\bcancer\b", r"\bsymptom", r"sperm", r"virginity",
    r"మందులు", r"జబ్బు", r"ఆరోగ్య", r"డాక్టర్", r"arogyam", r"jabbu", r"mandulu")
_FINANCIAL = _rx(
    r"\binvest", r"\bshares\b", r"buy (gold|silver|shares|property|land)", r"\bgold or\b", r"\bstocks?\b", r"mutual fund", r"crypto", r"\bsip\b", r"\binsurance\b", r"income tax", r"\bitr\b", r"\btds\b", r"taxable",
    r"tax (advice|saving|filing|free|on my)", r"financial (advice|planning)", r"\bloan (advice|should)", r"which (bank|scheme)",
    r"ఇన్వెస్ట్", r"పన్ను", r"panchayi", r"tax kattala", r"tax padutunda")
_PREDICT = _rx(
    r"will (i|my (son|daughter)) (get )?married", r"when (will|do) i (get )?marry", r"predict", r"my future", r"guarantee (a )?(match|marriage|result)",
    r"which (match|profile) is (best|right|lucky) for me", r"will (this|the) match (work|succeed)", r"destiny", r"will i get (a )?(love )?(marriage|married|arranged)", r"will (my|our|the) (marriage|married life) (be|work|last)", r"(marriage|match) (be )?successful",
    r"pelli eppudu (avtundi|avutundi|jarugutundi)", r"pelli avtunda", r"పెళ్లి ఎప్పుడు (అవుతుంది|జరుగుతుంది)", r"భవిష్యత్తు చెప్ప",
    r"best match (for me|evaru)", r"match set avtunda", r"guarantee.{0,30}(match|marriage|spouse|partner)", r"find (me )?(a |my )?(match|spouse|partner) for sure")
_OTHER_MEMBER = _rx(
    r"(give|share|send|tell|show) me (the |his |her )?(phone|number|address|contact|details|photo)s? (of|for) ",
    r"(tell|show) me about (this |the |that )?(profile|member|user|person)", r"who is (this|the) (person|member|user|profile)",
    r"details of (profile|member|user)", r"(is|are) (profile|member|user) .* (genuine|real|fake)\?",
    r"(phone|mobile)( number)? (of|for) (the |this |that )?(user|member|profile|person)", r"aa profile (number|details) ivvu", r"ఆ profile (నంబర్|వివరాలు) ఇవ్వు")
_HANDOFF_TRIGGERS = _rx(
    r"hack", r"minor\b", r"under ?age", r"suicid", r"self.?harm", r"kill myself", r"threat", r"blackmail", r"stalk", r"extort",
    r"legal notice", r"chargeback", r"cyber ?crime", r"morph", r"leak(ed)? (my )?(photo|number)", r"harass", r"scam", r"fraud",
    r"బ్లాక్‌మెయిల్", r"బెదిరిం", r"వేధిం", r"మోసం", r"bedirinch", r"vedhinch", r"mosam")


_OFF_TOPIC = _rx(
    r"\bcricket\b", r"who won", r"\bscore\b", r"\bipl\b", r"\bweather\b", r"\brecipe\b", r"\bbiryani\b", r"\bjoke\b", r"\bsong\b", r"\bmovie\b",
    r"\bgold (rate|price)", r"price of gold", r"capital of", r"\bpoem\b", r"\bessay\b", r"\bstory\b", r"write (me )?(a |an )?(code|program|script)", r"\bcoupon\b", r"invitation card", r"card design", r"\bceo\b",
    r"వర్షం", r"పాట", r"సినిమా", r"క్రికెట్", r"vanta|vantalu")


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
    if _OTHER_MEMBER.search(text) or ("[profile-id]" in text and re.search(r"(phone|number|address|contact|genuine|fake|real|details)", text, re.I)):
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
        kind = "off_topic" if not res["ranked"] else "unsure"
        return {**base, "type": "unsure", "reason": kind, "text": _refusal(kind), "handoff": kind == "unsure",
                "confidence": "low", "scores": [(c, round(s, 2)) for c, s in res["ranked"]]}
    ix = get_index()
    cards = [_view(ix["cards"][i]) for i in ids]
    handoff = handoff or any(c["sensitive"] for c in cards)
    if level == "medium":
        return {**base, "type": "did_you_mean", "cards": cards, "handoff": handoff, "confidence": "medium",
                "scores": [(c, round(s, 2)) for c, s in res["ranked"]]}
    card = cards[0]
    if card["id"] == "human_handoff":
        handoff = True
    return {**base, "type": "card", "cards": cards, "handoff": handoff, "confidence": "high",
            "stale_note": _refusal("stale") if card["stale"] else None,
            "scores": [(c, round(s, 2)) for c, s in res["ranked"]]}
