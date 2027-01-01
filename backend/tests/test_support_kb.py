"""Support bot KB: no raw numbers, placeholders resolve, policy numbers match the published pages."""
import re
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
import support_kb as KB

ROOT = BACKEND.parent
FRONT = ROOT / "frontend" / "src"


def _page(name):
    raw = (FRONT / "app" / "(telugu)" / name / "page-client.tsx").read_text(encoding="utf-8")
    text = re.sub(r"<[^>]*>", " ", raw)
    return re.sub(r"\s+", " ", text)


def _all_text(card):
    return [card["title"]["en"], card["title"]["te"], card["summary"]["en"], card["summary"]["te"],
            card["body"]["en"], card["body"]["te"]]


def test_card_ids_unique_and_complete():
    ids = [c["id"] for c in KB.CARDS]
    assert len(ids) == len(set(ids))
    for c in KB.CARDS:
        assert len(c["questions"]) >= 8, c["id"]
        assert c["source"].startswith("/"), c["id"]
        assert c["last_reviewed"], c["id"]
        for field in ("title", "summary", "body"):
            assert c[field]["en"].strip() and c[field]["te"].strip(), (c["id"], field)
        assert any("\u0c00" <= ch <= "\u0c7f" for ch in c["body"]["te"]), c["id"]


def test_no_raw_numbers_in_card_text():
    """Every amount, duration or count must come from a placeholder."""
    for c in KB.CARDS:
        for t in _all_text(c):
            stripped = KB._PH_RE.sub("", t)
            assert not re.search(r"\d", stripped), (c["id"], stripped)
            assert "\u20b9" not in stripped, (c["id"], stripped)
    for k, r in KB.REFUSALS.items():
        for lang, t in r.items():
            assert not re.search(r"\d", KB._PH_RE.sub("", t)), (k, lang)


def test_every_placeholder_resolves_in_both_languages():
    for c in KB.CARDS:
        for t in _all_text(c):
            for name in KB.placeholders_in(t):
                assert name in KB.PLACEHOLDERS, (c["id"], name)
            for lang in ("en", "te"):
                out = KB.render(t, lang)
                assert "{{" not in out and out.strip()
    for r in KB.REFUSALS.values():
        for lang, t in r.items():
            assert "{{" not in KB.render(t, lang)


