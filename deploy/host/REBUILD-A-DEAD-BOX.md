# Rebuilding the box after a total loss

> **A rebuild is not proven by processes running or by `/healthz`. It is proven by the backend
> answering `/api/health` and the owner logging in.** Both of the silent half-rebuilds this
> document was written after had every other check green: one where the carried env mangled the
> owner's password hash so `control_auth` failed closed with the site up, and one where the backend
> exited on a `CORS_ORIGINS` production gate while the front answered 200. Do not stop at green.
>
> **An artefact must be cut from a sha whose gate has already finished green.** The check is not "a
> run exists" but "a run completed successfully on this exact sha": a run in progress is not a gate,
> and the release dispatch refuses a tag on an ungated commit for exactly that reason.


**Read `REBUILD-ORDERED.md` beside this file first.** That is the run order: every step in
sequence, the command, what to check after it and what a failure means for the steps after it.
This file is the reasoning behind each step, and the two are meant to be used together: the
ordered file for the run, this one for the why.

This is the runbook for the machine that actually runs Manavivaha: pm2, a shared virtualenv
under `/home/ubuntu`, and the data under `/home/ubuntu/manavivaha-data`. It assumes the old box
is gone: no release tree, no env file, no venv, no store, no Caddy config. Everything below is
either an artefact you can download or something this document tells you to create.

**Who runs what, because half of this document does not work as an ordinary user.**
Sections 0 to 6 are root work: packages, `/opt`, `/usr/local/bin`, `/etc/caddy`, the firewall.
Start with `sudo -i` and stay root until section 7. The site itself runs as the unprivileged
`manavivaha` user under `PM2_HOME=/home/manavivaha/.pm2`, because the flip scripts on the box
assume exactly that (`mv-pm2.sh:6`, `mv-flip.sh:2`) and a daemon started as `ubuntu` or `root`
is a different daemon that the flip cannot see. Section 7 says when to leave the root shell.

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
   Section 2 is where the file you pick here is copied onto the box, with its sidecar.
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
/home/ubuntu/shubhalagnam/              the clone the flip reads for drift, owned by ubuntu
/home/manavivaha/.pm2/                  the daemon that serves the site, owned by manavivaha
```

The venv path is `/home/ubuntu/venvs/`, not `/home/ubuntu/releases/`. This document said
`releases/manavivaha-venv-py311-*` until 2026-12-22, and the live box's own `run-api.sh` execs
`/home/ubuntu/venvs/mv-py311-20261221/bin/python`. If you are looking for the old venv to copy,
it is not there, and you should not copy it anyway: section 4 makes a new one.

The front and the API listen on loopback only; Caddy is the only thing on a public interface.

**One port pair, written down once and used in three places.** The numbers change per release,
and this document has carried three different pairs, so here is the rule instead of a number:
choose a free front port and a free back port, then use that same pair in the Caddyfile
(section 6), in the `pm2 start` lines (section 7) and in every check in section 7. The pair in
this document's examples is `3401` and `8401`. The archive's Caddyfile names the ports of the
release that was running when the backup was taken, and the live box has moved since; neither
of those is your pair. To see what the box you are replacing was using:

```sh
ss -ltnH | grep -E ':(3[0-9]{3}|8[0-9]{3}) '
```

The earlier version of that line matched `:(30[0-9][0-9]|80[0-9][0-9]) `, which cannot match
`3401` or `8401` and so printed nothing on exactly the pair section 7 starts.

### Two rebuilds, and only one of them ends with a box that can look after itself

**The encrypted archive is not only the data. It carries part of the host**, and this is the
first thing to understand about the procedure you are following:

```
restored/host/bin        every script in /home/ubuntu/bin (37 of them on 2026-12-23)
restored/host/localbin   mv-log-rotate.sh
restored/host/systemd    the mv-*.service, mv-*.timer and pm2-*.service units, with drop-ins
```

- **Rebuild from an archive** and section 7b installs all of it. The box can back itself up,
  snapshot before a change, test a rollback, keep releases from filling the disk, and tell
  someone a unit failed.
- **Rebuild from the repository alone** and you get none of the scripts the repository does not
  hold. As of 2026-12-24, 20 of the 28 scripts listed in `deploy/host/BOX-ONLY-SCRIPTS.md` have no
  file of that name anywhere in the repo; 8 do, and the flip-parity merge brought in `mv-flip.sh`
  with every file it calls. A box built without them serves the site and cannot do any of the
  things in the list above. Nothing about it looks wrong: the pages render, and the first
  discovery is a backup that never ran.

**If you have no archive, stop treating the rebuild as complete.** The scripts have to be
recreated by hand, and the list is `deploy/host/BOX-ONLY-SCRIPTS.md` in this repository: every
script, its line count, what it does, and what importing it would take, in five tiers. Work the
tiers in order and say in the handover which tiers you did not reach. Do not invent a script whose
name you half remember: a wrong `mv-flip-guard.sh` is worse than an absent one, because the flip
will call it and believe it.

Two facts that make "missing" mean different things than it sounds:

- `deploy/oci/mv-backup.sh` **is** in the repo, 759 lines, byte-identical to the box's copy
  (`sha256 fba72fa611231147...`). The backup script is not a hole.
- But `deploy/oci/mana-vivaha-backup.service` runs `ExecStart=/opt/mana-vivaha/scripts/backup-volume.sh`
  on a 15-minute timer, which is not `mv-backup.sh`. The repo's own provisioning and the live
  box's timer are two different programs claiming one job. If you install that unit, know which
  one you are installing; section 7b installs the units the archive carries, not these.

## 0. What the machine needs before anything else

A bare Ubuntu 22.04 has none of this. Measured on 2026-12-22 from an empty rootfs. Run it in a
root shell (`sudo -i`): every line below writes to `/opt`, `/usr/local/bin` or the apt database.

```sh
apt-get update && apt-get install -y curl git ca-certificates openssl python3 ffmpeg \
  software-properties-common sudo ufw
add-apt-repository -y ppa:deadsnakes/ppa && apt-get update
apt-get install -y python3.11 python3.11-venv          # not in 22.04 without the PPA
# The architecture is not a detail: the box must match the release artefact's architecture.
# The published asset is built on x86_64 CI, so an aarch64 box needs an aarch64-built release
# and the same Node build the release's node_modules were installed with. Pick it from uname
# rather than hard-coding either name.
ARCH=$(uname -m)
case "$ARCH" in
  x86_64)  NODE_DIR=node-v22.24.0-linux-x64;   CADDY_TAR=caddy_2.11.4_linux_amd64.tar.gz ;;
  aarch64) NODE_DIR=node-v22.24.0-linux-arm64; CADDY_TAR=caddy_2.11.4_linux_arm64.tar.gz ;;
  *) echo "STOP: no Node or Caddy build for $ARCH in this document"; exit 1 ;;
esac
curl -fsSL "https://nodejs.org/dist/v22.24.0/$NODE_DIR.tar.gz" | tar -xz -C /opt
for b in node npm npx; do
  ln -sf "/opt/$NODE_DIR/bin/$b" "/usr/local/bin/$b"
done
# caddy v2.11.4: the static binary from the caddy GitHub release
curl -fsSL -o /tmp/caddy.tar.gz \
  "https://github.com/caddyserver/caddy/releases/download/v2.11.4/$CADDY_TAR"
