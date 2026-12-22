# Rebuilding the box after a total loss

This is the runbook for the machine that actually runs Manavivaha: pm2, a shared virtualenv
under `/home/ubuntu`, and the data under `/home/ubuntu/manavivaha-data`. It assumes the old box
is gone: no release tree, no env file, no venv, no store, no Caddy config. Everything below is
either an artefact you can download or something this document tells you to create.

Measured end to end on 2026-12-22 against release `dd05420d`: **10 minutes 17 seconds** from an
empty directory to a site with a working member session, on the live box, using only the public
release asset, the encrypted archive in Drive, the repository and the backup key.

The same steps on a bare Ubuntu 22.04 rootfs the same day, with the packages from section 0
already installed, took **about five minutes**: restore under a minute, venv under three, backend
to `/api/health` in 25 seconds, front to its first 200 in about 12. Almost all of the difference
is the network: the live box pulled 376MB of wheels over minutes, this machine in seconds. Two
minutes of the ten is the work; the rest is download.

A second bare run that day, on a machine with the packages and wheels already cached, measured
**about 2 minutes 3 seconds** across its steps - pip's 60 packages in 10.2 seconds, the Next build
at 49.2 seconds as its largest single step. Those figures come from that run's own report rather
than from a stopwatch in this document, and the spread between the three totals is cache and
network, not work. Plan for ten minutes and be pleased with two.

## BEFORE YOU START: how old is the newest backup?

**A rebuild restores to the age of the newest archive that is off the box.** Check it first and
write the answer down, because everything the site had after that moment is gone and the person
who owns the product needs that number before you start, not after.

1. Open the owner's Google Drive (the account the courier uploads to) and find the encrypted
   archives. On 2026-12-22 they sat in the Drive root of `charan.pendota98@gmail.com`, not in a
   subfolder: the folder named `Manavivaha Backups` existed and was empty. The backup-key item is
   in the vault, named `Manavivaha backup encryption key (openssl AES-256, do not delete)`.
2. Take the newest filename of the form `data-YYYYMMDDTHHMMSSZ.tar.gz.enc`. The stamp inside the
   name is UTC and is the moment the snapshot was taken.
3. Subtract it from now. That difference is the data you are about to lose.

On 2026-12-22 06:33Z the newest archive was `data-20261221T121820Z`, which was **18 hours 15
minutes old**. Archives are made hourly on the box and uploaded only when the courier is
allowed to run, so a gap of this size is normal and is the number that matters to the owner.
Say it out loud before you rebuild anything.

### The one file in that folder you must not use

**Take only a file whose name ends `.tar.gz.enc` and that has a matching `.sha256` beside it.
Nothing else in that folder is a backup you may restore, whatever its name says.**

A plain `.tar.gz` sits there too. One is on record: `manavivaha-full-private-20261119T141208Z.tar.gz`,
1,136,887 bytes, created 19 November 2026, and it opens with no key at all. It holds member
records including password hashes, media, and an environment file whose credentials are still
live on the box. Restoring it would bring back unencrypted member data and live secrets into a
machine you are rebuilding under pressure, and nothing about the result would announce that it
was wrong. That is worse than restoring nothing.

Do not delete it and do not move it. It is the owner's decision, not yours. If you cannot find a
`.tar.gz.enc` with a sidecar, stop and ask; do not fall back to the file that opens without a key.

## The shape you are rebuilding

```
/home/ubuntu/manavivaha-front-<sha8>/   built front: server.js, .next, node_modules, public, BUILD_ID
/home/ubuntu/manavivaha-back-<sha8>/    backend source, plus run-api.sh and run-api.env (mode 600)
/home/ubuntu/manavivaha-data/           state/ media/ backups/ stores/ posters/
/home/ubuntu/venvs/mv-py311-<date>/      the shared venv every backend runs from
/home/ubuntu/bin/                       the deploy and backup scripts, if this box had them; not needed to rebuild
```

The venv path is `/home/ubuntu/venvs/`, not `/home/ubuntu/releases/`. This document said
`releases/manavivaha-venv-py311-*` until 2026-12-22, and the live box's own `run-api.sh` execs
`/home/ubuntu/venvs/mv-py311-20261221/bin/python`. If you are looking for the old venv to copy,
it is not there, and you should not copy it anyway: section 4 makes a new one.

