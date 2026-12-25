# Rebuilding Manavivaha: the ordered run

This is the order, not the explanation. `REBUILD-A-DEAD-BOX.md` says why each step exists and
what breaks without it; this file says what to run, what to look at afterwards, and what a
failure here does to the steps after it. Read both once before you start, then work from this.

**Who does what:** steps 1 to 9 are root work (`sudo -i`). Step 10 is where you leave the root
shell, because the site runs as the unprivileged `manavivaha` user and a pm2 command run as root
talks to a daemon that is not serving anything.

**Time:** ten minutes of work and about two of waiting on a warm box; plan for twenty on a cold
network, where the wheel download and the Node build dominate.

**Have these four in hand before step 1, or the run stops somewhere expensive:**

1. The newest `data-YYYYMMDDTHHMMSSZ.tar.gz.enc` **and** its `.sha256`, downloaded from the
   owner's Drive. Without the sidecar the restore refuses, correctly.
2. The backup key, from the owner's password manager, item named
   `Manavivaha backup encryption key (openssl AES-256, do not delete)`. No command can fetch it.
3. An Ubuntu 22.04 x86 instance with root and a public IPv4, and the SSH key you will log in with.
4. Control of the name's DNS. The Caddyfile serves `manavivaha.in` and `www.manavivaha.in`, and
   a name with no A record gets no certificate.

**Write these down as you go, because they are the handover:** the archive's timestamp and age
(step 4), the release sha (step 5), which source you chose at step 0, and every check that did
not pass.

---

## Step 0. Decide which source you are rebuilding from, and say it out loud

The two sources do not give the same box. Choose before you type anything, because the answer
changes steps 4 and 12 and cannot be changed afterwards without starting over.

| | **Rebuild from the encrypted archive** | **Rebuild from the repository alone** |
| --- | --- | --- |
| What you get | data, the env file with its secrets, the release launcher, **and `restored/host/`**: every script in `/home/ubuntu/bin`, `mv-log-rotate.sh`, and the `mv-*.service` / `mv-*.timer` / `pm2-*.service` units with their drop-ins | data only if you also have a release asset; no env, no launcher, no scripts, no units |
| Can it serve the site | yes | yes, once you reconstruct an env |
| Can it **flip** to a new release | yes | no, until you recreate 20 scripts the repo does not hold (`deploy/host/BOX-ONLY-SCRIPTS.md`) |
| Can it back itself up, snapshot before a change, test a rollback, rotate logs, alert on a failed unit | yes | no |
| Is it a recovery | **yes** | a site that serves and cannot look after itself |

**Only the archive path is a recovery.** If you have no archive, the honest statement at the end
is "the site is up and the box cannot be deployed to or backed up", plus the list of tiers from
`BOX-ONLY-SCRIPTS.md` you did not reach. Do not describe a repository-only rebuild as a rebuild.

Check: write the answer down, with the archive's filename and age, before step 1.

---

## Step 1. The instance

A fresh Ubuntu 22.04, x86_64, with a public IPv4, and root through `sudo`.

Check, on the box:

```sh
lsb_release -ds && uname -m && id -u && curl -s https://ifconfig.me; echo
```

You want `Ubuntu 22.04.x LTS`, `x86_64`, `0`, and a public address.

**If it fails:** `uname -m` = `aarch64` means step 2's Node and Caddy URLs are wrong for the box
(they are `linux-x64` and `linux_amd64`); stop and get an x86 instance rather than mixing
architectures on a recovery. No public address means step 9 cannot get a certificate, so nothing
after it can be proved.

---

## Step 2. Packages, in this order

