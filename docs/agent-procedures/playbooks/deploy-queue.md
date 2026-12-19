# Playbook: deploy queue

**Last reviewed:** 2026-12-19, cycle 20:51 IST. A playbook rots silently, so the date is part of the file.

Read `027-verifying-what-the-site-does.md` for the cross-lane rules. This file is only what this lane owns. The deep version, with the steps and the handoff, is `../skills/release-and-gate.md`; this sheet is what a run reads first.

**Every entry here is a habit or a guard. A habit gets a guard within a week or it is deleted, and this file says which it is.**

## 1. What this lane owns
Taking an approved patch from handoff to merged main, then to a live release: resolving the base, reading the gate results, deciding build versus no-build, and reporting the rung reached. It does not own the patch's contents, the judgement that a change is correct, or anyone's unapproved work. A patch that arrives without a base is not this lane's to guess.

## 2. Invariants it must not break
- The release id comes from the commit being built, never a constant: `frontend/scripts/healthz-release-identity.test.mjs:18-39`, which also forbids `/healthz` reporting a made-up release.
- A production build typechecks: `frontend/scripts/build-config-guard.test.mjs`, which fails `typescript.ignoreBuildErrors` true, missing, and undeclared.
- The type-check is skipped only with proof that `origin/main` equals the sha **and** `gate-ok-<sha>.json` exists: `deploy/build/build-release.sh:6-12`. A broken proof costs a slow build, never an unproven artefact.
- Every guard file is reachable from a gate: `frontend/scripts/gate-parity.mjs`, with reasons in `gate-parity.json` and a stale entry failing. As of 2026-12-19 that means a gate root reaches it transitively, not that some script key names it.
- Gate jobs are named, and `gate-completeness` and `gate-record` decide whether a PR that skipped the browser shards may merge: `.github/workflows/ci.yml:687` and `:720`.

## 3. Proof standard
A tree identity: the sha read from `git rev-parse`, never typed. Then the gate result naming the job and its conclusion, then `/healthz` showing `release` equal to that sha with a `buildId`. Merged is not live, a green PR is not a green job, and a release tree that carries a fix is not proof the box runs it. **Guard:** none of this is enforced end to end; the lane's own report is the instrument, so it states the rung in these words: patch, branch, merged, live. **What would make this report wrong:** the tree moved after the check, the gate result came from a run on a different sha, or the release id was read from a build log rather than from `/healthz` on the box serving traffic.

## 4. Three mistakes this lane has made
- An invented forty-character sha typed from the eight-character short form (`38ca1d3128…`), caught before the build ran. Now: `git rev-parse`, and the API answers 422 for a sha that does not exist.
- A patch accepted with a base that does not exist (`91310a80`), whose tree comparison was a green that meant nothing. Now: resolve the base first and say so in the report. **Habit.**
- A build from a shared clone with `ignoreBuildErrors` true, shipped because CI happened to have typechecked the same tree earlier. Now: `build-config-guard`. **Guard.**

## 5. Where the open work lives
Live release `c09450ad` (buildId `POvL6UPH1_tY_gaUag1zD`), main `b031189` as of 2026-12-19 20:50 IST. The seven-patch docs series is superseded by one consolidated patch per night; anything else with a sha in it is dead. The queue's own open items live in main's todo, not here.