The front and the API listen on loopback only; Caddy is the only thing on a public interface.
Check the live pair before you start, because the numbers change per release:
`ss -ltnH | grep -E ':(30[0-9][0-9]|80[0-9][0-9]) '`.

## 0. What the machine needs before anything else

A bare Ubuntu 22.04 has none of this. Measured on 2026-12-22 from an empty rootfs:

```sh
apt-get update && apt-get install -y curl git ca-certificates openssl python3 ffmpeg \
  software-properties-common
add-apt-repository -y ppa:deadsnakes/ppa && apt-get update
apt-get install -y python3.11 python3.11-venv          # not in 22.04 without the PPA
curl -fsSL https://nodejs.org/dist/v22.24.0/node-v22.24.0-linux-x64.tar.gz \
  | tar -xz -C /opt
ln -sf /opt/node-v22.24.0-linux-x64/bin/node /usr/local/bin/node
# caddy v2.11.4: the static binary from the caddy GitHub release
curl -fsSL -o /tmp/caddy.tar.gz \
  https://github.com/caddyserver/caddy/releases/download/v2.11.4/caddy_2.11.4_linux_amd64.tar.gz
tar -xzf /tmp/caddy.tar.gz -C /usr/local/bin caddy && caddy version
# pm2, because section 7 leaves two processes that must survive your ssh session
npm install -g pm2 && pm2 --version
```

**`ca-certificates` is the one that bites.** Without it every https step below fails with a
certificate error that reads like a network problem, and you will spend the next hour on DNS.
Install it first. `python3.11` is not in 22.04 at all, so the venv step in section 4 needs the
PPA above, and the PPA needs `add-apt-repository`, which is in `software-properties-common` and
not in a base image; node is needed for the front, caddy for the proxy, and ffmpeg for voice
notes at runtime, not for the restore: `backend/voice_media.py` probes for both `ffmpeg` and
`ffprobe`, and the Ubuntu package provides both.

**`openssl` and `python3` are for the restore, not the app.** `ops/restore/mv-restore.sh` calls
`openssl` seven times and `python3` once to check the extracted content. Neither is in a base
image, and installing `python3.11` does not provide the name `python3`. Miss them and the restore
dies at the first decrypt with `openssl: command not found`, or later with `python3: not found`,
which reads like a broken archive rather than a missing package.

What a base image does have, checked against `ubuntu-base-22.04.5-base-amd64.tar.gz`
(sha256 `242cd8898b33ea806ef5f13b1076ed7c76f9f989d18384452f7166692438ff1a`): `bash`, `tar`,
`sha256sum`, `awk`, `sed`, `grep`, `mktemp`, `dpkg` and `apt-get`. It has no `curl`, no `git`, no
`openssl`, no `python3`, no certificate bundle, no `add-apt-repository`, no `node`, no `caddy`,
no `ffmpeg`, no `xz` and no init. The `xz` matters: the node tarball also ships as `.tar.xz`, and
`tar -xJ` on a base image fails with `xz: Cannot exec: No such file or directory`, so the line
above takes the `.tar.gz` instead. A cloud image differs: it carries `python3` and `openssl` for
cloud-init and does carry a certificate bundle. Check rather than assume, with `command -v` for
each.

## 1. Choose a durable root, never /tmp

The backend refuses to start on ephemeral storage, correctly:

```
RuntimeError: Production persistence cannot use the container root or ephemeral /tmp
```

Use `/home/<user>/...`. A rebuild done under `/tmp` cannot start, and the refusal used to name
the rule without naming the fix; it now names the fix.

```sh
R=/home/ubuntu/rebuild-$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p "$R" && cd "$R"
umask 077
```

## 2. The release artefact, and the repository the restore script lives in

**The release tarball does not contain `ops/`.** It holds `backend/`, `public/`, `node_modules/`,
`server.js`, `package.json`, `BUILD_ID`, `BUILD_SHA`, `BUILT_AT` and `MANIFEST.sha256`, and
nothing else. The restore script is in the repository, which is the only reason `git` is in
section 0. Clone it before you need it, and run the restore from its root:

```sh
git clone --depth 1 https://github.com/charanpendota98-prog/shubhalagnam.git repo
ls repo/ops/restore/mv-restore.sh          # if this is missing, stop: the runbook is out of date
```

Release assets on this repository are **public**. Download them anonymously:

```sh
SHA=<full 40-character sha>          # the release you are rebuilding
S8=${SHA:0:8}
BASE="https://github.com/charanpendota98-prog/shubhalagnam/releases/download/artifact-$S8"
curl -fsSL -o "release-$SHA.tar.gz"        "$BASE/release-$SHA.tar.gz"
curl -fsSL -o "release-$SHA.tar.gz.sha256" "$BASE/release-$SHA.tar.gz.sha256"
sha256sum -c "release-$SHA.tar.gz.sha256"
tar -xzf "release-$SHA.tar.gz"
cat "release-$S8/BUILD_ID"           # must be the build id you expect
```

`deploy/build/build-release.sh` also downloads this asset, and it now tries the anonymous
download before it looks for `GH_TOKEN` in `/home/ubuntu/deploy.env`. On a new box that file does
not exist, and the old script stopped there even though the download would have worked. Do not
run that script on the box you are rebuilding: it builds a release, and you are trying to
restore one.

If a release has no asset, the artefact does not exist and you cannot rebuild from it. Do not
improvise a build on this box: a front build needs about 750MB that does not fit beside the
live site (2026-12-19: load 13.05, swap 2,412MB, `/en/pricing` served "no plans" for 20s).

## 3. Restore the data

**If this box is already serving, stop the backend before you restore and start it again after.**
The backend keeps the store in memory and writes that memory back on shutdown, unconditionally, so
a restore into a data root that a live backend is holding is undone by that backend's own exit
seconds later: the files are right, then they are not, and nothing logs an error. Stop it, restore,
then start it. `ops/restore/test-restore-ordering.sh` proves the difference and fails if the order
is put back the wrong way.

On a cold box nothing is running and this costs you nothing. It matters on a second restore, on a
box you are rebuilding over a deployment that is still up, or any time you restore without
following section 7 from the beginning.

```sh
# the key comes from the vault item named above, written to a mode-0600 file, never typed
./ops/restore/mv-restore.sh \
  --archive "$R/data-<stamp>.tar.gz.enc" \
  --key     "$R/backup-key" \
  --dest    "$R/restored"
```

The script is in the repository, not in the release, so run it from the repository root, or call
`repo/ops/restore/mv-restore.sh` by its path from `$R`. Run from `$R` with the relative path
above and it fails with `./ops/restore/mv-restore.sh: No such file or directory`, which reads
like a broken runbook rather than a missing clone.

**There are two copies of this script in the repository and they are not the same.**
`ops/restore/mv-restore.sh` carries the destination guard and the per-collection count
assertions; `deploy/host/mv-restore.sh` is an older, shorter copy without them. Check the one you
are about to run rather than trusting the path:

```sh
grep -c "already exist" repo/ops/restore/mv-restore.sh    # must be more than 0
grep -c "count\."       repo/ops/restore/mv-restore.sh    # must be more than 2
```

A copy that fails either check will happily overwrite a destination that already exists, and
will pass a restore that dropped payment or interest rows. Neither failure announces itself.

**Check the copy inside the archive by its sha256, not by its date.** An archive carries the
scripts as they were when it was written, so an archive made before the restore swap on
2026-12-22 carries the old 131-line script in `host/bin/`. The guarded copy is 185 lines and its
sha256 is:

```
e2405d31d99cfeaf09fa77ee87fd93076ffb436ae336b927061820b669020395
```

```sh
sha256sum restored/host/bin/mv-restore.sh
```

If it differs, replace it with the repository's `ops/restore/mv-restore.sh` before you run
anything:

```sh
cp repo/ops/restore/mv-restore.sh restored/host/bin/mv-restore.sh
sha256sum restored/host/bin/mv-restore.sh        # must print e2405d31...
```

The weak copy is `cab6f3671a34f28d9a28d7cbd6df7886577c26655330e63ecff48a55d06d63d2`, 131 lines, and
what makes it worth a sha check rather than a shrug is its failure path: on a real assertion
failure, with a destination that already held a file, it exited 70 and deleted that file.
Demonstrated on a fixture on 2026-12-22, not inferred. A date is a proxy for the thing you care
about and asks the reader to trust that the archive was made after the swap; the sha is the fact.

Success looks like this, in shape:

```
ok: sidecar verified before decrypt
  members: restored <N>, manifest <N>
  media_files: restored <N>, manifest <N>
  media_bytes: restored <N>, manifest <N>
  photos: <N>
  store files: <N>
RESTORE PASSED
```

