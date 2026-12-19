# Apply-clean is not rebased

**Rule.** Deliver a branch whose base is current main, and report the base sha. `git apply` succeeding, or a three-way merge resolving without a conflict, says nothing about whether the change belongs on today's main.

**Why.** 2026-12-18, 01:05:08 IST. `agent-01MA2JB15C38M9755SFRPHYTQP`: "The cc22081 patch did apply to 28e6a4a without a conflict, but a patch that happens to apply is not a branch that belongs on current main, so I rebased rather than leaving it hanging off 67ba827. Two files overlapped main's ten new commits." The patch was cut on a base that had moved and only applied because git guessed.

**Why the hand check matters.** At 00:51:24 the imagery merge conflicted in `frontend/package.json`, exactly on the `test:static` chain where every merge appends a guard. A resolution there can silently drop a guard: the branch still builds and the gate still passes.

**Check.** `git merge-base --is-ancestor origin/main HEAD` exits 0, and the report names the base sha. When a merge resolved a file by hand, the report quotes the resolved line (here, the end of the `test:static` chain) instead of trusting the merge.

**Retires when.** The delivery route refuses a branch or patch whose base is not current main (a check in the deploy step or in CI), which makes the base an enforced precondition rather than a thing to remember.
