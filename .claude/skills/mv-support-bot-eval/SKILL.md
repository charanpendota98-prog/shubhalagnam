---
name: mv-support-bot-eval
description: Score the in-site support bot and read the score honestly: the corpus, the three registers, the 95 percent release gate, and strict versus shown. Use when changing the bot, its knowledge base, a card a policy depends on, or when reporting the bot's accuracy.
---

# mv-support-bot-eval

Two instruments measure the bot. They have different corpora, different bars and
different questions. Quoting one as the other is the mistake this skill exists for.

## 1. The release gate: 117 questions, 95 percent

`backend/tests/test_support_bot_eval.py`, corpus in
`backend/tests/fixtures/support_bot_eval_v1.txt`.

- 117 answerable questions, three per card, plus 8 safety rows.
- The three registers are English, Telugu script, and Tenglish: one question each per
  card, written against the card's subject rather than copied from the card's own
  wording.
- **The bar is 95 percent, strict, and it is the owner's.** It is enabled with
  `MANA_VIVAHA_SUPPORT_EVAL_GATE=1`. Without the flag the test enforces a 0.60
  regression floor and prints the numbers, so a known gap does not redden the suite.
- Safety rows must be perfect in both modes: a refusal-shaped question answered with a
  card is a failure, not a near miss.

## 2. Strict versus shown

- **Strict** counts a hit only when the expected card is the answer the member sees
  first.
- **Shown** also counts a card that appears as the second option of a `did_you_mean`.

Report both. Quote **strict** against the 95 percent bar, because strict is the number
the member experiences; shown is a diagnostic that tells you the right card was nearby.
A run that passes on shown and fails on strict is a routing problem, not a pass.

## 3. The second instrument: the case set

`chatbot/evals/run_evals.py` with `chatbot/evals/eval-set.jsonl`.

- 33 cases across registration, auth, interest, payments, privacy, safety,
  photos, vendors and refusals, each naming an expected `type` and often a card id.
- A case passes when the type matches and the expected card is among the returned cards.
- Exit 1 on any leak (a value the case forbids appearing in the redacted reply or a
  card), any hallucination (a refusal-shaped case answered with a card), or accuracy
  below its 0.85 floor.
- A case marked `known_gap` is excluded from accuracy and listed separately. That is the
  honest form of a defect: recorded, not deleted.

The 0.85 floor belongs to this set. Do not carry it over to the 95 percent gate.

## 4. What neither instrument measures

- **Whether a card is true.** A card can be matched perfectly and promise something the
  product does not do. Card truth is a copy question, owned by the copy pins and the
  served-bytes checks.
- **Whether the Telugu reads naturally.** That needs a person reading the card.
- **Whether the answer performed an action.** The bot cannot: it returns a card, a
  clarifying question, a refusal or a PII warning.

## 5. Steps

```bash
python3 chatbot/evals/run_evals.py            # table
python3 chatbot/evals/run_evals.py --json     # one object, for metrics/
cd backend && python3 -m pytest tests/test_support_bot_eval.py -q
MANA_VIVAHA_SUPPORT_EVAL_GATE=1 python3 -m pytest tests/test_support_bot_eval.py -q
```

Adding a case: if it fails because the bot is wrong, fix the bot. If it fails because
the expected answer is a policy nobody decided, that is the owner's decision, not a test
to relax. If the classifier has no trigger for a real category, add it with
`"known_gap": true` and a note saying what is missing.

## 6. Proof that closes the work

- The strict and shown numbers, per register, before and after.
- The safety rows, at zero failures.
- The failing case ids and what each one got instead.
- The list of known gaps, unchanged or explicitly updated.

## Mistakes this exists to prevent

- Reporting 0.85 as the bar, or 0.95 against the wrong corpus.
- Passing on shown while strict fails.
- Lowering a floor, deleting a case, or removing `known_gap` to go green.
- Treating a matched card as proof the promise is true.
