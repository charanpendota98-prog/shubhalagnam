---
name: mv-telugu-copy
description: Write or review member-facing Telugu and English copy by the house rules: everyday spoken Telugu, common English words left in English, both languages on every card, no romanised Telugu. Use when writing or changing any string, card, label, email or error a member reads.
---

# mv-telugu-copy

Copy is a defect surface, not decoration. Three classes of defect are defects even when
the sentence is grammatical.

## 1. The three defects

1. **Romanised Telugu inside a Telugu sentence.** "మీ profile verify cheyandi" is
   wrong; "మీ ప్రొఫైల్ వెరిఫై చేయండి" is the shape.
2. **English written in Telugu script.** If the word is on the keep-English list it
   stays in Latin script inside the Telugu sentence. Transliterating it into Telugu
   letters is the defect, not the fix.
3. **Telugu that reads machine-made.** "కన్ఫర్మేషన్ కాలేదు" became
   "కన్ఫర్మ్ అవ్వలేదు" because the first is grammar without a speaker.

## 2. The rules

- **Jathakam, not Porutham.** The horoscope feature is జాతకం. Never పొరుతం or
  Porutham in member copy. `docs/telugu-vocabulary.json` records the ruling and the
  only two allowed paths: the support bot's input synonym map and the KB's sample
  questions, both of which are what a user types, not copy we render.
- **Common English words stay English.** Age, Place, Matches, Payments, profile,
  photo, login, OTP. The definition is `ALLOWED_ENGLISH` in
  `frontend/scripts/i18n-allowed-english.mjs` (`i18n-audit.mjs` re-exports it). Do not
  keep a private copy, and do not add a word locally: adding one is a site-wide
  decision.
- **Everyday spoken Telugu only.** Read the line aloud. If a person would not say it at
  home, it is too deep. వెరిఫై over ధృవీకరించు, రివ్యూ over పరిశీలన, ఫోన్ over మొబైల్.
- **Both languages on every card and every state.** A Telugu screen carrying one
  English-only chip is a defect. Body text follows the same rule; a Latin technical
  term is allowed once, defined in Telugu the first time it is used.
- **Settled terms are settled.** `register-table.md` is the per-word ruling. Do not
  re-litigate a ruled term inside a page change; if a page needs a new ruling, say so
  and leave the word alone.

## 3. How to change a string

1. Follow the string to the component the route actually renders, then quote the page
   title beside the reading. Two agents once reported a live string from a component
   the route never imports.
2. Change both languages in the same edit.
3. Check every Latin word against `ALLOWED_ENGLISH`.
4. Read the Telugu aloud.
5. Run the checks:

```bash
cd frontend
npm run i18n:audit       # report: exits 0 even with findings
npm run test:static      # the copy checks that actually gate
node --test scripts/telugu-vocabulary.test.mjs
```

6. Screenshot both widths and both languages.

## 4. What is a finding and what is not

"This reads oddly" is a register judgement. "This is not Telugu" is a defect, and only
the second blocks a release. Check the shipped string before calling it
ungrammatical: a heading was objected to on a spelling the page does not carry, and the
text on the page was correct.

Safety copy is exact. A vaguer instruction is worse than an awkward one, and
`frontend/tests/safety-factual-copy.spec.ts` pins the wording on purpose. Do not
paraphrase safety text.

## 5. Never

- Never pin copy in a test. Assert the behaviour, or find the control by role and test
  id (LESSONS 4). A pin belongs on a claim that must not drift: verification, safety,
  price, contact.
- Never treat a green `i18n:audit` as proof the Telugu is right. It is a report.
- Never mix scripts inside one word, and never ship a Telugu screen whose only Telugu
  is a heading.

## What the report carries

The old and new string in both languages, the file and component, the page title you
read it on, the audit output, and the screenshots.