tar -xzf /tmp/caddy.tar.gz -C /usr/local/bin caddy && caddy version
# pm2, because section 7 leaves two processes that must survive your ssh session
npm install -g pm2
ln -sf "/opt/$NODE_DIR/bin/pm2" /usr/local/bin/pm2
```

**Which architecture, and why it is a hard constraint rather than a preference.** The repository's
`deploy/oci/README.md` specifies Ubuntu 22.04 **ARM64**, Ampere A1 Flex, 2 OCPU and 12 GB; the live
box is x86_64, so the platform documented and the platform running are not the same thing. Whichever
you build, the box and the release must agree: the release tarball carries `node_modules`, and a
native module built for one architecture will not load on the other. Read `uname -m`, build or
download a release for that architecture, and say in the handover which pair you used.

**Prove the four names resolve before you go on.** `npm install -g pm2` writes pm2 into the
same directory node was unpacked into, and until 2026-12-23 this section symlinked `node` only,
so on a bare box the pm2 line above was `npm: command not found`, and even after a global
install `pm2 --version` failed because `/opt/node-v22.24.0-linux-x64/bin` is not on `PATH`:

```sh
command -v node npm npx pm2      # four lines, each under /usr/local/bin
pm2 --version                    # a version number, not "command not found"
```

`sudo` is in that package list because the flip scripts call it (`mv-pm2.sh:6` runs
`sudo -u manavivaha`), and `ufw` because section 6b needs it.

**If the instance was provisioned with `deploy/oci/cloud-init.yaml`, read this before the block
above.** That file deliberately installs a different stack, and its own header says it installs
host prerequisites only. An instance that ran it already has: `caddy` from apt (2.4 on jammy) and
enabled, Docker CE installed and enabled with a `/etc/docker/daemon.json`, a `manaops` user,
sysctl hardening, `/var/lib/mana-vivaha`, and ufw with 22 from `OPERATOR_CIDR` plus 80 and 443.
Two of those collide with this document. The apt caddy is a second Caddy, and if it is running it
holds 80 and 443, so the unit section 6 writes cannot bind and fails at boot. Docker is not part
of the box this document rebuilds, and nothing below uses it.

So check, and take the package caddy out of the way **before** section 6 writes its own unit of
the same name, or the disable command hits the unit you just installed:

```sh
dpkg -l caddy 2>/dev/null | tail -1           # a package caddy, if cloud-init ran
systemctl is-active caddy 2>/dev/null        # active means it holds 80 and 443
systemctl disable --now caddy 2>/dev/null    # the package unit; section 6 installs its own
```

**`ca-certificates` is the one that bites.** Without it every https step below fails with a
certificate error that reads like a network problem, and you will spend the next hour on DNS.
Install it first. `python3.11` is not in 22.04 at all, so the venv step in section 4 needs the
PPA above, and the PPA needs `add-apt-repository`, which is in `software-properties-common` and
not in a base image; node is needed for the front, caddy for the proxy, and ffmpeg for voice
notes at runtime, not for the restore: `backend/voice_media.py` probes for both `ffmpeg` and
`ffprobe`, and the Ubuntu package provides both.

**`openssl` and `python3` are for the restore, not the app.** `ops/restore/mv-restore.sh` calls
`openssl` once, to decrypt (`mv-restore.sh:82`), and `python3` once to check the extracted
content. Neither is in a base image, and installing `python3.11` does not provide the name
`python3`. Miss them and the restore dies at the first decrypt with `openssl: command not
found`, or later with `python3: not found`, which reads like a broken archive rather than a
missing package. (An earlier version of this paragraph said seven times; it is one.)

What a base image does have, checked against `ubuntu-base-22.04.5-base-amd64.tar.gz` (the amd64
image; the arm64 image's file list differs in the binary names and was not audited)
(sha256 `242cd8898b33ea806ef5f13b1076ed7c76f9f989d18384452f7166692438ff1a`): `bash`, `tar`,
`sha256sum`, `awk`, `sed`, `grep`, `mktemp`, `dpkg` and `apt-get`. It has no `curl`, no `git`, no
`openssl`, no `python3`, no certificate bundle, no `add-apt-repository`, no `node`, no `caddy`,
no `ffmpeg`, no `xz` and no init. The `xz` matters: the node tarball also ships as `.tar.xz`, and
`tar -xJ` on a base image fails with `xz: Cannot exec: No such file or directory`, so the line
above takes the `.tar.gz` instead. A cloud image differs: it carries `python3` and `openssl` for
cloud-init and does carry a certificate bundle. Check rather than assume, with `command -v` for
each.

## 1. The filesystem: a durable root, the app user, and the paths the flip expects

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

`umask 077` keeps the backup key private, and it also makes everything you create below
unreadable to the app user. Section 7 fixes the two directories that matter with an explicit
`chmod` and `chown`; do not rely on the umask being wrong or right.

**The four things the flip needs and a fresh box does not have.** Create them now, because
section 7b's scripts assume them and fail in ways that look like a broken deploy:

```sh
# the app user. mv-pm2.sh runs every pm2 command as this user; a box without it
# cannot flip, and a box that runs the site as root or ubuntu has a different daemon.
useradd --create-home --shell /bin/bash manavivaha
install -d -o manavivaha -g manavivaha -m 0700 /home/manavivaha/.pm2
# the migration apply writes its record here, through privilege (mv-flip.sh:426)
install -d -o root -g root -m 0700 /var/lib/manavivaha/reports
# the flip reads this clone for its drift line (mv-flip.sh:339)
sudo -u ubuntu git clone https://github.com/charanpendota98-prog/shubhalagnam.git \
  /home/ubuntu/shubhalagnam
```

A full clone, not `--depth 1`: the drift line runs `git -C /home/ubuntu/shubhalagnam rev-list
--count <sha>..origin/main`, and a shallow clone cannot answer it, so the flip reports the drift
as `unknown` instead of a number. Nothing fails, and nothing is measured either.

Those commands assume an `ubuntu` account, because the flip scripts are written against
`/home/ubuntu/bin`, `/home/ubuntu/manavivaha-data` and `/home/ubuntu/shubhalagnam`. An OCI Ubuntu
image has that user; a bare rootfs does not. Create it rather than renaming the paths:
`useradd --create-home --shell /bin/bash ubuntu`.

`/var/lib/manavivaha` itself (the store snapshots at `mv-flip.sh:711-713`) is created by the flip
as root; only the `reports` directory has to exist in advance.

## 2. Restore the data

**Why this is section 2 and the artefact is section 3: the archive names the release and the
release does not name the archive.** `MANIFEST.txt` inside the restored tree carries the release
directory that was running when the backup was taken, and section 3 needs that name to build its
download URL. Run in the other order, a reader has a tarball and no way to know which commit it
should have been, which is what an earlier revision of this document asked them to guess.

The restore script is in the repository, which section 1 already cloned. The run below uses
that clone's absolute path, so the "run it from the repository root" trap cannot bite:

### Get the archive onto the box

**The archive is in the owner's Google Drive, not on this box, and nothing in this document
fetches it for you. You are the transfer.** An earlier revision of this section ran the restore
against `$R/data-<stamp>.tar.gz.enc` without ever putting the file there, which a cold reader
reaches holding a filename and no file.

On your own machine, in the Drive, take the newest `data-YYYYMMDDTHHMMSSZ.tar.gz.enc` **and** the
file whose name is that plus `.sha256`. Both, every time. The restore verifies the sidecar before
it decrypts, so an archive without its `.sha256` is a stop, not a warning. Download the two files
individually: Drive's "download all" on a multi-file selection arrives as a zip, and the names
inside it are not the names the restore expects.

```sh
# on your own machine, from the folder you downloaded into
scp data-<stamp>.tar.gz.enc data-<stamp>.tar.gz.enc.sha256 \
    ubuntu@<the box's public IP>:/home/ubuntu/rebuild-<stamp>/
```

`$R` is the directory section 1 created, under `umask 077`, so the ciphertext and its sidecar
land where only root and `ubuntu` can read them. The box's public address is the one section 6b
points DNS at; if you do not have it yet, the OCI console shows it on the instance's VNIC, and
section 6b has the metadata call.

Then, on the box, before anything decrypts:

```sh
cd "$R"
sha256sum -c data-<stamp>.tar.gz.enc.sha256
```

`OK` is the only acceptable answer. A mismatch means the file did not survive the download or was
never the file you think it was, and the restore's own sidecar check would refuse it one step
later anyway. If the `.sha256` is missing, stop and go back to the Drive: a restore that cannot
verify its input is not a restore, and there is no flag in this document that skips the check.

**The key is the one secret in this document that no command can fetch for you.** It is a vault
item, and a vault item is shown to its owner, not to an agent. Open the item named above, use its
copy page, and paste it at a prompt that does not echo and does not enter your shell history:

```sh
umask 077
read -rs -p "paste the backup key, then Enter: " MV_KEY && printf '%s\n' "$MV_KEY" > "$R/backup-key"
unset MV_KEY
chmod 600 "$R/backup-key"
test -s "$R/backup-key" || echo "STOP: the key file is empty"
```

Not `export KEY=...` on a command line, which lands in history and in `ps`; not a paste into a
chat. The file is mode 600 in a directory created under `umask 077`, and the restore reads it with
`--key`.

```sh
test -f /home/ubuntu/shubhalagnam/ops/restore/mv-restore.sh \
  || echo "STOP: the runbook is out of date, that path is gone"

# the key comes from the vault item named above, written to a mode-0600 file, never typed
bash /home/ubuntu/shubhalagnam/ops/restore/mv-restore.sh \
  --archive "$R/data-<stamp>.tar.gz.enc" \
  --key     "$R/backup-key" \
  --dest    "$R/restored"
```

An earlier revision of this step used the relative `./ops/restore/mv-restore.sh` from `$R` and
then explained, three paragraphs later, that it fails there with `No such file or directory`. The
absolute path cannot fail that way.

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

The restored tree is `restored/data/{state,media,stores,posters}`, `restored/env/` (the runtime
config: `run-api.env`, `Caddyfile`, `pm2-jlist.json`, `dump.pm2`, `run-api.sh`,
`live-processes.txt`, and any `ecosystem-*.json`), **`restored/host/`**, and `MANIFEST.txt`.

`restored/host/` is the operating machinery: `host/bin` (every script in `/home/ubuntu/bin`, 37
of them as of 2026-12-23), `host/localbin` (`mv-log-rotate.sh`) and `host/systemd` (the
`mv-*.service`, `mv-*.timer` and `pm2-*.service` units, with their drop-ins). The backup script
ships it on purpose (`deploy/oci/mv-backup.sh:382-410`, archive members at `mv-backup.sh:686`),
and section 7b installs from it. Nothing else in this document mentions it, and a restorer who
does not know it is there copies a partial set of scripts from the repository instead.

## 3. The release artefact, the release id, and the repository

**The release tarball does not contain `ops/`, and it does not contain the restore script.**
At its top level it holds `server.js`, `BUILD_ID`, `BUILD_SHA`, `BUILT_AT`, `MANIFEST.sha256`,
`package.json`, `public/`, `.next/`, `node_modules/` and `backend/`. The restore script came from
the repository clone section 1 made, and section 2 already ran it.

Release assets on this repository are **public**. Download them anonymously.

### The release id survives in the archive. The archive's name does not carry it.

`data-20261221T121820Z.tar.gz.enc` is a timestamp, not a release, so a reader who follows the
old instruction ("the release id in the archive's name") looks for something that is not there.
The id is inside the restored tree in two places, and the backup script writes both
(`deploy/oci/mv-backup.sh:663-666`):

- `restored/MANIFEST.txt`, in its `pm2.<app>=<status>:<pm_cwd>` lines, where the cwd is
  `/home/ubuntu/manavivaha-back-<sha8>`;
- `restored/env/run-api.sh` and `restored/env/dump.pm2`, which are the launcher and the pm2 dump
  copied out of that same release directory.

```sh
grep -oE 'manavivaha-(back|front)-[0-9a-f]{8}' "$R/restored/MANIFEST.txt" | sort -u
SHA8=dd05420d      # EXAMPLE from the 2026-12-22 archive; substitute the eight characters you
                   # just read. This is not the current release: live on 2026-12-24 was
                   # 7c789abdf8df2b47e8b48e16687756fcd2fb02e2, so a rebuild that restores
                   # dd05420d comes up one release behind and the archive you pick decides which.
```

The full forty characters are not in the archive. Get them from the release itself. The tag is
`artifact-` plus the first eight characters on older releases and the first twelve on anything
built since, so do not build the URL from `SHA8` by hand:

```sh
REPO=charanpendota98-prog/shubhalagnam
TAG=$(git ls-remote --tags "https://github.com/$REPO" \
  | sed 's|.*refs/tags/||' | grep -E "^artifact-$SHA8([0-9a-f]{0,4})$" | head -1)
