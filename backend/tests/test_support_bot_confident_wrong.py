"""Confident wrongness: a card the member's words did not reach must not be an answer.

The site answers "What is a Pelli Choopulu?" on its own page and no KB card covers
it; before this gate the bot answered it with the hide-profile card in English and
Telugu. The floor here is structural, not a copy change: a card may answer only when
the member's words reached it on a concept, on two of their own words, on a close
phrasing match, or when the shared word is the whole question.
"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
import support_bot as B


def _ids(q):
    return [c["id"] for c in B.answer(q)["cards"]]


def test_price_question_reaches_the_plan_card_in_both_registers():
    assert _ids("What does it cost to contact someone?")[:1] == ["plans"]
    assert _ids("సంప్రదించడానికి ఖర్చు ఎంత?")[:1] == ["plans"]


def test_meeting_safely_reaches_the_safety_card_in_both_registers():
    for q in ["How do we meet safely?", "How do I stay safe while meeting someone?",
              "సురక్షితంగా ఎలా కలవాలి?", "కలిసేటప్పుడు భద్రంగా ఎలా ఉండాలి?"]:
        assert _ids(q)[:1] == ["safety_money"], q


def test_a_question_no_card_covers_is_unsure_not_a_wrong_card():
    for q in ["What is a Pelli Choopulu?", "పెళ్లి చూపులు అంటే ఏమిటి?"]:
        r = B.answer(q)
        assert r["type"] == "unsure", (q, r["type"], [c["id"] for c in r["cards"]])
        assert r["handoff"] is True, q


def test_one_shared_word_cannot_answer_a_longer_question():
    # "pelli" is the wedding word and sits in two cards; on its own it must not
    # decide an answer to a question about a wedding custom.
    res = B.search("pelli choopulu meaning")
    assert res["filtered"] >= 1
    assert res["ranked"] == [] or res["ranked"][0][0] != "hide_profile"


def test_a_one_word_question_still_answers():
    ids = _ids("refund")
    assert ids and ids[0].startswith("refund_"), ids


def test_paying_safely_is_still_a_payment_question():
    assert _ids("is it safe to pay here")[:1] == ["checkout_status"]


def test_bureau_and_vendor_cards_need_their_own_subject_word():
    assert _ids("Is there a separate plan for second marriage?")[:1] != ["bureau"]
    assert "bureau" in " ".join(_ids("bureau registration plan"))