```sh
apt-get update && apt-get install -y curl git ca-certificates openssl python3 ffmpeg \
  software-properties-common sudo ufw
add-apt-repository -y ppa:deadsnakes/ppa && apt-get update
apt-get install -y python3.11 python3.11-venv
curl -fsSL https://nodejs.org/dist/v22.24.0/node-v22.24.0-linux-x64.tar.gz | tar -xz -C /opt
for b in node npm npx; do ln -sf "/opt/node-v22.24.0-linux-x64/bin/$b" "/usr/local/bin/$b"; done
curl -fsSL -o /tmp/caddy.tar.gz \
  https://github.com/caddyserver/caddy/releases/download/v2.11.4/caddy_2.11.4_linux_amd64.tar.gz
tar -xzf /tmp/caddy.tar.gz -C /usr/local/bin caddy && caddy version
npm install -g pm2
ln -sf /opt/node-v22.24.0-linux-x64/bin/pm2 /usr/local/bin/pm2
```

Check:

```sh
command -v node npm npx pm2      # four lines, all under /usr/local/bin
pm2 --version                    # a version number
python3.11 -V && openssl version && ffmpeg -version | head -1
dpkg -l caddy 2>/dev/null | tail -1   # empty on a clean image
```

**If it fails:** `npm: command not found` means the `npm` symlink is missing, and every pm2 step
later fails with the same message, so fix it here rather than at step 10. `python3.11: not found`
means the PPA did not add; the venv in step 6 cannot be made and the backend never starts.
A `caddy` package line that is not empty means the image ran `cloud-init.yaml`: run
`systemctl disable --now caddy` before step 8 or the unit you write there cannot bind 80/443.

---

## Step 3. Filesystem, app user, and the four things the flip expects

```sh
R=/home/ubuntu/rebuild-$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p "$R" && cd "$R"
umask 077
useradd --create-home --shell /bin/bash manavivaha
install -d -o manavivaha -g manavivaha -m 0700 /home/manavivaha/.pm2
install -d -o root -g root -m 0700 /var/lib/manavivaha/reports
sudo -u ubuntu git clone https://github.com/charanpendota98-prog/shubhalagnam.git \
  /home/ubuntu/shubhalagnam
```

Check:

```sh
ls -ld "$R" /home/manavivaha/.pm2 /var/lib/manavivaha/reports /home/ubuntu/shubhalagnam
git -C /home/ubuntu/shubhalagnam rev-list --count HEAD    # a number, not "shallow"
```

**If it fails:** a shallow clone makes the flip's drift line report `unknown` instead of a count,
so nothing fails and nothing is measured; re-clone without `--depth`. No `manavivaha` user means
`mv-pm2.sh` cannot run and the flip reports success while nothing restarts.

---

## Step 4. The data: the archive, its sidecar, the key

Copy **both** files from the owner's Drive onto the box, then:

```sh
cd "$R"
sha256sum -c data-<stamp>.tar.gz.enc.sha256        # OK, or stop
umask 077
read -rs -p "paste the backup key, then Enter: " MV_KEY && printf '%s\n' "$MV_KEY" > "$R/backup-key"
unset MV_KEY && chmod 600 "$R/backup-key" && test -s "$R/backup-key"
bash /home/ubuntu/shubhalagnam/ops/restore/mv-restore.sh \
  --archive "$R/data-<stamp>.tar.gz.enc" --key "$R/backup-key" --dest "$R/restored"
```

Check: the output ends `RESTORE PASSED`, and the counts it prints (members, media_files,
media_bytes, photos, store files, the six `count.*` lines) each say `restored N, manifest N`.

**If it fails:** a sidecar mismatch means the file did not survive the copy; nothing was
decrypted, so re-copy rather than re-keying. `REFUSING: no sidecar` is a stop, not a warning: the
hash is the only truncation check this format has. `RESTORE FAILED` names the collection that
disagrees; that is a bad archive, and steps 5 to 12 cannot fix it. Do not fall back to the
plain `.tar.gz` that opens without a key: it carries unencrypted member data and live secrets.

**If you are rebuilding from the repo alone:** you have no archive, so you have no data, no env
and no `restored/host/`. Stop and say so; steps 5 to 12 will produce a site with an empty store.

---

## Step 5. The release the archive names

