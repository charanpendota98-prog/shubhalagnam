"""Register parity: one question, three registers, one answer.

A member can type Telugu script, romanised Telugu ("Tenglish") or English. tokens() folds all
three onto the same concepts, so the register must not change which card leads. This file holds
the invariant that was broken on 2026-12-19: "నా ఖాతా డిలీట్ చేయాలి" answered with
referral_withdraw first and account_delete second, while the same question in Tenglish and
English answered account_delete.

The invariant is asserted, not the example: every register of account/profile deletion must rank
account_delete above every money card.
"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
import support_bot as B  # noqa: E402
import support_kb as KB  # noqa: E402

MONEY_TOPICS = set(B.MONEY_TOPICS)
TOPIC = {c["id"]: c["topic"] for c in KB.CARDS}

DELETION = {
    "telugu script": [
        "నా ఖాతా డిలీట్ చేయాలి",
        "నా ఖాతాను డిలీట్ చేయాలి",
        "నా ఖాతాలో డిలీట్",
        "నా ఖాతాకి డిలీట్ చేయాలి",
        "నా ఖాతాతో డిలీట్ చేయాలి",
        "నా ఖాతా తొలగించండి",
        "నా ప్రొఫైల్ తీసేయాలి",
        "నా ఖాతా close చేయాలి",
        "అకౌంట్ డిలీట్ చేయాలి",
        "ఖాతా మూసివేయండి",
        "ఖాతా తీసేయండి",
        "ఖాతా రద్దు చేయండి",
        # Pinned 2026-12-21 from a live survey of the deployed bot. They passed when they were
        # measured, and a passing case that nothing asserts is a case that regresses silently the
        # first time someone touches the lexicon.
        "నా ఖాతా డిలీట్ చేయండి",
        "నా అకౌంట్ తీసేయండి",
        "ఖాతా మూసేయాలి అనుకుంటున్నాను",
        "నా ప్రొఫైల్ డిలీట్ చేసి పారేయండి",
        "అకౌంట్ పోవాలి",
        "నా ఖాతా తీసేయాలి",
        "ఖాతా డిలీట్",
    ],
    "romanised": [
        "naa account delete cheyali",
        "naa khata delete cheyali",
        "naa khaata teeseyali",
        "account close cheyali",
        "naa profile remove cheyali",
        "naa account cancel cheyali",
        "account teeseyandi",
        "naa account teesestandi",
        "account delete cheyandi please",
        "account delete",
    ],
    "english": [
        "delete my account",
        "close my account",
        "remove my account",
        "cancel my account",
        "deactivate my account",
        "shut down my account",
        "remove my profile permanently",
        "erase my information",
    ],
    "mixed": [
        "account delete చేయాలి",
        "నా account delete చేయాలి",
        "delete my ఖాతా",
        "నా account డిలీట్ చేయాలి",
        "account close చేయండి",
    ],
    # "teesi pareyandi" / "తీసి పారేయండి" is how a member says remove without the word delete.
    # Until 2026-12-21 these answered with nothing at all, or with the age-rule card.
    "removal verb": [
        "naa profile teesi pareyandi",
        "నా ప్రొఫైల్ తీసి పారేయండి",
        "naa account teesi pareyandi",
    ],
}


def _ids(q):
    return [c["id"] for c in B.answer(q)["cards"]]


def test_account_word_is_not_read_as_pay():
    """fold() collapses ఖాతా (khaataa, account) and కట్టు (kattu, pay) onto "kata"."""
    assert B.tokens("ఖాతా") == B.tokens("account") == ["c_profile"]
    assert B.tokens("ఖాతాను") == ["c_profile"]
    assert B.tokens("ఖాతాలో") == ["c_profile"]
    assert B.tokens("కట్టు") == B.tokens("డబ్బు") == ["c_pay"]


def test_deletion_leads_in_every_register():
    """The invariant: account deletion outranks every money card, whatever the register."""
    failures = []
    for register, questions in DELETION.items():
        for q in questions:
            ids = _ids(q)
            if not ids or ids[0] != "account_delete":
                failures.append((register, q, ids))
                continue
            for pos, cid in enumerate(ids):
                if cid != "account_delete" and TOPIC[cid] in MONEY_TOPICS and pos < ids.index("account_delete"):
                    failures.append((register, q, ids))
    assert failures == []


def test_deletion_answers_are_the_same_card_in_every_register():
    for q in ("నా ఖాతా డిలీట్ చేయాలి", "naa account delete cheyali", "delete my account"):
        r = B.answer(q)
        assert r["type"] == "card" and r["cards"][0]["id"] == "account_delete", (q, r["type"], _ids(q))


def test_precedence_is_structural_not_a_phrase_list():
    """A deletion question that also carries a money concept still leads with the deletion card."""
    ids = _ids("account delete dabbulu")
    assert ids[0] == "account_delete", ids
    assert B.tokens("account delete dabbulu") == ["c_profile", "c_delete", "c_pay"]


def test_ending_an_account_does_not_land_on_a_money_card():
    """Cancelling or closing an account is not a subscription cancel: the money cards stay down."""
    assert _ids("cancel my plan")[0] == "no_autorenew"
    assert _ids("how do I cancel my subscription")[0] == "no_autorenew"
    assert _ids("what is your cancellation policy")[0] == "refund_policy"
    assert _ids("cancel chesthe dabbulu vastaya")[0] == "refund_policy"


def test_precedence_does_not_fire_on_a_sub_item_delete():
    """A bare delete concept is not account deletion: these keep their own cards."""
    assert _ids("delete my referral link")[0] == "referral_link"
    assert _ids("remove my referral qr")[0] == "referral_link"
    assert _ids("referral link delete cheyali")[0] == "referral_link"


def test_a_removal_verb_on_a_photo_keeps_the_photo_card():
    """Removing a photo is not deleting the account, so the photo question keeps its card.

    The removal verb is added as a delete concept only when no photo is named. Without this the
    fix above would have turned "remove my photo" into "delete my account", which is the one
    answer a member leaving for a photo reason would find most alarming.
    """
    for q in ("naa photo teesi pareyandi", "నా ఫోటో తీసి పారేయండి", "naa profile photo teesi pareyandi"):
        ids = _ids(q)
        assert ids and ids[0] in ("photo_rules", "profile_edit"), (q, ids)
        assert "account_delete" not in ids, (q, ids)


def test_payment_failure_leads_in_every_register():
    """Live on 2026-12-21, the Telugu script question returned the safety card at high confidence
    while Tenglish and English returned payment_failed: "పేమెంట్" romanises to "pimimt" and never
    reached the pay concept. A member whose payment failed is not asking about safety."""
    for q in ("పేమెంట్ ఫెయిల్ అయింది", "పేమెంట్ ఫెయిల్ అయ్యింది", "నా పేమెంట్ ఫెయిల్",
              "చెల్లింపు ఫెయిల్ అయింది", "payment fail aindi", "my payment failed", "payment failed"):
        ids = _ids(q)
        assert ids and ids[0] == "payment_failed", (q, ids)


def test_money_back_is_read_as_a_refund_in_every_register():
    """English reaches the refund card through "back"; the Telugu idiom "tirigi kavali" carries no
    refund word at all, so the same request landed on the invoice and credits cards. The word
    "refund" itself worked in every register before this; the idiom did not.

    The register must change neither the card nor the confidence. A Telugu speaker getting a list
    of guesses while an English speaker gets the answer is the same defect as a wrong first card,
    so the idiom is rewritten as the English phrase and all three registers produce the same
    tokens, the same score and the same single card.
    """
    # A register that mixes Telugu script with Telugu spelled in Latin letters is covered by the
    # same rule - each word may be in either script - and answers the same card, but the literal
    # cannot live in this file: the i18n guard reads one string holding both scripts as mixed
    # copy, and it is right to keep that rule for copy. Measured in the PR body instead.
    for q in ("నా డబ్బులు తిరిగి కావాలి", "naa dabbulu tirigi kavali", "డబ్బులు తిరిగి ఇవ్వండి",
              "I want my money back", "నాకు రిఫండ్ కావాలి", "refund kavali"):
        r = B.answer(q)
        ids = [c["id"] for c in r["cards"]]
        assert ids and ids[0] == "refund_policy", (q, ids)
        assert r["type"] == "card", (q, r["type"], ids)


def test_the_money_back_idiom_scores_the_same_in_every_register():
    """Not just the same card: the same tokens, so the same score. A register that reaches the
    right card with less confidence still answers "did you mean" instead of the card."""
    scores = {}
    for q in ("నా డబ్బులు తిరిగి కావాలి", "naa dabbulu tirigi kavali", "I want my money back"):
        r = B.search(q, top_n=1)
        assert r["ranked"], q
        scores[q] = (tuple(r["tokens"]), round(r["ranked"][0][1], 6))
    assert len(set(scores.values())) == 1, scores


def test_other_intents_keep_their_topic_in_every_register():
    """Evidence, not a claim of perfection: the first card is the right topic in all registers.

    Refund and payment both live in the payments topic, so this asserts the topic, not the card.
    """
    cases = [
        (["నా డబ్బులు వాపసు కావాలి", "naa dabbulu refund kavali", "i want a refund"], "payments",
         {"refund_policy", "refund_how"}),
        (["ఫేక్ ప్రొఫైల్ report చేయాలి", "fake profile report ela cheyali", "how do i report a fake profile"],
         "safety", {"safety_report"}),
        (["చెల్లింపు ఎలా చేయాలి", "payment ela cheyali", "how do i pay"], "payments",
         {"checkout_status", "plans"}),
    ]
    for questions, topic, allowed in cases:
        for q in questions:
            ids = _ids(q)
            assert ids and TOPIC[ids[0]] == topic, (q, ids)
            assert ids[0] in allowed, (q, ids)
