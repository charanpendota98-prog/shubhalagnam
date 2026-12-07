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


def test_support_email_matches_policy_facts_file():
    facts = (FRONT / "lib" / "policy-facts.ts").read_text(encoding="utf-8")
    assert KB.SUPPORT_EMAIL in facts


def test_policy_numbers_match_published_pages():
    refund, privacy = _page("refund"), _page("privacy")
    P = KB.POLICY
    assert "within %s days of payment date" % P["REFUND_DAYS"] in refund
    assert "within %s working days" % P["REFUND_REPLY_DAYS"] in refund
    assert "%s–%s working days" % (P["REFUND_CREDIT_MIN"], P["REFUND_CREDIT_MAX"]) in refund
    assert "%s–%s working days" % (P["DUP_REFUND_MIN"], P["DUP_REFUND_MAX"]) in refund
    assert "fixed or refunded in %sh" % P["TECH_FIX_HOURS"] in refund
    assert "within %s hours of payment" % P["GST_HOURS"] in refund
    assert "response within %sh" % P["SUPPORT_REPLY_HOURS"] in refund
    assert "Mon–Sat, %s AM – %s PM IST" % (P["WORK_FROM"], P["WORK_TO"]) in refund
    assert "within %s days" % P["GRIEVANCE_DAYS"] in privacy
    assert "acknowledged within %sh" % P["ACK_HOURS"] in privacy
    assert "bride %s+, groom %s+" % (P["MIN_AGE_BRIDE"], P["MIN_AGE_GROOM"]) in privacy


def test_request_rules_match_interest_module():
    src = (BACKEND / "interest.py").read_text(encoding="utf-8")
    assert "Request %s days valid" % KB.POLICY["REQUEST_VALID_DAYS"] in src
    assert "max %s requests" % KB.POLICY["DAILY_REQUEST_CAP"] in src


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


def test_checkout_status_follows_pay_config(monkeypatch):
    for k in ("RAZORPAY_KEY_ID", "RAZORPAY_KEY", "RAZORPAY_KEY_SECRET", "RAZORPAY_SECRET", "PAY_UPI_ID"):
        monkeypatch.delenv(k, raising=False)
    assert "not available" in KB.render("{{CHECKOUT_STATUS}}", "en")


def test_policy_summaries_start_with_yes_no_or_direct_answer():
    for c in KB.CARDS:
        if c["topic"] in ("payments", "referral", "privacy"):
            first = c["summary"]["en"].split()[0].strip(".,").lower()
            assert first in {"yes", "no", "you", "each", "check", "one-time", "bureaus", "vendor", "your", "{{ref_status}}", "email",
                             "numbers", "this", "plans"} or c["summary"]["en"].startswith("{{"), (c["id"], first)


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
