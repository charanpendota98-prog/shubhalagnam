# A three-way apply that exits 0 has not told you what it did

**Rule.** `git apply --3way` exiting 0 means git found a way to place every hunk. It does not mean each hunk was placed once. When the base already carries the lines a patch adds, git inserts them a second time and reports success. After any three-way apply, read the touched functions and count the predicate, not the diffstat.

**Why.** 2026-12-19, 14:41 to 14:42, `agent-01MA1XR81QN92WCG1PB0KZMCD9`, rebasing a grants patch onto main `81f51156`. The patch carried a card-route approval gate that had already landed on main from another PR. `git apply --3way` reported the file applied cleanly, exit 0, no conflict. The gate then existed twice inside `guarded_profile_card`, at 2787 and 2817: the same predicate and the same 404, which is exactly why it would have shipped unnoticed, been reviewed as fine, and passed every test.

**How it was found.** By reading the function after the rebase instead of trusting the exit code, then counting: `grep -c "_is_approved_profile" backend/main.py` was 63 on the clean tree and 64 on the patched one. A difference of exactly one, when the patch was supposed to add nothing there, is the signature.

**The opposite behaviour, which is a different failure.** Two patches that add *different* lines to the same region conflict loudly and stop. Two patches where the second re-adds the *same* lines do not. So the same tool is loud in one case and silent in the other, on the same day, and a reader who knows both will sequence patches deliberately: apply them in the order that makes the second one conflict, rather than the order that makes it apply.

**What I could not reproduce, and what that means.** In a minimal repository, applying a patch whose added lines were already present with `--3way` applied cleanly as a no-op and the count stayed at one. The duplicate needs the shape the incident had, where the patch's context still matches somewhere else in the function so git places the addition again. So the tool cannot be relied on to announce this, and no test in a scratch repo proves your rebase is clean. The check is the read and the count.

**Check.** After any three-way apply, before committing: `git diff` the touched files, read each changed function end to end, and count the predicate or guard the patch adds, on the base and on the patched tree. If the base already had it, the patch's version must be dropped by hand. If two patches touch the same route, apply the one that will conflict second.

**Retires when.** The delivery path refuses a patch whose added lines already exist in the target, or patches arrive as commits and are merged rather than applied as files, so git does the reconciliation and reports it.
