# The merge queue

Written down because the order otherwise lives in a conversation nobody on shift will read.
One line per item, in the order it is meant to land, with what it is waiting for.
Main hands authority per PR. Nothing here merges on its own.

**Last true: 2026-12-22 16:37 IST.** main `9b9800fb7376001cce350872626281137a5fd13a`
(#754 then #757 merged), live `5ad8e5745551342c91bdb63ca385a75b972e489d`.
If main is no longer that commit, this file is a snapshot rather than the state: update it before
believing it, because a document that claims to be current and is a day old is worse than none.

## Two rules that decide everything below

1. **A green is only evidence on the base it will land on.** Every merge moves main, and every
   waiting green older than that move is stale. A stale green is re-gated with an empty commit
   (`ci: re-gate on <main short sha>`) whose only effect is to fire the gate; the tree before and
   after must be identical, or stop.
2. **The merge tree check.** For a single PR: the merge commit's tree must equal a local merge of
   (current main, head), computed with `git merge --no-ff --no-commit` then `git write-tree`.
   It equals the head tree only when the head was cut on current main, which is never true after
   an empty-commit re-gate. For a train batch: the merge commit's tree must equal the gated tip.

## Order

| # | item | state | waiting for |
|---|---|---|---|
| 1 | #756 backup consolidation (`fix/mv-backup-consolidated` @85deed60) | green on 5ad8e574, stale | re-gate on current main, then Main's word |
| 2 | #758 core payment replay guard (`fix/core-payment-replay-guard` @c7887cd0) | green on 5ad8e574, stale | re-gate on current main, then Main's word |
| 3 | #759 telugu term consistency (`fix/telugu-term-consistency` @ffdaec76) | green on 2d6377b2, stale | re-gate on current main, then Main's word |
| 4 | #729 degraded read state (`fix/degraded-read-state` @e2ab5585) | green on 5ad8e574, stale | re-gate on current main, then Main's word |
| 5 | #760 login throttle (`fix/login-throttle-per-client-main` @701f9148) | RED | lane re-cut: `datetime.utcnow()` in the persisted state file fails `test_no_new_naive_timestamps.py` |
| 6 | rollback patches 1-3 (`fix/grant-rollback-merge` @8d3b467b, tree 502e0a85) | stored, applies clean | a gate slot |
| 7 | #739 shared-bucket 429 truth (`fix/shared-bucket-429-truth` @7cc7ae03) | open, applies clean | empty-commit re-gate |
| 8 | isolation bundle (`audit-remediation-isolation` @77365a91, tree d0c8514d) | stored, test-only | a gate slot |
| 9 | height-range selector (`fix/height-range-selector` @844a1f91) | stored | a gate slot; confirm the BUILT page at 390 |
| 10 | photo check visibility (`fix/photo-check-visibility` @d5e73456) | stored, gate:parity clean | a gate slot |
| 11 | header icon sprite (`perf/header-icon-sprite` @932013e7) | stored | a gate slot; confirm the BUILT page renders the icons |
| 12 | test-deletion guard | not built | design agreed; before batch 1 |
| 13 | merge train batch 1: this file first, then cosmetic PRs | script dry-run clean | everything above |

`docs/QUEUE.md` itself is the first item of train batch 1: a markdown file is the lowest-risk
change in the repository, so it is the right first thing for a machine that has never landed
anything, and it stops being a separate line in the order it describes.

## Waiting, no branch decision yet

prose chain (`ec574385`), rank-channel (`576db0a0`), registration off-loop (`36a4e09f`),
route-trail (`767ac8d`), leading-token (`77142673`), audit trail
(`task/erasure-audit-series` @2910a671, tree 6c51b702 - landing it moves #748's head).

## Hard limits

- Do not merge #594, #598, #599, #600, #683, or `deploy/host-scripts` without Main's word.
  #603 is a legal hold. #715 stays parked.
- The production box (144.24.144.218) is halted: no execution of any kind on it.
- Nothing merges on an old-base green, ever.
