# Playbook: page pipeline

**Last reviewed:** 2026-12-19, cycle 20:51 IST. A playbook rots silently, so the date is part of the file.

Read `027-verifying-what-the-site-does.md` for the cross-lane rules. This file is only what this lane owns. The deep version is `../skills/page-planning.md`; this sheet is what a run reads first.

**Every entry here is a habit or a guard. A habit gets a guard within a week or it is deleted, and this file says which it is.**

## 1. What this lane owns
The route register, the plan for the next page, and the acceptance criterion each item must meet. It does not build the page (a builder lane does), does not write the copy, and does not merge. A plan whose every item needs another lane is a queue, not a plan, and it should say which items are self-contained.

## 2. Invariants it must not break
- No component is written and then forgotten, and every API path the frontend calls exists on the backend: `frontend/scripts/component-coverage.test.mjs:50`, `:77`.
- A page that opens with `SceneStage` renders no second `h1`, and the exemption map carries a reason per entry with a stale entry failing: `frontend/scripts/route-frame.test.mjs:115`.
- A change under `frontend/src/app/`, `components/` or `lib/` must be exercised by the browser shards: `frontend/scripts/gate-scope.json`, read by `gate-scope.mjs`.
- The shared layout owns the single main landmark and skip target: `frontend/scripts/shared-landmarks.test.mjs:7`.
- No page copy offers a per-request rate or a verification claim: `frontend/scripts/no-per-request-copy.test.mjs:84`.

## 3. Proof standard
Every plan item names the page, the observable change, the acceptance criterion, and the evidence the verifier must produce. Every claim about today's behaviour carries a file and line, or the served bytes with the URL. **Guard:** the five guards above hold structure; none holds a plan. **What would make this report wrong:** a behaviour claim taken from source rather than from served bytes, a board cell not re-read after the work landed, or an item marked done because a patch exists.

## 4. Three mistakes this lane has made
- Served HTML read as the rendered page: a bare "Loading profiles" string was called a blank page, when it is an `sr-only` label inside a real skeleton that sighted members see as shimmer cards. Now: two instruments before any claim about what a member sees. **Habit.**
- Twelve plans and 472 items, every one assuming a builder with a commit path, so the plan could not be executed by anyone. Now: say which items are self-contained. **Habit.**
- A build cell that still read "Not patched" after the patch existed, which misleads the next reader more than an empty cell. Now: re-read the board after the work, not before. **Habit.**

## 5. Where the open work lives
The route register and the stage board are the lane's live surfaces; the next page's plan is the open item. Both live with Main's todo, and this file does not copy them, because a copy goes stale the moment the original moves.