```sh
grep -oE 'manavivaha-(back|front)-[0-9a-f]{8}' "$R/restored/MANIFEST.txt" | sort -u
SHA8=<the eight characters you just read>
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
echo "tag=$TAG sha=$SHA"
BASE="https://github.com/$REPO/releases/download/$TAG"
curl -fsSL -o "release-$SHA.tar.gz"        "$BASE/release-$SHA.tar.gz"
curl -fsSL -o "release-$SHA.tar.gz.sha256" "$BASE/release-$SHA.tar.gz.sha256"
# If the download 404s, the repository has gone private. It needs a token with repo read, and the
# owner holds one; ask for it rather than minting your own. Use it without putting it in history:
#   read -rs -p 'token: ' GH_TOKEN && export GH_TOKEN
#   curl -fsSL -H "Authorization: Bearer $GH_TOKEN" -o "release-$SHA.tar.gz" "$BASE/release-$SHA.tar.gz"
sha256sum -c "release-$SHA.tar.gz.sha256"
S8=${SHA:0:8}
mkdir -p "release-$S8"
tar -xzf "release-$SHA.tar.gz" -C "release-$S8" --strip-components=1
test -s "release-$S8/BUILD_ID" || { echo "extraction produced no BUILD_ID"; exit 1; }
cat "release-$S8/BUILD_ID" "release-$S8/BUILD_SHA"
```

Check: the tag resolves, the sidecar says `OK`, the extraction produced `BUILD_ID`, and
`BUILD_SHA` equals `$SHA`. `BUILD_ID` is the full sha on current builds and eight characters on
older ones (dd05420d is eight); compare it to `${SHA:0:8}` or `$SHA`, never to one of them alone.

**If it fails:** an empty `TAG` means no published asset for that release, and a rebuild cannot be
improvised from a build on this box. A tarball whose top-level directory is not the one you
stripped is not a problem as long as you passed `--strip-components=1`; that is why it is there.

---

## Step 6. The Python environment

```sh
python3.11 -m venv "$R/venv"
"$R/venv/bin/pip" install -q --upgrade pip
"$R/venv/bin/pip" install -q -r "$R/release-$S8/backend/requirements.txt"
chmod -R go+rX "$R/release-$S8" "$R/venv"
```

Check: `"$R/venv/bin/python" -c 'import fastapi, uvicorn; print("ok")'` prints `ok`.

**If it fails:** on a 1 GB box the install can be killed for memory; retry with
`pip install --no-cache-dir` once, and if it still dies, add swap rather than skipping a package.
A missing `python3.11` here is step 2's failure arriving late.

---

## Step 7. The env file: copy, set four, rewrite the rest, then check

```sh
cp "$R/restored/env/run-api.env" "$R/run-api.env" && chmod 600 "$R/run-api.env"
```

Set the four the process refuses to start without (`MANA_VIVAHA_PERSISTENT_ROOT=$R/restored/data`,
`MANA_VIVAHA_STATE_DIR=$R/restored/data/state`, `TSAP_DB_FILE=$R/restored/data/state/data_db.json`,
`APP_ENV=production`), then rewrite the archive's absolute paths with the block in
`REBUILD-A-DEAD-BOX.md` section 5, then run the check there.

Check: the rewrite prints `N value(s) rewritten, 0 outside <R>`, and the check prints
`0 path(s) outside <R>` plus, if the archive names a release directory,
`RELEASE PATH (allowed, outside the durable root)` for those values only.

**If it fails:** the check names each offender. A path under the old durable root or
`/var/lib/manavivaha` means the rewrite did not run; a path under the old venv means the launcher
and the env disagree. Do not proceed: a half-rewritten env boots or refuses for reasons that read
like a broken restore.

---

## Step 8. The values that live only in the running process

Some settings were applied to the live process and are in no file. `PHOTO_QUALITY_V2` is the one
on record: `off` (default) / `shadow` / `enforce`, read from the environment by
`backend/main.py:9658`. If someone exported it and restarted the backend, it is in that process
and in the pm2 dump, and the next restart from systemd resurrects a process without it. A
rebuild from the archive therefore brings back the file's values and silently loses the rest.

