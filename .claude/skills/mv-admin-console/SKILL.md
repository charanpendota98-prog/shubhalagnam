---
name: mv-admin-console
description: Work the staff side: the approval queue, tickets, operations and the audit trail, without letting a staff screen become a second source of truth. Use when changing anything under /control, or when a dashboard number and a member record disagree.
---

# mv-admin-console

The member's record is the truth. A staff screen is a view of it, with an audit line
saying who looked and who acted.

## 1. The surface

`/control`, backed by `/api/control/*` in `backend/main.py`:

- `login`, `me`, `logout`: the control session, separate from a member session.
- `summary`, `profile-queue`, `operations`, `bureaus`, `analytics`: reads.
- `profile/{tsap_id}/action`, `.../upgrade`, `.../counselor-note`: writes.
- `reports`, `reports/{report_id}/resolve`, `spotlight/queue`: moderation.
- A kill switch for the support bot.

Every write requires an admin or staff role (`require_admin(staff_ok=True)`) and writes
a control audit line naming the actor, the time, the profile, the action and the result.

## 2. Never a second truth

- A staff action writes through the same store the member's own screens read. If a
  control panel keeps its own copy of a status, the two will disagree and the member
  will be right.
- A dashboard count is a measurement with a date. Quote it with the time it was read;
  do not carry it into a later report as a fact.
- A staff-only field the member's record does not have is a defect: it becomes a second
  place to be wrong about the same person.
- The staff view must show what the member sees, plus controls. Not a different story
  about the same profile.

## 3. The approval queue

- Approve and reject act on a record and are audited. A rejected profile's reason is
  stored in both languages, because the member reads it.
- Photo and selfie decisions are their own queue with their own revision check; a stale
  revision is a 409, never a silent overwrite (see `mv-photo-review`).
- Role access was a real defect: admin role access and the mobile approve buttons were
  both broken on 2026-11-16/17. Test the queue at phone width, as a staff role, not only
  as owner on a laptop.

## 4. Tickets and operations

- A support ticket is a record with an id. An escalation email carries the id only,
  never the member's text.
- Ops reads (health, counts, disk) are diagnostics, not product state. A green ops tile
  does not prove a member flow works.
- Never delete member data to make a queue or a test pass.

## 5. Proof that closes the work

- The role you used, and what a lower role sees (a staff role must not see owner-only
  finance reads).
- The audit line for every write you performed, quoted.
- The same profile read from the member's own screen and from `/control`, showing the
  same status.
- The queue at 390 and 1280.

## Mistakes this exists to prevent

- A control action with no audit line, so nobody can say what was decided.
- A dashboard total that disagrees with the store.
- A staff-side field that the member record never receives.
- A staff flow tested only as owner, on a laptop.
