# Scripts the box runs that the repo does not hold

Written 2026-12-23. Source of truth for the list: `host/bin/` inside `data-20261223T062014Z.tar.gz.enc`,
an archive the box wrote itself. The archive carries these files, so a rebuild **from an archive** has
them; a rebuild **from the repo** does not. That is the whole point of this list: the archives make
the gap survivable, which is exactly what makes it easy to leave.

Counts on 2026-12-24: 37 scripts in the archive's `host/bin`, 32 files in the repo's `deploy/host`
(27) and `deploy/oci` (5), and 20 of the 31 script names in this file have no file of that name
anywhere in the repo. Eleven do, most of them brought over by the flip-parity merge on
2026-12-23. The header said 29 named and 9 present on 23 December; those two drifted as files
landed, and the 20 archive-only count has not moved.

This file records them and what it would take to close each one. Nothing here is a plan until
someone picks a tier.

## Tier 1 - read-only checkers. Cheapest to bring in, and they can run in CI today

| script | lines | what it does |
| --- | --- | --- |
| `mv-pm2.sh` | 6 | wrapper that runs pm2 as the unprivileged `manavivaha` user; a deploy must never call pm2 directly |
| `mv-ttfb-sample.sh` | 14 | samples time-to-first-byte from the local front port |
| `mv-cpu-split.py` | 75 | CPU split sampler with an arithmetic self-check |
| `mv-release-drift.sh` | 76 | names every file where a live release directory and `origin/main` disagree |
| `store_subset.py` | 80 | proves the post-flip store still contains everything the pre-flip store contained |
| `mv-postflip-checks.sh` | 131 | the checks that belong to the flip rather than to a checklist beside it |
| `mv-store-count.py` | 134 | one named, re-runnable count of the member store |
| `mv-verify-tree.sh` | 186 | verifies a release tree against the `MANIFEST.sha256` inside its tarball |
| `mv-ownership-guard.py` | 226 | asserts a flip left ownership and modes as the app user needs them |
| `mv-postflip-pages.py` | 361 | asserts the first response of every prerendered route |

Cost: copy the file, add a `--selftest` where it has none, and wire it into a gate that can run
without a box. `mv-release-drift.sh` and `mv-verify-tree.sh` are the two that pay for themselves
first, because both answer "is this tree what we think it is" and that is the question a rebuild
asks. `mv-postflip-pages.py` needs a served build, so it is the most expensive of the ten.

## Tier 2 - monitoring. Box paths, but nothing on the box changes when they run

| script | lines | what it does |
| --- | --- | --- |
| `mv-build-capped.sh` | 10 | runs a build inside `mvbuild.slice` so it cannot starve the live site |
| `mv-unit-alert-pending.sh` | 34 | lists recorded unit failures nobody has acknowledged; exit 1 when there are any |
| `mv-unit-alert.sh` | 57 | records a failed systemd unit where it survives journal rotation |
| `mv-backup-watchdog.sh` | 84 | proves the scheduled backup happened, rather than that the timer is configured |

Cost: same as tier 1, plus they need their report directory to exist. The watchdog is the one with a
known defect behind it: its closed-pipe failure is live and intermittent (2 in 31 runs on 22-23 Dec),
patched and not yet installed.

## Tier 3 - they change the live box. A guarded install and a rehearsal each

| script | lines | what it does |
| --- | --- | --- |
| `mv-flip-guard.sh` | 31 | refuses to act while a flip is in progress |
| `privsep-move.sh` | 38 | moves pm2 apps from the `ubuntu` user to the `manavivaha` service user, with rollback |
| `mv-flip-abort.sh` | ~~42~~ **156** | aborts a holding flip: Caddy back on the old colour, stop the new colour. **IMPORTED 2026-12-25** as `deploy/host/mv-flip-abort.sh`, with `deploy/host/test-mv-flip-abort.sh` run by ci.yml. The imported copy also fixes two defects the box's 42-line version has: a failed Caddy reload no longer falls through to stopping the new colour, and the public build id is compared against the old release before anything is deleted. The box still runs the 42-line copy until a pre-flip install |
| `mv-backswap.sh` | 61 | same-port backend swap |
| `mv-flip-finish.sh` | 67 | finishes a holding flip once the external gates pass |
| `mv-release-retention.sh` | 81 | keeps the newest release directories, reclaims the rest |
| `mv-flip-front.sh` | 93 | front-only blue/green flip |
| `mv-eco.py` | 108 | writes the two pm2 ecosystem files for a blue/green colour |

Cost: these are the ones where a wrong merge is an outage rather than a red gate. Each needs the
same shape the backup and restore scripts got: import the file, add a refusal self-test, and record
the install as its own step with a rollback. `mv-flip.sh` itself is the exception - it is in the repo
and it is a generation behind; see below.

## Tier 4 - rehearsal harnesses

| script | lines | what it does |
| --- | --- | --- |
| `mv-stub-server.py` | 22 | few-MB stand-in for the front or backend, for the serial rehearsal |
| `mv-pm2-stub.sh` | 32 | stand-in for `mv-pm2.sh`, used only by the serial rehearsal |
| `mv-drill-eco.py` | 164 | builds a pm2 ecosystem for the restore-drill backend from the live app's config |
| `mv-rollback-test.sh` | 481 | executes the flip's rollback paths for real, without touching live |

Cost: they only matter if the flip paths are being rehearsed, so they come after tier 3.

## Tier 5 - historical, and probably not worth importing