The numbers belong to the archive, not to this document. On 2026-12-22 the archive carried 21
members, 43 media files, 6,728,114 bytes, 21 photos and 12 store files; the archive the deploy lane
proved later that day carried 147 members. **What has to match is each `restored` against its own
`manifest` on the same line, and the manifest against the archive that was passed in.** A total
that differs from the figures above is not a failure. A line reading `restored 0, manifest 0` is:
the manifest declared nothing, and the archive is not the one you think it is.

The restored tree is `restored/data/{state,media,stores,posters}` plus `restored/env/`, which
matters in the next two steps.

## 3a. The operating machinery is in the archive, and nothing else installs it

Recent archives carry `host/` beside `data/` and `env/`: `host/bin/` (backup, courier, deploy,
flip), `host/localbin/` (scripts the units call at `/usr/local/bin`), `host/systemd/` (units and
drop-ins). The restore extracts the archive whole, so `host/` lands in `restored/host/` and sits
there. The hourly archive that makes this rebuild possible is one of those scripts: a box that
serves and takes no backups looks finished and is not.

This section was written untested, then run against an archive that carries `host/` by someone who
did not write it. It was wrong in seven places. All seven are below, as the commands that fix
them.

**The service user comes first, because the archive records it as a number.**

```sh
getent passwd manavivaha || useradd --system --uid 995 --create-home \
  --home-dir /home/manavivaha --shell /usr/bin/bash manavivaha
stat -c '%u %U' restored/data/state/data_db.json    # the archive's number; 995 on 2026-12-22
```

`tar` records ownership by uid, so a fresh image leaves the tree owned by the number `995`. If you
create the user with a different uid, the service user cannot open its own store and it reads as a
corrupt archive. If `995` is taken on your image, chown instead of recreating the user.

**Install, with nothing hidden.**

```sh
set -e
ls restored/host/bin | wc -l                      # 0 means the archive predates host/: stop and ask
install -d -m 755 /home/ubuntu/bin
install -m 755 restored/host/bin/* /home/ubuntu/bin/
install -m 755 restored/host/localbin/* /usr/local/bin/     # the units call these by full path
command -v /usr/local/bin/mv-log-rotate.sh || { echo "localbin not installed"; exit 1; }
install -m 644 restored/host/systemd/*.service restored/host/systemd/*.timer /etc/systemd/system/
for d in restored/host/systemd/*.d; do [ -d "$d" ] && cp -r "$d" /etc/systemd/system/; done
chown -R manavivaha:manavivaha restored/data
stat -c '%U:%G %n' restored/data/state/data_db.json restored/data/state/identity_phase2.sqlite3
```

No `2>/dev/null` on any line above: an `install` that fails silently leaves a unit that never
runs, and the section then exits 0 and tells you it worked.

**Ownership in the archive is mixed, and that is why a root rebuild can pass and prove nothing.**
On 2026-12-22 `data/state/identity_phase2.sqlite3` was `root:root 0600`, `data/state/data_db.json`
was `manavivaha:manavivaha 0600`, `env/run-api.env` was `manavivaha:manavivaha`, and
`host/bin/mv-backup.sh` was `root:root`. A rebuild run entirely as root serves pages and looks
green. The same tree read by the service user cannot open the root-owned identity store. Chown the
data tree to the service user, as above, before you judge the rebuild.

**Name the double-run pairs, and never enable both sides.**

```sh
for u in mv-backup mv-backup-watchdog mv-log-rotate mv-plaintext-sweep mv-release-retention; do
  echo "$u: $(ls /etc/systemd/system/$u.timer /etc/systemd/system/$u.service 2>/dev/null | wc -l) files"
done
```

Each of those five has a `.timer` that triggers a `.service`, and both were installed above.
Enable the timers, never the services: enabling both runs the job twice, once on schedule and once
at boot.

**`mv-plaintext-sweep` will alert on your own rebuild every hour.** Its excludes are
`/home/ubuntu/manavivaha-data`, `/home/ubuntu/releases` and `/tmp/testdeps`. Section 1 puts the
rebuild at `/home/ubuntu/rebuild-<stamp>/`, which is inside the sweep, and the restored tree holds
member records in the clear. It is read-only, so nothing is destroyed, but it exits 1, the unit has
`OnFailure`, and the box pages itself about the rebuild until the tree is deleted. Either add
`--exclude /home/ubuntu/rebuild-*` to that script, or leave that one timer disabled until the
restored tree is gone and delete it as the closeout says.

**Enable, and prove it took, on a box that has systemd.**

