---
name: mv-abuse-and-reports
description: Handle a report, a block, and the safety route: what the categories mean, what the site does automatically, what staff do, and what the reporter is told. Use when touching the report form, the block controls, the moderation queue, or safety copy.
---

# mv-abuse-and-reports

A report is a promise that someone will look. The skill is keeping the promise narrow
enough to be true.

## 1. Report

`backend/safety.py` owns the categories, their severity and the auto-flag.

| Category | Severity |
|---|---|
| fake_profile, advance_money, harassment, already_married | high |
| wrong_photo, other | medium |
| spam | low |

- The category set is closed. An unknown category is refused with the list, in both
  languages.
- You cannot report yourself, and the same reporter cannot open two reports of the same
  category against the same profile: a repeat updates the open row's `repeat_count`
  instead of creating a second one.
- The profile is auto-hidden before an admin sees it at **two distinct high-severity
  reporters, or three distinct reporters overall**. Reporters are counted as distinct
  accounts on purpose: a single account must never be able to hide another member by
  filing several categories. It is a safety action, not a verdict; staff still review.

## 2. What the reporter is told

`report_ack_text()` is the only sentence the reporter gets:

- the report was recorded for review,
- the timing and the outcome may vary,
- the reporter's identity is never shown to the reported profile's owner,
- if money was asked for, keep screenshots and payment details.

It never says "action has been taken", never names a punishment, and never promises a
reply. A member who is told a lie about enforcement is a member who stops reporting.

## 3. Block

`block_user` / `unblock_user`. A block means: the blocked member cannot see your
profile, cannot send you interest, and you do not appear in their search. Blocking also
revokes outstanding contact-reveal tokens in both directions.

The block is not complete until every surface agrees. On 2026-11-16 a blocked member's
phone number was still visible on the Requests page: the profile was hidden and the
contact was not.

## 4. The safety route

`/safety` carries the guidance, in both languages: no chat on the site, meet in public,
verify on a video call, never send money. `frontend/tests/safety-factual-copy.spec.ts`
pins the wording on purpose. Do not paraphrase safety text, and do not soften it into
something vaguer.

## 5. What happens after a report is sent

1. The row is stored with reporter, target, category, detail, status `open`.
2. High-severity reports count toward the auto-hide threshold.
3. Staff resolve from the queue: warn, hide, ban or dismiss. Each action has its own
   message; `dismiss` is a real outcome, not a failure.
4. The reported member is not told who reported them.

Identity verification is a separate workflow and is never granted by resolving a report.

## 6. Proof that closes the work

- Submit one report of each severity on a test member; show the ack text and the stored
  row, and that a repeat from the same reporter updates it rather than duplicating it.
- Two high-severity reports from two accounts: show the profile auto-hidden and still
  queued for review. Then the negative: several reports from one account hide nothing.
- Block a member who had an accepted interest: their contact token stops resolving, the
  profile is absent from search, and the Requests page shows no phone.
- Resolve a report as each action and show the member-visible result.

## Mistakes this exists to prevent

- A block that hides the profile but leaves the phone number on screen.
- An ack that claims enforcement.
- A report form that accepts a free-text category and silently stores nothing.
- Safety copy reworded "to read better".
- A staff action with no audit line, so nobody can say what was decided or when.
