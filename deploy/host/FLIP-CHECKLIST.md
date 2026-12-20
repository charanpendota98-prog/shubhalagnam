# Flip day: the checklist

Read `FLIP-RUNBOOK.md` first for why each step exists. This file is the order, the commands, and
the evidence to keep. It assumes the box conventions: apps run as user `manavivaha`, pm2 is only
ever called through `/home/ubuntu/bin/mv-pm2.sh`, and every listener is on `127.0.0.1`.

Fill in the four values before starting, and do not start with minutes left in a run.

    NEW_SHA=<full 40-char commit sha>
    NEW_S8=<first 8 characters>
    EXPECT_BUILD=<the BUILD_ID inside the published artefact - read it, do not type it>
    PREV_BUILD=<the buildId the live site reports right now>

## 0. Facts before anything

    curl -s "https://manavivaha.in/healthz?cb=$(date +%s)"        # PREV_BUILD, live release
    cat /tmp/relx/release-1/BUILD_ID                                # EXPECT_BUILD
    ss -ltn | grep -E ':(30[0-9][0-9]|80[0-9][0-9])\b'              # the two new ports are free
    sudo -u manavivaha pm2 list                                     # what is running, and as whom

Record: live release, live buildId, the free ports, and the pm2 names of the old colour.

## 1. Trees and ecos

- Backend tree from the release commit (the artefact carries only the front):
  `git archive`/tarball of `$NEW_SHA`, extract `backend/`, plus `run-api.sh` and `run-api.env`
  with `PORT` = the new backend port, `RELEASE_ID` = `$NEW_SHA`, `MANA_VIVAHA_RELEASE_DIR` = the
  new tree, `PREVIEW_DIR` = a path the backend owns, and `APP_ENV=production`.
- Front tree: the unpacked artefact, `BUILD_ID` verified against `$EXPECT_BUILD`.
- Four ecos: new front, new back, and the rollback pair for the old colour on its own ports.
  The new front's eco **must** carry `HOSTNAME=127.0.0.1` and `BACKEND_URL=http://127.0.0.1:<new backend port>`.
- `chown manavivaha:manavivaha` and `chmod 640` on all four, **before** any preflight runs.

## 2. Gates before the flip

    python3 og-endpoints.py https://manavivaha.in          # og guard BEFORE
    sudo bash /home/ubuntu/bin/mv-preflight-flip.sh static <newF> <newB> <newFport> <newBport> <oldF> <oldB>

Both must pass. Record the og line verbatim.

## 3. The window - the order is the whole point

The old colour flushes its in-memory copy of the store on shutdown. Applying the backfill and
then stopping the old colour undoes the backfill. So:

1. **Stop the old colour first** (if the plan allows it), or apply the backfill only after it is
   gone. Never apply, then stop.
2. Apply the backfill:
   `sudo python3 /home/ubuntu/backups/backfill-20261220/backfill_20.py --apply`
   Record `sha_before` and `sha_after`, and the file's mtime.
3. **Restart the backend that will serve it**, so it loads the file, and record the restart time.
4. `--verify-live`. Keep its own line - `backend pid N started Xs after the store was written` -
   because that is the ordering as evidence rather than as assurance. It also closes the window
   in which a sign-in could persist the store between the write and the restart.

## 4. The flip, held

    sudo MV_HOLD_OLD=1 bash /home/ubuntu/bin/mv-flip.sh \
      $NEW_S8 <newF> <newB> <rbF> <rbB> $NEW_SHA $PREV_BUILD <oldF> <oldB> <newFport> <newBport> <oldFport> <oldBport>

It runs the static preflight, starts the new backend, starts the new front, waits for the front,
waits for the backend's own port, runs the post-start preflight (including the loopback check on
both new ports), exercises a backend-reading route twice, backs up the Caddyfile, validates and
reloads Caddy, proves the public buildId and the public `/api/health`, then **stops** with result
`held_awaiting_gates` and the old colour still running. The Caddy backup path is written to
`/home/ubuntu/flip-caddy-backup-<sha>.path`.

If it returns anything other than `held_awaiting_gates`, stop and read
`/home/ubuntu/flip-<sha>.log`. A `did_not_flip` leaves the old colour serving and Caddy untouched.

## 5. Gates after the flip, before anything is stopped

    python3 og-endpoints.py https://manavivaha.in          # og guard AFTER
    CHROME_BIN=/usr/bin/google-chrome CONC=6 WIDTHS=390,1440 node /tmp/verif/pinfast.js

Pin-to-pin is 92 URLs at both widths and must be a **complete** run at each. Run one width at a
time if the harness would otherwise be killed by a timeout - a truncated run is incomplete, not a
pass. Keep `/tmp/verif/evidence/pin-390.json` and `pin-1440.json`.

## 6. Finish or abort

Both gates green:

    sudo bash /home/ubuntu/bin/mv-flip-finish.sh $NEW_S8 <oldF> <oldB> $EXPECT_BUILD

It refuses unless the public buildId still equals `$EXPECT_BUILD`, then stops the old colour.
Record the time it stopped.

Either gate red:

    sudo bash /home/ubuntu/bin/mv-flip-abort.sh $NEW_S8 <newF> <newB>

It restores Caddy from the recorded backup, stops the new colour, and leaves the old one running.
It refuses if no backup was recorded for that sha.

## 7. The report

Separate facts, each with the instrument that produced it:

- **merged**: sha, PR, the gate run that went green.
- **live**: release and buildId, read from `https://manavivaha.in/healthz` after the old colour
  stopped - not before.
- **verified**: the gate lines (og before and after, pin 390 and 1440 with counts, post-start
  preflight), the backfill's `--verify-live` line with both timestamps, and the time the old
  colour stopped.

If a gate failed: which one, the exact line, and that the site is still on the previous buildId
with the old colour running - read from healthz, not assumed.

## 7b. Known state on the box, so it is not a surprise at 2am

- **node is 20.20.2 and the app requires >=22.12.0.** That is fine exactly as long as nothing
  builds here: releases are shipped from a CI artefact, and `build-release.sh` no longer runs
  `npm ci` or `npm run build` at all. It prints a warning on every run saying so. If a build
  path ever comes back into that script, the node assertion becomes fatal in the same commit
  that brings the path back - a build here would produce a release on an unsupported toolchain.
- **`MANIFEST.sha256` in artefacts published before 2026-12-20 lists itself** (the shell created
  the file before `find` ran, so it recorded the hash of an empty file). `sha256sum -c` fails on
  that one line in those artefacts and it is not corruption. `build-release.sh` excludes that
  line and says how many entries it verified; new artefacts are generated without it.
- **The pm2 logs rotate weekly** by `mv-log-rotate.timer` (copy-then-truncate, one previous
  generation, `/home/manavivaha/.pm2/logs` only). Stopped-release logs are kept deliberately.
- **`--no-access-log` is on the backend launcher** until the access-log patch ships; see 8.

## 8. Paired changes that must land together

- The access-log patch (`request_privacy.py`, the `record.args` fix) and removing
  `--no-access-log` from the backend launcher. If the patch is not in the release, the flag stays.
  A flip report that shows the patch live with the flag still on is a defect in the flip.
- Any new eco carries `HOSTNAME=127.0.0.1`; the post-start loopback check is what catches it if not.
