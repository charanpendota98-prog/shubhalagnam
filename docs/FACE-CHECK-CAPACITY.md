# Photo face check: capacity and the busy/failed distinction

Written 2026-12-18 after a founding-cohort rehearsal found that nine of ten
simultaneous registrations were told "the photo face check could not finish".

## The number, first

| What | Value | Where it lives |
| --- | --- | --- |
| Face checks running at once, per box | **1** | `photo_face.FACE_CHECK_CONCURRENCY` |
| How long a member waits for the slot | **3 s** | `MANA_VIVAHA_FACE_CHECK_WAIT_SECONDS` |
| Wall limit on one check child | **5 s** | `MANA_VIVAHA_FACE_CHECK_TIMEOUT_SECONDS` |
| Peak RSS of one child | ~170 MiB | `photo_gate.py` module docstring |
| Box memory | 1 GiB | deployment |

One at a time is not an oversight. Each child loads OpenCV and the YuNet detector
with a 384 MiB address-space rlimit, and two at once on a 1 GiB box risks the OOM
killer taking the site down, which is worse than making a member wait three seconds.

## What changed on 2026-12-18

Before: the slot was a **try-lock**. The second caller did not wait, it failed
instantly, and every refusal carried the same string: "the photo face check could not
finish... your photo has not been approved". Ten simultaneous registrations produced
one success and nine messages that read like a broken feature. Members do not retry a
broken feature; they leave.

After:

1. **Bounded wait.** The slot is acquired with a 3 second timeout, and the cross-process
   file lock in `photo_gate` retries on the same deadline instead of failing on the
   first attempt. Three seconds is under one child cycle, so a waiter has a real chance
   of getting in, and short enough that waiters cannot tie up the server's worker
   threads.
2. **Two truths, two messages.** `FACE_CHECK_BUSY` says the site is checking other
   photos and the photo has not been judged yet. `FACE_CHECK_UNAVAILABLE` still means
   the check ran and could not finish. Both answer 503, because to the client both mean
   "not now"; the payload carries `code: FACE_CHECK_BUSY` and `retry_after_seconds` so
   the difference is visible in logs and to the member reading the message.
3. **The slot count was not raised.** One is a measurement of the box, not a guess.

Measured with ten concurrent checks against the same test portrait:

| | eligible | busy | failed | wall time |
| --- | --- | --- | --- | --- |
| before | 1 | 0 (9 reported as failed) | 9 | 0.10 s |
| after | 10 | 0 | 0 | 0.97 s |
| after, wait forced to 0 s | 1 | 9 | 0 | 0.10 s |

The third row is the point of the message split: when the wait genuinely runs out, the
member is told the site is busy and that the photo has not been judged, not that the
check failed.

## For an operator

- If members report "the site is checking other photos" during a burst, the box is
  serving the burst correctly and slowly. Nothing is broken; watch the wait time.
- Do **not** raise `FACE_CHECK_CONCURRENCY` to fix a burst. Measure free memory first:
  a second child needs roughly another 170 MiB peak, and the box has been down to
  68 MiB free under build load. A capacity change on a box with no headroom turns a
  queueing problem into an outage.
- If the box is upgraded to 2 GiB, raise the slot count and set `PHOTO_CHECK_LOCK=""`
  together: the file lock serialises across processes, so raising one without the
  other does nothing.
- A rising `FACE_CHECK_UNAVAILABLE` (as opposed to busy) is the signal to look at:
  that one means the child ran and could not finish, which points at the model file,
  the memory limits, or the child's wall time.