```sh
command -v systemctl || { echo "no systemd on this machine: nothing below can run"; exit 1; }
systemctl daemon-reload
for u in mv-backup mv-backup-watchdog mv-log-rotate mv-release-retention; do
  systemctl enable --now "$u.timer"
done
systemctl list-timers --all | grep -E "mv-" | head
journalctl -u mv-backup.service -n 20 --no-pager
```

Leave `mv-plaintext-sweep.timer` out of that loop until the rebuild tree is deleted.

**The pm2 unit encodes a box this document does not build.** `pm2-manavivaha.service` is
`User=manavivaha`, `Group=manavivaha`, `PM2_HOME=/home/manavivaha/.pm2`,
`ExecStart=pm2 resurrect`. Without the user step above it resurrects an empty process list for a
user that does not exist, out of a home directory that does not exist. Section 7's pm2 commands
must run as that user, with that `PM2_HOME`:

```sh
sudo -u manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 save
```

Read the units before you enable anything:

```sh
grep -hE "^(User|Group|ExecStart|Environment|WorkingDirectory)=" /etc/systemd/system/mv-*.service \
  /etc/systemd/system/pm2-manavivaha.service
```

Three things are wrong in most units copied from a dead box: they name the old paths and the old
release (`manavivaha-back-<old sha8>`), they name the venv from the old box which section 4 does
not recreate at that path, and they assume the data root is `/home/ubuntu/manavivaha-data` rather
than wherever you rebuilt. A unit that points at a directory this box does not have fails at its
first timer, quietly, in the journal.

## 4. The Python environment

Nothing else in this repository tells you this, and it is the longest step: about six minutes
and 376MB over a cold network, ten seconds from a warm wheel cache. That spread is the whole
difference between the ten-minute rebuild and the two-minute one.

```sh
python3.11 -m venv venv
./venv/bin/pip install -q --upgrade pip
./venv/bin/pip install -q -r release-$S8/backend/requirements.txt
```

**The archived env names a venv that does not exist on a new box** (`pm_exec_path`, e.g.
`/home/ubuntu/venvs/mv-py311-20261221/bin/python`). Copying that field makes the rebuild look
configured and fail. Use the venv you just made.

## 5. The backend environment is in the archive

`restored/env/run-api.env` holds 96 variables, including `ADMIN_KEY`, `RESEND_API_KEY` and
`TSAP_AUTH_SECRET`, so the secrets survive a dead box. It is a pm2 process dump, not a
hand-written file, so it also carries pm2 internals and paths from the release that was running
when the backup was taken.

The whole of `restored/env/` is `run-api.env`, `Caddyfile`, `pm2-jlist.json`, `dump.pm2`,
`run-api.sh` and `live-processes.txt`. **There is no `ecosystem-back-*.json` in the archive**, so
do not write an extractor that looks for one: `pm2-jlist.json` has no `apps` key, and a reader
that assumes one takes a wrong dict and writes a two-line file that looks like success. If you
do write an extractor, make it refuse: it must not write `run-api.env` unless `ADMIN_KEY` is in
what it read, and when it is missing it must say which file it parsed and which keys it found.
A backend started from a half-written env fails on `ADMIN_KEY` and points at the env file, not
at the extractor that emptied it.

```sh
cp restored/env/run-api.env run-api.env && chmod 600 run-api.env
```

Rewrite these for the new box, every one of them. In the 2026-12-22 rebuild, 37 lines pointed at
the old root:

- every value under `/home/ubuntu/manavivaha-data` → `$R/restored/data`
- `MANA_VIVAHA_RELEASE_DIR` → `$R/release-$S8/backend`
- `MANA_VIVAHA_STANDALONE_DIR` → `$R/release-$S8`
- leave the `pm_*` variables alone; nothing reads them when you start the app directly

Then check you got them all:

```sh
grep -c "manavivaha-data" run-api.env     # must be 0
```

## 6. The Caddy config is in the archive too

`restored/env/Caddyfile` is the config that was serving when the backup was taken. **It carries
the ports of the release that was running then, not the ones you are about to start.** In the
2026-12-22 archive that was `8036` for the backend and `3036` for the front, while the live box
was on `8029` and `3039`. Read the ports out of the file and change every one of them: the
`handle /api/*` block, the `/photos`, `/cards`, `/voice`, `/docs`, `/metrics` and `/openapi.json`
handlers, and the catch-all at the bottom. A sed against the ports you happen to remember
changes nothing at all.