**Read them off the old box before it is gone, or off the running process now:**

```sh
# as the app user, on the box that is still up
sudo -iu manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 list
sudo -iu manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 env <id>   # that process's environment
# or straight out of the kernel, when pm2 is not what you trust:
PID=$(pgrep -f 'uvicorn backend.main' | head -1)
sudo tr '\0' '\n' < /proc/$PID/environ | sort
```

Then diff that against the env file, and carry every key that is in the process and not in the
file:

```sh
PID=$(pgrep -f 'uvicorn backend.main' | head -1)
sudo tr '\0' '\n' < /proc/$PID/environ | sort > /tmp/proc.env
cut -d= -f1 "$R/run-api.env" | sort > /tmp/file.env
comm -23 <(cut -d= -f1 /tmp/proc.env) /tmp/file.env     # in the process, not in the file
```

**Restore them the way they will survive a restart**, which is in the env file the launcher
sources or in the ecosystem file the flip starts the app from, never as an `export` in your
shell:

```sh
grep -q '^PHOTO_QUALITY_V2=' "$R/run-api.env" || echo 'PHOTO_QUALITY_V2=<value read above>' >> "$R/run-api.env"
```

Check: after step 10's restart, `pm2 env <id> | grep PHOTO_QUALITY_V2` shows the value, and it
still shows it after `systemctl restart pm2-manavivaha`.

**If it fails:** a value that survives only until the next restart is worse than one that is
absent, because it looks applied during the acceptance checks and disappears at 3am on a reboot.
If you cannot read the old process (the box is already dead), say in the handover which keys you
could not recover, and do not guess a value for a flag that changes what members see.

---

## Step 9. Caddy: config, user, unit

```sh
grep -oE 'reverse_proxy localhost:[0-9]+' "$R/restored/env/Caddyfile" | sort -u
install -d -m 0755 /etc/caddy
cp "$R/restored/env/Caddyfile" /etc/caddy/Caddyfile
sed -i 's|localhost:<archive back port>|localhost:8401|g; s|localhost:<archive front port>|localhost:3401|g' /etc/caddy/Caddyfile
grep -oE 'reverse_proxy localhost:[0-9]+' /etc/caddy/Caddyfile | sort -u   # only 8401 and 3401
useradd --system --home /var/lib/caddy --shell /usr/sbin/nologin caddy 2>/dev/null || true
install -d -o caddy -g caddy -m 0750 /var/lib/caddy /var/log/caddy
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
```

then the `caddy.service` unit from section 6, then:

```sh
systemctl daemon-reload && systemctl enable --now caddy && systemctl is-active caddy
```

Check: `Valid configuration` from the validate, `active` from systemd, and
`stat -c '%U:%G %a' /var/log/caddy` says `caddy caddy 750`.

**If it fails:** `Valid configuration` proves the syntax and nothing else; a config with every
upstream pointed at a dead port validates cleanly. `active` proves the process, not the
certificate. Both are checked for real at step 12.

---

## Step 10. Firewall and the name

```sh
ufw --force default deny incoming && ufw --force default allow outgoing
ufw allow 22/tcp && ufw allow 80/tcp && ufw allow 443/tcp && ufw --force enable
ufw status verbose
curl -s -H 'Authorization: Bearer Oracle' http://169.254.169.254/opc/v2/vnics/ \
  | python3 -c 'import json,sys;print([v["publicIp"] for v in json.load(sys.stdin) if v.get("publicIp")])'
curl -fsS "https://dns.google/resolve?name=<the name>&type=A"
```

Plus the cloud side, which no command on the box can do: ingress TCP 80 and 443 from
`0.0.0.0/0`, and 22 from the operator's address only, in the VCN's security list or the NSG on
the instance's VNIC.

Check: `ufw status` lists 22/80/443, the metadata call prints the instance's public address, and
the DNS query returns the same address.

