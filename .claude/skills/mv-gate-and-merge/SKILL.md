---
name: mv-gate-and-merge
description: Open, update and merge a pull request through the gates: what has to be green, why a rebase during a run buys nothing, the vision gate, and the merge note. Use when a change is ready to land, or when someone asks whether it can.
---

# mv-gate-and-merge

There is one merge route. It is the gate, and the gate reports; keeping the rule is
yours.

## 1. What has to be green

`.github/workflows/ci.yml` runs nine jobs on every pull request to main and every push
to main. Seven are verdict legs:

| Leg | Job |
|---|---|
| backend | Backend regression matrix |
| frontend | Frontend lint, static gates, production build |
| browser-visual | Responsive viewport checks, 8 shards |
| browser-axe | Rendered WCAG and keyboard-focus checks |
| browser-qa | Real-browser responsive and accessibility QA (aggregate) |
| containers | Hardened OCI container build and Compose contract |
| supply-chain | Secret and dependency visibility checks |

One job rolls them up. `gate-completeness (no silent skips)` runs `if: always()`, needs
all seven, and fails on any result that is not `success`, so a skipped or cancelled leg
can never read as a pass. It is the required check; the seven legs are what it reports
on.

The ninth job, `gate-record (tree identity)`, is additive and deliberately outside that
verdict: it emits an artifact tying the run to a tree, not to a sha. A squash merge
makes a new sha with the same tree, so the tree is the only honest link between "this
content" and "that run". It cannot take a passing suite down.

Seven verdict legs, one roll-up, one additive record. If you want a smaller number for a
summary, make it your own grouping and say so; the tree does not have one. The matrix in
`ci.yml` is the count, and comments drift: two leftover strings still say "four" beside
the eight-shard matrix.

## 2. Never push to main, and mind the ref

- Open the pull request on the head you verified. Read the head from the API immediately
  before creating it and again before merging; stop if it moved (#385 was opened on
  `61a0134d` after the branch had moved to `3d8a3c7d` and needed a force-push).
- Never force-push a branch with an open PR. Bring main in with a merge commit, so a
  review that already happened still refers to real commits.
- Force-push only when the person you report to says so, and only to correct a PR head.

## 3. Why a rebase during a run buys nothing

`ci.yml` serialises per ref: `concurrency.group` is keyed to the PR head or the main
commit, with `cancel-in-progress: false`. A new push therefore **queues behind the run
still in flight on that ref**. A rebase or a merge from main while a run is going does
not speed anything up; it stacks a second run behind the first and costs the queue. Do
either one only when nothing is running on the ref.

Cancelling is a separate, explicit decision. It used to cancel on every non-main ref,
which killed eight browser shards mid-run and manufactured a red aggregate that had
nothing to do with the code.

## 4. The vision gate

Any change a member or visitor can see needs rendered screenshots at 390 and 1280 in
English and Telugu, showing the specific thing the change alters, supplied with the
patch. `gate-completeness` cannot see a screenshot, so this one is the merger's rule,
not a check. An email counts: rendered at phone width, plus its text.

If the browser jobs did not run or did not fully pass, do not merge. Report the skip;
reporting it is not a substitute for it. A manual `workflow_dispatch` is diagnosis only,
never a merge gate.

## 5. The merge note

Write it in this order, short:

1. **What changed** and where, in behaviour terms.
2. **Base and head** shas, and the PR number.
3. **Gate**: the run id, `gate-completeness` success, and the tree hash from
   `gate-record`.
4. **Vision**: the screenshots, by width and language.
5. **Not tested**, plainly.
6. **The rung**: merged, deployed, or live-verified, and the evidence for it.

## Mistakes this exists to prevent

- Merging on a green that skipped a leg.
- Describing the gate from memory, or from a stale comment, instead of from the jobs
  `gate-completeness` needs.
- A merge note that says "deployed and verified" when only merged was true.
- A rebase that queued behind its own old run.
- A user-visible change merged with no screenshot.
