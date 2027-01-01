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
asks. `mv-postflip-pages.py` needs a served build, so it is the most expensive of the ten, and it
needs `mv-postflip-pages-baseline.json` installed beside it in the same directory: the script
resolves the baseline from its own path, and a missing baseline fails the pass rather than
passing it.

## Tier 2 - monitoring. Box paths, but nothing on the box changes when they run

| script | lines | what it does |
| --- | --- | --- |
| `mv-build-capped.sh` | 10 | runs a build inside `mvbuild.slice` so it cannot starve the live site |
| `mv-unit-alert-pending.sh` | 70 | lists recorded unit failures nobody has acknowledged; exit 1 when there are any, exit 3 when the queue could not be read. **Changed on the box 2027-01-01** - see the section at the end of this file |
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

## Changed on the box 2027-01-01: `mv-unit-alert-pending.sh`, a failed read is no longer an empty queue

This one is a change to a box-only script rather than an import, and it belongs here for the same
reason: the archives carry it, the repository does not.

**What was wrong.** With no alert index present the script printed `no alerts recorded` and exited
0. A reader on the other side cannot tell that from a queue with nothing in it, and the whole
point of the reading contract agreed with the backup lane on 2027-01-01 is that a failed read must
never look like a clean one.

**What it does now.** Absent index, unreadable index, or a read that fails part-way: nothing on
stdout, one line on stderr naming the cause, exit 3. Exit codes are 0 nothing pending, 1 pending,
3 the queue could not be read. The reading contract is in the script's own header. The `--ack`
path, the row format and the state directory are untouched.

**Hashes.**
- before: `002efd118e2ae3743d4239de9615d422bc15683f8fd52ec8945d3b07b0dbd354`
- after: `5600c2425d74c4cc5882ccc6bcc1b7d8c3c4c8b8ddc8f222d65bbde91114bcb0`

**Backup on the box:** `/home/ubuntu/bin/mv-unit-alert-pending.sh.bak-20270101T052200Z-002efd11`
(mode 755), so a revert is a copy and not a reconstruction:
`sudo install -m 755 -o root -g root /home/ubuntu/bin/mv-unit-alert-pending.sh.bak-20270101T052200Z-002efd11 /home/ubuntu/bin/mv-unit-alert-pending.sh`

**Demonstrated on the box, same box, same commands.** Before, `ALERT_DIR=/tmp/mv-no-such-alerts-dir`
gave rc=0 and `no alerts recorded`. After, the same command gives rc=3, empty stdout, and
`READ FAILED: no alert index at ... (the queue is unread, not empty)` on stderr. The real index
still gives rc=0 and `no unacknowledged unit failures`, and a scratch index with two synthetic
rows gives rc=1, two rows, and `PENDING: 2 unacknowledged unit failure(s)`.

**Who asked:** main, 2027-01-01 10:50 IST, carried from the backup lane's reading contract of
10:49 IST. The box's own copy of this record is `/home/ubuntu/bin/CHANGES-BOX-ONLY.md`.