read -r TAG SHA < <(curl -fsSL "https://api.github.com/repos/$REPO/releases/tags/$TAG" \
  | python3 -c '
import json,sys
d=json.load(sys.stdin)
for a in d["assets"]:
    n=a["name"]
    if n.startswith("release-") and n.endswith(".tar.gz"):
        print(d["tag_name"], n[len("release-"):-len(".tar.gz")]); break
')
echo "tag=$TAG sha=$SHA"      # tag=artifact-dd05420d sha=dd05420db4c15cffd1abdb229e7606616fbd9291
[ -n "$SHA" ] || echo "STOP: no published asset for $SHA8; you cannot rebuild from an artefact that does not exist"
```

`git ls-remote` needs no token and no rate limit; the API call is one request. Both were run
against this repository on 2026-12-23 and returned the tag and the full sha above.

### Download, and extract it into the name this document uses

```sh
BASE="https://github.com/$REPO/releases/download/$TAG"
curl -fsSL -o "release-$SHA.tar.gz"        "$BASE/release-$SHA.tar.gz"
curl -fsSL -o "release-$SHA.tar.gz.sha256" "$BASE/release-$SHA.tar.gz.sha256"
sha256sum -c "release-$SHA.tar.gz.sha256"
S8=${SHA:0:8}
mkdir -p "release-$S8"
tar -xzf "release-$SHA.tar.gz" -C "release-$S8" --strip-components=1
test -s "release-$S8/BUILD_ID" || { echo "extraction produced no BUILD_ID"; exit 1; }
cat "release-$S8/BUILD_ID" "release-$S8/BUILD_SHA"
```

**The tarball's single top-level directory is a staging name, and it has changed: do not depend
on it.** Measured on 2026-12-24 against both ends of the range: `artifact-dd05420d`'s tarball
opens with `release-dd05420d/`, while `release-artifact.yml` today stages `/tmp/release-1` and
tars it with `tar -C /tmp ... release-1`, so a release built after that change opens with
`release-1/`. The name is a staging directory and has nothing to do with the commit, which is why
no hardcoded name can be right for both. Until 2026-12-23 this document wrote `release-$S8` about
fifteen times and extracted the tarball without stripping the prefix: the extract created a
directory named after whatever the workflow staged, and the very next line died with
`cat: release-dd05420d/BUILD_ID: No such file or directory` on today's assets, or
`cat: release-1/BUILD_ID: No such file or directory` on a newer one.

Two fixes are possible and both work. This document strips the prefix and keeps its own name, for
three reasons. `--strip-components=1` does not care what the top-level directory is called, so it
works on the artifacts already published, which carry `release-dd05420d` and older names alike,
and on a future one that carries `release-1`. Reading the name out of the archive (`tar tzf ... | head -1`) depends on
the entry order: a pax header or a `./` prefix makes that first line something that is not the
directory, and the failure is a path with a piece missing in the middle of a restore. And the
name below is one the reader can see for themselves when they `ls`, instead of a variable they
have to remember. `deploy/build/build-release.sh:124` unpacks with `--strip-components=1` for the
same reason.

The `test -s` line is not decoration. The old failure was silent for fifteen commands, and this
turns it into one line at the extraction, where the reader is standing.

`BUILD_ID` is the Next build id and `BUILD_SHA` is the source commit. **They are not always the
same shape, and this document's own worked example is the exception.** Measured on 2026-12-24:
`artifact-dd05420d` carries `BUILD_ID=dd05420d` (eight characters) with `BUILD_SHA` the full
forty, while the release live that day, `7c789abdf8df2b47e8b48e16687756fcd2fb02e2`, answers
`/healthz` with `"buildId":"7c789abdf8df..."` - the full sha. So check `BUILD_SHA` against `$SHA`
(full, on every release), and compare `BUILD_ID` to `${SHA:0:8}` *or* `$SHA` rather than assuming
either. An earlier revision of this paragraph said `BUILD_ID` equals the full sha, which is true
of the current release and false of the artefact the example in this section downloads, so a
restorer following the example would have concluded a perfect artefact was corrupt.

`deploy/build/build-release.sh` also downloads this asset, and it now tries the anonymous
download before it looks for `GH_TOKEN` in `/home/ubuntu/deploy.env`. On a new box that file does
not exist, and the old script stopped there even though the download would have worked. Do not
run that script on the box you are rebuilding: it builds a release, and you are trying to
restore one. (Its own tag line is `artifact-$S8` at `build-release.sh:85`, which is why the
lookup above goes through the tag list rather than copying that line.)

If a release has no asset, the artefact does not exist and you cannot rebuild from it. Do not
improvise a build on this box: a front build needs about 750MB that does not fit beside the
live site (2026-12-19: load 13.05, swap 2,412MB, `/en/pricing` served "no plans" for 20s).

## 4. The Python environment

Nothing else in this repository tells you this, and it is the longest step: about six minutes
and 376MB over a cold network, ten seconds from a warm wheel cache. That spread is the whole
difference between the ten-minute rebuild and the two-minute one.

```sh
python3.11 -m venv "$R/venv"
"$R/venv/bin/pip" install -q --upgrade pip
"$R/venv/bin/pip" install -q -r "$R/release-$S8/backend/requirements.txt"
```

**The archived env names a venv that does not exist on a new box** (`pm_exec_path`, e.g.
`/home/ubuntu/venvs/mv-py311-20261221/bin/python`). Copying that field makes the rebuild look
configured and fail. Use the venv you just made.

**Let the app user read the code it runs.** Section 1's `umask 077` made `$R` and everything in
it private to root, and section 7 starts the backend as `manavivaha`. Code is read-only to that
user; the data directory is the only thing it writes:

```sh
chmod -R go+rX "$R/release-$S8" "$R/venv"
```

## 5. The backend environment is in the archive

`restored/env/run-api.env` holds 96 variables, including `ADMIN_KEY`, `RESEND_API_KEY` and
`TSAP_AUTH_SECRET`, so the secrets survive a dead box. It is a pm2 process dump, not a
hand-written file, so it also carries pm2 internals and paths from the release that was running
when the backup was taken.

The whole of `restored/env/` is `run-api.env`, `Caddyfile`, `pm2-jlist.json`, `dump.pm2`,
`run-api.sh` and `live-processes.txt`, plus `ecosystem-*.json` for a release that was running
when the backup was taken (`mv-backup.sh:566-580` copies those and skips the rest, and
`MANIFEST.txt` records the count as `env.ecosystem_files=`). Do not write an extractor that
depends on an ecosystem file being there: on a host with none, `env.files=` in `MANIFEST.txt`
says so. And do not parse `pm2-jlist.json` for an `apps` key: it is a JSON array, and a reader
that assumes an object takes a wrong dict and writes a two-line file that looks like success.
If you do write an extractor, make it refuse: it must not write `run-api.env` unless `ADMIN_KEY`
is in what it read, and when it is missing it must say which file it parsed and which keys it
found. A backend started from a half-written env fails on `ADMIN_KEY` and points at the env
file, not at the extractor that emptied it.

```sh
cp "$R/restored/env/run-api.env" "$R/run-api.env" && chmod 600 "$R/run-api.env"
```

**The four variables the process refuses to start without, named because this document used to
name two that nothing reads.** `MANA_VIVAHA_RELEASE_DIR` and `MANA_VIVAHA_STANDALONE_DIR` appear
in no file under `backend/`; setting them changes nothing. These four do:

| variable | value on the rebuilt box | what happens without it |
| --- | --- | --- |
| `MANA_VIVAHA_PERSISTENT_ROOT` | `$R/restored/data` | refuses: "must be an absolute durable-volume path" |
| `MANA_VIVAHA_STATE_DIR` | `$R/restored/data/state` | refuses: "must be an absolute durable state path" |
| `TSAP_DB_FILE` | `$R/restored/data/state/data_db.json` | refuses: the store resolves outside the durable volume, or inside the code tree |
| `APP_ENV` | `production` | refuses: "APP_ENV is not set, so this process cannot say what kind of deployment it is" |

`backend/production_gates.py:90-135` is the gate: the root must be absolute, must not be `/` or
`/tmp`, the token-revocation file must sit inside `MANA_VIVAHA_STATE_DIR`, and every other
configured path must resolve inside the root. `APP_ENV=production` is also what switches on the
storage, operator-config and secret-length gates (`production_gates.py:13-40`), so a refusal at
boot that names a variable is the gate doing its job, not a broken restore.

### The eight refusals a production boot makes, in the order it makes them

**Measured on 2026-12-24 by booting the 7059c995 artefact against an empty store**, not by reading
the gates: each line below is a refusal that stopped the process, in this order. The archive's
`run-api.env` carries all eight, which is why the box works and why nobody has noticed that this
document named four. A rebuild that has to reconstruct the environment instead of restoring it
hits these one at a time, with no list of what is still missing, which is the worst way to meet
them.

| # | what it wants | enforced at | what it says |
| --- | --- | --- | --- |
| 1 | `APP_ENV=production` | `production_gates.py:381` | "APP_ENV must explicitly select production" |
| 2 | `TSAP_AUTH_SECRET` (or `JWT_SECRET`), 32+ chars | `hardening.py:99` | "TSAP_AUTH_SECRET/JWT_SECRET must be configured in production" |
| 3 | `ADMIN_KEY`, 32+ random chars | `production_gates.py:394` | "ADMIN_KEY (32+ random chars) is required in production" |
| 4 | `TSAP_TOKEN_VERSIONS_FILE` inside `MANA_VIVAHA_STATE_DIR` | `hardening.py:190` | "TSAP_TOKEN_VERSIONS_FILE must point to durable storage in production" |
| 5 | 22 store paths outside the code tree | `main.py:270-305`, `production_gates.py:60-83` | one refusal naming every offender, e.g. "CMS content -> .../backend/cms15.json" |
| 6 | the core database must already exist | `production_gates.py:205` | "Production core database is missing at ...; startup is blocked to protect registrations" |
| 7 | a CONTROL owner account carrying a `password_hash` | `control_auth.py:64-101`, `production_gates.py:398` | "No CONTROL owner/worker account configured in production" |
| 8 | `EMAIL_MODE=resend`, `RESEND_API_KEY`, and `MANA_VIVAHA_EMAIL_FROM` at an `@manavivaha.in` address | `auth_policy.py:9-21` | "Production verified-email recovery requires EMAIL_MODE=resend, RESEND_API_KEY and an approved manavivaha.in sender" |

Three of those deserve a sentence each, because each one is a trap rather than a missing value.

**Row 5 is the ratio worth remembering.** This document names four environment variables in total
and the code needs twenty-two for the stores alone. They are listed nowhere except
`production_gates.py`'s own table, and the refusal names them all at once, so the cheapest way to
find them is to boot and read the refusal. On a rebuild from an archive this row never fires; on a
rebuild that reconstructs the environment it fires on the first boot and names twenty-two paths,
each of which needs its own variable.

**Row 6 has an escape hatch that is only for a brand-new install.** `backend/bootstrap_core_db.py
--confirm-new-install` creates an empty core database and says so; it is the right answer for a
scratch store and the wrong one on a box that was supposed to restore a real one, because an empty
core database looks exactly like a working one until the first member tries to sign in.

**Row 8 is not optional and cannot be turned off.** A production process refuses to boot with
`EMAIL_MODE=off`: verified-email recovery is a supported path, so the gate requires a provider, a
key and a sender at the real domain. On a rebuild from an archive the key is the live one and email
works. On a scratch store the honest configuration is `EMAIL_MODE=resend` with a syntactically
valid but non-existent key (`re_...`) and a sender such as `phasea-replay@manavivaha.in`: the email
path is enabled in code, every send is rejected at the provider, and nothing can be delivered. Do
not put that shape on the real box; there it has to be the archive's key and a mailbox someone
reads.

In the 2026-12-22 rebuild, 37 lines in the dump carried an absolute path from the old box. Until
2026-12-24 this document gave a check that failed on those lines and no command that fixed them,
so the reader had to invent the rewrite - and a half-rewritten env is the failure this section
exists to prevent, because it boots or refuses for reasons that read like a broken restore.

**Rewrite the paths first, with the mapping spelled out.** The old durable root and
`/var/lib/manavivaha` become `$R/restored/data`; the old release directory becomes this box's
`$BACK`; the old venv becomes `$R/venv`. The script refuses rather than leaving a value it could
not place, and prints every change so the diff can be read:

```sh
BACK=/home/ubuntu/manavivaha-back-$S8      # the directory section 7 installs the release into
python3 - "$R" "$BACK" <<'PY'
import os, re, sys
root, back = sys.argv[1].rstrip("/"), sys.argv[2].rstrip("/")
ok_outside = {"PATH", "PYTHONPATH", "HOME", "TMPDIR", "LD_LIBRARY_PATH", "PM2_HOME", "PWD"}
src = os.path.join(root, "run-api.env")

def rewrite(v):
    if not v.startswith("/"):
        return v
    for old, new in (("/home/ubuntu/manavivaha-data", root + "/restored/data"),
                     ("/var/lib/manavivaha", root + "/restored/data")):
        if v == old or v.startswith(old + "/"):
            return new + v[len(old):]
    m = re.match(r"^/home/ubuntu/manavivaha-back-[0-9a-f]{8}", v)
    if m:
        return back + v[m.end():]
    m = re.match(r"^/home/ubuntu/venvs/[^/]+", v)
    if m:
        return root + "/venv" + v[m.end():]
    return v

lines, rewrote, outside = [], [], []
for line in open(src, encoding="utf-8", errors="replace"):
    line = line.rstrip("\n")
    m = re.match(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$", line)
    if not m:
        lines.append(line); continue
    k, v = m.group(1), m.group(2).strip().strip('"').strip("'")
    new = rewrite(v)
    if new != v:
        rewrote.append((k, v, new)); lines.append("%s=%s" % (k, new))
    else:
        lines.append(line)
for k, v, new in rewrote:
    print("rewrote %s: %s -> %s" % (k, v, new))
for line in lines:
    m = re.match(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$", line)
    if not m:
        continue
    k, v = m.group(1), m.group(2).strip().strip('"').strip("'")
    if k in ok_outside or not v.startswith("/"):
        continue
    if v == back or v.startswith(back + "/"):
        continue          # the release tree is code, not a store, and lives outside the root
    if not (v == root or v.startswith(root + "/")):
        outside.append((k, v))
if outside:
    print("REFUSING: %d value(s) still outside %s; nothing written:" % (len(outside), root))
    for k, v in outside:
        print("  %s=%s" % (k, v))
    sys.exit(1)
tmp = src + ".new"
open(tmp, "w", encoding="utf-8").write("\n".join(lines) + "\n")
os.chmod(tmp, 0o600); os.replace(tmp, src)
print("%d value(s) rewritten, 0 outside %s" % (len(rewrote), root))
PY
```

Then check that every path in the file landed where it should. The old check was
`grep -c "manavivaha-data" run-api.env`, which passes a file pointing at `/var/lib/manavivaha`
or at an old release tree, and there are about forty-five path-bearing variables in `backend/`
(`TSAP_DB_FILE`, `TSAP_TOKEN_VERSIONS_FILE`, `CONTROL_AUDIT_FILE`,
`MANA_VIVAHA_ERASURE_LOG_FILE`, `VENDOR_POSTER_DIR`, `MANA_VIVAHA_MEDIA_DIR` and the rest).
The check below takes `$BACK` as a second argument because a release path under it is legitimate:
`$BACK` holds code, and only stores have to sit inside the durable root.

```sh
python3 - "$R" "$BACK" <<'PY'
import re, sys
root = sys.argv[1].rstrip("/")
back = sys.argv[2].rstrip("/") if len(sys.argv) > 2 else ""
# Values that are legitimately outside the rebuild root: the process environment, not data.
ok_outside = {"PATH", "PYTHONPATH", "HOME", "TMPDIR", "LD_LIBRARY_PATH", "PM2_HOME", "PWD"}
bad, release = [], []
for line in open("run-api.env", encoding="utf-8", errors="replace"):
    m = re.match(r'\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$', line.rstrip("\n"))
    if not m:
        continue
    k = m.group(1)
    v = m.group(2).strip().strip('"').strip("'")
    if k in ok_outside or not v.startswith("/"):
        continue
    if v == root or v.startswith(root + "/"):
        continue
    if back and (v == back or v.startswith(back + "/")):
        release.append((k, v)); continue
    bad.append((k, v))
for k, v in release:
    print("RELEASE PATH (allowed, outside the durable root): %s=%s" % (k, v))
for k, v in bad:
    print("OUTSIDE THE ROOT: %s=%s" % (k, v))
print("%d path(s) outside %s" % (len(bad), root))
sys.exit(1 if bad else 0)
PY
```

It exits 1 and names every offender. A value pointing at `/home/ubuntu/manavivaha-data`, at
the old venv or at `/var/lib/manavivaha` fails it, which is the point: on the rebuilt box the
durable root is `$R/restored/data` and nothing else is a store. Move the data to
`/home/ubuntu/manavivaha-data` instead if you prefer, but then use that path in all four
variables above, and note that the flip's own defaults point there (`mv-flip.sh:424-425`).

## 6. Caddy: the config, the user, and the unit nothing else gives you

`restored/env/Caddyfile` is the config that was serving when the backup was taken. **It carries
the ports of the release that was running then, not the ones you are about to start.** In the
2026-12-22 archive that was `8036` for the backend and `3036` for the front, while the live box
was on `8029` and `3039`. Read the ports out of the file and change every one of them: the
`handle /api/*` block, the `/photos`, `/cards`, `/voice`, `/docs`, `/metrics` and
`/openapi.json` handlers, and the catch-all at the bottom. A sed against the ports you happen to
remember changes nothing at all.

```sh
grep -oE 'reverse_proxy localhost:[0-9]+' "$R/restored/env/Caddyfile" | sort -u
```

Take the two numbers it prints (your archive's, not the ones above), then:

```sh
install -d -m 0755 /etc/caddy
cp "$R/restored/env/Caddyfile" /etc/caddy/Caddyfile
# substitute YOUR archive's two ports with YOUR new pair, everywhere
sed -i 's|localhost:8036|localhost:8401|g; s|localhost:3036|localhost:3401|g' /etc/caddy/Caddyfile
grep -oE 'reverse_proxy localhost:[0-9]+' /etc/caddy/Caddyfile | sort -u    # only the new pair
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
```

**Nothing starts Caddy for you, and the archive cannot.** The backup copies `mv-*.service`,
`mv-*.timer` and `pm2-*.service` out of `/etc/systemd/system` (`mv-backup.sh:400-402`), and
`caddy.service` is not in any of those globs, so `restored/host/systemd` has no Caddy unit. The
distro package would bring one, but 22.04's repository has Caddy 2.4 while the live box runs
2.11.4, which is why section 0 installs the static binary. So write the unit. Caddy runs as its
own unprivileged `caddy` user with the one capability it needs to bind 443; the certificate and
autosave state live in `/var/lib/caddy`, and the access log the archived Caddyfile writes goes to
`/var/log/caddy`.

```sh
useradd --system --home /var/lib/caddy --shell /usr/sbin/nologin caddy 2>/dev/null || true
install -d -o caddy -g caddy -m 0750 /var/lib/caddy /var/log/caddy
cat > /etc/systemd/system/caddy.service <<'UNIT'
[Unit]
Description=Caddy (Manavivaha reverse proxy)
Documentation=https://caddyserver.com/docs/
After=network-online.target
Wants=network-online.target

[Service]
Type=notify
User=caddy
Group=caddy
Environment=HOME=/var/lib/caddy
Environment=XDG_DATA_HOME=/var/lib/caddy/.local/share
Environment=XDG_CONFIG_HOME=/var/lib/caddy/.config
ExecStart=/usr/local/bin/caddy run --config /etc/caddy/Caddyfile --adapter caddyfile
ExecReload=/usr/local/bin/caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile --force
Restart=on-failure
RestartSec=2
LimitNOFILE=1048576
AmbientCapabilities=CAP_NET_BIND_SERVICE
CapabilityBoundingSet=CAP_NET_BIND_SERVICE
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now caddy
systemctl is-active caddy        # active
```

`Valid configuration` from the validate step means the syntax parses. It does not mean anything
is listening on the upstreams: on 2026-12-22 a config with every `/api` handler pointed at a dead
port validated cleanly, and would have served 502s to everyone. `systemctl is-active caddy` says
the proxy is running, not that it found a certificate; section 6b is what makes that possible,
and section 7 is where you check it.

Do not hand-write the site block from `Caddyfile.example`: the live config has separate handlers
for `/api/*`, `/photos`, `/cards`, `/voice`, `/docs`, `/metrics` and `/openapi.json` pointing at
the backend, and a catch-all to the front. Getting that wrong makes `/api/health` answer 500 from
the front while the backend is healthy.

## 6b. Open the ports and point the name at the box

Until 2026-12-23 this document had no firewall step and no DNS step, and every check in it used
`localhost`. A restorer could pass all of them and own a site nobody could reach: Caddy cannot
get a certificate for a name that does not resolve to it, and ACME needs port 80 reachable even
when you only serve 443.

1. **The cloud firewall, outside the box.** In the OCI console: Networking, the VCN, then the
   security list or the NSG attached to the instance's VNIC. Ingress rules for TCP 80 and TCP
   443 from `0.0.0.0/0`, and TCP 22 from the operator's address only. The repository's own
   cloud-init does the host half and says this half is yours: `deploy/oci/cloud-init.yaml:1`
   ("Review and parameterize OPERATOR_CIDR in the OCI NSG before applying") and its closing
   message ("Review OCI NSG, mount encrypted volume, provision secrets").
2. **The host firewall**, the same rules the cloud-init applies at `cloud-init.yaml:75-81`:

   ```sh
   ufw --force default deny incoming
   ufw --force default allow outgoing
   ufw allow 22/tcp
   ufw allow 80/tcp
   ufw allow 443/tcp
   ufw --force enable
   ufw status verbose
   ```

3. **DNS.** Two A records at the registrar (`manavivaha.in` is at GoDaddy): `manavivaha.in` and
   `www.manavivaha.in`, both pointing at the instance's public IP. Both are required: the
   Caddyfile's site address is `manavivaha.in, www.manavivaha.in` (`deploy/caddy/Caddyfile.production:11`),
   and a name with no record fails its own certificate.

   The address itself comes from the instance, not from the console: on OCI the metadata service
   answers it, and a box behind NAT is exactly where that is the only reliable source.

   ```sh
   # OCI metadata: the VNIC's public address
   curl -s -H 'Authorization: Bearer Oracle' http://169.254.169.254/opc/v2/vnics/ \
     | python3 -c 'import json,sys;print([v["publicIp"] for v in json.load(sys.stdin) if v.get("publicIp")])'
   # if that returns nothing (not an OCI instance), ask the outside instead
   curl -s https://ifconfig.me; echo
   ```

   ```sh
   curl -fsS "https://dns.google/resolve?name=manavivaha.in&type=A" | python3 -c 'import json,sys;print([a["data"] for a in json.load(sys.stdin).get("Answer",[])])'
   curl -fsS "https://dns.google/resolve?name=www.manavivaha.in&type=A" | python3 -c 'import json,sys;print([a["data"] for a in json.load(sys.stdin).get("Answer",[])])'
   ```

   Both must print the instance's public IP before you expect a certificate. If a port is open
   in the NSG and in ufw and still refuses from outside, read `iptables -S INPUT` before changing
   anything else: OCI images have shipped their own INPUT rules, and ufw is not the only filter
   on the box.

## 7. Start it and prove it

**A rebuilt box that serves and cannot be deployed to is half a box.** Every script that ships a
release addresses it by a name, and the tree section 3 extracted has neither the name nor the
launcher: `build-release.sh:47-48` sets `FRONT_DIR=/home/ubuntu/manavivaha-front-<sha8>` and
`BACK_DIR=/home/ubuntu/manavivaha-back-<sha8>`, `mv-flip.sh:326` computes the same pair, and
`build-release.sh:157-158` refuses to run without a PREVIOUS backend directory carrying
`run-api.env`. So install the tree under both names, give the backend its launcher and its env,
and write the two ecosystem files a flip is invoked with. All of that before anything starts.

### Install the release as the two directories the deploy path expects

```sh
# S8 is the eight characters the extraction in section 3 already used
FRONT=/home/ubuntu/manavivaha-front-$S8
BACK=/home/ubuntu/manavivaha-back-$S8
FRONT_PORT=3401          # the pair section 6 put in the Caddyfile
BACK_PORT=8401

rm -rf "$FRONT" "$BACK"
mkdir -p "$FRONT" "$BACK"
# the whole tree goes to the front directory, including the backend/ that build-release.sh
# also leaves there; the backend directory gets its own copy, as that script does at 145-160
cp -a "$R/release-$S8/." "$FRONT/"
cp -a "$R/release-$S8/backend" "$BACK/backend"
install -m 600 "$R/run-api.env" "$BACK/run-api.env"
chown -R manavivaha:manavivaha "$FRONT" "$BACK"
chmod -R go+rX "$FRONT" "$BACK"
# THE DURABLE ROOT THE BACKEND WRITES, which section 1 promised this section would fix and
# which no line here did until 2026-12-24. The restore leaves $R/restored root-owned and 0700
# (section 1's umask 077, and mv-restore.sh:79 chmods its own destination to 700), and $R itself
# is 0700 too, so a backend running as manavivaha cannot even traverse to its own store: it dies
# on the first read with a permission error the troubleshooting table never listed. Measured
# 2026-12-24: the restored tree is 700, and section 7 chowned only $FRONT and $BACK.
chmod 0755 "$R" "$R/restored"
chown -R manavivaha:manavivaha "$R/restored/data"
```

A copy, not a move: `$R/release-$S8` stays where it is until the box has been proved, and the two
directories above are what pm2 and every later deploy address.

### The launcher, with three paths rewritten

`restored/env/run-api.sh` is the release's own launcher, copied from the release that was running
when the backup was taken, so it names three things that are wrong on this box: the old release
directory, the old venv python, and the old port. Rewrite all three, then install it.

```sh
sed -i -e "s|/home/ubuntu/manavivaha-back-[0-9a-f]\{8\}|$BACK|g" \
       -e "s|/home/ubuntu/venvs/[^ ]*/bin/python|$R/venv/bin/python|g" \
       -e "s|--port [0-9]*|--port $BACK_PORT|g" "$R/restored/env/run-api.sh"
bash -n "$R/restored/env/run-api.sh"                                  # parses
grep -c "$BACK" "$R/restored/env/run-api.sh"                          # at least 2: the cd and the app-dir
grep -oE '/[^ ]*/bin/python' "$R/restored/env/run-api.sh" | head -1   # $R/venv/bin/python
grep -oE -- '--port [0-9]+' "$R/restored/env/run-api.sh"              # --port 8401
install -m 755 "$R/restored/env/run-api.sh" "$BACK/run-api.sh"
test -x "$R/venv/bin/python" || echo "STOP: the launcher names a python that does not exist"
```

Two things read that file and neither tolerates a wrong path: `mv-migrate-apply.py:98` takes the
interpreter from it, and `build-release.sh:164-165` copies the venv line out of the PREVIOUS
release's copy and dies with "could not read the venv python" when it cannot.

### The two ecosystem files, written from that run-api.env

The artefact carries no ecosystem file and the archive carries none either (its `env/` is six
files: `Caddyfile`, `dump.pm2`, `live-processes.txt`, `pm2-jlist.json`, `run-api.env`,
`run-api.sh`). On the box they are written per colour by `mv-eco.py`, which derives a new one from
a previous one and dies at line 52 on a box that has none. So the first colour is written here,
from the env already rewritten above, in the names every consumer opens: `eco-back-<sha8>.json`
and `eco-front-<sha8>.json` (`deploy-guarded.sh:31`, `PM2-REBOOT-SURVIVAL.md:77-78`).

**Three names, three places, and swapping any two produces a file that parses, starts, and serves
the wrong tree.** `apps[0].name` is the pm2 app name (`manavivaha-backend-<sha8>`);
`apps[0].cwd` is the directory (`/home/ubuntu/manavivaha-back-<sha8>`); a MANIFEST line inside an
archive reads `<app name>=online:<directory>`. `mv-flip.sh:387-388` reads only the cwd.

```sh
python3 - "$BACK" "$FRONT" "$SHA" "$BACK_PORT" "$FRONT_PORT" "$BACK/run-api.env" <<'ECO'
import json, os, sys
back, front, sha, bport, fport, envfile = sys.argv[1:7]
def read_env(path):
    out = {}
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        out[key.strip()] = value.strip().strip('"').strip("'")
    return out
env = read_env(envfile)
env["PORT"] = bport
env["RELEASE_ID"] = sha
s8 = sha[:8]
json.dump({"apps": [{"name": "manavivaha-backend-" + s8,
                     "script": os.path.join(back, "run-api.sh"),
                     "cwd": back, "interpreter": "/bin/bash", "env": env}]},
          open("/home/ubuntu/eco-back-%s.json" % s8, "w"), indent=1)
json.dump({"apps": [{"name": "manavivaha-frontend-" + s8,
                     "script": "server.js", "cwd": front,
                     "interpreter": "/usr/local/bin/node",
                     "env": {"PORT": fport, "NODE_ENV": "production",
                             "HOSTNAME": "127.0.0.1",
                             "BACKEND_URL": "http://127.0.0.1:" + bport,
                             "RELEASE_ID": sha}}]},
          open("/home/ubuntu/eco-front-%s.json" % s8, "w"), indent=1)
print("wrote eco-back-%s.json and eco-front-%s.json" % (s8, s8))
ECO
```

Read them back rather than trusting the write, and check the three names against each other:

```sh
python3 - "$S8" <<'READBACK'
import json, os, sys
s8 = sys.argv[1]
for role, word in (("back", "backend"), ("front", "frontend")):
    path = "/home/ubuntu/eco-%s-%s.json" % (role, s8)
    app = json.load(open(path))["apps"][0]
    print(path)
    print("  name:", app["name"], "| cwd:", app["cwd"], "| exists:", os.path.isdir(app["cwd"]))
    print("  script:", app["script"], "| port:", app["env"].get("PORT"))
    assert app["name"] == "manavivaha-%s-%s" % (word, s8)
    assert app["cwd"] == "/home/ubuntu/manavivaha-%s-%s" % (role, s8)
    assert os.path.isdir(app["cwd"])
    print("  OK")
READBACK
```

The two assertions are the point: the app name ends in `backend`/`frontend` and the directory in
`back`/`front`. A file that parses and fails these is the swap this section exists to prevent.

Leave the root shell here: the site runs as `manavivaha`, under the daemon the flip scripts will
talk to. `sudo -iu manavivaha` gives you a login shell as that user, with its own environment, so
the variables you source below belong to the pm2 client and are handed to the app. `sudo -u
manavivaha env PM2_HOME=... pm2 start` would not: sudo resets the environment, and the backend
would come up with no secrets.

```sh
sudo -iu manavivaha
export PM2_HOME=/home/manavivaha/.pm2
export PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
```

**Do not source this file in your own shell. The release's own launcher sources it, inside the
process pm2 starts, and that is the only place the box has ever done it.** `build-release.sh`
writes a per-release `run-api.sh` that does `set -a; . run-api.env; set +a; cd; exec uvicorn`
(`deploy/build/build-release.sh:299-311`), and the flip relies on exactly that: "the per-release
launcher sources its own run-api.env AFTER pm2 sets the eco environment, so the FILE wins"
(`deploy/host/mv-flip.sh:561`). An operator who sources it by hand is doing something the box never
does, in a shell that is not the one the app runs in.

Two measurements from 2026-12-25, on a runner, of the `set -a; . run-api.env; set +a` line this
document used to prescribe:

- under `set -u` it aborts before pm2 is reached: `run-api.env: line 13: $6: unbound variable`,
  because `CONTROL_ACCOUNTS_JSON` carries a hash of the shape `pbkdf2_sha256`, then a dollar sign, the iteration count, a dollar sign, the salt, a dollar sign, the digest;
- without `set -u` it does not abort, and that is worse. `$600000` expands as `$6` plus `00000`,
  so the iteration count collapses to zeros and the digest is destroyed, and a JSON value containing spaces collapses to its
  first word: `[{username:`. Measured on the same file, the value arrives in the process as 138
  bytes where the file holds 174. `control_auth._accounts()` then gets unparseable JSON, returns
  `{}`, and **fails closed**: the site is up, `/healthz` is green, and no owner can log in.

So the file must be quoted before anything sources it. This rewrites every value single-quoted,
keeping whatever `export ` prefix the line had, and saves the original beside it:

```sh
python3 - "$BACK/run-api.env" <<'QUOTEENV'
import os, re, shutil, sys
p = sys.argv[1]
shutil.copy2(p, p + ".orig")
out, changed = [], 0
for raw in open(p, encoding='utf-8', errors='replace'):
    line = raw.rstrip("\n")
    m = re.match(r'^(\s*(?:export\s+)?)([A-Za-z_][A-Za-z0-9_]*)=(.*)$', line)
    if not m:
        out.append(line)
        continue
    lead, k, v = m.group(1), m.group(2), m.group(3)
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        v = v[1:-1]
    q = "'" + v.replace("'", "'\\''") + "'"
    if q != m.group(3):
        changed += 1
    out.append("%s%s=%s" % (lead, k, q))
tmp = p + ".new"
open(tmp, "w", encoding='utf-8').write("\n".join(out) + "\n")
os.chmod(tmp, 0o600)
os.replace(tmp, p)
print("quoted %d values in %s (original kept at %s.orig)" % (changed, p, p))
QUOTEENV
```

Then a check that the file holds nothing but assignments, because a launcher that sources a file
runs whatever is in it, including a `PATH=` that would hide `pm2` and `node` for that process:

```sh
if grep -nEv '^[[:space:]]*(#|$|(export[[:space:]]+)?[A-Za-z_][A-Za-z0-9_]*=)' "$BACK/run-api.env"; then
  echo "REFUSED: the lines above are not KEY=value; sourcing them would run them"; exit 1
fi
export PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
export PM2_HOME=/home/manavivaha/.pm2
command -v pm2 node python3                                 # three paths, not "not found"
```

Write the launcher and run it in the foreground once, so a boot failure is readable rather than a
red status in `pm2 list`:

```sh
cat > "$BACK/run-api.sh" <<LAUNCHER
#!/bin/bash
set -a
. $BACK/run-api.env
set +a
cd $BACK || exit 1
exec $R/venv/bin/python -m uvicorn backend.main:app \\
  --app-dir $BACK/backend --host 127.0.0.1 --port 8401 \\
  --no-access-log
LAUNCHER
chmod 755 "$BACK/run-api.sh"
"$BACK/run-api.sh"
```

**The `cd $BACK` in the launcher is load-bearing, not tidiness.** The release ships a flat
`backend/` directory: `main.py`, `ads.py` and the rest sit at its top, so `backend.main` only
resolves when the working directory is the release root, which is its parent. `--app-dir` on its
own is not enough, and the failure is `ModuleNotFoundError: No module named 'backend'`. The live
box works because pm2's `cwd` is the release directory, and nothing else in this repository says
so.

A good boot prints `[REFERRAL] N users ki unique codes ready`, the `[QUEUE]` line, and
`Application startup complete`. Stop it with Ctrl-C, then start both processes under pm2 - the
backend through the launcher, which is what the box does:

```sh
cd "$BACK" && pm2 start "$BACK/run-api.sh" --name mv-back

cd "$FRONT" && PORT=3401 NODE_ENV=production HOSTNAME=127.0.0.1 \
  BACKEND_URL=http://127.0.0.1:8401 pm2 start server.js --name mv-front

pm2 save
```

Then prove the environment arrived intact. This reads the running process's own `/proc` and
compares it with the file, by length and sha256 - never printing a secret:

```sh
BACKPID=$(pm2 pid mv-back | tr -d '[:space:]')
python3 - "$BACK/run-api.env" "/proc/$BACKPID/environ" <<'ENVGUARD'
import hashlib, json, re, sys
def parse(path):
    out = {}
    for raw in open(path, encoding='utf-8', errors='replace'):
        m = re.match(r'^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$', raw.rstrip("\n"))
        if not m:
            continue
        v = m.group(2)
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
            v = v[1:-1]
        out[m.group(1)] = v
    return out
want = parse(sys.argv[1])
have = {}
for item in open(sys.argv[2], 'rb').read().split(b'\0'):
    if b'=' in item:
        k, v = item.split(b'=', 1)
        have[k.decode()] = v.decode('utf-8', 'replace')
def h(s):
    return hashlib.sha256(s.encode()).hexdigest()[:12] if s else '<absent>'
bad = []
for k in ('CONTROL_ACCOUNTS_JSON', 'TSAP_AUTH_SECRET', 'ADMIN_KEY'):
    if k not in want:
        continue
    if want[k] != have.get(k):
        bad.append(k)
    print('  %-22s file %d bytes sha %s | process %d bytes sha %s'
          % (k, len(want[k]), h(want[k]), len(have.get(k, '')), h(have.get(k))))
if bad:
    print('REFUSED: the launcher handed the app a different value for %s.' % ', '.join(bad))
    sys.exit(1)
json.loads(have['CONTROL_ACCOUNTS_JSON'])
print('ENV INTACT: CONTROL_ACCOUNTS_JSON reached the process byte-identical to the file and parses')
ENVGUARD
```

A mismatch here is a refusal, not a warning. The process will look healthy and the owner login will
be dead, which is the one failure a rebuild must not hand back.

**A carried env can also stop the app from booting at all, and the front will still look healthy.**
Measured on 2026-12-25 on the runner: the backend exited during startup with
`RuntimeError: CORS_ORIGINS allows local origins in production (http://127.0.0.1:3000,
http://localhost:3000, http://localhost:8000)` from `production_gates.validate_public_surface`
(`backend/production_gates.py:325`), because the carried file still listed the local origins. pm2
showed the app cycling, the front answered `/healthz` with 200 the whole time, and the only thing
that caught it was a request to the backend's own port. So after starting, wait for
`/api/health` to answer and refuse if it does not - do not read `pm2 start` as success. On a
rebuilt box `CORS_ORIGINS` must name the live origins (`https://manavivaha.in`,
`https://www.manavivaha.in`) and nothing local.

**The env must name every durable store, not just the root.** The next thing the same boot refused
with, measured on 2026-12-25: `RuntimeError: Production data paths resolve inside the code
directory (.../backend): CMS content -> .../backend/cms15.json; WhatsApp anti-abuse state ->
.../backend/wa_state.json; WhatsApp instance state -> .../backend/wa_pool_state.json; ad campaigns
-> .../backend/ads13.json; astrology records -> .../backend/astro13...; weekly showcase ->
.../backend/weekly_showcase.json` (`production_gates.py:83`, `assert_paths_outside_code`). A store
the environment does not name resolves beside the code, and a writable release tree is persistence:
the process could edit the file it runs. `backend/main.py:258-305` lists every path the gate checks,
43 of them; the variables that name them are on the live box's own `run-api.env`, so a rebuild must
carry that file whole rather than a hand-written subset. A half-filled env does not degrade, it
refuses to boot.

**`BACKEND_URL` on the front line is not optional either, and this document used to say the
opposite.** The Next build bakes an API proxy into `.next/routes-manifest.json` with a hard-coded
upstream such as `http://127.0.0.1:8018`, and `server.js` itself reads only `PORT`, `HOSTNAME`,
`NODE_ENV`, `KEEP_ALIVE_TIMEOUT` and `__NEXT_PRIVATE_STANDALONE_CONFIG`. That much is true, and
it is why `/api` through the front's port answers 500 with `ECONNREFUSED 127.0.0.1:8018` on a
rebuilt box: production never uses that path, because Caddy sends `/api/*` straight to the
backend.

But fourteen frontend modules read `process.env.BACKEND_URL` **at request time**, not at build
time: the caste hubs, the vendor pages, the profile pages, the search page, the pricing page,
both safety pages, both org layouts, `lib/member-session.ts`, `lib/control-session.ts` and
`proxy.ts`. With `BACKEND_URL` unset they fall back to `http://localhost:8000`, and the box's own
flip preflight refuses a front without it: "new front has no BACKEND_URL in its environment;
server-side fetches would fall back to localhost:8000" (`mv-preflight-flip.sh:126-129`). It is
the variable a restorer must export, and it must name the backend's port.

### Make pm2 survive a reboot, and make systemd own the daemon

pm2 survives a reboot only if its boot hook is installed AND the unit that hook belongs to has
actually run. Those are two different things, and this document used to concede the first one was
missing and then never fix it, so a rebuilt box came back with nothing running.

```sh
exit                                        # back to root
pm2 startup systemd -u manavivaha --hp /home/manavivaha
```

That writes `/etc/systemd/system/pm2-manavivaha.service` - the same unit name the live box has -
with `User=manavivaha`, `PM2_HOME=/home/manavivaha/.pm2` and `ExecStart=<pm2> resurrect`. Now
hand the daemon to it, rather than leaving a hand-started daemon beside a unit that has never
run:

```sh
sudo -iu manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 save
sudo -iu manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 kill
systemctl enable pm2-manavivaha
systemctl start pm2-manavivaha
```

The site is down between `pm2 kill` and `systemctl start`. Expect seconds.

**The trap this avoids is the live box's own state**, and it is worth knowing because it is what
you would get by stopping here. On 22 December that box had `pm2-manavivaha.service` installed and
enabled, `WantedBy=multi-user.target`, `ExecStart=pm2 resurrect`, `Restart=on-failure` - and
`systemctl show pm2-manavivaha` answered `ActiveState=inactive`, `MainPID=0`, a unit that had
never run since it was installed. The daemon serving the site had been started by hand, was not
systemd's child, and `systemctl stop pm2-manavivaha` and `systemctl restart pm2-manavivaha` both
returned success and did nothing.

**And the same trap in the other direction is the one that matters on a rebuild**: a pm2 command
run as the wrong user talks to a different daemon. `mv-pm2.sh:2-4` says it in one line, and it
belongs here: "as ubuntu that talks to the ubuntu daemon, which is empty since the move, so the
command would report success while nothing restarted." A `pm2 pid` or a `pm2 restart` as `root`
or `ubuntu` prints an empty list, exits 0, and changes nothing. The check that talks to the
daemon actually serving the site names the user and the PM2_HOME every time:

```sh
systemctl is-enabled pm2-manavivaha                              # enabled
systemctl show -p ActiveState -p MainPID pm2-manavivaha          # active, MainPID non-zero
sudo -iu manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 pid   # the God Daemon pid
sudo -iu manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 list  # mv-back and mv-front online
```

`MainPID` must equal the pid `pm2 pid` prints. If it does not, the unit is not running the daemon
that serves the site, and every `systemctl` answer about pm2 is theatre.

### Prove it, all six. A page that renders is not proof.

| check | command | expected |
| --- | --- | --- |
| front alive | `curl -s localhost:3401/healthz` | `buildId` is `${SHA:0:8}` on `dd05420d` and the full `$SHA` on current releases (see section 3) |
| home page | `curl -s -o /dev/null -w '%{http_code}' localhost:3401/` | 200, about 200KB |
| front reaches the backend | the block below | the caste hub does NOT print its no-count fallback |
| backend alive | `curl -s localhost:8401/api/health` | `"service":"manavivaha-api"` |
| member session | the login command below, on the backend port | `success:true` and `mv_member_session` set |
| public edge | `curl -sS https://manavivaha.in/api/health` | `"service":"manavivaha-api"`, over a real certificate |

**The third row used to be `curl -s localhost:3401/castes/kapu-bride` expecting 200, labelled
"front reaches the backend". It cannot fail.** That page reads `process.env.BACKEND_URL ||
"http://localhost:8000"` at request time, and `loadCommunitySnapshot` is written so a dead
backend still renders the page: the count is simply absent and the page prints "The current count
is not available right now" (or its Telugu equivalent). With `BACKEND_URL` unset it returns 200
and about 130KB against a port nothing listens on, which is exactly the failure it was supposed to
catch. The check below fails when the backend is dead, when `BACKEND_URL` is unset, and when it
names the wrong port:

```sh
code=$(curl -s -o /tmp/caste.html -w '%{http_code}' localhost:3401/castes/kapu-bride)
body=$(cat /tmp/caste.html)
if [ "$code" != 200 ]; then
  echo "FAIL: the caste hub answered $code"
elif printf '%s' "$body" | grep -qE 'count is not available right now|లెక్క ఇప్పుడు అందుబాటులో లేదు'; then
  echo "FAIL: the front could not read the backend, so the page printed its no-count fallback"
else
  echo "PASS: the front read the backend and rendered a count"
fi
```

Run it as the first request after the front starts: the snapshot is cached for five minutes per
community, so a stale success can outlive a backend that has since died.

**`/api/health`'s `release` field is the environment's `RELEASE_ID`, not the tree that is
running.** `backend/main.py` takes `RELEASE_ID` from the environment when it is set, and the
archive's `run-api.env` carries the release that was live when the backup was taken. A host
rebuilt from that archive therefore answers with the old release id while running the new tree:
on 2026-12-22 a rebuild of `dd05420d` answered `"release":"1ea1d81f..."`, the archive's, and
`"version":"2.2-hardened"` either way. Use `/api/health` to prove the process is alive and
answering. Never use it to decide which code you are running: that comes from `BUILD_SHA` and
`BUILD_ID` in the tree you extracted, and from the release id the archive recorded in
`MANIFEST.txt`. (This paragraph used to send you to "the release id in the archive's name", which
is a timestamp; section 3 is where the id actually survives.)

**You cannot log in as an existing member.** Passwords are PBKDF2 hashes and are not recoverable,
which is correct, but it means "log in and check" is not a check a restorer can perform. To prove
the session path, add a fixture member to the restored store **before the backend starts** (if it
is already running, stop it first: it holds the store in memory and rewrites it on shutdown), then
start it and log in as that member:

```sh
# stop the backend first: it holds the store in memory and flushes on shutdown
python3 - "$R/restored/data/state/data_db.json" <<'PY'
import json, hashlib, sys
p = sys.argv[1]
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

Then log in and read one page of search with the session, on the backend port:

```sh
curl -s -c /tmp/mv-cookies -X POST localhost:8401/api/auth/login-password \
  -H 'content-type: application/json' \
  -d '{"phone":"9000000123","password":"ColdTest123!"}'
grep -c mv_member_session /tmp/mv-cookies                     # 1
curl -s -b /tmp/mv-cookies 'localhost:8401/api/search?limit=1' | head -c 300
```

`success:true`, the cookie, and a search result that is not an error: that is the database being
read, not just served.

### The end-to-end criterion, which is the only one that involves the domain

Every check above uses `localhost`, and a box that passes all of them can still be dark. This is
the one that proves the whole chain - DNS, the cloud firewall, ufw, Caddy, TLS, the front, the
backend - and it fails at whichever of them is wrong:

```sh
curl -sS -o /dev/null -w '%{http_code}\n' https://manavivaha.in/healthz          # 200
curl -sS https://manavivaha.in/api/health | grep -o '"service":"manavivaha-api"' # the marker
curl -sS -o /dev/null -w '%{http_code}\n' https://www.manavivaha.in/             # 200, same cert
echo | openssl s_client -connect manavivaha.in:443 -servername manavivaha.in 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates
```

A 502 on the first or second line is Caddy answering for a dead upstream (the backend or the
front); a certificate error or a timeout is DNS, a closed port or Caddy never getting a
certificate. `notAfter` on the last line is the certificate's real expiry, issued by Let's
Encrypt, not something you configured.

**The first https attempt can fail for about thirty seconds, and that is expected.** Caddy answers
`systemctl is-active` as soon as it starts and obtains the certificate afterwards, over port 80 or
443. A failure in that first half-minute is the certificate arriving, not a broken config. Watch it
instead of editing anything:

```sh
journalctl -u caddy -n 50 --no-pager | grep -iE 'certificate|obtain|acme|challenge'
```

## 7b. The flip scripts live in `/home/ubuntu/bin/`, and the flip refuses without them

A rebuilt box can serve the site with none of these. It cannot **flip** to a new release without
them, and the failure is not a graceful one: `mv-flip.sh` calls eleven files by absolute path from
`/home/ubuntu/bin/`, so a missing one stops a deploy rather than degrading it.

The user, the PM2_HOME, `/var/lib/manavivaha/reports` and the clone at
`/home/ubuntu/shubhalagnam` are section 1. What is left is the scripts themselves.

### Where to install from: the archive, not the repository

| what | in the archive | in the repo at this commit | on the box |
| --- | --- | --- | --- |
| the scripts | `restored/host/bin` (37 files) | `deploy/host/` (27 files) | `/home/ubuntu/bin/` |
| the units | `restored/host/systemd` (`mv-*.service`, `mv-*.timer`, `pm2-*.service`, with drop-ins) | none | `/etc/systemd/system/` |
| `mv-log-rotate.sh` | `restored/host/localbin` | none | `/usr/local/bin/` |
| `migrations.manifest.json` | `restored/host/bin` | `deploy/host/migrations.manifest.json` | `/home/ubuntu/bin/` |

**Install from `restored/host/bin`.** It is the only complete copy: 37 files, written by the box
itself. The repository holds 27 files in `deploy/host`, and `deploy/host/BOX-ONLY-SCRIPTS.md`
lists the box scripts with no repo counterpart. That list was written on 2026-12-23 before the
parity merge, so two of its counts drifted: recounted on 2026-12-24 it carries **31 script
names, 11 of which have a file of that name in the repo and 20 of which are still only in the
archive** (`mv-eco.py`, `mv-flip-guard.sh`, `mv-flip-abort.sh`,
`mv-backswap.sh`, `mv-release-retention.sh`, `mv-flip-front.sh`, `mv-ownership-guard.py`,
`mv-build-capped.sh`, `mv-unit-alert.sh`, `mv-backup-watchdog.sh`, `mv-rollback-test.sh` and the
rest of tiers 2 to 5). Copying `deploy/host/` alone gives you a box that can serve and cannot
flip, or that flips until it reaches a script nobody installed.

```sh
install -d -o root -g root -m 0755 /home/ubuntu/bin
cp -a "$R/restored/host/bin/." /home/ubuntu/bin/
cp -a "$R/restored/host/localbin/." /usr/local/bin/
# the units, EXCEPT pm2-*.service: section 7's pm2 startup wrote one for THIS box's pm2
# path, and the archived one names /usr/lib/node_modules/pm2/bin/pm2, which is not here
for u in "$R/restored/host/systemd/"*; do
  case "$(basename "$u")" in
    pm2-*.service|pm2-*.service.d) echo "skipped $(basename "$u"): the generated unit names this box's pm2"; continue ;;
  esac
  cp -a "$u" /etc/systemd/system/
done
chmod 0755 /home/ubuntu/bin/*.sh /home/ubuntu/bin/*.py 2>/dev/null
systemctl daemon-reload
```

**Why the `pm2-*.service` exclusion is load-bearing, and the one line that proves it held.** The
archive's `pm2-manavivaha.service` is the live box's own unit, and its `ExecStart` is
`/usr/lib/node_modules/pm2/bin/pm2 resurrect` (`PM2-REBOOT-SURVIVAL.md:11`), which is where pm2
lives when it comes from the distro package. On this box pm2 came from the node tarball and lives
at `/opt/node-v22.24.0-linux-x64/bin/pm2`, so copying the archived unit over the generated one
replaces a unit that starts with one whose binary does not exist, and the reboot survival section
7 just proved fails silently at the first boot. Copy it over and nothing complains until the box
comes back with nothing running.

```sh
# the unit that is left must name a pm2 that exists on this box
unit=/etc/systemd/system/pm2-manavivaha.service
grep -h '^ExecStart=' "$unit"
bin=$(sed -n 's/^ExecStart=\([^ ]*\).*/\1/p' "$unit")
test -x "$bin" || echo "STOP: $unit names $bin, which is not executable here"
systemctl is-enabled pm2-manavivaha        # enabled
systemctl show -p MainPID --value pm2-manavivaha   # unchanged, non-zero
```

**Then prove the copies agree with the repository, because a copy nobody compared is a copy you
are guessing about.** `deploy/host/test_deploy_parity.sh` compares fourteen pairs and takes the
archive as its box side:

```sh
/home/ubuntu/shubhalagnam/deploy/host/test_deploy_parity.sh --box-root /home/ubuntu/bin
```

Exit 0 means every pair is byte-identical, 1 means at least one differs (both sides printed), 2
means a box copy could not be read, which is not the same as agreeing. If a pair differs, the
archive is older than the repo or the repo is older than the box: decide which one you are
installing, and say so in the deploy record, because the next person will hit the same line.

### The dependency set, read from the scripts rather than from a list someone wrote down

Every path here is resolved by the flip path and must exist under `/home/ubuntu/bin/`:

- `mv-flip.sh` calls: `mv-migrate-apply.py`, `mv-migration-gate.py`, `migrations.manifest.json`,
  `mv-pm2.sh`, `mv-postflip-checks.sh`, `mv-postflip-pages.py`, `mv-preflight-flip.sh`,
  `mv-release-drift.sh`, `mv-store-count.py`, `mv-verify-tree.sh`, `store_subset.py`
- `mv-postflip-checks.sh` calls: `mv-store-count.py`, `store_subset.py`
- `mv-flip-finish.sh` calls: `mv-pm2.sh`, `mv-postflip-checks.sh`
- `mv-flip-refusals.sh` reads `/etc/caddy/Caddyfile` and writes a backup beside it

That is eleven files under `/home/ubuntu/bin/`, not ten. An earlier version of this paragraph said
ten and then listed eleven.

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

### Two things a flip needs, and section 7 already created both

- **The release's own `run-api.sh`.** Section 7 rewrites its three paths and installs it into
  `$BACK/run-api.sh`. Without it, `mv-migrate-apply.py:98` cannot name the interpreter and
  `build-release.sh:164-165` dies with "could not read the venv python".
- **The ecosystem files the flip is invoked with.** `mv-flip.sh` takes four as arguments (new
  front, new back, rollback front, rollback back). Section 7 writes the first colour's two from
  `run-api.env`. From the second deploy onward `mv-eco.py` derives a new pair from a previous one,
  and it must be told which one, because its default is hardcoded to a colour this box has never
  run and it dies at line 52 without it:

  ```sh
  # from the second deploy onward: the new colour's ecos, derived from the colour it replaces
  python3 /home/ubuntu/bin/mv-eco.py <full-40-char-sha> <new-front-port> <new-back-port> \
    --from-front /home/ubuntu/eco-front-<previous-sha8>.json \
    --from-back  /home/ubuntu/eco-back-<previous-sha8>.json
  ```

  The same two port numbers then go to `mv-flip.sh`, where they bind `NF_PORT` and `NB_PORT`
  (`mv-flip.sh:12,21`). Neither is a step that degrades: without the ecos the flip cannot be
  invoked at all, and a box that has both but no `mv-eco.py` can flip exactly once.

## 8. The counts will look wrong and are not

`/api/stats` reports only approved profiles. On 2026-12-22 the archive held 21 members, of which
**2 were approved and 19 sat in the review queue**, so the public stats said `profiles_count: 2`
and a search returned 2 results. That is the real state of the data, not a failed restore.

Confirm the real count from the store itself, not from the public pages:

```sh
python3 -c "import json;d=json.load(open('$R/restored/data/state/data_db.json'));print(len(d['users']),'members')"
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
  validated but never loaded. Section 6b and section 7's end-to-end criterion are the steps that
  would prove it; they have not been run on a fresh instance, so treat them as the procedure and
  not as a measurement.
- **A reboot.** Nothing here has been proved by rebooting a rebuilt box: `pm2 startup` and
  `systemctl start pm2-manavivaha` are the machinery, and only a reboot tests the boot path.
- **The flip, on a rebuilt box.** Section 7b installs what the flip calls and names the two
  artefacts it also needs. No flip has been run from a box built this way.
- **Provisioning time for the instance itself.** The 10m17s starts with a directory on a working
  machine. A cold OCI instance adds its own boot, DNS and certificate time on top.

## How this document was checked

Five passes, each against something outside the writer's head, because a document agrees with
whoever wrote it:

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
5. **Follow it cold, as a stranger on a dead box, on 2026-12-23**, against the tree at `89be6da`.
   That pass produced this revision: the tarball's top-level directory is `release-1` and the
   document assumed `release-<sha8>`; `npm` and `pm2` never reached `PATH`; no line had `sudo` on
   it and section 0 is all root work; nothing started Caddy and nothing said which user it runs
   as; the pm2 lines started a daemon the flip cannot see; `pm2 startup` was named and never run;
   the archive's `host/` was never mentioned; the copy step installed 27 repo files where the box
   has 37; the "front reaches the backend" check could not fail; there was no firewall, no DNS
   and no check that involved the domain; section 7b's four prerequisites were created nowhere;
   the env check passed a dirty env; and the release id was said to be in the archive's name,
   which is a timestamp. Every one of those was verified against the files named in the fix, not
   against a memory of them.

**Missing steps stop a person. Wrong steps are followed.** Both kinds were in this document. When
you find either, fix it here rather than working around it, because the workaround you invent at
3am is a step this document does not have and the next person will not know about.

## If it does not work

| symptom | cause | fix |
| --- | --- | --- |
| `Production persistence cannot use ... /tmp` | root under `/tmp` | use `/home/<user>/...` |
| `APP_ENV is not set, so this process cannot say what kind of deployment it is` | the archive's env has no `APP_ENV` | set `APP_ENV=production` (section 5) |
| `Token-version state cannot be read` | `TSAP_TOKEN_VERSIONS_FILE` points at the old box | point it inside `MANA_VIVAHA_STATE_DIR` |
| backend exits with no message | a path in the env still names the old box | the section 5 check must print `0 path(s) outside` |
| `ModuleNotFoundError: No module named 'backend'` | started without `cd` to the release root | start from `cd "$BACK"` |
| `/api/health` 500 through the front's port | the baked proxy at `127.0.0.1:8018`, which production does not use | route `/api/*` to the backend (section 6) |
| the caste hub prints "The current count is not available right now" | the front has no `BACKEND_URL`, or it names the wrong port | export it on the `pm2 start` line (section 7) |
| `pm2` commands succeed and nothing restarts | you are talking to another user's daemon | `sudo -iu manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 ...` |
| Caddy is active and https still fails | port 80 or 443 closed, or no DNS record | section 6b, then `journalctl -u caddy -n 50` |
| `tar: release-dd05420d/BUILD_ID: No such file or directory` | the tarball's top-level directory is `release-1`, not `release-<sha8>` | extract with `--strip-components=1` into `release-$S8` (section 3) |
| public stats show 2 of 21 | 19 members are pending review | not a fault; see section 8 |
