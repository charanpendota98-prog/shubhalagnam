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
| `mv-backup-watchdog.sh` | 508 | proves the archive was made, that what was made has left the machine, and that the alert record has been read - **now in this repo, see below** |

Cost: same as tier 1, plus they need their report directory to exist. The watchdog is the one with a
known defect behind it: its closed-pipe failure was live and intermittent (2 in 31 runs on 22-23 Dec),
patched and installed 2026-12-22.

### Closed 2026-12-25: `mv-backup-watchdog.sh`

The watchdog was box-only, which meant nobody could say which bytes were installed without logging into
the box - and it had already been rebuilt in place twice. It is now in this repo:

    deploy/host/mv-backup-watchdog.sh                      the script, installs to /home/ubuntu/bin/
    deploy/host/mv-backup-watchdog.installed-ce7b8ef5.sh   the bytes installed before this change,
                                                           verbatim: the rollback, and the red side
                                                           of the tests
    deploy/host/test_mv-backup-watchdog.sh                 44 fixture checks, red then green

The rollback file is the box's own copy, extracted from `data-20261225T041514Z.tar.gz.enc` (`host/bin`),
sha256 `ce7b8ef591015153a23d83934dacc24551ee7111cad7115dff63cf52bf08cf6b`, 220 lines. It is not a
candidate that was never installed: a rollback to one of those is not a rollback.

What the new version changes, and nothing in the installed copy was taken away: the carry limit
150 -> 90 minutes (archives are hourly, so the old limit tolerated two missed carries before speaking);
the box's archives compared to the carried set by name, so an archive behind a fresh stamp is still
found; the archive-age limit 405 -> 150 minutes, which was six missed hourly archives; a catch-up line
that reports the gap it closed; and the epoch rule below.

The carry log the comparison reads is written by the carrier, not by this script: a header
`# epoch <utc> <archive-name>` written once and never rewritten, then one `<utc> <archive-name>` line per
carried archive, appended. Anything created at or before the epoch is UNKNOWN - not counted as behind
and not counted as carried - because the log is not backfilled and the box keeps about 96 archives. The
health file carries `carried_set_epoch` beside `carried_set_source`, so a zero cannot be read as
"everything since the beginning is carried". Without a log the check falls back to the stamp, says so in
`carried_set_source`, and `backlog_scope` states what that comparison can and cannot see. With no stamp
at all the backlog fields say `not_run` rather than a clean zero.

## Tier 3 - they change the live box. A guarded install and a rehearsal each

| script | lines | what it does |
| --- | --- | --- |
| `mv-flip-guard.sh` | 31 | refuses to act while a flip is in progress |
| `privsep-move.sh` | 38 | moves pm2 apps from the `ubuntu` user to the `manavivaha` service user, with rollback |
| `mv-flip-abort.sh` | 42 | aborts a holding flip: Caddy back on the old colour, stop the new colour |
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
