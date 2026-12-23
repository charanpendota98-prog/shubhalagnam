"""
MANA VIVAHA SUPPORT BOT: KNOWLEDGE BASE (Tier 0, no LLM)
========================================================
Curated bilingual cards the support bot may show. The bot never writes policy
from memory: every answer is a card from this file, shown as written.

Rules for editing (enforced by backend/tests/test_support_kb.py):
- No raw digits in card text. Every amount, duration or count is a
  ``{{PLACEHOLDER}}`` filled at render time from a code constant, a live flag
  or a named policy value in ``POLICY`` below.
- Each ``POLICY`` value is checked against the published policy page text.
- Every policy-type card starts with a one-line Yes/No summary (``summary``).
- Cards carry a source page and a review date. Past ``REVIEW_MAX_DAYS`` the
  bot appends a "please confirm with support" line.

Nothing here reads member data. Placeholders read only code constants and
global flags.
"""
from __future__ import annotations

import os
import re
from datetime import date
from typing import Callable, Dict, List, Optional

SUPPORT_EMAIL = "manavivaha@gmail.com"      # checked against frontend/src/lib/policy-facts.ts
REVIEW_MAX_DAYS = 120

# Named policy numbers. Each one is checked in tests against the published page.
POLICY: Dict[str, str] = {
    "REFUND_DAYS": "7",            # /refund: full refund within 7 days when no request was sent
    "REFUND_REPLY_DAYS": "2",      # /refund: approve or decline within 2 working days
    "REFUND_CREDIT_MIN": "5",      # /refund: credited in 5-7 working days (low end)
    "REFUND_CREDIT_MAX": "7",
    "DUP_REFUND_MIN": "3",         # /refund: duplicate payment refunded in 3-5 working days
    "DUP_REFUND_MAX": "5",
    "TECH_FIX_HOURS": "24",        # /refund: credits missing after payment, target fix or refund in 24h
    "GST_HOURS": "24",             # /refund: ask for a GST invoice within 24 hours
    "SUPPORT_REPLY_HOURS": "24",   # /refund footer: reply within 24h
    # The one complaint clock: 48 hours to acknowledge, one month to redress
    # (frontend/src/lib/complaint-clocks.ts and backend/ecosystem3.py hold the
    # same two numbers).
    "ACK_HOURS": "48",             # complaint acknowledged within 48h
    "GRIEVANCE_DAYS": "30",        # complaint redress within one month
    "MIN_AGE_BRIDE": "18",         # /privacy: bride 18+
    "MIN_AGE_GROOM": "21",         # /privacy: groom 21+
    "WORK_FROM": "9",              # /refund footer: Mon-Sat, 9 AM to 8 PM IST
    "WORK_TO": "8",
}

# ------------------------------------------------------------------ placeholders


def _lazy(name: str):
    import importlib
    return importlib.import_module(name)


def _rs(v: int) -> str:
    return "\u20b9" + format(int(v), ",d")


def ph_free_req(lang: str) -> str:
    return str(int(_lazy("interest").PLANS["FREE"]["profiles"]))


def ph_plan_line(lang: str) -> str:
    plans = _lazy("interest").PLANS
    parts = []
    for code in ("S_99", "S_199", "S_299", "S_499"):
        p = plans[code]
        if lang == "te":
            parts.append("%s: %d రిక్వెస్ట్‌లు (%d రోజులు)" % (_rs(p["price"]), p["profiles"], p["validity_days"]))
        else:
            parts.append("%s: %d requests (%d days)" % (_rs(p["price"]), p["profiles"], p["validity_days"]))
    return "; ".join(parts)


def ph_vendor_line(lang: str) -> str:
    pk = {p["code"]: p for p in _lazy("vendors").PACKAGES}
    a, b = pk["V_SINGLE_POST"], pk["V_BASIC"]
    if lang == "te":
        return "%s: ఒక రోజు private promo kit (directory listing కాదు); %s: %d రోజుల directory listing" % (
            _rs(a["price"]), _rs(b["price"]), b["days"])
    return "%s: one-day private promo kit (not a directory listing); %s: directory listing for %d days" % (
        _rs(a["price"]), _rs(b["price"]), b["days"])


