---
name: mv-patch-cut
description: Cut a patch that applies cleanly on a stated base, prove it is red before and green after, and prove it carries only your change. Use when a change is handed over as a patch or bundle instead of a pushed branch, or when you receive one back.
---

# mv-patch-cut

A patch is a claim: "this change, on this base, does this." Four checks make the claim
true. A patch sent without them is a diff someone hopes is right.

## 1. Start on the stated base, with a clean tree

```bash
git fetch origin
git status --porcelain        # must print nothing
git rev-parse HEAD            # must equal the base you were given
git rev-parse HEAD^{tree}     # the tree hash your report quotes
```

A tree that already carries another pending change makes your patch carry its lines
too, and the two become inseparable: neither can be reviewed, reverted or blamed on
its own. If the tree is not the base, stash or move the neighbour change first.

## 2. Cut one commit

```bash
git add -A && git commit -m "type(scope): what changed"
git format-patch -1 --stdout > /tmp/<name>.patch
git apply --stat /tmp/<name>.patch    # the file list and line counts
```

One commit per patch unless told otherwise. Read the file list: a file you did not
mean to touch is a neighbour's line arriving through the back door.

## 3. Prove it applies

On a clean worktree at the base:

```bash
git apply --check /tmp/<name>.patch
```

Then apply it for real and read the result. Two ways this lies:

- **Apply-clean is not rebased.** A patch can apply to current main while hanging off
  a base that has moved (procedure 005).
- **`git apply --3way` exiting 0 has not told you what it did.** On 2026-12-19 it
  re-added a card gate main already had, exit 0 and no conflict, and the file then
  held the same predicate and the same 404 twice (procedure 025). Read the applied
  file, not the exit code.

## 4. Prove red before, green after

Run the test without the patch and watch it fail for the right reason, then with the
patch and watch it pass. Count the tests that executed.

- Twenty-one backend tests reported green for months and never ran: `python test_x.py`
  is a program, not a runner (LESSONS 1). A file that runs zero tests must fail.
- A test you have not watched fail is not evidence. If it cannot fail, it is not a test.

## 5. Prove the patch that came back is a superset of the one that went out

```bash
node --test scripts/patch-superset.test.mjs
```

`scripts/patch-superset.mjs` compares the sent and returned patch per file and per
added line, counted as a multiset. A re-cut can drop a hunk and still be longer, so
length proves nothing (2026-12-20: a re-cut silently dropped a hunk the queue lane
required, and nothing compared the two). The gate-record job runs this test; a green
`git apply --check` does not replace it.

## 6. Prove the content was gated, not the sha

A squash merge makes a new sha with the same tree. `scripts/gate-record.mjs` ties a
gate run to a tree, not a sha:

```bash
git rev-parse <commit>^{tree}       # the tree being shipped
git rev-parse <gate-run-head>^{tree} # the tree that was tested
```

These two strings must be equal. A file named `gate-ok-<sha>.json` is an assertion
someone wrote, not evidence.

## 7. Hand it over

Send: the patch, its sha256, the base it applies to, and the head it was cut from.
A file another agent must read travels as an attachment or lives on a pushed branch;
a `/downloads` path is private to its writer and temporary (LESSONS 18). A worker with
no push credential hands over a thin bundle instead:

```bash
git bundle create x.bundle main..branch && sha256sum x.bundle
```

and the pusher re-reads the remote ref before pushing.

## Traps, each one paid for

- Lines from a neighbour change inside your patch.
- A longer patch read as a complete one.
- A three-way apply that exits 0 and duplicates code.
- A test file that collected nothing and exited 0.
- A patch reported as a landed change: photo work "built" at 19:15 was a patch file
  that was never applied (procedure 006).

## What the report carries

Patch name and line count, base sha and tree hash, the red run and the green run with
their test counts, the superset comparison, and the checks you did not run.