**If it fails:** ports open in both firewalls and still refusing from outside means the image
shipped its own `iptables` rules; read `iptables -S INPUT` before changing anything else. A name
that does not resolve to this box gets no certificate, and step 12's first line fails with a
certificate error that looks like a network problem.

---

## Step 11. Install the release as the two directories the deploy path expects

```sh
FRONT=/home/ubuntu/manavivaha-front-$S8
BACK=/home/ubuntu/manavivaha-back-$S8
rm -rf "$FRONT" "$BACK" && mkdir -p "$FRONT" "$BACK"
cp -a "$R/release-$S8/." "$FRONT/"
cp -a "$R/release-$S8/backend" "$BACK/backend"
install -m 600 "$R/run-api.env" "$BACK/run-api.env"
chown -R manavivaha:manavivaha "$FRONT" "$BACK"
chmod -R go+rX "$FRONT" "$BACK"
chmod 0755 "$R" "$R/restored"
chown -R manavivaha:manavivaha "$R/restored/data"
```

then the launcher rewrite (`run-api.sh`: old release dir, old venv python, old port), the two
ecosystem files written from `run-api.env`, and the readback assertions, all from section 7.

Check: `bash -n "$BACK/run-api.sh"` parses, the launcher names `$BACK`, `$R/venv/bin/python` and
`--port 8401`; the readback prints `OK` for both ecos; and
`sudo -u manavivaha test -r "$R/restored/data/state/data_db.json"` succeeds.

**If it fails:** a readback assertion is the file naming the wrong tree; the app starts and serves
the wrong release, which is harder to notice than a crash. A permission error reading the store
means the `chown`/`chmod` above did not run, and the backend will die on its first read.

---

## Step 12. Start it, prove it

```sh
sudo -iu manavivaha
export PM2_HOME=/home/manavivaha/.pm2
export PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
if grep -nEv '^[[:space:]]*(#|$|(export[[:space:]]+)?[A-Za-z_][A-Za-z0-9_]*=)' "$BACK/run-api.env"; then
  echo "REFUSED: the lines above are not KEY=value"; exit 1; fi
set -a; . "$BACK/run-api.env"; set +a
export PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
export PM2_HOME=/home/manavivaha/.pm2
cd "$BACK" && "$R/venv/bin/python" -m uvicorn backend.main:app \
  --app-dir "$BACK/backend" --host 127.0.0.1 --port 8401 --no-access-log
```

In the foreground first, so a refusal is readable. Then Ctrl-C and:

```sh
cd "$BACK" && pm2 start "$R/venv/bin/python" --name mv-back --interpreter none -- \
  -m uvicorn backend.main:app --app-dir "$BACK/backend" --host 127.0.0.1 --port 8401 --no-access-log
cd "$FRONT" && PORT=3401 NODE_ENV=production HOSTNAME=127.0.0.1 \
  BACKEND_URL=http://127.0.0.1:8401 pm2 start server.js --name mv-front
pm2 save
exit
pm2 startup systemd -u manavivaha --hp /home/manavivaha
sudo -iu manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 save
sudo -iu manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 kill
systemctl enable pm2-manavivaha && systemctl start pm2-manavivaha
```

The six checks, all of which must pass:

| check | command | expected |
| --- | --- | --- |
| front alive | `curl -s localhost:3401/healthz` | `{"status":"ok","service":"manavivaha-web","buildId":"<8 chars or the full sha>"}` |
| home page | `curl -s -o /dev/null -w '%{http_code}' localhost:3401/` | 200, about 200KB |
| front reaches the backend | the caste-hub block in section 7 | it does NOT print the no-count fallback |
| backend alive | `curl -s localhost:8401/api/health` | `"service":"manavivaha-api"`, `"status":"ok"`, `"version":"2.2-hardened"` |
| member session | the fixture login in section 7 | `success:true` and a `mv_member_session` line in the cookie jar |
| public edge | `curl -sS https://<the name>/api/health` | the same marker, over a certificate issued to that name |

