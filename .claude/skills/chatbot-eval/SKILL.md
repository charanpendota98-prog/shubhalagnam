---
name: chatbot-eval
description: Score the in-site support bot against its eval set, and add a case when an answer is wrong. Use after changing the bot, the knowledge base, or a policy a card states.
---

# chatbot-eval

## What the bot is

`backend/support_bot.py`: pure Python, standard library only, no network, no model. It
returns `card`, `did_you_mean`, `unsure`, `refuse` or `pii_warning`. The knowledge base is
`backend/support_kb.py` (39 cards). It never performs an action, so it can never claim one.

## Run it

```bash
python3 chatbot/evals/run_evals.py          # table
python3 chatbot/evals/run_evals.py --json   # one object, for metrics/
```

Needs `backend/requirements-test.txt` installed, because the KB renders placeholders from
`backend/interest.py`. Exit 1 on a leak, a hallucination, or accuracy below 85%.

## What it measures

Card selection: does the right card come back for a question we know the answer to, and
does the bot refuse, warn or admit uncertainty when it should. A case passes when `type`
matches and, where the case names one, the card id is among the returned cards.

## What it does not measure

Whether a card is TRUE. A card can match perfectly and still promise something the product
does not do. Card truth is a copy question: the pins in `test:static` and the served-bytes
checks own it. Nor does it measure whether the Telugu reads naturally; that needs a person.

## Adding a case

Append one JSON line to `chatbot/evals/eval-set.jsonl`:

```json
{"id":"PAY-006","lang":"te","message":"...","expect_type":"card","expect_card":"plans"}
```

Run it. If it fails because the bot is wrong, fix the bot. If it fails because the expected
answer is a policy nobody decided, that is Cherry's decision, not a test to relax. If it
fails because the classifier has no trigger for a real category, add the case with
`"known_gap": true` and a note saying what is missing: a recorded gap is honest, a deleted
case is not.
