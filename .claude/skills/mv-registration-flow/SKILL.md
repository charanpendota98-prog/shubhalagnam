---
name: mv-registration-flow
description: Walk the five-step registration, the completion step and the review gate, so the confirmation screen only ever claims what the server actually did. Use when touching registration, the completion step, or anything that tells a member their profile was submitted.
---

# mv-registration-flow

Registration creates a draft. It does not submit a profile for review. The whole flow
exists to carry a member from draft to submitted without ever telling them something
that did not happen.

## 1. The shape

`frontend/src/app/(telugu)/register/page-client.tsx` is five steps; `CompletionStep.tsx`
is the sixth screen, and it appears only when the server says fields are missing.

- Step 5 posts multipart to `/api/register` through XHR, so a phone shows upload
  progress and can retry the same request.
- The server answers with the profile id, `review` (the gate's state block) and,
  sometimes, an `auth_token` the page keeps only in `sessionStorage`.
- Progress is not success. Nothing is called registered until the JSON arrives and
  `registrationConfirmation()` accepts it.

## 2. Where review state is written

`backend/review_gate.py` is the owner.

- `CORE_REVIEW_FIELDS` is a named set of eight: about_myself, expectations, height,
  marital_status, education, job, district, family_type. The rule is the set, not a
  percentage; a threshold drifts whenever the weights change.
- `phone_verified` is deliberately absent. OTP is off in this deployment, so requiring
  it would make review unreachable for every member.
- `review_state()` returns `submitted` only when the member submitted and the core set
  is complete. Everything else, including a record written before the rule existed, is
  `draft`.
- `state_block()` returns state, `can_submit`, `missing`, the whole `core` list, counts
  and both-language notes. The screen renders this; it does not compute its own idea of
  complete.

## 3. The confirmation screen must never claim a submission

Registration writes `review_state: draft`. The only caller of submit-for-review is the
account page, which also refuses until the eight fields are filled.

The screen every member reads after registering said "Submitted for review" anyway.
That was a claim about something that had not happened, on the most-read screen in the
product. It now reads `result.review.state`:

- `approved` → Approved
- `submitted` → Submitted for review
- anything else → "Saved — not submitted for review yet"

When `review.missing` is non-empty, the page renders `CompletionStep` instead of a
success banner. It asks only for the fields the response named. Saving calls
`/api/profile/update`; submitting calls the gate's own route; if the gate refuses, its
`missing` list comes back on screen.

## 4. What the member is handed next

- The profile id (`tsap`), in the form they will need it.
- Their real state, in both languages, in the words above.
- That the photo is submitted now and reviewed before it may be shown.
- The fact that this session is the one that finishes the profile: OTP is not
  configured, so once it ends they cannot sign in again. That is why the completion
  step lives inside registration with their answers intact, and why the page pins the
  language switch (`document.documentElement.dataset.langKeep`) instead of navigating
  and dropping the result.

## 5. Traps

- **A success banner on a failed save.** The page must render what the server returned,
  not what the click intended.
- **A draft resumed as a fresh form.** The draft key carries `{data, step, savedAt}`;
  resume it, do not blank it.
- **Validating only the current step at submit.** At step 5 the page validates steps
  1-5; a member who skipped back must not submit past an empty required field.
- **A passkey prompt after registration.** It was removed; do not reintroduce a setup
  ask on the success screen.
- **A field the quick form never collects.** The gate names it; the completion step
  asks for it. Do not lower the gate to make the quick form pass.

## What the report carries

Which screens you opened, at 390 and 1280 in both languages, the server response you
rendered (state, missing count), and the sentence the member actually reads. Pass,
Fail, Blocked or Not Tested.
