# Admin route rules

Written after five instances of one defect were found on the member review path in a
single evening (2026-12-21). Read this before adding an admin list or an admin action
route.

## The defect class

An admin list or action route that re-derives "is this record open?" from whatever fields
it happens to have, instead of asking a shared predicate.

Five instances, all found in one evening:

1. **The pending queue** filtered on `is_approved` and `is_banned` and never on `status`,
   so a deleted member sat in the review queue with their photo.
2. **`admin_approve`** wrote `is_approved` and `status` without asking what the status
   already was, so anything holding a `tsap_id` could publish a deleted member even once
   the queue was fixed.
3. **The member moderation route** checked `status == "pending"` for staff but had no
   status check at all on its owner branch.
4. **The photo-reject route** set `photo_status` to rejected and left an approved profile
   live and faceless - a state nobody chose and no screen explained.
5. **The story approve route** wrote approved or rejected onto any story, without checking
   the story's own state or whether its member still existed.

## The shared predicate

`is_actionable(user)` in `backend/main.py`, over
`CLOSED_MEMBER_STATUSES = {deleted, married_fixed}`, plus `not banned`.

For a record that belongs to a member - a story, a photo, a payout - the member's
predicate applies as well as the record's own state:

`story_is_actionable(story)` = `story.status == "pending"` **and** `is_actionable(member)`.

## What a new admin route must do

- Call `is_actionable()` on the record before offering it in a list **or** writing a
  decision to it. Hiding a record from a list is not refusing the action: both halves are
  needed, and the list is the one people remember to fix.
- Use a distinct status code for "closed" (409) versus "not found" (404), so a caller can
  never confuse the two.
- If the record belongs to a member, call `is_actionable()` on the member as well.
- Call the predicate rather than re-deriving the condition. Two independent derivations is
  how one of them came to read two flags while the other read nothing at all.
- If the record has a state of its own that can be decided more than once, the predicate
  covers that too: a decision that can be silently overwritten is not a decision.

## Tests

Each predicate carries a table of every status the store can hold, with the expected
answer for each, so a new status has to be decided in one place rather than being silently
included by a filter somewhere else. Each route test asserts the outcome, not a copy of
the condition, and is break-checked by removing the guard and watching the case go red.