```sh
mkdir -p /etc/caddy
cp restored/env/Caddyfile /etc/caddy/Caddyfile
# edit the ports in /etc/caddy/Caddyfile now, all of them, as above
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
```

**Nothing starts Caddy for you, and this section does not.** Validation is a syntax check on a
file. To serve, something has to run `caddy run --config /etc/caddy/Caddyfile` and keep running;
on a rebuilt box that is either the unit from the old box or a pm2 app, and section 7 says how
to leave processes running. A restorer who validates and stops here has a valid file and no
site.

`Valid configuration` means the syntax parses. It does not mean anything is listening on the
upstreams: on 2026-12-22 a config with every `/api` handler pointed at a dead port validated
cleanly, and would have served 502s to everyone.

Do not hand-write one from `Caddyfile.example`: the live config has separate handlers for
`/api/*`, `/photos`, `/cards`, `/voice`, `/docs`, `/metrics` and `/openapi.json` pointing at the
backend, and a catch-all to the front. Getting that wrong makes `/api/health` answer 500 from
the front while the backend is healthy.

## 7. Start it and prove it

```sh
cd "$R/release-$S8"
set -a; . "$R/run-api.env"; set +a
"$R/venv/bin/python" -m uvicorn backend.main:app \
  --app-dir "$R/release-$S8/backend" --host 127.0.0.1 --port 8401 --no-access-log
```

**The `cd` is load-bearing, not tidiness.** The release ships a flat `backend/` directory:
`main.py`, `ads.py` and the rest sit at its top, so `backend.main` only resolves when the working
directory is the release root, which is its parent. `--app-dir` on its own is not enough, and the
failure is `ModuleNotFoundError: No module named 'backend'`. The live box works because pm2's
`cwd` is the release directory, and nothing else in this repository says so. Run those four
lines as one block, starting from the `cd`.

A good boot prints `[REFERRAL] N users ki unique codes ready`, the `[QUEUE]` line, and
`Application startup complete`. Then:

```sh
PORT=3401 NODE_ENV=production HOSTNAME=127.0.0.1 node "$R/release-$S8/server.js"
```

**Those two commands run in the foreground and die with your ssh session.** Run them under pm2
(installed in section 0) if the box has to keep serving after you log out:

```sh
cd "$R/release-$S8" && pm2 start "$R/venv/bin/python" --name mv-back --interpreter none -- \
  -m uvicorn backend.main:app --app-dir "$R/release-$S8/backend" \
  --host 127.0.0.1 --port 8401 --no-access-log
cd "$R/release-$S8" && PORT=3401 NODE_ENV=production HOSTNAME=127.0.0.1 \
  pm2 start server.js --name mv-front
pm2 save
```

`--interpreter none` is not optional: without it pm2 runs the file with node, because a binary
with no extension looks like a script, and you get a node error about a syntax error in a file
that is not javascript. The live box does not use these lines at all: it starts the release's own
`run-api.sh`, which execs the same python and uvicorn. If that file exists in your release, start
it instead.

Run every pm2 command here as the service user and with its `PM2_HOME`, or the process you start
is invisible to `pm2-manavivaha.service` and to the resurrect that runs at boot:

```sh
sudo -u manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 list
sudo -u manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 save
```

Section 3a creates that user and explains why its uid has to be the archive's.

pm2 does not read `run-api.env` by itself: `set -a; . "$R/run-api.env"; set +a` in the shell you
start it from, or the backend boots without its secrets.

**pm2 survives a reboot only if its boot hook is installed AND the unit that hook belongs to has
actually run.** Those are two different things, and this document does the first one nowhere: section
0 installs pm2 and never runs `pm2 startup`, so a box built from it comes back with nothing running.

The live box shows why the second thing is the one to check. On 22 December it had
`/etc/systemd/system/pm2-manavivaha.service` installed and enabled, `WantedBy=multi-user.target`,
`ExecStart=pm2 resurrect`, `Restart=on-failure` - and `systemctl show pm2-manavivaha` answered
`ActiveState=inactive`, `MainPID=0`, a unit that had never run since it was installed. pm2 was
running as a plain background daemon instead, started by hand, not a child of systemd.

**That state is a trap, because `systemctl stop pm2-manavivaha` and `systemctl restart
pm2-manavivaha` both return success and do nothing.** systemd is acting on a unit that was never
started; the daemon holding the two apps is not its child and keeps serving. A restorer restarts the
supervisor, gets no error, and watches nothing happen - and the command that looks like it worked is
the one that cannot work yet.