and the daemon check that catches the split:

```sh
systemctl show -p ActiveState -p MainPID pm2-manavivaha
sudo -iu manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 pid    # must equal MainPID
```

**If it fails:** `ModuleNotFoundError: No module named 'backend'` means it was started without
`cd` to the release root. A 500 from `/api/health` on the front's port is the baked proxy at
`127.0.0.1:8018`, which production does not use. The caste hub printing its fallback means the
front has no `BACKEND_URL`. `MainPID` not equal to `pm2 pid` means systemd is not running the
daemon that serves the site, and every `systemctl` answer about pm2 is theatre.

---

## Step 13. The scripts that make it a box rather than a site

Only possible if step 0 chose the archive.

```sh
install -d -o root -g root -m 0755 /home/ubuntu/bin
cp -a "$R/restored/host/bin/." /home/ubuntu/bin/
cp -a "$R/restored/host/localbin/." /usr/local/bin/
for u in "$R/restored/host/systemd/"*; do
  case "$(basename "$u")" in
    pm2-*.service|pm2-*.service.d) echo "skipped $(basename "$u"): step 12 wrote this box's own"; continue ;;
  esac
  cp -a "$u" /etc/systemd/system/
done
chmod 0755 /home/ubuntu/bin/*.sh /home/ubuntu/bin/*.py 2>/dev/null
systemctl daemon-reload
grep -h '^ExecStart=' /etc/systemd/system/pm2-manavivaha.service
test -x "$(sed -n 's/^ExecStart=\([^ ]*\).*/\1/p' /etc/systemd/system/pm2-manavivaha.service)" \
  || echo "STOP: the unit names a pm2 that is not on this box"
/home/ubuntu/shubhalagnam/deploy/host/test_deploy_parity.sh --box-root /home/ubuntu/bin
```

Check: the parity test exits 0, the pm2 unit's `ExecStart` is the pm2 `command -v pm2` prints,
and `/home/ubuntu/bin` holds the archive's full set (37 on 2026-12-23), not the repo's 27.

**The flip runs the same comparison itself, so this line is a second opinion rather than the only
one.** `mv-flip.sh` calls `test_deploy_parity.sh --rev <sha>` in its static preflight, before
anything is started and before Caddy is touched, and refuses when the box's host scripts are not
the bytes that sha carries. That means `/home/ubuntu/bin/test_deploy_parity.sh` must be installed
with the other host scripts - if it is missing, the flip refuses rather than skipping the check.

**If it fails:** the archived `pm2-manavivaha.service` runs
`/usr/lib/node_modules/pm2/bin/pm2`, which does not exist when pm2 came from the npm prefix under
`/opt`; copying it over the unit step 12 generated gives a box that boots with nothing running.
Exit 1 from the parity test means the archive and the repo disagree on a script: decide which one
you are installing and say so in the handover, because the next deploy will hit the same line.

---

## Step 14. What is still not proved until you do it

- **A reboot.** `systemctl reboot`, then the same six checks. Only this proves the boot path.
- **A flip.** `mv-flip.sh` with the two ecos and the port pair. Until it runs, the box can serve
  and cannot be deployed to. Four pre-flight numbers are in `MOVING-TO-A-NEW-BOX.md` section 6:
  the two flip-script digests the box must match, `MV_MIN_AVAILABLE_MB=400` (the default is 300),
  the memory readings to log because there is no absolute SwapFree floor, and the artefact digest.
- **The certificate's renewal.** Caddy obtains it at step 12; renewal is a 30-day question.

Write the answers into the handover, and write down what you did not run.

---

## The three things that decide whether this run succeeded

1. The archive's age at step 4. That number is the data the owner lost, and it is said out loud
   before anything is rebuilt, not after.
2. `0 path(s) outside` at step 7. Everything after it assumes the env points at this box.
3. `MainPID` equal to `pm2 pid` at step 12. Everything systemd says about the site depends on it.