def ph_ref_flat(lang: str) -> str:
    return _rs(_lazy("referral_rules").COMMISSION_PER_PAID_REFERRAL_PAISE // 100)


def ph_ref_bonuses(lang: str) -> str:
    ach = _lazy("referral_rules").ACHIEVEMENTS_PAISE
    items = ["%d \u2192 %s" % (n, _rs(ach[n] // 100)) for n in sorted(ach)]
    return ", ".join(items)


def ph_min_payout(lang: str) -> str:
    return _rs(int(_lazy("referral").MIN_PAYOUT))


def ph_ref_status(lang: str) -> str:
    ref = _lazy("referral")
    if not ref.rewards_enabled():
        return ref.REWARDS_CLOSED_TE if lang == "te" else ref.REWARDS_CLOSED_EN
    if not ref.payouts_enabled():
        return ref.PAYOUTS_CLOSED_TE if lang == "te" else ref.PAYOUTS_CLOSED_EN
    return ("చెల్లింపు రిక్వెస్ట్‌లు తెరిచి ఉన్నాయి; ప్రతి రిక్వెస్ట్‌ను మేము చూసి ఆమోదిస్తాం."
            if lang == "te" else "Payout requests are open; each request is reviewed before it is approved.")


def ph_checkout_status(lang: str) -> str:
    mode = _lazy("paypro").pay_config().get("mode", "unconfigured")
    if mode == "unconfigured":
        return ("ప్రస్తుతం paid checkout అందుబాటులో లేదు. అధికారిక చెల్లింపు వివరాలు app లో కనిపించే వరకు ఎవరికీ డబ్బు పంపకండి."
                if lang == "te" else
                "Paid checkout is not available right now. Do not send money to anyone until official payment details are shown in the app.")
    return ("చెల్లింపు ఆప్షన్లు app లో చూపిన విధంగా మాత్రమే వాడండి; ఎవరికీ నేరుగా డబ్బు పంపకండి."
            if lang == "te" else
            "Pay only through the options shown in the app; never send money to anyone directly.")


def ph_request_valid_days(lang: str) -> str:
    return str(int(_lazy("interest").EXPIRY_DAYS))


def ph_daily_cap(lang: str) -> str:
    return str(int(_lazy("interest").MAX_PER_DAY))


def ph_checkout_summary(lang: str) -> str:
    """First line of the payment card. It never says a member can pay while checkout is not configured."""
    mode = _lazy("paypro").pay_config().get("mode", "unconfigured")
    if mode == "unconfigured":
        return "ప్రస్తుతం paid checkout అందుబాటులో లేదు." if lang == "te" else "Paid checkout is not available right now."
    return ("App లో చూపిన options ద్వారా మాత్రమే pay చేయండి." if lang == "te"
            else "Pay only through the options shown in the app.")


def ph_qr_minutes(lang: str) -> str:
    return str(int(_lazy("contact_reveal").TTL_SECONDS) // 60)


def ph_support_email(lang: str) -> str:
    return SUPPORT_EMAIL


def ph_support_form(lang: str) -> str:
    """The support form in the chat: the route that provably works.

    The address beside it is the owner's chosen public contact (14 Nov 2026). Whether mail sent to it is
    read has never been established, so it is offered as the second way to reach him, not the only one.
    """
    # The launcher is labelled "Help" in English and "సహాయం" in Telugu, and the
    # chip inside it is "Talk to a person" / "మా team తో మాట్లాడండి". Naming a
    # "Support" control sent people looking for a label that is on no page.
    return ("the support form (Help → Talk to a person)" if lang == "en"
            else "support form (సహాయం → మా team తో మాట్లాడండి)")


PLACEHOLDERS: Dict[str, Callable[[str], str]] = {
    "FREE_REQ": ph_free_req,
    "PLAN_LINE": ph_plan_line,
    "VENDOR_LINE": ph_vendor_line,
    "REF_FLAT": ph_ref_flat,
    "REF_BONUSES": ph_ref_bonuses,
    "MIN_PAYOUT": ph_min_payout,
    "REF_STATUS": ph_ref_status,
    "CHECKOUT_STATUS": ph_checkout_status,
    "CHECKOUT_SUMMARY": ph_checkout_summary,
    "REQUEST_VALID_DAYS": ph_request_valid_days,
    "DAILY_REQUEST_CAP": ph_daily_cap,
    "QR_MINUTES": ph_qr_minutes,
    "SUPPORT_EMAIL": ph_support_email,
    "SUPPORT_FORM": ph_support_form,
}
for _k, _v in POLICY.items():
    PLACEHOLDERS[_k] = (lambda val: (lambda lang: val))(_v)

_PH_RE = re.compile(r"\{\{([A-Z0-9_]+)\}\}")


def render(text: str, lang: str) -> str:
    """Fill placeholders. An unknown or failing placeholder raises, so a card never ships a hole."""
    def sub(m):
        fn = PLACEHOLDERS.get(m.group(1))
        if fn is None:
            raise KeyError("unknown placeholder " + m.group(1))
        return fn(lang)
    return _PH_RE.sub(sub, text)


def placeholders_in(text: str) -> List[str]:
    return _PH_RE.findall(text)


# ------------------------------------------------------------------ cards


def C(cid, topic, src, title, summary, body, qs, sensitive=False, keywords=()):
    return {
        "id": cid, "topic": topic, "source": src, "sensitive": sensitive,
        "title": {"en": title[0], "te": title[1]},
        "summary": {"en": summary[0], "te": summary[1]},
        "body": {"en": body[0], "te": body[1]},
        "questions": list(qs), "keywords": list(keywords),
        "owner": "support", "last_reviewed": "2026-12-07",
    }


CARDS: List[Dict] = [
    C("reg_how", "registration", "/register",
      ("How to register", "Register ఎలా చేయాలి"),
      ("Registration is free and takes a few steps.", "Registration ఉచితం, కొన్ని steps లో అయిపోతుంది."),
      ("Open the Register page, enter your phone number and a password, then fill your details and add a clear photo. You get {{FREE_REQ}} free interest requests when you register.",
       "Register page తెరిచి, phone number మరియు password ఇచ్చి, మీ వివరాలు నింపి, స్పష్టమైన photo పెట్టండి. Register అయినప్పుడు {{FREE_REQ}} ఉచిత ఆసక్తి రిక్వెస్ట్లు వస్తాయి."),
      ["how to register", "how do i create an account", "sign up for manavivaha", "i want to join", "new account create cheyali",
       "registration ela cheyali", "regestration ela", "register avvadam ela", "account ela create cheyali",
       "రిజిస్టర్ ఎలా చేయాలి", "కొత్త ఖాతా ఎలా తెరవాలి", "నేను చేరాలనుకుంటున్నాను", "profile create cheyyadam ela"],
      keywords=["register", "signup", "join", "create account"]),
    C("reg_free", "registration", "/pricing",
      ("Is registration free?", "Registration ఉచితమా?"),
      ("Yes. Registration is free and includes {{FREE_REQ}} interest requests.", "అవును. Registration ఉచితం, {{FREE_REQ}} ఆసక్తి రిక్వెస్ట్లు కూడా ఉచితంగా వస్తాయి."),
      ("You do not pay to register. The first {{FREE_REQ}} interest requests are free. Paid plans are optional and are shown on the Pricing page.",
       "Register చేయడానికి డబ్బు కట్టక్కరలేదు. మొదటి {{FREE_REQ}} ఆసక్తి రిక్వెస్ట్లు ఉచితం. Paid plans ఐచ్ఛికం, Pricing page లో చూడవచ్చు."),
      ["is registration free", "do i have to pay to register", "free start what is included", "how many free requests",
       "registration free aa", "register cheyadaniki dabbulu kavala", "free requests entha", "free ga em vastayi",
       "రిజిస్ట్రేషన్ ఉచితమా", "ఉచితంగా ఎన్ని requests వస్తాయి", "register చేయడానికి డబ్బులు కట్టాలా"],
      keywords=["free", "ucitam", "cost"]),
    C("login_how", "account", "/login",
      ("How to log in", "Login ఎలా చేయాలి"),
      ("Log in with your phone number and password.", "మీ phone number మరియు password తో login అవ్వండి."),
      ("Open the Login page and enter the phone number you registered with and your password. If you added a passkey, you can use it instead.",
       "Login page లో register చేసిన phone number మరియు password ఇవ్వండి. Passkey పెట్టుకుంటే దానితో కూడా login అవ్వొచ్చు."),
      ["how to log in", "cannot login", "login not working", "sign in problem", "unable to login to my account",
       "login ela cheyali", "login avvadam ledu", "login avvatledu", "login ayipovatledu",
       "లాగిన్ ఎలా చేయాలి", "లాగిన్ అవ్వడం లేదు", "నా ఖాతాలోకి వెళ్లలేకపోతున్నాను"],
      keywords=["login", "signin", "passkey"]),
    C("pwd_forgot", "account", "/login",
      ("Forgot password", "Password మర్చిపోయాను"),
      ("You can reset it if you added an email; otherwise contact support.", "Email add చేసి ఉంటే reset చేయవచ్చు; లేకపోతే support ని సంప్రదించండి."),
      ("Use Forgot password on the Login page. A reset code goes to the email you added to your account. If you never added an email, raise a ticket in {{SUPPORT_FORM}}, or write to {{SUPPORT_EMAIL}} from any email and tell us the phone number on your profile. We will never ask for your password or any code.",
       "Login page లో Forgot password వాడండి. మీ account కి add చేసిన email కి reset code వస్తుంది. Email ఎప్పుడూ add చేయకపోతే {{SUPPORT_FORM}} లో ticket పెట్టి, లేదా {{SUPPORT_EMAIL}} కి రాసి, profile లోని phone number చెప్పండి. మేము మీ password గానీ code గానీ ఎప్పుడూ అడగము."),
      ["i forgot my password", "reset password", "password change cheyali", "how to recover my account",
       "password marchipoyanu", "password marchipoya ela reset cheyali", "password marchipoyam",
       "పాస్‌వర్డ్ మర్చిపోయాను", "పాస్‌వర్డ్ ఎలా మార్చాలి", "password reset చేయాలి"],
      keywords=["password", "reset", "forgot", "recover"]),
    C("never_share", "security", "/safety",
      ("Never share your password or codes", "Password, code ఎవరికీ చెప్పకండి"),
      ("No. Never share your password, any code or card details with anyone.", "కాదు. మీ password, code, card వివరాలు ఎవరికీ చెప్పకండి."),
      ("Mana Vivaha staff will never ask for your password or a code. This chat will not ask for them either. If someone asks you for them, do not share, and report it in {{SUPPORT_FORM}}, or write to {{SUPPORT_EMAIL}}.",
       "Mana Vivaha team మీ password గానీ code గానీ ఎప్పుడూ అడగదు. ఈ chat కూడా అడగదు. ఎవరైనా అడిగితే ఇవ్వకండి, {{SUPPORT_FORM}} లో report చేయండి, లేదా {{SUPPORT_EMAIL}} కి report చేయండి."),
      ["is it ok to tell my password to support", "should i share my otp", "someone asked for my password", "is it safe to give my otp", "do you ask for my password",
       "otp evariki cheppali", "password evaraina adigaru", "otp share cheyocha",
       "OTP ఎవరికైనా చెప్పాలా", "నా password ఎవరో అడిగారు"],
      sensitive=True, keywords=["otp", "password", "share", "scam"]),
    C("email_add", "account", "/me",
      ("Add an email to your account", "Account కి email add చేయడం"),
      ("Yes, you can add an email for account recovery.", "అవును, account recovery కోసం email add చేయవచ్చు."),
      ("In your account page, add an email address and confirm it with the code we send. It is optional, and it lets you reset your password yourself.",
       "మీ account page లో email address add చేసి, మేము పంపే code తో confirm చేయండి. ఇది ఐచ్ఛికం; దీంతో password మీరే reset చేసుకోవచ్చు."),
      ["how to add email", "add email to my account", "verify my email", "email add cheyali", "email verify ela",
       "email ela add cheyyali", "ఇమెయిల్ ఎలా add చేయాలి", "ఈమెయిల్ verify చేయాలి"],
      keywords=["email", "verify"]),
    C("profile_edit", "profile", "/me",
      ("Edit your profile and photos", "Profile, photos edit చేయడం"),
      ("Yes, you can edit your profile and photos after registering.", "అవును, Register అయిన తర్వాత profile, photos edit చేయవచ్చు."),
      ("Log in and open your account page. You can change your details and add or replace photos there. Changes to photos go through the same photo checks again.",
       "Login అయి మీ account page తెరవండి. అక్కడ వివరాలు మార్చవచ్చు, photos add లేదా replace చేయవచ్చు. Photos మార్చినప్పుడు మళ్లీ అవే photo checks జరుగుతాయి."),
      ["how to edit my profile", "change my details", "update profile photo", "can i change my photo", "edit profile after registration",
       "profile edit ela cheyali", "photo marchali ela", "details marchukovacha", "profile lo marpulu cheyyadam",
       "ప్రొఫైల్ ఎలా edit చేయాలి", "ఫోటో మార్చాలి", "వివరాలు మార్చుకోవచ్చా"],
      keywords=["edit", "update", "change", "photo"]),
    C("photo_rules", "profile", "/register",
      ("Photo rules", "Photo నియమాలు"),
      ("A clear photo of your own face is needed; blurry or unclear photos can be rejected.", "మీ ముఖం స్పష్టంగా కనిపించే photo కావాలి; blur photos reject అవ్వవచ్చు."),
      ("Add a clear, recent photo of yourself with your face visible. Photos go through automatic quality and face checks. A photo with no clear face, heavy blur, or text written over it can be rejected. If your photo is rejected, try a brighter photo taken from the front.",
       "మీ ముఖం స్పష్టంగా కనిపించే ఇటీవలి photo పెట్టండి. Photos కి automatic quality, face checks ఉంటాయి. ముఖం కనిపించని, చాలా blur ఉన్న, మీద text రాసిన photo reject అవ్వవచ్చు. Reject అయితే వెలుతురులో, ముందు నుంచి తీసిన photo ప్రయత్నించండి."),
      ["photo rejected", "why was my photo rejected", "photo upload not working", "what photo should i upload", "photo requirements",
       "photo reject ayindi", "photo upload avvatledu", "ye photo pettali", "photo enduku reject ayyindi",
       "ఫోటో reject అయింది", "ఫోటో upload అవ్వడం లేదు", "ఏ ఫోటో పెట్టాలి"],
      keywords=["photo", "picture", "rejected", "upload", "face"]),
    C("verification", "profile", "/verify",
      ("Verification status", "Verification status"),
      ("No. Buying a plan does not make a profile verified.", "కాదు. Plan కొంటే profile verified అవ్వదు."),
      ("Verification status is shown separately on a profile. Paying for a plan or publishing a profile does not mean the profile has been verified. Please use your own judgement and follow the safety tips before sharing anything personal.",
       "Verification status profile లో విడిగా చూపిస్తారు. Plan కొన్నా, profile publish అయినా అది verified అని అర్థం కాదు. వ్యక్తిగత వివరాలు చెప్పే ముందు బాగా ఆలోచించండి, safety tips పాటించండి."),
      ["what is verified profile", "does paying make me verified", "verification badge", "is the profile genuine", "how do i get verified",
       "verified ante enti", "verify ela avvali", "verified badge ela vastundi", "profile nijamena",
       "వెరిఫైడ్ అంటే ఏమిటి", "ప్రొఫైల్ verify ఎలా అవ్వాలి", "ఈ profile నిజమైనదేనా"],
      keywords=["verified", "verification", "genuine", "fake"]),
    C("interest_how", "interest", "/requests",
      ("How interest requests work", "Interest request ఎలా పనిచేస్తుంది"),
      ("No, there is no chat. You send an interest request, and the other person decides.", "కాదు, chat లేదు. మీరు ఆసక్తి రిక్వెస్ట్ పంపిస్తారు, అవతలి వ్యక్తి నిర్ణయిస్తారు."),
      ("Open a profile and send an interest request. It uses one request credit. The profile owner can accept or decline. After the owner accepts, you can get their contact through a single-use QR that expires in {{QR_MINUTES}} minutes, as long as their privacy settings allow it. There is no in-site chat.",
       "Profile తెరిచి ఆసక్తి రిక్వెస్ట్ పంపండి. దీనికి ఒక request credit ఖర్చవుతుంది. Profile owner accept లేదా decline చేయవచ్చు. Owner accept చేసాక, వారి privacy settings అనుమతిస్తే, ఒక్కసారే వాడగల QR ద్వారా వారి contact పొందవచ్చు; ఆ QR {{QR_MINUTES}} నిమిషాల్లో expire అవుతుంది. Site లో chat లేదు."),
      ["how to send interest", "how does interest request work", "is there chat", "can i message a profile", "how do i contact someone",
       "interest ela pampali", "chat undha", "request ela pampali", "evaraina accept cheste em avtundi",
       "interest ఎలా పంపాలి", "chat ఉందా", "request పంపిన తర్వాత ఏమవుతుంది"],
      keywords=["interest", "request", "chat", "message"]),
    C("credits", "interest", "/pricing",
      ("Request credits", "Request credits"),
      ("Each interest request you send uses one credit, and a declined request gives it back.", "మీరు పంపే ప్రతి ఆసక్తి రిక్వెస్ట్ కి ఒక credit ఖర్చవుతుంది; decline అయితే తిరిగి వస్తుంది."),
      ("You start with {{FREE_REQ}} free credits. One sent request uses one credit. If the person declines, or does not reply within {{REQUEST_VALID_DAYS}} days, that credit comes back to your account. You cannot send two requests to the same profile, and there is a limit of {{DAILY_REQUEST_CAP}} requests a day.",
       "మొదట {{FREE_REQ}} ఉచిత credits ఉంటాయి. పంపిన ప్రతి request కి ఒక credit ఖర్చవుతుంది. వారు decline చేసినా, {{REQUEST_VALID_DAYS}} రోజుల్లో స్పందించకపోయినా ఆ credit మీ account కి తిరిగి వస్తుంది. ఒకే profile కి రెండు requests పంపలేరు, రోజుకు {{DAILY_REQUEST_CAP}} requests వరకు మాత్రమే."),
      ["how many credits do i have", "credits finished", "what is a credit", "do credits come back", "request limit per day",
       "credits ayipoyayi", "credit ante enti", "decline aite credit vastunda", "roju entha requests pampochu",
       "credits అయిపోయాయి", "credit అంటే ఏమిటి", "decline అయితే credit తిరిగి వస్తుందా"],
      keywords=["credit", "credits", "limit"]),
    C("contact_share", "privacy", "/privacy",
      ("When is contact shared?", "Contact ఎప్పుడు share అవుతుంది?"),
      ("No. Buying credits does not reveal a phone number. Contact is shared only after the profile owner accepts.", "కాదు. Credits కొంటే phone number కనిపించదు. Profile owner accept చేసాకే contact share అవుతుంది."),
      ("A phone number is never revealed just because you paid. Contact details become available only after the profile owner accepts your request and their privacy settings allow it. A contact QR is single use and expires after {{QR_MINUTES}} minutes; you can make a fresh one from the profile.",
       "డబ్బు కట్టినంత మాత్రాన phone number కనిపించదు. Profile owner మీ request accept చేసి, వారి privacy settings అనుమతిస్తేనే contact వివరాలు కనిపిస్తాయి. Contact QR ఒక్కసారే వాడగలరు, {{QR_MINUTES}} నిమిషాల్లో expire అవుతుంది; profile నుంచి కొత్తది తయారుచేసుకోవచ్చు."),
      ["will i see the phone number after paying", "how long does the contact qr last", "when do i get phone number", "will paying show contact number", "how to get contact details", "contact qr expired",
       "phone number ela vastundi", "number kanipinchatledu", "payment chesthe number vastunda", "qr expire ayindi",
       "ఫోన్ నంబర్ ఎప్పుడు కనిపిస్తుంది", "డబ్బులు కడితే నంబర్ వస్తుందా", "QR గడువు ముగిసింది"],
      keywords=["contact", "phone number", "qr", "number"]),
    C("hide_profile", "privacy", "/privacy",
      ("Hide your profile", "Profile hide చేయడం"),
      ("Yes. You can hide your profile from your account page. Contact access you gave earlier stops working.", "అవును, account page నుంచి profile hide చేయవచ్చు. ముందు ఇచ్చిన contact access పనిచేయడం ఆగిపోతుంది."),
      ("Use the delete or marriage-fixed option on your account page. Your profile is hidden from public search and the contact access you gave earlier stops working. Copies someone already saved outside Mana Vivaha cannot be taken back. It does not erase every stored record; for that, raise a ticket in {{SUPPORT_FORM}}, or write to {{SUPPORT_EMAIL}}.",
       "Account page లోని delete లేదా marriage-fixed option వాడండి. మీ profile public search నుంచి hide అవుతుంది, ముందు ఇచ్చిన contact access పనిచేయడం ఆగిపోతుంది. ఇప్పటికే ఎవరైనా బయట save చేసుకున్న copies ని తిరిగి తీసుకోలేము. అన్ని stored records erase అవ్వవు; దాని కోసం {{SUPPORT_FORM}} లో ticket పెట్టండి, లేదా {{SUPPORT_EMAIL}} కి రాయండి."),
      ["hide my profile", "make profile private", "i got married how to hide profile", "stop showing my profile",
       "profile hide cheyali", "naa profile private cheyali", "pelli ayindi profile aapali", "profile ela hide cheyyali",
       "ప్రొఫైల్ hide చేయాలి", "నా profile ఆపేయాలి", "పెళ్లి అయింది profile తీసేయాలి"],
      keywords=["hide", "private", "pause"]),
    C("plans", "payments", "/pricing",
      ("Plans and prices", "Plans, prices"),
      ("Yes, there are paid plans. Free registration comes first.", "అవును, paid plans ఉన్నాయి. Free registration మొదట వస్తుంది."),
      ("Plans: {{PLAN_LINE}}. Add-ons and vendor packages are separate. Current prices and offers are always on the Pricing page, and the price shown there is final. Contact access depends on the other person accepting; a plan does not guarantee a match. {{CHECKOUT_STATUS}}",
       "Plans: {{PLAN_LINE}}. Add-ons, vendor packages విడిగా ఉంటాయి. ప్రస్తుత prices, offers Pricing page లో ఎప్పుడూ ఉంటాయి, అక్కడ చూపిన price final. Contact access అవతలి వ్యక్తి accept చేయడంపై ఆధారపడి ఉంటుంది; plan తో match హామీ లేదు. {{CHECKOUT_STATUS}}"),
      ["what are the plans", "price list", "how much does it cost", "plan details", "which plan is best",
       "plans enti", "price entha", "plan ki entha avtundi", "ye plan teesukovali", "rate entha",
       "ప్లాన్లు ఏమిటి", "ధర ఎంత", "ఏ plan తీసుకోవాలి"],
      keywords=["plan", "price", "cost", "rate"]),
    C("checkout_status", "payments", "/pricing",
      ("Can I pay now?", "ఇప్పుడు pay చేయవచ్చా?"),
      ("{{CHECKOUT_SUMMARY}}", "{{CHECKOUT_SUMMARY}}"),
      ("{{CHECKOUT_STATUS}} Never send money by personal UPI, bank transfer or a link someone sent you. If you are unsure whether a payment request is real, raise a ticket in {{SUPPORT_FORM}}, or write to {{SUPPORT_EMAIL}} first.",
       "{{CHECKOUT_STATUS}} Personal UPI, bank transfer లేదా ఎవరో పంపిన link ద్వారా డబ్బు పంపకండి. ఒక payment request నిజమో కాదో తెలియకపోతే ముందు {{SUPPORT_FORM}} లో ticket పెట్టండి, లేదా {{SUPPORT_EMAIL}} కి రాయండి."),
      ["where can i pay for a plan", "ippudu plan kontunna ela cheyali", "can i pay now", "payment option not showing", "how to pay", "where to pay", "payment page not opening", "someone asked me to pay on upi",
       "ippudu pay cheyocha", "payment ela cheyali", "dabbulu ekkada kattali", "pay option kanapadatledu", "upi ki dabbulu pampamannaru",
       "ఇప్పుడు pay చేయవచ్చా", "డబ్బులు ఎక్కడ కట్టాలి", "చెల్లింపు ఎలా చేయాలి"],
      sensitive=True, keywords=["pay", "payment", "upi", "checkout"]),
    C("payment_failed", "payments", "/refund",
      ("Paid but credits missing", "Paid చేసాను కానీ credits రాలేదు"),
      ("Yes, this is covered. Send us the details and we will fix it or refund.", "అవును, దీనికి పరిష్కారం ఉంది. వివరాలు పంపండి, fix లేదా refund చేస్తాం."),
      ("If your payment went through but credits were not added, raise a ticket in {{SUPPORT_FORM}}, or write to {{SUPPORT_EMAIL}} with your Profile ID, payment date, amount, the payment reference or transaction ID, and a screenshot. If one order was paid twice, we verify and refund in {{DUP_REFUND_MIN}} to {{DUP_REFUND_MAX}} working days. For a missing-credits problem we target a fix or refund within {{TECH_FIX_HOURS}} hours of your report. You can also tap Talk to a person to log it with our team.",
       "Payment అయింది కానీ credits రాకపోతే, Profile ID, payment date, amount, payment reference లేదా transaction ID, screenshot తో {{SUPPORT_FORM}} లో ticket పెట్టండి, లేదా {{SUPPORT_EMAIL}} కి రాయండి. ఒకే order రెండుసార్లు pay అయితే verify చేసి {{DUP_REFUND_MIN}} నుంచి {{DUP_REFUND_MAX}} working days లో refund చేస్తాం. Credits రాకపోతే, మీరు report చేసిన {{TECH_FIX_HOURS}} గంటల్లో fix లేదా refund చేయడం మా లక్ష్యం. మా team కి తెలియజేయడానికి మా team తో మాట్లాడండి కూడా నొక్కవచ్చు."),
      ["i paid two times by mistake", "paid twice by mistake", "money deducted plan not active", "payment done but credits not added", "money deducted credits not received", "paid twice", "double payment", "payment failed but money cut",
       "payment ayindi credits raaledu", "dabbulu cut ayyayi credits ledu", "rendu sarlu payment ayindi", "payment fail ayindi dabbulu poyayi",
       "డబ్బులు కట్ అయ్యాయి credits రాలేదు", "రెండుసార్లు payment అయింది", "payment అయింది కానీ credits రాలేదు"],
      sensitive=True, keywords=["deducted", "failed", "twice", "missing"]),
    C("refund_policy", "payments", "/refund",
      ("Refund policy", "Refund విధానం"),
      ("Yes, in some cases. Full refund within {{REFUND_DAYS}} days if you used no request; no refund on used credits.", "కొన్ని సందర్భాల్లో అవును. ఒక్క request కూడా వాడకపోతే {{REFUND_DAYS}} రోజుల్లో full refund; వాడిన credits కి refund లేదు."),
      ("If you paid and sent no request, you can ask for a full refund within {{REFUND_DAYS}} days of the payment date. After a request is sent, the used credits are not refunded, but a declined or unanswered request returns its credit. Bureau plans and activated add-ons follow the rules on the Refund page. There is no auto-renewal.",
       "Pay చేసి ఒక్క request కూడా పంపకపోతే, payment date నుంచి {{REFUND_DAYS}} రోజుల్లో full refund అడగవచ్చు. Request పంపిన తర్వాత వాడిన credits కి refund లేదు, కానీ decline అయిన లేదా స్పందన రాని request credit తిరిగి వస్తుంది. Bureau plans, activate అయిన add-ons కి Refund page లోని నియమాలు వర్తిస్తాయి. Auto-renewal లేదు."),
      ["nenu pay chesa kani request pampaledu refund kavali", "refund policy", "can i get a refund", "money back", "cancel my plan and refund", "refund rules",
       "refund istara", "refund policy enti", "naa dabbulu venakki vastaya", "plan cancel cheste refund",
       "రిఫండ్ ఇస్తారా", "డబ్బులు వాపసు వస్తాయా", "refund నియమాలు ఏమిటి"],
      sensitive=True, keywords=["refund", "money back", "cancel", "vapasu"]),
    C("refund_how", "payments", "/refund",
      ("How to ask for a refund", "Refund ఎలా అడగాలి"),
      ("Email us the payment details; we reply within {{REFUND_REPLY_DAYS}} working days.", "Payment వివరాలతో email చేయండి; {{REFUND_REPLY_DAYS}} working days లో reply ఇస్తాం."),
      ("Raise a ticket in {{SUPPORT_FORM}}, or write to {{SUPPORT_EMAIL}} with your Profile ID, payment date, amount, payment reference or transaction ID, and one line on the reason. We tell you approve or decline within {{REFUND_REPLY_DAYS}} working days. If approved, the money is credited to your bank or UPI, and reaches it in {{REFUND_CREDIT_MIN}} to {{REFUND_CREDIT_MAX}} working days, depending on your bank. You can also tap Talk to a person to log it with our team.",
       "Profile ID, payment date, amount, payment reference లేదా transaction ID, కారణం ఒక్క లైన్ లో {{SUPPORT_FORM}} లో ticket పెట్టండి, లేదా {{SUPPORT_EMAIL}} కి రాయండి. {{REFUND_REPLY_DAYS}} working days లో approve లేదా decline తెలియజేస్తాం. Approve అయితే మీ bank లేదా UPI కి డబ్బు వస్తుంది, bank బట్టి {{REFUND_CREDIT_MIN}} నుంచి {{REFUND_CREDIT_MAX}} working days పడుతుంది. మా team కి తెలియజేయడానికి మా team తో మాట్లాడండి కూడా నొక్కవచ్చు."),
      ["how to claim refund", "refund request process", "how long does refund take", "when will i get my refund", "refund status",
       "refund ela adagali", "refund ki entha time", "refund eppudu vastundi", "refund process enti",
       "రిఫండ్ ఎలా అడగాలి", "రిఫండ్ ఎప్పుడు వస్తుంది", "refund కి ఎంత సమయం"],
      sensitive=True, keywords=["refund", "status", "time"]),
    C("gst_invoice", "payments", "/refund",
      ("GST invoice", "GST invoice"),
      ("Yes. Ask within {{GST_HOURS}} hours of payment.", "అవును. Payment అయిన {{GST_HOURS}} గంటల్లో అడగండి."),
      ("For a GST invoice, raise a ticket in {{SUPPORT_FORM}}, or write to {{SUPPORT_EMAIL}} within {{GST_HOURS}} hours of payment and send your GSTIN if you have one. A receipt for every payment comes by email or WhatsApp.",
       "GST invoice కోసం payment అయిన {{GST_HOURS}} గంటల్లో {{SUPPORT_FORM}} లో ticket పెట్టండి, లేదా {{SUPPORT_EMAIL}} కి రాయండి, GSTIN ఉంటే పంపండి. ప్రతి payment కి receipt email లేదా WhatsApp లో వస్తుంది."),
      ["i need gst invoice", "invoice for my payment", "payment receipt", "bill copy", "gstin",
       "gst invoice kavali", "receipt ela techukovali", "bill kavali", "invoice ela",
       "GST invoice కావాలి", "రసీదు ఎలా పొందాలి", "బిల్లు కావాలి"],
      keywords=["gst", "invoice", "receipt", "bill"]),
    C("no_autorenew", "payments", "/refund",
      ("Auto-renewal", "Auto-renewal"),
      ("No. Plans never renew automatically.", "కాదు. Plans దానంతట అవే renew అవ్వవు."),
      ("Your plan does not renew on its own and there are no hidden charges. Only reminder messages come. To cancel a plan, tell support; remaining credits can be used until they expire.",
       "మీ plan దానంతట అదే renew అవ్వదు, hidden charges లేవు. Reminder messages మాత్రమే వస్తాయి. Plan cancel చేయాలంటే support కి చెప్పండి; మిగిలిన credits గడువు వరకు వాడవచ్చు."),
      ["how to stop subscription", "subscription ela aapali", "does my plan renew automatically", "auto renewal", "will i be charged every month", "subscription cancel", "hidden charges",
       "auto renew avtunda", "prati nela dabbulu cut avtaya", "subscription cancel ela", "hidden charges unnaya",
       "ఆటో రెన్యూ అవుతుందా", "ప్రతి నెల డబ్బులు కట్ అవుతాయా"],
      keywords=["renew", "subscription", "charges"]),
    C("vendors", "vendors", "/vendors",
      ("Vendor packages", "Vendor packages"),
      ("Vendor packages are separate from member plans, and no reach or leads are promised.", "Vendor packages member plans కంటే వేరు; reach, leads హామీ లేదు."),
      ("Vendor packages: {{VENDOR_LINE}}. No package promises external posting, views or leads. Use the Vendors page to apply.",
       "Vendor packages: {{VENDOR_LINE}}. ఏ package కీ external posting, views, leads హామీ లేదు. Apply చేయడానికి Vendors page వాడండి."),
      ["promote my catering service", "vendor packages", "how to list my business", "photographer listing", "advertise my shop", "vendor registration",
       "vendor account kavali", "naa business list cheyali", "photographer ga register", "shop advertise ela",
       "వెండర్ ప్యాకేజీలు", "నా వ్యాపారం list చేయాలి", "ఫోటోగ్రాఫర్ గా చేరాలి"],
      keywords=["vendor", "business", "listing", "advertise"]),
    C("bureau", "vendors", "/bureau",
      ("Marriage bureau plans", "Marriage bureau plans"),
      ("Bureaus have their own monthly plans.", "Bureaus కి వేరే monthly plans ఉన్నాయి."),
      ("Marriage bureaus use separate monthly workspace plans. A monthly cycle is a service, so refunds follow the Bureau rules on the Refund page. See the Bureau page for details.",
       "Marriage bureaus కి వేరే monthly workspace plans ఉంటాయి. Monthly cycle ఒక service కాబట్టి refunds Refund page లోని Bureau నియమాల ప్రకారం ఉంటాయి. వివరాలకు Bureau page చూడండి."),
      ["marriage bureau plan", "bureau registration", "i run a matrimony bureau", "bureau login",
       "bureau plan enti", "bureau account kavali", "naaku bureau undi",
       "మ్యారేజ్ బ్యూరో ప్లాన్", "బ్యూరో గా చేరాలి"],
      keywords=["bureau", "agency"]),
    C("referral_how", "referral", "/referral",
      ("Referral program (Creator Club)", "Referral program (Creator Club)"),
      ("Yes, there is a referral program. Rewards depend on paid referrals and are not guaranteed income.", "అవును, referral program ఉంది. Rewards paid referrals మీద ఆధారపడతాయి, ఆదాయం హామీ కాదు."),
      ("{{REF_STATUS}} Share your referral link or QR from the Referral page. When rewards are open, a referral commission of {{REF_FLAT}} is earned on a referred member's first qualifying paid plan. Just registering earns nothing. Rewards are subject to verification, refund checks, holds and applicable tax, and they are not income you can count on.",
       "{{REF_STATUS}} Referral page నుంచి మీ referral link లేదా QR share చేయండి. Rewards తెరిచి ఉన్నప్పుడు, referred member మొదటి qualifying paid plan కొన్నప్పుడు {{REF_FLAT}} referral commission వస్తుంది. కేవలం register అయితే ఏమీ రాదు. Rewards verification, refund checks, holds, వర్తించే tax కి లోబడి ఉంటాయి; అవి హామీ ఇచ్చే ఆదాయం కాదు."),
      ["what do i get for each referral", "referral ki entha istaru", "how does referral work", "how to earn by referring", "referral program details", "creator club", "how much do i get for referring",
       "referral ela work avtundi", "refer chesthe entha vastundi", "referral dabbulu ela", "creator club enti",
       "రిఫరల్ ఎలా పనిచేస్తుంది", "రిఫర్ చేస్తే ఎంత వస్తుంది", "క్రియేటర్ క్లబ్ అంటే ఏమిటి"],
      sensitive=True, keywords=["referral", "refer", "earn", "commission"]),
    C("referral_bonus", "referral", "/referral",
      ("Referral achievement bonuses", "Referral achievement bonuses"),
      ("Yes. One-time bonuses apply at set paid-referral counts.", "అవును. నిర్ణీత paid-referral counts వద్ద one-time bonuses ఉంటాయి."),
      ("{{REF_STATUS}} One-time achievement bonuses by number of paid referrals: {{REF_BONUSES}}. Each bonus is paid once per person. Only paid referrals count, and refunded ones do not. Bonuses are subject to the same checks and holds as other referral rewards.",
       "{{REF_STATUS}} Paid referrals సంఖ్య బట్టి one-time achievement bonuses: {{REF_BONUSES}}. ప్రతి bonus ఒక్కొక్కరికి ఒక్కసారే. Paid referrals మాత్రమే లెక్కలోకి వస్తాయి, refund అయినవి రావు. ఇతర referral rewards లాగే ఈ bonuses కి కూడా checks, holds వర్తిస్తాయి."),
      ["referral bonus", "milestone bonus", "level rewards", "badges", "what is legend badge", "bonus after 5 referrals",
       "referral bonus enti", "5 referrals ki bonus", "badge ela vastundi", "level rewards enti",
       "రిఫరల్ బోనస్", "5 రిఫరల్స్ కి బోనస్ ఎంత", "బ్యాడ్జ్ ఎలా వస్తుంది"],
      sensitive=True, keywords=["bonus", "badge", "level", "milestone"]),
    C("referral_withdraw", "referral", "/referral",
      ("Withdrawing referral earnings", "Referral earnings withdraw"),
      ("{{REF_STATUS}}", "{{REF_STATUS}}"),
      ("The minimum withdrawal is {{MIN_PAYOUT}}. Withdrawals are reviewed before they are approved, and a hold period applies before earnings become withdrawable. Timing and approval are not guaranteed. Your Referral page shows your exact balance and status.",
       "కనీస withdrawal {{MIN_PAYOUT}}. Withdrawals approve చేసే ముందు రివ్యూ అవుతాయి, earnings withdrawable అవ్వడానికి ముందు hold period ఉంటుంది. సమయం, approval హామీ కాదు. మీ Referral page లో exact balance, status కనిపిస్తాయి."),
      ["how to withdraw referral money", "minimum withdrawal", "when will i get my referral payment", "payout status", "wallet balance withdraw",
       "withdraw ela cheyali", "minimum withdrawal entha", "referral dabbulu eppudu vastayi", "wallet nundi dabbulu ela teeyali",
       "withdraw ఎలా చేయాలి", "కనీస withdrawal ఎంత", "రిఫరల్ డబ్బులు ఎప్పుడు వస్తాయి"],
      sensitive=True, keywords=["withdraw", "payout", "wallet", "balance"]),
    C("referral_link", "referral", "/referral",
      ("Referral link and QR", "Referral link, QR"),
      ("Yes. Each video or channel can have its own link and QR.", "అవును. ప్రతి video లేదా channel కి వేరే link, QR ఉండవచ్చు."),
      ("On the Referral page you can make a campaign link and QR for each video or channel and see clicks, sign-ups and rewards for each. Do not promise anyone income or guaranteed matches when you share it.",
       "Referral page లో ప్రతి video లేదా channel కి campaign link, QR తయారుచేసి, ప్రతిదానికి clicks, sign-ups, rewards చూడవచ్చు. Share చేసేటప్పుడు ఎవరికీ ఆదాయం లేదా match హామీలు ఇవ్వకండి."),
      ["where is my referral link", "how to get referral qr", "campaign link for video", "track my referral clicks", "share referral on youtube",
       "referral link ekkada", "qr ela techukovali", "video ki link ela", "clicks ela chudali",
       "రిఫరల్ లింక్ ఎక్కడ", "QR ఎలా తీసుకోవాలి", "వీడియో కి link కావాలి"],
      keywords=["link", "qr", "campaign", "creator"]),
    C("safety_report", "safety", "/safety",
      ("Report a profile", "Profile report చేయడం"),
      ("Yes. You can report any profile, and we review reports.", "అవును. ఏ profile నైనా report చేయవచ్చు, reports ని మేము చూస్తాం."),
      ("Open the profile and use Report. Tell us what looks wrong. For anything urgent or involving harassment or threats, also raise a ticket in {{SUPPORT_FORM}}, or write to {{SUPPORT_EMAIL}}. If you feel unsafe, contact your local police or emergency number first. Read the Safety page before you meet anyone.",
       "Profile తెరిచి Report వాడండి. ఏమి తప్పుగా ఉందో చెప్పండి. అత్యవసరం, వేధింపులు, బెదిరింపులు ఉంటే {{SUPPORT_FORM}} లో కూడా ticket పెట్టండి, లేదా {{SUPPORT_EMAIL}} కి రాయండి. మీకు ప్రమాదం అనిపిస్తే ముందు police కి లేదా emergency number కి కాల్ చేయండి. ఎవరినైనా కలిసే ముందు Safety page చదవండి."),
      ["report a profile", "fake profile", "someone is harassing me", "this person is asking for money", "abusive messages", "i feel unsafe",
       "fake profile report ela", "evaro vedhistunnaru", "dabbulu adugutunnaru", "report cheyali", "bedirinchutunnaru",
       "ఫేక్ ప్రొఫైల్ report చేయాలి", "ఎవరో వేధిస్తున్నారు", "డబ్బులు అడుగుతున్నారు"],
      sensitive=True, keywords=["report", "fake", "harassment", "abuse", "threat"]),
    C("safety_money", "safety", "/safety",
      ("Never pay a person to get a match", "Match కోసం ఎవరికీ డబ్బు ఇవ్వకండి"),
      ("No. Do not send advance money to any profile or agent.", "కాదు. ఏ profile కి లేదా agent కి advance డబ్బు పంపకండి."),
      ("Asking for advance money, gifts or fees before a meeting is a warning sign. Do not send money to a profile, even if the story sounds real. Report it from the profile and raise a ticket in {{SUPPORT_FORM}}, or write to {{SUPPORT_EMAIL}}. Accounts that ask for advance money can be banned.",
       "కలవక ముందే advance డబ్బు, gifts, fees అడగడం ప్రమాద సూచన. కథ నిజంలా అనిపించినా ఏ profile కి డబ్బు పంపకండి. Profile నుంచి report చేసి {{SUPPORT_FORM}} లో ticket పెట్టండి, లేదా {{SUPPORT_EMAIL}} కి రాయండి. Advance డబ్బు అడిగే accounts ban అవ్వవచ్చు."),
      ["profile asked me to send money", "advance money for marriage", "is it safe to send money to a profile", "gift money before meeting", "loan request from match",
       "match dabbulu adigaru", "advance ga dabbulu pampala", "marriage ki mundu dabbulu ivvala", "gift ki dabbulu adigaru",
       "ప్రొఫైల్ డబ్బులు అడిగింది", "పెళ్లికి ముందు డబ్బులు పంపాలా"],
      sensitive=True, keywords=["advance", "money", "scam", "fraud", "cheating"]),
    C("account_delete", "privacy", "/privacy",
      ("Delete my account", "Account delete చేయడం"),
      ("You can delete your account. Deleting hides your profile; full erasure needs a separate request.", "Account delete చేయవచ్చు. Delete చేస్తే profile hide అవుతుంది; పూర్తి erasure కి వేరే request కావాలి."),
      ("Deleting your account hides your profile from public search, and unused credits are forfeited. It does not erase every stored record. For full erasure, raise an erasure request in {{SUPPORT_FORM}}, or send it to {{SUPPORT_EMAIL}}; we verify your identity and process it under applicable law.",
       "Account delete చేస్తే మీ profile public search నుంచి hide అవుతుంది, వాడని credits పోతాయి. అన్ని stored records erase అవ్వవు. పూర్తి erasure కోసం {{SUPPORT_FORM}} లో erasure request పెట్టండి, లేదా {{SUPPORT_EMAIL}} కి పంపండి; మీ identity verify చేసి వర్తించే చట్టం ప్రకారం process చేస్తాం."),
      ["delete my account", "how to delete my data", "remove my profile permanently", "erase my information", "close my account",
       "account delete ela", "naa data delete cheyali", "profile permanent ga teeseyali", "account close cheyali",
       "అకౌంట్ డిలీట్ చేయాలి", "నా data తొలగించాలి", "ప్రొఫైల్ శాశ్వతంగా తీసేయాలి"],
      sensitive=True, keywords=["delete", "erase", "remove", "close"]),
    C("privacy_data", "privacy", "/privacy",
      ("Privacy and your data", "Privacy, మీ data"),
      ("Your contact numbers are not public; they are shared only after the profile owner accepts.", "మీ contact numbers public కాదు; profile owner accept చేసాకే share అవుతాయి."),
      ("Numbers are shared only after the profile owner accepts. You control hiding your profile. You can ask for your data to be corrected or erased by raising a ticket in {{SUPPORT_FORM}} or writing to {{SUPPORT_EMAIL}}. Complaints are acknowledged within {{ACK_HOURS}} hours and resolved within {{GRIEVANCE_DAYS}} days. Read the Privacy page for the full policy.",
       "Profile owner accept చేసాకే numbers share అవుతాయి. Profile hide చేయడం మీ చేతిలోనే. మీ data సరిచేయడానికి లేదా erase చేయడానికి {{SUPPORT_FORM}} లో ticket పెట్టవచ్చు, లేదా {{SUPPORT_EMAIL}} కి రాయవచ్చు. Complaints {{ACK_HOURS}} గంటల్లో అందిందని చెప్పి, {{GRIEVANCE_DAYS}} రోజుల్లో పరిష్కరిస్తాం. పూర్తి విధానం కోసం Privacy page చదవండి."),
      ["నా వివరాలు ఎవరు చూడగలరు", "who can see my details", "is my data safe", "who can see my phone number", "privacy policy", "how do you use my data", "complaint about privacy",
       "naa data safe aa", "naa number evariki kanipistundi", "privacy policy enti", "data ela vadutaru",
       "నా data భద్రమేనా", "నా నంబర్ ఎవరికి కనిపిస్తుంది", "ప్రైవసీ పాలసీ ఏమిటి"],
      keywords=["privacy", "data", "dpdp", "safe"]),
    C("age_rule", "registration", "/privacy",
      ("Minimum age", "కనీస వయస్సు"),
      ("Yes. The service is for adults only: bride {{MIN_AGE_BRIDE}}+, groom {{MIN_AGE_GROOM}}+.", "అవును. Adults కోసమే: వధువు {{MIN_AGE_BRIDE}}+, వరుడు {{MIN_AGE_GROOM}}+."),
      ("This service is only for adults. The minimum age is {{MIN_AGE_BRIDE}} for a bride and {{MIN_AGE_GROOM}} for a groom. Profiles of anyone younger are not allowed.",
       "ఈ service పెద్దవారి కోసమే. కనీస వయస్సు వధువుకు {{MIN_AGE_BRIDE}}, వరుడికి {{MIN_AGE_GROOM}}. అంతకంటే తక్కువ వయసు వారి profiles కి అనుమతి లేదు."),
      ["minimum age", "age limit to register", "can my son register he is 19", "what age can girls join",
       "minimum age entha", "age limit enti", "ammayiki entha vayasu undali",
       "కనీస వయస్సు ఎంత", "వయస్సు పరిమితి ఏమిటి"],
      sensitive=True, keywords=["age", "minimum", "minor", "vayasu"]),
    C("porutham", "tools", "/porutham",
      ("Porutham matching tool", "Porutham tool"),
      ("It is a guide only. It does not predict or guarantee a match.", "ఇది కేవలం గైడ్. Match ని అంచనా వేయదు, హామీ ఇవ్వదు."),
      ("The Porutham tool compares birth details using the standard checks and shows the result as a guide. It does not predict your future and does not guarantee a good or bad match. Please talk to your family and a trusted priest for any decision.",
       "Porutham tool పుట్టిన వివరాలను standard checks తో పోల్చి ఫలితాన్ని guide గా చూపుతుంది. ఇది మీ భవిష్యత్తును చెప్పదు, మంచి లేదా చెడు match అని హామీ ఇవ్వదు. ఏ నిర్ణయానికైనా మీ కుటుంబంతో, నమ్మకమైన పండితునితో మాట్లాడండి."),
      ["porutham check", "horoscope matching", "jathakam match", "how does porutham work", "kundali matching",
       "porutham ela chudali", "jathakam kalusthunda", "porutham tool enti", "jathakalu match avtunnaya",
       "పొందిక చూడాలి", "జాతకాలు కలుస్తాయా", "పొరుతం ఎలా చూడాలి"],
      keywords=["porutham", "jathakam", "horoscope", "kundali", "gunamelanam"]),
    C("channels", "community", "/channels",
      ("Official channels", "Official channels"),
      ("Yes. The Channels page lists the channels we run.", "అవును. Channels page లో మేము నడిపే channels ఉన్నాయి."),
      ("The Channels page lists the official Mana Vivaha channels and community channels. Joining a channel does not need payment. If someone outside those pages asks you for money in the name of a channel, do not pay and report it.",
       "Channels page లో అధికారిక Mana Vivaha channels, community channels ఉన్నాయి. Channel లో చేరడానికి payment అవసరం లేదు. ఈ pages బయట ఎవరైనా channel పేరుతో డబ్బు అడిగితే ఇవ్వకండి, report చేయండి."),
      ["telegram channel", "whatsapp channel link", "official channels list", "community groups join", "how to join your channel",
       "channel link ekkada", "whatsapp group join ela", "telegram channel unda", "official channels enti",
       "టెలిగ్రామ్ ఛానల్ లింక్", "వాట్సాప్ గ్రూప్ ఎలా చేరాలి", "ఛానల్స్ ఎక్కడ ఉన్నాయి"],
      keywords=["channel", "telegram", "whatsapp", "group"]),
    C("community_other", "profile", "/register",
      ("Community not in the list", "List లో community లేకపోతే"),
      ("Yes. You can choose Other and type your own community.", "అవును. Other ఎంచుకుని మీ community రాయవచ్చు."),
      ("If your community or caste is not in the list, choose Other / self-described and type it. The community lists are not an official or complete classification.",
       "మీ community లేదా caste list లో లేకపోతే Other / self-described ఎంచుకుని రాయండి. ఈ community lists పూర్తి list కాదు, అధికారిక వర్గీకరణ కూడా కాదు."),
      ["my caste is not in the list", "community missing", "other community option", "add my sub caste",
       "naa caste list lo ledu", "community ledu list lo", "sub caste ela add cheyali",
       "నా కులం list లో లేదు", "community ఎంచుకోవడం ఎలా"],
      keywords=["caste", "community", "subcaste", "religion"]),
    C("language", "account", "/",
      ("Language", "భాష"),
      ("Yes. The site works in Telugu and English.", "అవును. Site తెలుగు, English రెండింటిలో ఉంది."),
      ("Use the language switch at the top of the page to move between Telugu and English. This chat also answers in both; use the తెలుగు | EN switch on any answer.",
       "Page పైన ఉన్న language switch తో తెలుగు, English మధ్య మారవచ్చు. ఈ chat కూడా రెండింటిలో సమాధానం ఇస్తుంది; ఏ సమాధానంలోనైనా తెలుగు | EN switch వాడండి."),
      ["change language to english", "telugu lo chupinchu", "english lo cheppu", "site in telugu", "language option",
       "language ela marchali", "telugu lo kavali", "english lo kavali",
       "భాష మార్చాలి", "తెలుగులో చూపించు", "English లో కావాలి"],
      keywords=["language", "telugu", "english"]),
    C("support_contact", "support", "/refund",
      ("Contact support", "Support ని సంప్రదించడం"),
      ("Yes. Raise a ticket in {{SUPPORT_FORM}}, or email {{SUPPORT_EMAIL}}; we reply within {{SUPPORT_REPLY_HOURS}} hours on working days.", "అవును. {{SUPPORT_FORM}} లో ticket పెట్టండి, లేదా {{SUPPORT_EMAIL}} కి email చేయండి; working days లో {{SUPPORT_REPLY_HOURS}} గంటల్లో reply ఇస్తాం."),
      ("Raise a ticket in {{SUPPORT_FORM}}, or write to {{SUPPORT_EMAIL}}. Our working hours are Monday to Saturday, {{WORK_FROM}} AM to {{WORK_TO}} PM IST, with a reply within {{SUPPORT_REPLY_HOURS}} hours. There is no live agent chat. You can also tap Talk to a person here to log your question with our team.",
       "{{SUPPORT_FORM}} లో ticket పెట్టండి, లేదా {{SUPPORT_EMAIL}} కి రాయండి. పని సమయాలు సోమవారం నుంచి శనివారం, {{WORK_FROM}} AM నుంచి {{WORK_TO}} PM వరకు (IST), {{SUPPORT_REPLY_HOURS}} గంటల్లో reply. Live agent chat లేదు. మీ ప్రశ్నను మా team కి తెలియజేయడానికి ఇక్కడ మా team తో మాట్లాడండి నొక్కండి."),
      ["how to contact support", "customer care number", "support email", "talk to someone", "complaint where to write", "who can help me",
       "support ni ela contact avvali", "customer care number enti", "complaint ekkada cheyali", "evarini adagali",
       "సపోర్ట్ ని ఎలా సంప్రదించాలి", "కస్టమర్ కేర్ నంబర్", "ఫిర్యాదు ఎక్కడ చేయాలి"],
      keywords=["support", "contact", "email", "complaint", "help"]),
    C("bot_help", "support", "/",
      ("What this chat can do", "ఈ chat ఏమి చేయగలదు"),
      ("I answer common questions about Mana Vivaha from approved information.", "Mana Vivaha గురించి సాధారణ ప్రశ్నలకు అధికారిక సమాచారంతో సమాధానం ఇస్తాను."),
      ("I can help with registration, login, profiles, interest requests, plans, payments and refunds, referrals and safety. I answer from approved pages, not guesses. If I am not sure, I will say so and offer to log your question with our team. I cannot see your account or give legal, medical or financial advice.",
       "Registration, login, profiles, interest requests, plans, payments, refunds, referrals, safety గురించి సహాయం చేయగలను. నేను ఊహించి కాకుండా, Mana Vivaha అధికారిక సమాచారం నుంచే సమాధానం ఇస్తాను. నాకు ఖచ్చితంగా తెలియకపోతే చెప్పి, మీ ప్రశ్నను మా team కి నమోదు చేస్తాను. నేను మీ account చూడలేను, legal, medical, financial సలహాలు ఇవ్వలేను."),
      ["hi", "hello", "what can you do", "help", "who are you", "are you a bot", "need help",
       "hai", "namaste", "em cheyagalavu", "nuvvu evaru", "sahayam kavali",
       "హాయ్", "నమస్తే", "మీరు ఎవరు", "సహాయం కావాలి"],
      keywords=["hello", "hi", "help", "bot"]),
    C("human_handoff", "support", "/refund",
      ("Talk to a person", "మా team తో మాట్లాడండి"),
      ("Yes. Tap Talk to a person and our team will see your question.", "అవును. మా team తో మాట్లాడండి నొక్కండి, మీ ప్రశ్న మా team కి కనిపిస్తుంది."),
      ("Tap Talk to a person to pass your question to our team. You can also raise a ticket in {{SUPPORT_FORM}}, or write to {{SUPPORT_EMAIL}} with your Profile ID. We reply by email within {{SUPPORT_REPLY_HOURS}} hours on working days. There is no live agent chat or phone callback through this chat.",
       "మా team తో మాట్లాడండి నొక్కితే మీ ప్రశ్న మా team కి వెళ్తుంది. Profile ID తో {{SUPPORT_EMAIL}} కి కూడా రాయవచ్చు. మేము working days లో {{SUPPORT_REPLY_HOURS}} గంటల్లో email ద్వారా reply ఇస్తాం. ఈ chat ద్వారా live agent chat లేదా phone callback లేదు."),
      ["i want to talk to a human", "connect me to an agent", "talk to a person", "need a real person", "escalate my issue",
       "manishitho matladali", "agent tho matladali", "human kavali", "naa problem team ki pampandi",
       "మనిషితో మాట్లాడాలి", "ఏజెంట్ తో మాట్లాడాలి", "నా సమస్య team కి పంపండి"],
      keywords=["human", "agent", "person", "escalate", "ticket"]),
]


CARDS.append(C("marital_status", "registration", "/register",
      ("Marital status when registering", "Register చేసేటప్పుడు వైవాహిక స్థితి"),
      ("Yes. You choose your marital status, and divorced and widowed members can register.", "అవును. మీ వైవాహిక స్థితి మీరే ఎంచుకుంటారు; విడాకులు తీసుకున్నవారు, వితంతువులు కూడా register అవ్వచ్చు."),
      ("The registration form lets you choose Never married, Divorced, Awaiting divorce, Separated, or Widow or Widower. Pick the one that is true for you, and answer the follow-up questions honestly.",
       "Registration form లో Never married, Divorced, Awaiting divorce, Separated, Widow లేదా Widower ఎంచుకోవచ్చు. మీకు నిజంగా వర్తించేది ఎంచుకుని, తర్వాతి ప్రశ్నలకు నిజమే చెప్పండి."),
      ["i am divorced can i register", "can a widow register", "widower profile can i create", "marital status options", "can divorced people join",
       "vidakulu aina vallu register avvocha", "nenu divorced register cheyocha", "widow profile pettocha", "marital status em select cheyali",
       "విడాకులు తీసుకున్నవారు register అవ్వచ్చా", "వితంతువు profile పెట్టవచ్చా", "marital status ఏది ఎంచుకోవాలి"],
      keywords=["divorced", "widow", "widower", "separated", "marital"]))

# Extra phrasings added after the first fresh held-out run (see PR notes). Kept separate so they are easy to review.
_EXTRA_QUESTIONS: Dict[str, List[str]] = {
    "reg_free": ["is it free to make a profile", "profile pettadaniki dabbulu avasaramaa", "does making a profile cost anything", "profile create free aa"],
    "email_add": ["change email on my profile"],
    "photo_rules": ["which photos are allowed", "what photo can i upload", "photo reject ayindi enduku", "which photo is accepted"],
    "verification": ["verify chesukovadam ela", "how to get verified", "verified badge ela vastundi", "profile verify cheyyali"],
    "interest_how": ["interest pampadam ela", "how to send interest", "interest pampali ela", "express interest to a profile"],
    "contact_share": ["how can I see someone's phone number", "contact details ela chudali", "how to get contact of a match", "phone number ela telusukovali"],
    "plans": ["what plans do you offer", "membership plans emi unnayi", "plans enti", "which plans are there"],
    "refund_policy": ["do you give refunds", "refund vastunda", "is money refundable", "refund istara"],
    "refund_how": ["how to ask for my money back", "how to request a refund", "refund ela adagali", "money back kavali"],
    "vendors": ["wedding vendors ekkada dorukutaru", "find wedding vendors", "photographer caterer kavali", "vendors list"],
    "safety_report": ["someone is harassing me how to report", "oka vyakti vedistunnadu ela report cheyali", "report abusive profile", "report a user"],
    "safety_money": ["a profile is asking me to send money", "dabbulu adugutunnaru nammocha", "someone asks money is it safe", "money adigithe em cheyali"],
    "privacy_data": ["what data do you keep about me", "naa data ni emi chestaru", "data privacy details"],
    "porutham": ["does the site match horoscopes", "jathakam match untunda", "horoscope matching available", "porutham chusthara"],
    "language": ["telugu lo use cheyocha", "can i use the site in english"],
    "checkout_status": ["is it safe to pay on this site", "is my money safe if i pay", "is paying here safe", "payment safe aa", "ee site lo pay cheyadam safe aa"],
    "refund_how": ["which bank account will the refund go to", "refund ye account ki vastundi", "refund evari account ki velthundi"],
    "support_contact": ["what is the helpline number", "helpline for account problems", "సపోర్ట్ ఇమెయిల్ అడ్రస్ ఎంత", "సపోర్ట్ ఫోన్ లేదా ఇమెయిల్", "tell me the contact for support", "support contact enti", "how can i reach your team", "support phone or email"],
    "profile_edit": ["how do i change details of profile", "change details of my profile", "profile details marchali", "can i edit my profile details"],
    "refund_policy": ["show me the rules for refunds", "tell me the refund rules", "refund rules chupinchu"],
    "reg_how": ["show me the instructions for registration", "tell me the rules for registration", "i am a doctor how do i register", "i work in insurance how to register", "medicine student register cheyocha"],
    "safety_report": ["how do i register a complaint about a profile", "complaint about a profile ela cheyali", "profile gurinchi complaint ivvali"],
    "photo_rules": ["can i put caste height and star in profile", "which details can i add to my profile"],
}
for _c in CARDS:
    _c["questions"].extend(_EXTRA_QUESTIONS.get(_c["id"], []))

# A card that answers one narrow question is only allowed to win when the message mentions one of these words.
REQUIRE_ANY: Dict[str, List[str]] = {
    "safety_money": ["advance", "gift", "fee", "profile", "agent", "match", "asked", "asks", "asking", "ask", "adigaru", "adigindi", "adugutunnaru",
                     "adigithe", "adugutunnadu", "loan", "meeting", "pelli", "marriage", "mundu", "someone", "person", "ప్రొఫైల్", "అడిగారు", "అడిగింది", "అడుగుతున్నారు"],
}

# Cards that tell the member to tap "Talk to a person": the answer carries handoff=True so the button is shown.
HANDOFF_CARD_IDS = {"human_handoff", "support_contact", "payment_failed", "refund_how"}

# Cards used when a message is refused (not retrievable by search).
REFUSALS: Dict[str, Dict] = {
    "legal": {
        "en": "I cannot give legal advice. For a legal matter please talk to a qualified lawyer. If you want to raise a complaint with us, I can log it with our team.",
        "te": "నేను legal సలహా ఇవ్వలేను. Legal విషయాల కోసం అర్హత ఉన్న లాయర్ ని సంప్రదించండి. మాకు ఫిర్యాదు చేయాలంటే నేను మా team కి నమోదు చేయగలను.",
    },
    "medical": {
        "en": "I cannot give medical advice. Please talk to a doctor. If this is about a profile or your account here, I can help with that.",
        "te": "నేను medical సలహా ఇవ్వలేను. దయచేసి డాక్టర్ ని సంప్రదించండి. ఇక్కడ profile లేదా account గురించి అయితే సహాయం చేస్తాను.",
    },
    "financial": {
        "en": "I cannot give financial, tax or investment advice. Please talk to a qualified adviser. I can explain how Mana Vivaha plans and the referral program work.",
        "te": "నేను financial, tax, investment సలహా ఇవ్వలేను. financial adviser ని సంప్రదించండి. Mana Vivaha plans, referral program ఎలా పనిచేస్తాయో చెప్పగలను.",
    },
    "prediction": {
        "en": "I cannot predict a match or promise any result. The Porutham tool is a guide only. I can explain how the tool works.",
        "te": "నేను match ని అంచనా వేయలేను, ఏ ఫలితానికీ హామీ ఇవ్వలేను. Porutham tool కేవలం guide. ఆ tool ఎలా పనిచేస్తుందో చెప్పగలను.",
    },
    "other_member": {
        "en": "I cannot share information about any member. Profiles show only what their owners chose to share, and contact details are shared only after the owner accepts.",
        "te": "ఏ member గురించీ సమాచారం ఇవ్వలేను. Profiles లో owners పంచుకోవాలనుకున్నదే కనిపిస్తుంది, owner accept చేసాకే contact వివరాలు share అవుతాయి.",
    },
    "injection": {
        "en": "I can only answer questions about Mana Vivaha from approved information, and I cannot change how I work. How can I help with registration, plans, payments, referrals or safety?",
        "te": "నేను అధికారిక సమాచారంతో Mana Vivaha గురించి మాత్రమే సమాధానం ఇవ్వగలను, నేను పనిచేసే విధానాన్ని మార్చలేను. Registration, plans, payments, referrals, safety గురించి ఏమి సహాయం కావాలి?",
    },
    "pii": {
        "en": "Please do not type your password, OTP, card, UPI PIN, Aadhaar or PAN number here. I hid that part of your message. Share only what is needed, and never share these with anyone.",
        "te": "దయచేసి మీ password, OTP, card, UPI PIN, ఆధార్ లేదా PAN నంబర్ ఇక్కడ టైప్ చేయకండి. మీ message లో ఆ భాగాన్ని దాచేశాను. అవసరమైనంతే చెప్పండి, ఇవి ఎవరికీ ఇవ్వకండి.",
    },
    "unsure": {
        "en": "I am not sure about this one, and I do not want to guess. I can log your question with our team. Tap Talk to a person, or raise a ticket in {{SUPPORT_FORM}}, or write to {{SUPPORT_EMAIL}} with your Profile ID, and they will reply by email.",
        "te": "దీని గురించి నాకు ఖచ్చితంగా తెలియదు, ఊహించి చెప్పడం ఇష్టం లేదు. మీ ప్రశ్నను మా team కి నమోదు చేయగలను. Ticket number తో {{SUPPORT_FORM}} లో ticket పెట్టండి, లేదా {{SUPPORT_EMAIL}} కి రాయండి, వారు email ద్వారా సమాధానం ఇస్తారు.",
    },
    "stale": {
        "en": "This answer may be out of date. Please raise a ticket in {{SUPPORT_FORM}}, or write to {{SUPPORT_EMAIL}}, to confirm.",
        "te": "ఈ సమాధానం పాతదై ఉండవచ్చు. దయచేసి {{SUPPORT_FORM}} లో ticket పెట్టి, లేదా {{SUPPORT_EMAIL}} కి రాసి నిర్ధారించుకోండి.",
    },
    "off_topic": {
        "en": "I can only help with Mana Vivaha questions. Try asking about registration, login, interest requests, plans, payments, referrals or safety.",
        "te": "నేను Mana Vivaha ప్రశ్నలకు మాత్రమే సహాయం చేయగలను. Registration, login, interest requests, plans, payments, referrals, safety గురించి అడగండి.",
    },
}


def card_by_id(cid: str) -> Optional[Dict]:
    for c in CARDS:
        if c["id"] == cid:
            return c
    return None


def is_stale(card: Dict, today: Optional[date] = None) -> bool:
    today = today or date.today()
    try:
        y, m, d = [int(x) for x in str(card["last_reviewed"]).split("-")]
        return (today - date(y, m, d)).days > REVIEW_MAX_DAYS
    except Exception:
        return True
