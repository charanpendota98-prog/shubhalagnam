---
name: mv-accessibility
description: Prove a change is usable by keyboard and screen reader, and measure contrast, instead of asserting it. Use when adding or changing an interactive control, a form, a modal, a focus style, a status message, or any colour pair a member reads.
---

# mv-accessibility

Three questions, three different instruments, and none of them is "it looks fine".

## 1. Keyboard

- Tab through the page and say where focus goes, in order, including what happens when a
  modal opens and closes. `proposal-modal-keyboard.spec.ts` is the pattern: focus moves
  in, is trapped, and returns to the control that opened it.
- Every interactive element is reachable and operable: Enter and Space on buttons,
  Escape on overlays, arrow keys where the control implies them.
- A visible focus ring is required. Removing `outline` without a replacement is a defect
  the static check looks for.

## 2. Screen reader

- A live region is proven by hearing it announce. `role="status"` or `aria-live` in the
  DOM proves the attribute exists, nothing more: an empty region, a region that changes
  before it is attached, or a duplicate region all read as silence.
- The evidence is a screen-reader transcript (VoiceOver, TalkBack or NVDA) naming the
  control and the announcement. There is no automated substitute.
- If no screen reader is available, say **Not Tested** for that part. A DOM assertion is
  not a substitute, and "aria-live is present" is not a pass.
- Labels are real labels: an input's accessible name, a button's purpose, a heading that
  describes the section. Icon-only controls carry an accessible name.

## 3. Contrast

- Measure the rendered pair, not the token. A gold on maroon that passes on one surface
  can fail on another.
- 4.5:1 for body text, 3:1 for large text and UI boundaries. A pill measured at 4.28:1
  was fixed to about 6.8:1 on 2026-12-09; the fix was a colour change, not a bigger font.
- Telugu text needs the same contrast and more vertical room; a gradient clip across a
  Telugu heading is both a contrast and a clipping defect.

## 4. The commands

```bash
cd frontend
npm run test:a11y      # static checks, no browser
npm run test:axe       # axe WCAG 2.0/2.1 A+AA on 6 routes
```

- Only `serious` and `critical` axe violations fail; moderate and minor are printed for
  triage. A green run does not mean accessible, it means nothing serious was found.
- `scripts/a11y-static.test.mjs` keeps a per-file baseline (275 pre-existing findings).
  A file may improve freely and must never regress; a new file starts at zero.
- Re-baseline only with `--update-baseline`, and say why in the commit.

## 5. The set, not the member

A 44px tap-target floor was asserted on the menu button while a 23px language toggle sat
next to it, and the guard stayed green. When you guard an accessibility rule, enumerate
the full set the rule covers and assert over the set: every interactive control, every
form field, every route.

## 6. Proof that closes the work

- The keyboard walk, with focus order and the overlay behaviour.
- axe output for the routes touched, quoting the counts.
- The measured contrast ratio before and after, with the two colours.
- The screen-reader transcript, or **Not Tested** with the reason.
- Screenshots at 390 and 1280 in both languages for anything visual.

## Mistakes this exists to prevent

- A guard that checks one control and calls the page accessible.
- `aria-live` present and never announcing.
- Contrast judged by eye from a design token.
- A focus ring removed to "clean up" a control.