`mv-flip-11ce78e5.sh` and `mv-flip-c6f1315c.sh` (156 lines each) are pins to specific old colours on
specific dates. They belong in the archive history, not in the repo. Recommend leaving them out and
saying so in the runbook.

## The one that is not on this list and should be

`mv-flip.sh`, which was the worst of them and is now closed. The repo held 122 lines against the
box's 992; the flip-parity merge brought the box's copy in at 1104 lines together with every file it
calls, and `deploy/host/test_deploy_parity.sh` compares fourteen pairs so the next drift is caught by
a run instead of by reading both files. It still cannot run in a merge gate (the box copies are only
on the box, or in an archive), which is why it is a box-side step in `frontend/scripts/gate-parity.json`
and nothing in CI runs it.

Re-measured 2026-12-24: the repo's copy is 1,104 lines (`sha256 10f15203...`) and the box's is
1,115, so the parity merge's copy has drifted again, in the box's favour, by eleven lines. The
same date, `deploy/oci/mv-backup.sh` is 759 lines and byte-identical to the box's copy
(`fba72fa611231147...`), so it is not one of the missing scripts; but
`deploy/oci/mana-vivaha-backup.service` runs `/opt/mana-vivaha/scripts/backup-volume.sh` on a
15-minute timer rather than `mv-backup.sh`, so the repo's provisioning and the box's timer are
two different programs for one job. The count above (20 of 28 with no repo file) still holds when
re-run against `7059c995`.

## 2026-12-26 - twenty-one imported, eight divergences recorded, counted by hash rather than by name

Re-measured from the live box (`/home/ubuntu/bin`, 77 files) against `origin/main` by CONTENT hash,
because a renamed copy is still a copy and a same-named file with different bytes is the worse case.
Result: 18 of the 77 had content that already existed somewhere in the repo, 21 had no counterpart at
any path and are now imported here with a manifest and a test, and 8 have the same NAME as a repo file
with different bytes and are recorded below rather than imported.

The 21 imported, with their hashes in `BOX-SCRIPTS.sha256` and `test-box-scripts-present.sh` failing on
any of them missing, changed or non-executable:

  mv-backswap.sh          mv-flip-front.sh        mv-offbox-stamp-check.sh   mv-snapshot.sh
  mv-backup-watchdog.sh   mv-flip-guard.sh        mv-ownership-guard.py      mv-stub-server.py
  mv-build-capped.sh      mv-load-curve.py        mv-pm2-stub.sh             mv-ttfb-sample.sh
  mv-cpu-split.py         mv-load-gate.sh         mv-release-retention.sh    mv-unit-alert-pending.sh
  mv-drill-eco.py         mv-offbox-freshness.sh  mv-rollback-test.sh        privsep-move.sh
  mv-eco.py

Of those, the ones a fresh host needs before it can start and flip, as opposed to conveniences:
`mv-eco.py` (writes the eco that the port guard and the flip both read - without it a new host cannot
pass its own port guard), `mv-backswap.sh` and `mv-flip-guard.sh` (the rollback's companions),
`mv-unit-alert-pending.sh` (the consumer side of the alerting: a record nobody reads is the same as no
record), and `mv-offbox-freshness.sh` with `mv-offbox-stamp-check.sh` (the last mile of the backup
chain). `mv-load-curve.py`, `mv-load-gate.sh`, `mv-rollback-test.sh`, `mv-drill-eco.py`, `mv-pm2-stub.sh`
and `mv-stub-server.py` are the rehearsal harnesses - they decide whether a rollback is TRUSTED, not
whether the host can come up, and `mv-release-retention.sh`, `mv-snapshot.sh`, `mv-build-capped.sh`,
`mv-cpu-split.py`, `mv-ttfb-sample.sh`, `mv-flip-front.sh` and `privsep-move.sh` are conveniences or
one-time operations.

The 8 divergences, with the date each side was last written. Five of them are the repo AHEAD, which
means the box is running an older script than the one that was reviewed:

| script | repo last changed | box mtime | which is newer |
| --- | --- | --- | --- |
| `mv-flip-abort.sh` | 2026-12-25 23:06 (the abort that must not lie) | 2026-12-20 06:51 | repo, by five days |
| `mv-backup.sh` | 2026-12-26 09:34 (#882, stage the whole state dir) | 2026-12-22 12:41 | repo |
| `mv-restore.sh` | 2026-12-26 09:34 (#882) | 2026-12-22 12:52 | repo |
| `mv-capture-process-env.sh` | 2026-12-25 20:24 | 2026-12-25 11:20 | repo |
| `test_deploy_parity.sh` | 2026-12-26 08:05 (#877) | 2026-12-25 21:20 | repo |
| `mv-plaintext-sweep.sh` | 2026-12-20 23:49 | 2026-12-21 01:44 | box |
| `mv-caddy-install.sh` | 2026-12-20 23:49 | 2026-12-21 06:18 | box |
| `mv-preflight-flip.sh` | 2026-12-20 23:49 | 2026-12-23 07:04 | box |

THE FIRST ROW IS THE ONE THAT MATTERS. `mv-flip-abort.sh` is the only rollback this box has, and the
copy on the box predates the reviewed one by five days. The three where the box is ahead are the sweep
reconciliation's set, where the box copy is the base and the repo's is the older edit.

Nothing here was imported from the divergent eight. Importing one side of a divergence silently is how
the wrong copy becomes the record, and which side wins is a decision per file, not a rule.
