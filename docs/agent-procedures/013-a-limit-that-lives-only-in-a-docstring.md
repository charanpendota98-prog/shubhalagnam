# A limit that lives only in a docstring

**Rule.** When the system can do one thing at a time, that number belongs in a document a capacity plan would open, with the value in it. A limit that is correct, deliberate, and documented only inside a function's docstring is a limit nobody can find.

**Why.** 2026-12-18, 01:48. Nine of ten concurrent registrations answered `503 FACE_CHECK_UNAVAILABLE`, and the tenth succeeded. The mechanism: `photo_face.check_photo_face` takes a non-blocking per-process lock, and `photo_gate.acquire_photo_gate` takes an `flock` with `LOCK_NB` across processes, so the box serves exactly one face check at a time and refuses the rest instantly with a message that says the check "could not finish, retry shortly". That sentence is true of a failure and false of contention, which is why it read like capacity trouble.

The number was written down in exactly one place: the function's own docstring, "One child at a time, no queue, five-second wall limit". Not in a config, not in an ops note, not as a number anywhere a capacity plan would look. It was a property of two lock calls.

**What was fixed, and what was not.** A bounded three-second wait replaced the try-lock, and `FACE_CHECK_BUSY` became its own reason with its own sentence: "The site is checking other photos right now. Your form is still here and your photo has not been judged yet." Measured on ten concurrent checks: before, 1 eligible and 9 refused in 0.10s; after, 10 eligible in 0.97s; with the wait forced to zero, 1 eligible and 9 BUSY, none failed. The slot count stayed at one, and the reason was written next to the number rather than in a commit message. `docs/FACE-CHECK-CAPACITY.md` now leads with the four numbers: one check at a time per box, 3 second wait, 5 second child wall limit, ~170 MiB peak per child against a 1 GiB box.

**Why the distinction mattered.** "Busy" and "failed" looked identical to the member and to the log, so a contention problem was being reported as a broken feature. Two truths need two messages even when they share a status code.

**Check.** Every limit that decides throughput has a number, a document that states it in a table, and a log line that distinguishes "could not" from "not yet". A 503 whose body cannot be told apart from a different 503 is a limit you have not described.

**Retires when.** Capacity limits are declared in one configuration file that the capacity document is generated from.