def test_support_card_offers_the_ticket_handoff_without_a_mailbox():
    import support_bot as bot

    contact = (FRONT / "components" / "SupportBot.tsx").read_text(encoding="utf-8")
    assert "Talk to a person" in contact and '"/api/support-bot/escalate"' in contact
    answer = bot.answer("how to contact support")
    assert answer["handoff"] is True
    for lang in ("en", "te"):
        form = KB.render("{{SUPPORT_FORM}}", lang)
        # The card names the page that raises a ticket. It used to name a label sequence,
        # "Support → Talk to a person", and no page carried a control labelled Support, so the
        # sentence sent a member looking for something that did not exist.
        assert "/support/new" in form
        assert "Support →" not in form
        for _, _, text in _all_rendered(lang):
            assert "mailto:" not in text.lower()
            assert not re.search(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", text, re.I)


def test_account_delete_card_uses_the_configured_grace_period(monkeypatch):
    import erasure
    import support_bot as bot

    card = KB.card_by_id("account_delete")
    assert "ERASURE_GRACE_DAYS" not in KB.POLICY
    for configured_days in ("9", "23"):
        monkeypatch.setenv("MANA_VIVAHA_ERASURE_GRACE_DAYS", configured_days)
        days = erasure.grace_days()
        en = KB.render(card["body"]["en"], "en")
        te = KB.render(card["body"]["te"], "te")
        assert f"{days} days from confirmation" in en
        assert f"{days} రోజుల గడువు" in te
        assert "scheduled date before you confirm" in en
        assert "if it appears" in card["summary"]["en"]
        assert KB.render("{{SUPPORT_FORM}}", "en") in en
    answer = bot.answer("how to delete my data")
    assert answer["handoff"] is True
    assert answer["cards"][0]["id"] == "account_delete"


def test_policy_numbers_match_published_pages():
    refund, privacy = _page("refund"), _page("privacy")
    P = KB.POLICY
    assert "within %s days of payment date" % P["REFUND_DAYS"] in refund
    assert "within %s working days" % P["REFUND_REPLY_DAYS"] in refund
    assert "%s–%s working days" % (P["REFUND_CREDIT_MIN"], P["REFUND_CREDIT_MAX"]) in refund
    assert "%s–%s working days" % (P["DUP_REFUND_MIN"], P["DUP_REFUND_MAX"]) in refund
    # The missing-credits window is a target on both surfaces, because the published
    # page is the policy: the bot must not promise more than the page does.
    tech_target = "we target a fix or refund within %s hours" % P["TECH_FIX_HOURS"]
    assert tech_target in refund
    failed_card = KB.card_by_id("payment_failed")
    failed_en = KB.render(failed_card["body"]["en"], "en")
    failed_te = KB.render(failed_card["body"]["te"], "te")
    assert tech_target in failed_en
    assert "గంటల్లో fix లేదా refund చేయడం మా లక్ష్యం" in failed_te
    # Drift either way fails: neither surface may state the window as a guarantee.
    assert "fixed or refunded in %sh" % P["TECH_FIX_HOURS"] not in refund
    assert "fixed or refunded within %s hours" % P["TECH_FIX_HOURS"] not in failed_en
    assert "గంటల్లో fix లేదా refund చేస్తాం" not in failed_te
    assert "within %s hours of payment" % P["GST_HOURS"] in refund
    # The reply window the refund footer states, from the same constant.
    assert "we reply to refund requests within %s hours" % P["SUPPORT_REPLY_HOURS"] in refund
    assert "Mon–Sat, %s AM – %s PM IST" % (P["WORK_FROM"], P["WORK_TO"]) in refund
    assert "within %s days" % P["GRIEVANCE_DAYS"] in privacy
    assert "acknowledged within %sh" % P["ACK_HOURS"] in privacy
    assert "bride %s+, groom %s+" % (P["MIN_AGE_BRIDE"], P["MIN_AGE_GROOM"]) in privacy


def test_request_rules_follow_interest_constants(monkeypatch):
    """The 7-day expiry and the daily cap come from the code constants, so changing a constant changes the card."""
    import interest
    assert KB.render("{{REQUEST_VALID_DAYS}}", "en") == str(interest.EXPIRY_DAYS)
    assert KB.render("{{DAILY_REQUEST_CAP}}", "en") == str(interest.MAX_PER_DAY)
    monkeypatch.setattr(interest, "MAX_PER_DAY", 37)
    monkeypatch.setattr(interest, "EXPIRY_DAYS", 11)
    assert "37" in KB.render(KB.card_by_id("credits")["body"]["en"], "en")
    assert "11 days" in KB.render(KB.card_by_id("credits")["body"]["en"], "en")
    assert "REQUEST_VALID_DAYS" not in KB.POLICY and "DAILY_REQUEST_CAP" not in KB.POLICY


def test_plan_and_referral_placeholders_follow_code_constants():
    import interest, referral_rules, referral
    line = KB.render("{{PLAN_LINE}}", "en")
    for code in ("S_99", "S_199", "S_299", "S_499"):
        p = interest.PLANS[code]
        assert "\u20b9%d: %d requests (%d days)" % (p["price"], p["profiles"], p["validity_days"]) in line
    assert KB.render("{{REF_FLAT}}", "en") == "\u20b9%d" % (referral_rules.COMMISSION_PER_PAID_REFERRAL_PAISE // 100)
    assert KB.render("{{MIN_PAYOUT}}", "en") == "\u20b9%d" % referral.MIN_PAYOUT
    for n, paise in referral_rules.ACHIEVEMENTS_PAISE.items():
        assert "%d \u2192 \u20b9%s" % (n, format(paise // 100, ",d")) in KB.render("{{REF_BONUSES}}", "en")


def test_referral_status_follows_live_flags(monkeypatch):
    monkeypatch.delenv("MANA_VIVAHA_REFERRAL_REWARDS_ENABLED", raising=False)
    monkeypatch.delenv("MANA_VIVAHA_PAYOUTS_ENABLED", raising=False)
    assert "not open" in KB.render("{{REF_STATUS}}", "en")
    monkeypatch.setenv("MANA_VIVAHA_REFERRAL_REWARDS_ENABLED", "1")
    assert "Payouts are not open" in KB.render("{{REF_STATUS}}", "en")
    monkeypatch.setenv("MANA_VIVAHA_PAYOUTS_ENABLED", "1")
    assert "reviewed" in KB.render("{{REF_STATUS}}", "en")


_PAY_ENV = ("RAZORPAY_KEY_ID", "RAZORPAY_KEY", "RAZORPAY_KEY_SECRET", "RAZORPAY_SECRET", "PAY_UPI_ID")
_CAN_PAY_PHRASES = ("pay only", "pay through", "you can pay", "can pay", "payment options", "చెల్లింపు ఆప్షన్లు", "options ద్వారా")


def _clear_pay_env(monkeypatch):
    for k in _PAY_ENV:
        monkeypatch.delenv(k, raising=False)


def _all_rendered(lang):
    out = []
    for c in KB.CARDS:
        for field in ("title", "summary", "body"):
            out.append((c["id"], field, KB.render(c[field][lang], lang)))
    for k, r in KB.REFUSALS.items():
        out.append((k, "refusal", KB.render(r[lang], lang)))
    return out


def test_unconfigured_checkout_never_implies_members_can_pay(monkeypatch):
    _clear_pay_env(monkeypatch)
    assert "not available" in KB.render("{{CHECKOUT_STATUS}}", "en")
    assert "not available" in KB.render("{{CHECKOUT_SUMMARY}}", "en")
    assert "అందుబాటులో లేదు" in KB.render("{{CHECKOUT_SUMMARY}}", "te")
    for lang in ("en", "te"):
        for cid, field, text in _all_rendered(lang):
            low = text.lower()
            assert not any(p.lower() in low for p in _CAN_PAY_PHRASES), (cid, field, text)


def test_checkout_wording_changes_when_checkout_is_configured(monkeypatch):
    _clear_pay_env(monkeypatch)
    monkeypatch.setenv("PAY_UPI_ID", "shop@upi")
    assert "options shown in the app" in KB.render("{{CHECKOUT_SUMMARY}}", "en")
    assert "options shown in the app" in KB.render("{{CHECKOUT_STATUS}}", "en")
    _clear_pay_env(monkeypatch)
    monkeypatch.setenv("RAZORPAY_KEY_ID", "k")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "s")
    assert "options shown in the app" in KB.render("{{CHECKOUT_SUMMARY}}", "en")


def test_payment_card_summary_is_direct_in_both_languages(monkeypatch):
    import support_bot as B
    _clear_pay_env(monkeypatch)
    r = B.answer("can i pay now")
    assert r["cards"][0]["id"] == "checkout_status"
    assert r["cards"][0]["summary"]["en"] == "Paid checkout is not available right now."


def test_referral_cards_lead_with_the_live_reward_status(monkeypatch):
    monkeypatch.delenv("MANA_VIVAHA_REFERRAL_REWARDS_ENABLED", raising=False)
    monkeypatch.delenv("MANA_VIVAHA_PAYOUTS_ENABLED", raising=False)
    for cid in ("referral_how", "referral_bonus"):
        for lang in ("en", "te"):
            body = KB.render(KB.card_by_id(cid)["body"][lang], lang)
            first = KB.render("{{REF_STATUS}}", lang)
            assert body.startswith(first), (cid, lang)
            assert body.index(first) < body.index("\u20b9"), (cid, lang)


def test_ticket_wording_matches_the_talk_to_a_person_button():
    """Cards may point to the Talk to a person button. They never say the bot itself creates or promises a ticket, and each of them
    is returned with handoff=True so the button is shown."""
    import support_bot as B
    for c in KB.CARDS:
        for t in _all_text(c):
            low = t.lower()
            assert "i will create" not in low and "i can create" not in low and "i create" not in low, c["id"]
            if "talk to a person" in low:
                assert c["id"] in KB.HANDOFF_CARD_IDS or c["sensitive"], c["id"]
    for q in ("how to contact support", "i paid two times by mistake", "how to claim refund", "i want to talk to a human"):
        assert B.answer(q)["handoff"] is True, q


def test_escalation_wording_does_not_offer_to_collect_an_email():
    for c in KB.CARDS:
        for t in _all_text(c):
            low = t.lower()
            assert "your email" not in low or c["id"] in ("email_add", "pwd_forgot"), c["id"]
            assert "contact email" not in low, c["id"]


def test_hide_profile_card_claim_is_backed_by_the_code():
    """The card says hiding ends contact access. In main.py the delete or marriage-fixed action calls invalidate_member and says so,
    and both the QR issue and resolve routes answer 410 for a hidden target.

    The member-facing sentence that says it is now conditional: it is emitted only for
    a member who actually had granted contact access, because telling someone who never
    accepted a contact that they lost one is untrue of them. So this guard checks the
    sentence a member sees AND the condition that decides when they see it, rather than
    a string that used to appear on every response."""
    main_src = (BACKEND / "main.py").read_text(encoding="utf-8")
    assert "contact_reveal.invalidate_member(clean_id)" in main_src
    assert re.search(r'_INACTIVE_STATUSES = \{[^}]*"hidden"', main_src)
    # The sentence the member is shown when their granted contact access is withdrawn
    # (delete response message_telugu, main.py 5636-5637; the English counterpart is in
    # msg_en just below it). A source scan cannot prove a conditional fires, and this
    # guard does not try to: whether the flag is ever true, in both directions, is
    # asserted by test_delete_revokes_contacts.py.
    assert "మీరు ఆమోదించిన సంప్రదింపు అనుమతి ఇకపై ఉండదు" in main_src
    body = KB.card_by_id("hide_profile")["body"]["en"]
    assert "cannot be taken back" in body and "stops working" in body


def test_marital_status_card_matches_register_options():
    main_src = (BACKEND / "main.py").read_text(encoding="utf-8")
    assert 'marital_options = ["Pelli Kaledu", "Divorced", "Awaiting Divorce", "Separated", "Widow" if gender == "Bride" else "Widower"]' in main_src
    body = KB.card_by_id("marital_status")["body"]["en"]
    for word in ("Never married", "Divorced", "Awaiting divorce", "Separated", "Widow"):
        assert word in body


def test_contact_wording_agrees_between_cards():
    """privacy_data and contact_share both say contact follows the owner accepting; interest_how names the QR and its expiry."""
    assert "after the profile owner accepts" in KB.card_by_id("privacy_data")["summary"]["en"]
    assert "single-use QR" in KB.card_by_id("interest_how")["body"]["en"]
    assert "{{QR_MINUTES}}" in KB.card_by_id("interest_how")["body"]["en"]


def test_telugu_copy_avoids_the_banned_word():
    banned = "ఆమోదించిన"
    for lang in ("te",):
        for cid, field, text in _all_rendered(lang):
            assert banned not in text, (cid, field)
    for c in KB.CARDS:
        for q in c["questions"]:
            assert banned not in q


def test_policy_summaries_start_with_yes_no_or_direct_answer(monkeypatch):
    _DIRECT = {"yes", "no", "email", "paid", "pay", "you", "your", "referral", "payout", "payouts"}
    for env in ({}, {"MANA_VIVAHA_REFERRAL_REWARDS_ENABLED": "1"},
                {"MANA_VIVAHA_REFERRAL_REWARDS_ENABLED": "1", "MANA_VIVAHA_PAYOUTS_ENABLED": "1"}):
        for k in ("MANA_VIVAHA_REFERRAL_REWARDS_ENABLED", "MANA_VIVAHA_PAYOUTS_ENABLED"):
            monkeypatch.delenv(k, raising=False)
        for k, v in env.items():
            monkeypatch.setenv(k, v)
        for c in KB.CARDS:
            if c["topic"] in ("payments", "referral", "privacy"):
                first = KB.render(c["summary"]["en"], "en").split()[0].strip(".,").lower()
                assert first in _DIRECT, (c["id"], first)


def test_stale_cards_are_flagged():
    from datetime import date
    card = dict(KB.CARDS[0], last_reviewed="2020-01-01")
    assert KB.is_stale(card, date(2026, 12, 7))
    assert not KB.is_stale(dict(card, last_reviewed="2026-12-07"), date(2026, 12, 7))


def test_every_placeholder_resolves_in_cards_and_refusals():
    import re
    for c in KB.CARDS:
        for field in ("title", "summary", "body"):
            for lang in ("en", "te"):
                txt = KB.render(c[field][lang], lang)
                assert "{{" not in txt and not re.search(r"\{\w", txt), (c["id"], field, lang)
    for k, v in KB.REFUSALS.items():
        for lang in ("en", "te"):
            assert "{{" not in KB.render(v[lang], lang), (k, lang)