Find out which state a box is in before you trust either answer:

```sh
systemctl is-enabled pm2-manavivaha
systemctl show -p ActiveState -p MainPID pm2-manavivaha
pm2 pid
```

`ActiveState=active` with a `MainPID` that matches `pm2 pid` means the unit owns the daemon and
`systemctl restart` is real. `ActiveState=inactive` with `MainPID=0` while `pm2 pid` still lists
processes means the hook exists and has never fired, and a reboot is the first thing that would test
it. Do not test it by rebooting a box you cannot console into: run `pm2 kill` and then
`systemctl start pm2-manavivaha`, which walks the unit's own `ExecStart`, the `pm2 resurrect` path a
reboot would take, with your ssh session still open. If the two apps come back, the unit is
live-owned from then on and `systemctl restart` becomes a real command.

**The front does not read `BACKEND_URL`, and this is the failure that looks like success.** The
Next standalone build bakes the API proxy into the build: `.next/routes-manifest.json` carries a
hard-coded upstream such as `http://127.0.0.1:8018/api`, and `server.js` reads only `PORT`,
`HOSTNAME`, `NODE_ENV`, `KEEP_ALIVE_TIMEOUT` and `__NEXT_PRIVATE_STANDALONE_CONFIG`. Start the
front with any backend address you like and it will ignore you.

What that looks like on a rebuilt box: every page renders 200, every `/api` call through the
front's port answers 500, and the front log holds one line,
`Error: connect ECONNREFUSED 127.0.0.1:8018`. Nothing on the page says anything is wrong. If you
see that, do not debug the backend: it is healthy.

Production never uses that baked proxy, because Caddy sends `/api/*` straight to the backend
(section 6). Prove login and search against the backend port directly, or through Caddy, and
never through the front's port.

Prove all five. A page that renders is not proof.

| check | command | expected |
| --- | --- | --- |
| front alive | `curl -s localhost:3401/healthz` | `buildId` equals the release |
| home page | `curl -s -o /dev/null -w '%{http_code}' localhost:3401/` | 200, about 200KB |
| front reaches the backend | `curl -s -o /dev/null -w '%{http_code}' localhost:3401/castes/kapu-bride` | 200, about 130KB |
| backend alive | `curl -s localhost:8401/api/health` | `"service":"manavivaha-api"` |
| member session | login with a member phone and password **on the backend port, not the front's** | `success:true` and `mv_member_session` set |

**`/api/health`'s `release` field is the environment's `RELEASE_ID`, not the tree that is
running.** `backend/main.py` takes `RELEASE_ID` from the environment when it is set, and the
archive's `run-api.env` carries the release that was live when the backup was taken. A host
rebuilt from that archive therefore answers with the old release id while running the new tree:
on 2026-12-22 a rebuild of `dd05420d` answered `"release":"1ea1d81f..."`, the archive's, and
`"version":"2.2-hardened"` either way. Use `/api/health` to prove the process is alive and
answering. Never use it to decide which code you are running: that comes from
`cat release-$S8/BUILD_ID` in the tree you extracted, and from the release id in the archive's
name. A restorer who asks `/api/health` which commit to check out gets the old environment's
claim with the document's blessing.

**You cannot log in as an existing member.** Passwords are PBKDF2 hashes and are not recoverable,
which is correct, but it means "log in and check" is not a check a restorer can perform. To prove
the session path, add a fixture member to the restored store **before the backend starts** (if it
is already running, stop it first: it holds the store in memory and rewrites it on shutdown), then
start it and log in as that member:

```sh
# stop the backend first: it holds the store in memory and flushes on shutdown
python3 - <<'PY'
import json, hashlib
p = "restored/data/state/data_db.json"
d = json.load(open(p))
salt, it = "00112233445566778899aabbccddeeff", 600000
h = hashlib.pbkdf2_hmac("sha256", b"ColdTest123!", bytes.fromhex(salt), it).hex()
d["users"].append({"tsap_id": "TSAP90001", "full_name": "Rebuild Test", "gender": "Male",
  "phone": "9000000123", "password_hash": "pbkdf2$%d$%s$%s" % (it, salt, h),
  "status": "active", "is_active": True, "is_approved": True, "caste": "Kapu",
  "education": "B.Tech", "job": "Engineer", "salary": "5L", "height": "5.4", "age": 29,
  "marital_status": "Never Married", "created_at": "2026-12-22T06:45:00",
  "dob": "1997-05-05", "district": "Hyderabad", "state": "Telangana"})
json.dump(d, open(p, "w"), ensure_ascii=False)
PY
```

