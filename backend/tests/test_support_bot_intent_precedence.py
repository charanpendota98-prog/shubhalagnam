"""An intent the member stated beats a word they happened to share.

Two questions in the member-facing FAQs were answered by the wrong card because a
card shared one word with them: "how much do I have to pay to get someone's number"
answered with the contact card, and "are the remarriage profiles checked" answered
with hide_profile in English and porutham in Telugu. Both are now settled by intent,
and both tests assert the two registers agree, because a fix that lands in one
register only is the register-parity defect wearing a new coat.
"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
import support_bot as B


def _ids(q):
    return [c["id"] for c in B.answer(q)["cards"]]


def test_a_price_question_puts_the_plan_card_first_in_both_registers():
    # The site answers "what does it cost to contact someone" with the price, so the plan
    # card leads; the contact card stays second, because both readings of that sentence
    # are fair and the member may want either.
    for q in ["How much do I have to pay to get someone's contact?",
              "ఒకరి నంబర్ తీసుకోవడానికి ఎంత కట్టాలి?"]:
        ids = _ids(q)
        assert ids[:1] == ["plans"], (q, ids)
        assert "contact_share" in ids, (q, ids)


def test_a_contact_details_question_still_answers_the_contact_card():
    for q in ["When do I get contact details?", "Contact details ఎప్పుడు వస్తాయి?"]:
        assert _ids(q)[:1] == ["contact_share"], q


def test_a_how_many_question_is_not_a_price_question():
    assert _ids("ఎంత మంది సభ్యులు ఉన్నారు") != ["plans"]


def test_profiles_checked_reaches_the_verification_card_in_both_registers():
    for q in ["Are the remarriage profiles checked?",
              "Are the profiles on the remarriage district page checked?",
              "పునర్వివాహం ప్రొఫైల్స్ చెక్ చేసినవా?",
              "పునర్వివాహ ప్రొఫైళ్లు వెరిఫై అయ్యాయా?"]:
        ids = _ids(q)
        assert ids[:1] == ["verification"], (q, ids)


def test_checking_a_refund_is_not_a_verification_question():
    for q in ["how much is my refund", "refund check status"]:
        assert _ids(q)[:1] != ["verification"], q
