---
name: mv-photo-review
description: Approve or reject a member photo, read the private-photo state, and treat duplicate and quality signals as hints for a reviewer rather than automatic rejections. Use when working the photo queue, the photo upload path, or any copy that describes a photo's state.
---

# mv-photo-review

One decision per photo, made by a person, recorded with the revision it was made
against. Every signal around it is a hint.

## 1. The decision

`POST /api/admin/photos/review` with `{tsap_id, kind: photo|selfie, decision:
approved|rejected, revision, reason, reason_te}`.

- A stale or missing `revision`, or a photo no longer `pending`, is a **409**: refresh
  the queue. Do not retry the same body; the image changed or was already reviewed.
- Approval sets `photo_status: approved`, `has_photo: true` and fills `photo_urls`.
  Rejection stores the reason in both languages and sets `has_photo: false`.
- The profile card is regenerated. If that or the persist fails, the record is rolled
  back and the call answers 503. A failed review leaves no half-state.
- The audit line is written only after the decision is durable, so a 400, 409 or 503
  never reads later as a decision.
- Nothing is sent to the member when you click. The reason is stored and shown on
  their own photo status screen. Say that, not "the member has been informed".

## 2. `photo_private`

`photo_private = true` (or `privacy_mode: private`) is a designed locked card with a
request-access grant, not a broken photo.

- The member's setting decides who may see it. Anonymous surfaces never receive the
  photo at all; `_public_teaser` reports `has_photo` only when the photo is approved
  **and** not private, and `photo_url` is empty.
- The card is `PrivatePhotoAccessCard`: request, owner approves for a bounded number of
  days, the grant expires and can be revoked.
- Never describe it to a viewer as "photo not added", "no photo" or a missing image.
  That is a lie about a deliberate privacy choice, and it punishes the member for it.

## 3. Duplicate detection

`backend/photo_quality.py` computes a 64-bit dHash and compares at
`DUP_MAX_DISTANCE = 6`.

The threshold is marked **UNCALIBRATED for false positives** in the code, and the
comment says where the check lives (`main._photo_dup_check`). So a hit means "this
looks like a photo already on file", which is a question for a human. It is not a
rejection, not a fraud finding, and not something to tell a member.

## 4. The burn-in hint

`PHOTO_QUALITY_V2` has three modes: `off` (default), `shadow`, `enforce`.

In `shadow`, the pipeline records face sharpness and the face ratio, plus staff-only
`synthetic_signals`, and **never rejects**. That is the burn-in: the signal runs on real
uploads so a reviewer can see what it says, while the thresholds are still guesses.

- A hint is shown to staff, never to the member.
- It never blocks an upload, never changes a status, and never appears in a member
  response.
- `enforce` is a separate, deliberate decision, taken only after the burn-in numbers
  have been read. Sunglasses and mask auto-rejection was dropped as unreliable because
  it would reject genuine members; the reviewer sees the face box instead.

A check that is right most of the time still costs a member a real rejection. That is
why the hint is a hint.

## 5. Claims staff and copy must never make

- Never "verified", "identity confirmed", "Aadhaar verified" or "genuine person". A
  photo review is a person looking at an image.
- Never "photo not added" for a private photo.
- Never state or imply a rejection reason the reviewer did not record.
- Never show or describe a member's photograph outside the task that needs it. If a
  task cannot be done without sampling a real photo, say so in the report.

## What the report carries

The profile ids you acted on, the decision and revision, the endpoint response, what
the member will see, and anything you left for a human to judge.