Then `POST /api/auth/login-password` with that phone and `ColdTest123!`, and run one search with
the session (`GET /api/search`) to prove the database is being read, not just served.

## 8. The counts will look wrong and are not

`/api/stats` reports only approved profiles. On 2026-12-22 the archive held 21 members, of which
**2 were approved and 19 sat in the review queue**, so the public stats said `profiles_count: 2`
and a search returned 2 results. That is the real state of the data, not a failed restore, and it
stays true as the archive grows: the number to compare against is the store's member count in the
next command, never the public one.

Confirm the real count from the store itself, not from the public pages:

```sh
python3 -c "import json;d=json.load(open('restored/data/state/data_db.json'));print(len(d['users']),'members')"
```

and compare it with the `members:` line the restore printed.

## What this runbook has NOT proved

- **A bare kernel.** On 2026-12-22 the whole path was run again inside an Ubuntu 22.04 base rootfs
  with nothing installed: packages, python3.11, node, caddy, ffmpeg, artefact, restore, venv, env,
  backend, front. It served 200 pages, logged a member in and returned one search result, so the
  OS layer is measured for a rootfs. What is still unmeasured is a real instance: cloud-init,
  `deploy/oci/cloud-init.yaml`, a kernel boot, and systemd or pm2 as the supervisor. The processes
  in that run were started directly.
- **Caddy in front, and TLS.** The rebuild served the front and backend directly on scratch
  ports. The real routing and the certificate were not part of it, and the Caddyfile was
  validated but never loaded.
- **Provisioning time for the instance itself.** The 10m17s starts with a directory on a working
  machine. A cold OCI instance adds its own boot, DNS and certificate time on top.

## How this document was checked

Four passes on 2026-12-22, each against something outside the writer's head, because a document
agrees with whoever wrote it:

1. **Run it** on the live box, end to end: 10m17s to a serving site with a member session.
2. **Run it on a bare rootfs**, installing every package from nothing, which is how the missing
   `openssl`, `python3` and `xz` were found - the run itself hid them, because they were supplied
   by hand as it went.
3. **Audit every command against the image's own file list**, which is the only way to see what a
   fresh machine has: `ubuntu-base-22.04.5-base-amd64.tar.gz`, 3,506 entries.
4. **Audit the section order** for steps that depend on something a later section installs, and
   the reverse: steps that are present and point at something that is not there. That found the
   repository nobody cloned, the Caddyfile nobody copied, the pm2 that was never installed, a
   venv path under `releases/` that is really under `venvs/`, and a pm2 line that would have run
   a python binary with node.

5. **Audit what the archive carries against what the document installs.** The restore extracts
   `host/` and nothing told anyone to install it, so a rebuilt box would serve and quietly stop
   taking backups. Section 3a is that gap closed.

**Missing steps stop a person. Wrong steps are followed.** Both kinds were in this document. When
you find either, fix it here rather than working around it, because the workaround you invent at
3am is a step this document does not have and the next person will not know about.

**After any structural edit to this file, count the headings and confirm one of each.**

`grep -n "^## " REBUILD-A-DEAD-BOX.md` and read the list. On 2026-12-22 an edit that replaced a
block by anchoring on two headings copied sections 4 to 8 twice, because the block being replaced
sat after section 8 rather than where the anchor assumed. The document went from 508 lines to 818
and looked fine until the headings were counted. A positional assumption about where something
sits is the same class of defect as a path that points at a directory that no longer exists: it is
true until the file moves, and nothing announces the move.

## If it does not work

| symptom | cause | fix |
| --- | --- | --- |
| `Production persistence cannot use ... /tmp` | root under `/tmp` | use `/home/<user>/...` |
| `Token-version state cannot be read` | `TSAP_TOKEN_VERSIONS_FILE` points at the old box | point it inside the new state dir |
| backend exits with no message | a path in the env still names the old box | `grep manavivaha-data run-api.env` must return nothing |
| `/api/health` 500 through the front | Caddy or the front is answering, not the backend | route `/api/*` to the backend |
| public stats are far below the store's member count | only approved profiles are counted | not a fault; see section 8 |
