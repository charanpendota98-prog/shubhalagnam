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
/home/ubuntu/bin/                       the deploy, flip and backup scripts - NEEDED TO FLIP, see 7b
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

Success looks like this and nothing less:

```
ok: sidecar verified before decrypt
  members: restored 21, manifest 21
  media_files: restored 43, manifest 43
  media_bytes: restored 6728114, manifest 6728114
  photos: 21
  store files: 12
RESTORE PASSED
```

The restored tree is `restored/data/{state,media,stores,posters}` plus `restored/env/`, which
matters in the next two steps.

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

## 7b. The flip scripts live in `/home/ubuntu/bin/`, and the flip refuses without them

A rebuilt box can serve the site with none of these. It cannot **flip** to a new release without
them, and the failure is not a graceful one: `mv-flip.sh` calls ten files by absolute path from
`/home/ubuntu/bin/`, so a missing one stops a deploy rather than degrading it.

**The repository location and the runtime location are different, and the order matters.**

| what | where it lives in the repo | where the box needs it |
| --- | --- | --- |
| `mv-flip.sh` and the scripts it calls | `deploy/host/` | `/home/ubuntu/bin/` |
| `migrations.manifest.json` | `deploy/host/migrations.manifest.json` | `/home/ubuntu/bin/migrations.manifest.json` |
| `mv-migrate-apply.py`, `mv-migration-gate.py` | `deploy/host/` | `/home/ubuntu/bin/` |

The install step is: copy `deploy/host/` into `/home/ubuntu/bin/`, mode 755, owned by root, then
check the absolute path by hand:

```
test -f /home/ubuntu/bin/migrations.manifest.json && echo manifest in place
```

`mv-flip.sh` passes that manifest to the migration gate by **absolute path**
(`/home/ubuntu/bin/migrations.manifest.json`). If it is not there, the gate refuses the flip by
name and the old colour keeps serving - it does not guess, and it must not be made to. A rebuild
instruction that says "put it in `deploy/`" produces a box that looks complete and refuses at the
first flip.

**The dependency set, read from the scripts on the box rather than from a list someone wrote down.**
Every path here is resolved by the flip path and must exist under `/home/ubuntu/bin/`:

- `mv-flip.sh` calls: `mv-migrate-apply.py`, `mv-migration-gate.py`, `migrations.manifest.json`,
  `mv-pm2.sh`, `mv-postflip-checks.sh`, `mv-postflip-pages.py`, `mv-preflight-flip.sh`,
  `mv-release-drift.sh`, `mv-store-count.py`, `mv-verify-tree.sh`, `store_subset.py`
- `mv-postflip-checks.sh` calls: `mv-store-count.py`, `store_subset.py`
- `mv-flip-finish.sh` calls: `mv-pm2.sh`, `mv-postflip-checks.sh`
- `mv-snapshot.sh` reads `/home/ubuntu/bin/mv-flip.sh` and writes `/home/ubuntu/unit-snapshots/`
- `mv-flip-refusals.sh` reads `/etc/caddy/Caddyfile` and writes a backup beside it

`store_subset.py` is the one that gets missed: nothing calls it by name in the flip script, and it
is executed from `mv-postflip-checks.sh`. It was found by grepping the box's scripts for absolute
paths, which is the method to repeat here rather than working from this list.

Four of these files existed nowhere but the box until 2026-12-23, and their sha256 at the time of
that copy were:

```
2f7c981608c5f706a63b248e9b7f9634312a435b3d016c9a4b8de600c96bf8b6  mv-flip-finish.sh
ecb887dc61cc7a8407fb1f2fc9645fdbe518a041bf38d65b1233fabec4539779  mv-migrate-apply.py
c4804093dcde4e545d87711bf3f0fa066def2b2205a972cd67253908588b5e60  mv-migration-gate.py
7da6a7f0e4e1421ae153f766868c9ea2090ba55e8cf0b899991c01b8d9acfe2d  migrations.manifest.json
```

The two python files are the post-flip versions: they read the migration ledger as the app user
(a 0700 state directory otherwise reads as an absent ledger, which refuses a flip that is in fact
recorded) and they write their record through privilege because `/var/lib/manavivaha/reports` is
root-only. A rebuild that installs the older versions will refuse on a store that is correct.

## 8. The counts will look wrong and are not

`/api/stats` reports only approved profiles. On 2026-12-22 the archive held 21 members, of which
**2 were approved and 19 sat in the review queue**, so the public stats said `profiles_count: 2`
and a search returned 2 results. That is the real state of the data, not a failed restore.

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

**Missing steps stop a person. Wrong steps are followed.** Both kinds were in this document. When
you find either, fix it here rather than working around it, because the workaround you invent at
3am is a step this document does not have and the next person will not know about.

## If it does not work

| symptom | cause | fix |
| --- | --- | --- |
| `Production persistence cannot use ... /tmp` | root under `/tmp` | use `/home/<user>/...` |
| `Token-version state cannot be read` | `TSAP_TOKEN_VERSIONS_FILE` points at the old box | point it inside the new state dir |
| backend exits with no message | a path in the env still names the old box | `grep manavivaha-data run-api.env` must return nothing |
| `/api/health` 500 through the front | Caddy or the front is answering, not the backend | route `/api/*` to the backend |
| public stats show 2 of 21 | 19 members are pending review | not a fault; see step 8 |
