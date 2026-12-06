# Matching v3 summary

Rebuilt from the merged code on main (0b85a4a). The original spec file is lost, so this describes what the code does, not what the spec said. Flags are OFF by default; nothing is deployed.

## Flags

- Backend: `MANA_VIVAHA_MATCH_FIT_ENABLED` (default off).
- Frontend: `NEXT_PUBLIC_MATCH_FIT_UI_ENABLED` (default off).
- With either off, behavior is unchanged for existing members.
- The backend flag alone changes nothing either: the response differs only when the request also sends `sort=best_fit`.

## Fit engine (`backend/match_fit.py`)

Pure functions, no I/O.

- Same religion only, and both sides must state it.
- Hindu-only fields (stars, rasis, gothram_exclude, dosham) are read only when both sides are Hindu.
- Hard gates: age, castes, marital status. A listed value outside the member's choice hides the profile. An unlisted value passes.
- "Must have" fields (only age, castes, marital status are allowed) also hide profiles that left the field blank. These are counted as "hidden because not listed".
- Nice-to-have keys: sub_castes, educations, jobs, districts, states, diet, mother_tongues, family_types, height, min_salary, and the four Hindu-only keys.
- A nice-to-have choice counts only when the member confirmed it. Starting values never count. "Any" clears a choice.
- Each counted choice is met, differs or unknown. Must-have gates are not points.
- Order: matched count, then percent, then profile completeness, then newest.
- Fewer than 3 confirmed choices: no count, newest first.
- Never ranks by the other person's private preferences, verification or payment.

## Storage

Member preferences carry `confirmed[]` and `must_have[]` (#303). New choice lists `mother_tongues` and `family_types` are capped at 60 and preserved when a save omits the key (#322, #323). For `confirmed` only (#326): a Hindu-only key that was never stored is rejected with a 400 for a non-Hindu profile, while one stored earlier and re-sent after a religion change is dropped silently, so the confirm panel does not fail on re-save. `must_have` accepts only age, castes and marital_statuses, so any other key there is a 400.

## Route

The partner-preferred matches route accepts `sort=best_fit` and `include_hidden` (#304, #321).

- Each row gets `fit` with matched, checked, unknown, show_count, percent and checks.
- Unlisted rows (with `include_hidden`) are marked, carry no count, and never outrank eligible rows.
- The response sets `compatibility_score_calculated` to false.
- `include_hidden` takes effect only when `sort=best_fit` is sent and the backend flag is on. No frontend caller sends it yet.

## UI

- Flag-gated "Your preferences" panel with a Best fit toggle (#306).
- Card line: "N matched of M checked, K not listed". The percent appears only in the "why" sheet.
- Copy never says perfect, best match, compatibility or guaranteed (#305).
- Confirm rows for mother tongue and family type (#325).
- Telugu copy is a draft: NEEDS_TELUGU_REVIEW.

## Not done

- Native Telugu review of the copy.
- Flag flip and deploy (owner's decision).
- FitChoicesPanel keeps its loaded preferences until remount (harmless).

## Tests

- Backend: `backend/tests/test_match_fit.py`, `backend/tests/test_matches_best_fit_route.py`.
- Frontend: `frontend/scripts/match-fit-*.test.mjs`, `match-reasons.test.mjs`, `match-results.test.mjs`.
