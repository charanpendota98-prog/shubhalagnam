# Rebuilding Manavivaha: the ordered run

This file is the run order: every step in sequence, with its command, what to check afterwards, and
what a failure does to the steps after it. `REBUILD-A-DEAD-BOX.md` is the reasoning behind each step
and the two are meant to be read together - that file is not a pointer to this one, and this one is
not a replacement for it.

**Four rules, learned by replaying this runbook and watching it fail in ways that looked like
success. The first three are one lesson at three layers: a check that passes because it is not
checking the thing. The fourth is what that lesson looks like when the thing being checked is a
file.**

1. **A rebuild is not proven by processes running or by `/healthz`. It is proven by the backend
   answering `/api/health` and the owner logging in.** Two rebuilds this document was written
   after had every other check green: one where the carried env mangled the owner's password hash
   so `control_auth` failed closed with the site up, and one where the backend exited on a
   `CORS_ORIGINS` production gate while the front answered 200.
2. **An artefact must be cut from a sha whose gate has already finished green.** "A run exists" is
   not the check; "a run completed successfully on this exact sha" is, and a run in progress is not
   a gate.
3. **A document that describes a secret shows its shape, never its value, and never a truncation of
   the value.** The failure of the env-sourcing line can be told completely without one character
   of a hash: the value contains a dollar sign followed by a digit, the shell expands it, the JSON
   becomes unparseable, `control_auth` fails closed. That is the whole lesson.
4. **A file that differs from the one you are landing on because your branch is behind is not a
   file your branch owns.** Rebuilding from a tree - or reconciling one - by taking "my version" of
   every path whose content differs looks like a merge and behaves like a revert: it takes the
   other side's newer work on files you never touched. On this repository that mistake would have
   carried away `backend/main.py`, `deploy/build/build-release.sh`, the frontend, `ci.yml` and
   `release-artifact.yml` in one commit. Compare against the base, not against the other side, and
   keep only the paths your own work changed.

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

On Oracle Cloud's Always Free tier - where this box runs - the x86 shape is
`VM.Standard.E2.1.Micro`: 1/8 OCPU and **1 GB of RAM**, two per tenancy, one availability domain
only. That is the same shape as production, so a free rebuild is representative rather than a
downgrade, and it is also the shape most likely to be killed during step 6's `pip install`. The Arm
shape (`VM.Standard.A1.Flex`, 2 OCPU / 12 GB free) is `aarch64` and this document's Node and Caddy
URLs do not fit it. "Out of host capacity" on the create is normal for Always Free and means retry
another availability domain or later, not that anything is wrong with the account.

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

Set the five values this box owns rather than the archive: `MANA_VIVAHA_PERSISTENT_ROOT=$R/restored/data`,
`MANA_VIVAHA_STATE_DIR=$R/restored/data/state`, `TSAP_DB_FILE=$R/restored/data/state/data_db.json`,
`APP_ENV=production`, and `PORT=8401`. The port is here, in the env, because that is the file the
launcher, the flip's eco files and every check below read it from; setting it in two places is how a
box ends up with the backend on one port and Caddy pointed at another. Then rewrite every absolute
path the archive carried. A half-rewritten env is
the failure this step exists to prevent: the backend boots against a store on a filesystem that is
not there, or refuses at a production gate naming a variable nobody set.

```sh
BACK=/home/ubuntu/manavivaha-back-$S8      # the directory step 11 installs the release into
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

Then check that every path landed where it should. `grep -c manavivaha-data` is not a check: a file
pointing at `/var/lib/manavivaha` or at an old release tree passes it, and there are about
forty-five path-bearing variables in `backend/`. This takes `$BACK` as a second argument because a
release path under it is legitimate - `$BACK` holds code, and only stores must sit inside the
durable root:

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

**First, look for a capture, because the process is a bad place to keep the only copy.**
`deploy/host/mv-capture-process-env.sh` writes the running backend's environment into the state
root as `process-env-<stamp>.json`, mode 0600, key names printed and values never printed. That
path matters: `backup39.state_files()` exports `*.json` and `*.jsonl` at the **top level** of
`MANA_VIVAHA_STATE_DIR`, so a capture taken before the box dies comes back with the archive as
`$R/restored/data/state/process-env-*.json`. If a capture exists, this step is a file read:

```sh
ls -t "$R/restored/data/state"/process-env-*.json 2>/dev/null | head -3
python3 - "$R/restored/data/state" <<'CAP'
import glob, json, os, sys
files = sorted(glob.glob(os.path.join(sys.argv[1], "process-env-*.json")), key=os.path.getmtime)
if not files:
    raise SystemExit("no capture in the archive: this step cannot be completed from the archive alone")
d = json.load(open(files[-1]))
print("newest capture:", os.path.basename(files[-1]), "taken", d.get("captured_at"), "app", d.get("app"))
print("keys:", ",".join(sorted(d.get("env") or {})))
CAP
```

**Run the capture while the old box is still up**, and treat "no capture and no live box" as values
lost rather than values defaulted:

```sh
# on the box that is still serving, as root or the app user; it never prints a value
/home/ubuntu/bin/mv-capture-process-env.sh
```

**Otherwise, read them off the old box before it is gone, or off the running process now:**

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
# The archive's Caddyfile names the ports the dead box used. On this box the front is 3xxx and the
# backend 8xxx, so rewrite by port family rather than by the literal old numbers, which you would
# otherwise have to read out of the file and type in by hand.
sed -i -E 's|localhost:3[0-9]{3}|localhost:3401|g; s|localhost:8[0-9]{3}|localhost:8401|g' \
  /etc/caddy/Caddyfile
grep -oE 'reverse_proxy localhost:[0-9]+' /etc/caddy/Caddyfile | sort -u   # only 3401 and 8401
useradd --system --home /var/lib/caddy --shell /usr/sbin/nologin caddy 2>/dev/null || true
install -d -o caddy -g caddy -m 0750 /var/lib/caddy /var/log/caddy
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
```

`caddy.service` is not in the archive: `restored/host/systemd` carries the `mv-*` and `pm2-*`
units and no Caddy unit, and the distro package on 22.04 is Caddy 2.4 while the box runs 2.11.4,
which is why step 2 installs the static binary. So write the unit. Caddy runs as its own
unprivileged `caddy` user with the one capability it needs to bind 443; the certificate and
autosave state live in `/var/lib/caddy`, and the access log the Caddyfile writes goes to
`/var/log/caddy`.

```sh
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

then the two ecosystem files written from `run-api.env`, and the readback that proves they name
this box's trees rather than the dead one's:

```sh
BACK_PORT=8401 FRONT_PORT=3401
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

The launcher itself is written at step 12, where it is started.

Check: `bash -n "$BACK/run-api.sh"` parses, the launcher names `$BACK`, `$R/venv/bin/python` and
`--port 8401`; the readback prints `OK` for both ecos; and
`sudo -u manavivaha test -r "$R/restored/data/state/data_db.json"` succeeds.

**If it fails:** a readback assertion is the file naming the wrong tree; the app starts and serves
the wrong release, which is harder to notice than a crash. A permission error reading the store
means the `chown`/`chmod` above did not run, and the backend will die on its first read.

---

## Step 12. Start it, prove it

**Do not source the env in your own shell.** `run-api.env` carries values with a dollar sign in
them, and a shell expands them: `$600000` becomes `$6` plus `00000`, the JSON in
`CONTROL_ACCOUNTS_JSON` stops parsing, `control_auth` returns `{}` and **fails closed** - the site
is up, `/healthz` is green, and no owner can log in. Under `set -u` it aborts instead. The box
never does this either: the release's own launcher sources the file inside the process pm2 starts,
which is why the file wins over the eco environment.

First quote every value, keeping the original beside it:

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

Then check the file holds nothing but assignments, and settle the four values that exist in more
than one file. **Each of these is read from the one place the other side also reads, and a
disagreement refuses with both values named** - the port, the two app names, and the front's backend
address. A recovery runbook is the worst place for a second copy, because the day it matters there is
nothing to compare against:

```sh
if grep -nEv '^[[:space:]]*(#|$|(export[[:space:]]+)?[A-Za-z_][A-Za-z0-9_]*=)' "$BACK/run-api.env"; then
  echo "REFUSED: the lines above are not KEY=value; sourcing them would run them"; exit 1; fi
BACK_APP=$(sed -n 's/^\(export \)\?name=//p' "$BACK/run-api.env" | head -1)
[ -n "$BACK_APP" ] || BACK_APP=manavivaha-backend-$S8   # the name build-release.sh writes; say which
echo "back app name: $BACK_APP$([ -n "$(sed -n 's/^\(export \)\?name=//p' "$BACK/run-api.env")" ] || echo ' (derived, the env carried none)')"
BACK_PORT=$(sed -n 's/^\(export \)\?PORT=//p' "$BACK/run-api.env" | head -1)
FRONT_PORT=3401
FRONT_APP=manavivaha-frontend-$S8
[ -n "$BACK_PORT" ] || { echo "REFUSED: run-api.env carries no PORT= line"; exit 1; }
if ! grep -q "localhost:$BACK_PORT" /etc/caddy/Caddyfile; then
  echo "REFUSED: Caddy does not point at the backend port the env names ($BACK_PORT). Caddy says:"
  grep -oE 'reverse_proxy localhost:[0-9]+' /etc/caddy/Caddyfile
  echo "  Fix the env or the Caddyfile, not both. Step 7 sets PORT, step 9 rewrites Caddy."
  exit 1
fi
echo "back: app=$BACK_APP port=$BACK_PORT | front: app=$FRONT_APP port=$FRONT_PORT"
```

Write the launcher the build writes, taking the port from that one variable:

```sh
cat > "$BACK/run-api.sh" <<LAUNCHER
#!/bin/bash
set -a
. $BACK/run-api.env
set +a
cd $BACK || exit 1
exec $R/venv/bin/python -m uvicorn backend.main:app \\
  --app-dir $BACK/backend --host 127.0.0.1 --port $BACK_PORT \\
  --no-access-log
LAUNCHER
chmod 755 "$BACK/run-api.sh"
```

Run it in the foreground once, so a refusal is readable, then Ctrl-C:

```sh
sudo -iu manavivaha
export PM2_HOME=/home/manavivaha/.pm2
export PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
"$BACK/run-api.sh"
```

The `cd $BACK` inside the launcher is load-bearing: the release ships a flat `backend/` directory,
so `backend.main` only resolves from the release root, and `--app-dir` alone is not enough. A good
boot prints `[REFERRAL] N users ki unique codes ready`, the `[QUEUE]` line, and
`Application startup complete`. A refusal here is one of the production gates, and they name
themselves: `CORS_ORIGINS allows local origins in production`, `Production data paths resolve
inside the code directory`, `Production storage path for <store> must be absolute and configured`.

Then start both under pm2, backend through the launcher:

```sh
cd "$BACK" && pm2 start "$BACK/run-api.sh" --name "$BACK_APP"
cd "$FRONT" && PORT="$FRONT_PORT" NODE_ENV=production HOSTNAME=127.0.0.1 \
  BACKEND_URL="http://127.0.0.1:$BACK_PORT" pm2 start server.js --name "$FRONT_APP"
pm2 save
exit
pm2 startup systemd -u manavivaha --hp /home/manavivaha
sudo -iu manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 save
sudo -iu manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 kill
systemctl enable pm2-manavivaha && systemctl start pm2-manavivaha
```

**Wait for the backend before believing anything, then prove the env arrived intact.** `pm2 start`
is not success: the app can exit during startup and pm2 will happily show it cycling.

```sh
for i in $(seq 1 30); do curl -fsS --max-time 3 "localhost:$BACK_PORT/api/health" >/dev/null && break; sleep 2; done
curl -fsS --max-time 5 "localhost:$BACK_PORT/api/health" >/dev/null || {
  echo "REFUSED: the backend never answered; pm2 logs $BACK_APP --lines 40 --nostream"; exit 1; }
pm2 jlist | python3 -c "import json,sys,os;a=[x for x in json.load(sys.stdin) if x['name']==os.environ['BACK_APP']][0];print(a['name'],a['pm2_env']['status'],'restarts',a['pm2_env']['restart_time']);assert a['pm2_env']['status']=='online'"
BACKPID=$(pm2 pid "$BACK_APP" | tr -d '[:space:]')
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

A mismatch here is a refusal, not a warning: the process will look healthy and the owner login
will be dead, which is the one failure a rebuild must not hand back.

The six checks, all of which must pass. The ports in them are the pair the block above settled
(`$FRONT_PORT` 3401, `$BACK_PORT` 8401) - if you changed the pair, change it in the env and the
Caddyfile and read it back from there, not from this table:

| check | command | expected |
| --- | --- | --- |
| front alive | `curl -s localhost:3401/healthz` | `{"status":"ok","service":"manavivaha-web","buildId":"<8 chars or the full sha>"}` |
| home page | `curl -s -o /dev/null -w '%{http_code}' localhost:3401/` | 200, about 200KB |
| front reaches the backend | Appendix A.1 | it does NOT print the no-count fallback |
| backend alive | `curl -s localhost:8401/api/health` | `"service":"manavivaha-api"`, `"status":"ok"`, `"version":"2.2-hardened"` |
| member session | Appendix A.2 | `success:true` and a `mv_member_session` line in the cookie jar |
| public edge | Appendix A.3 | the same marker, over a certificate issued to that name |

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
```

**And the two things no unit file does for you: install the key, and enable the timers.**
Step 4 pasted the key into the restore scratch, which is enough to OPEN an archive and not enough
to WRITE one. The service reads its own copy at the path its unit names. Without this block a
rebuilt box copies `mv-backup.timer` into place and never enables it, and every run that did fire
would fail closed on a missing key - hourly, silently, on the one box that exists because
something already went wrong.

```sh
install -d -o root -g root -m 0755 /etc/manavivaha
install -o root -g root -m 0400 "$R/backup-key" /etc/manavivaha/backup-enc.key
# Prove it is the KEY, not merely a file at the right path. The only authority on the key's value
# is whether it opens an archive this site actually made; a truncated paste passes `test -s` and
# fails at 03:00 on the one archive you need.
openssl enc -d -aes-256-cbc -pbkdf2 -pass file:/etc/manavivaha/backup-enc.key \
  -in "$R/data-<stamp>.tar.gz.enc" | tar -tz | head -3 \
  || echo "STOP: the installed key does not open the archive step 4 restored from"
sudo -u ubuntu test -r /etc/manavivaha/backup-enc.key \
  && echo "STOP: ubuntu can read the key; it should be root-only 0400"
for u in mv-backup.timer mv-plaintext-sweep.timer mv-backup-watchdog.timer; do
  [ -f "/etc/systemd/system/$u" ] && systemctl enable --now "$u"
done
systemctl list-timers 'mv-*' --no-pager
systemctl start mv-backup.service
systemctl show mv-backup.service -p ExecMainStatus -p Result -p ExecMainExitTimestamp
ls -1t /home/ubuntu/backups | head -2
```
grep -h '^ExecStart=' /etc/systemd/system/pm2-manavivaha.service
test -x "$(sed -n 's/^ExecStart=\([^ ]*\).*/\1/p' /etc/systemd/system/pm2-manavivaha.service)" \
  || echo "STOP: the unit names a pm2 that is not on this box"
/home/ubuntu/shubhalagnam/deploy/host/test_deploy_parity.sh --box-root /home/ubuntu/bin
```

**And check what you installed as the deploy path, because one guard lives in no tree.**
The box's `build-release.sh` carried a `provenance_check()` that read the release from GitHub and
refused to deploy when it could not, rather than trusting the bytes. `git log -S` finds that function
on no branch: it was never in a tree. So installing the merged `build-release.sh` removes it, and
nothing announces the removal. Whether a rebuild puts it back depends on one fact nobody has written
down - whether the archive's `host/bin` carries the box's own copy:

```sh
for f in /home/ubuntu/bin/build-release.sh \
         /home/ubuntu/shubhalagnam/deploy/build/build-release.sh; do
  [ -f "$f" ] || { echo "$f: absent"; continue; }
  printf '%s: %s provenance check(s), %s lines\n' "$f" "$(grep -c provenance "$f" || true)" "$(wc -l < "$f")"
done
```

**And one thing step 13 installs that you should know is temporary.**
`mv-backup.service.d/70-retention-override.conf` travels with the units, and it is a TEMPORARY
retention deviation (`KEEP_DAILY=96`) set on 2026-12-22 because the off-box upload gate is held
pending the owner's decision. Keep it while the gate is held - removing it today would cut
retention on a box that has no off-box copy. But when that gate opens it must be removed on the
box **and** from the archive's `host/systemd`, or every rebuild resurrects it and every archive's
MANIFEST reports `published_matches_copy=no` for as long as it lives. A deviation that travels
without a removal condition becomes permanent by accident.

Check, for the backup block: `systemctl list-timers 'mv-*'` shows a NEXT elapse for every timer
that exists on this box; `ExecMainStatus=0` and `Result=success` come from a run you started
yourself, not from a unit that merely looks enabled; and `/home/ubuntu/backups` holds a
`data-<stamp>.tar.gz.enc` whose stamp is that run. Then open that archive and read its MANIFEST,
because the failure this block exists for is a timer that looks enabled and a service that exits 0
having written nothing. If `mv-plaintext-sweep.timer` or `mv-backup-watchdog.timer` is absent from
`/etc/systemd/system/`, the archive you restored from predates it: say so in the handover, because
a box without `mv-plaintext-sweep.timer` is a box without the detector that found four plaintext
member stores on 26 December, and a box without `mv-backup-watchdog.timer` has nothing that
notices a stopped backup.

Check: the parity test exits 0, the pm2 unit's `ExecStart` is the pm2 `command -v pm2` prints,
`/home/ubuntu/bin` holds the archive's full set (37 on 2026-12-23), not the repo's 27, and **at least
one copy of `build-release.sh` on this box prints a provenance count above 0.** If every line prints
`0`, this rebuild has installed a deploy path that trusts any tarball it is handed: say so in the
handover in those words, because the box you rebuilt is not the box that was running - it is the box
with the check removed. The repair belongs in the tree (the function restored to
`deploy/build/build-release.sh` with a test that fails when the release cannot be read), not in this
document, and it is recorded as todo-01MANYRH3SBQDWT3HG0NEBWCN7.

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

**Before a flip: the release must carry `route-captures/expectations-<build>.txt`.** From the
release that carries #846, the flip runs the route comparison itself, and it reads a per-release
expectations file. Two consequences that stop a flip if nobody knows them:

- **The file is a release artefact, not a note.** Its name is
  `route-captures/expectations-<build>.txt`, where `<build>` is the build id of the release being
  flipped to. If it is absent, `mv-capture-routes.sh` prints that it does not exist and treats every
  change as undeclared, and because `/pricing` always churns - 130,567 bytes at capture and 130,390
  ten minutes later on the **same** colour on 2026-12-21 - the flip aborts at `/pricing` on a page
  nobody changed on purpose. That is fail-closed and it is correct; it is also a flip that stops for
  a reason that has nothing to do with the release.
- **A line is route, TAB, reason. A route with no reason is not honoured.** `mv-capture-routes.sh`
  treats a route listed without a reason as undeclared and refuses the exclusion, so a line carrying
  only a path looks like it declares something and declares nothing. Write the tab, and write the
  reason. The format is confirmed against the tree that carries #846: `expectations-EXAMPLE.txt`
  line 13 is `/pricing` with its reason, line 14 the same for `/en/pricing`.
- **The default route set already carries `/pricing` and `/en/pricing`** (`mv-capture-routes.sh`
  `DEFAULT_ROUTES`, and the flip's own `ROUTE_SET`). So this file is not how `/pricing` gets into the
  comparison - it is how the comparison is told that a change there is *expected*. Those are
  different jobs, and a reader who conflates them will think the file is optional.
- **The price check is its own step with its own abort, before the point of no return.** The flip
  runs the script in prices mode as a separate step (`PRICE_ROUTES`), and on failure it aborts
  *before the stop*, while the old colour is still fully serving. That is what makes it worth having:
  a pricing page that lost its plans stops the flip at a moment you can still walk away from.

So every release creates that file with at least these two lines, tab separated:

```
/pricing	Always churns: 130,567 bytes at capture and 130,390 ten minutes later on the same colour (2026-12-21). Covered by its own render-and-price check instead.
/en/pricing	Same as /pricing, for the English route.
```

**Why the flip runs this itself.** On 21 Dec the comparison that caught a changed sentence on
`/terms` was run **by hand**, by a person, over their own SSH session, between the Caddy move and
the finish. A guard that lives in a person works exactly as long as that person remembers. It is now
the flip's own step, it fails closed, and a changed route without a reason restores the Caddyfile
and aborts before the stop.

**What the price check does and does not prove.** `/pricing` is checked separately, in prices mode,
as its own step that aborts before the stop. It proves the page still renders a plan block with
visible text - it requires at least 40 characters of visible text and a marker from a small set that
includes a currency token. It does **not** prove the plan block survived in every case: the marker
set also contains the bare word `Free`, so a page that lost its plans but still shows "Free to join"
in marketing copy would pass. Treat it as "the pricing page is not empty and still reads like a
pricing page", not as "the prices are correct". The narrower marker lands in a later batch.
- **The certificate's renewal.** Caddy obtains it at step 12; renewal is a 30-day question.



### Confirming a dispatch, a run and a tag

**A dispatch or a tag is confirmed by finding its run id, never by reading on-screen text and never
by assuming a run exists.** This has cost this repository three separate times, with three
mechanisms and one shape:

- On 24 Dec a lane clicked the page's header "Run workflow" button instead of the dialog's submit, so
  nothing was requested. The screen then showed "Workflow run was successfully requested" - text left
  over from the previous dispatch - and it read that as confirmation until it went looking for a run
  and found none. A dispatch that visibly fails gets retried; a dispatch showing a stale success is
  indistinguishable from success unless somebody checks, and checking is what a busy person skips.
- A run was read as still in progress under an id that belonged to the **pull-request** run of a
  different sha, which had finished green twenty minutes earlier. The run that mattered was the push
  run on main, under a different id. A finished run watched under the wrong id reads as a stalled one.
- A damaged git pack produced a plausible merge result with two false conflicts: a merge that looked
  like work rather than like an error.

So:

```sh
# a dispatch is confirmed by the run id it created, with a created time after the click
gh run list --workflow=<file> --limit 5 --json databaseId,headSha,event,status,createdAt
# a run's state is read by its OWN id, and its sha and event are checked before anything is reported
gh run view <id> --json headSha,event,status,conclusion,createdAt
# a tag is confirmed by reading it back and comparing the sha it points at
git ls-remote --tags origin 'artifact-*' | tail -5
```

- No run id with a creation time after the click means the dispatch did not happen, whatever the page
  said.
- If an id was quoted to you from an earlier message, confirm it names the sha and the event you think
  it does before reporting anything about it.
- A tag that exists is not yet evidence that an artefact will: the release workflow refuses a tag
  whose sha has no **completed successful** gate, so a tag on an in-progress gate is a tag that will
  produce nothing.

**And the sentence underneath all three: a green-looking state that measures nothing is worse than a
red one, because a red one gets looked at.**

Write the answers into the handover, and write down what you did not run.

---

---

## The erasure ledger is only replayed by code that knows about it, and a rebuild that cannot replay it is not a completed rebuild

Measured on 2026-12-25 across every published artefact, by fetching `backend/main.py` at each tag and
counting `ERASURE_LEDGER.replay`:

| occurrences | artefacts, oldest first |
| --- | --- |
| **0 - no replay at all** | `9355d2bc` (20 Dec), `ba9a4b5e`, `7c06d466`, `5fdf42c7`, `15c0b7c2` (22 Dec), `dd05420d` (22 Dec), `5ad8e574`, `d4b71a15`, `82941c61` (23 Dec) |
| 2 | `3c93e118` (23 Dec), `09574161`, `8332ab92`, `7059c995` |
| 3 | `7c789abd` (24 Dec), `5d9cb96f`, `9d622e88`, `f1a84cf7` (25 Dec 02:58Z, the newest published artefact) |

**So: every artefact from `3c93e118` (23 Dec) forward replays the ledger; everything up to and
including `82941c61` does not.** Choose an artefact from the replaying set, and say in the handover
which one you restored from and what the count was.

**A tag is not an artefact, and the difference has a one-line cause.** The live tree is
`7ae5462a42748896eabe3c6be35ba2df70df48a2`; its code replays the ledger (3 occurrences), and its
`release-7ae5462a` tag has **no published release and no assets**, so the exact tree that is running
cannot be downloaded and cannot be rebuilt from. The newest thing anyone can restore from is
`f1a84cf7`.

The mechanism, read from `release-artifact.yml`: the publish step carries
`if: ${{ inputs.publish && inputs.prove_red == 'none' }}`, and on a **tag push** `inputs` is empty, so
the build runs, uploads a workflow artefact, and **skips publishing a release**. Every `artifact-*`
release that exists came from a `workflow_dispatch` run, where `publish` defaults to true. Ten of the
thirteen `release-*` tags have no published release for that reason.

So before you rely on an artefact, check that a release exists rather than that a tag does:

```sh
gh release view "artifact-${SHA:0:12}" --json tagName,assets
```

Write that down with the archive's age: the box may be running a release that has no artefact, and
that is a gap in the release process rather than in this document.

**A rebuild from an artefact whose `main.py` does not replay the ledger is not a completed rebuild.**
Not "does not preserve erasures" as a caveat - not completed. The site may serve, every check above
may pass, and the restore did not happen: every member who asked to be erased is back in the store,
and nothing on any screen says so. Cherry's top priority is that an erased member does not come back;
this is the one scenario where nobody is watching.

```sh
grep -c 'ERASURE_LEDGER.replay' "$BACK/backend/main.py"
```

Zero means stop and do the fallback below, or rebuild from an artefact that has it. Do not describe
the box as recovered in the meantime.

### What an erasure actually touches, and what a by-hand replay cannot reach

The ledger records one thing: the account id. The application's own erasure routine
(`_erase_account_now` in `backend/main.py`) touches far more than that, and it uses two more keys the
ledger does not carry - **the phone number and the full name** - which it reads from the profile row
before blanking it. So a by-hand replay that starts by deleting profile rows destroys the only pointer
to the phone-keyed and name-keyed traces, and then reports a clean store.

| store | key it is reached by | can a by-hand replay from the ledger alone remove it? |
| --- | --- | --- |
| `users` (profile row) | `tsap_id` | Yes - but the real erasure **blanks** the person and keeps the record, it does not delete the row |
| `interests` | `tsap_id` | Yes, blanked the same way |
| `saves`, `views`, `payments`, `digest` | `tsap_id` on the row | Yes |
| `otps` (a dict) | **phone** | **No.** The phone is only in the profile row |
| `verified_phones` (a list) | **phone** | **No**, same reason |
| identity/enterprise SQL: OTP challenges, sessions, registration drafts, quarantine rows, outbox, contact grants | **`tsap_id` and phone** | Partly - the id half only |
| other members' referral records (referrer name snapshot) | **the member's full name** | **No.** The ledger holds no name, and the name is the identifying data |
| spotlight placements, referral payouts, success stories, ecosystem records, contact tokens | `tsap_id` | Yes |
| media: photos, cards, voice, jathakam | **`tsap_id` in the filename** | Yes, but they are files outside the store, and nothing in the store read-back would show them |

**Which of the two you are reading matters.** This table describes a **by-hand replay from the ledger
file**, which knows one key. The **live routine** is not limited the same way: `_erase_account_now`
holds the phone at erase time, because it reads it from the profile row before blanking it, and reaches
every phone-keyed row with it. Measured by the erasure lane on 2026-12-25 with a planted member across
every store the routine touches, and searched for the exact phone and name in every artefact: **the
phone survives nowhere except the payment record, and the name survives in one place - a support ticket
that blanks `member_name` and keeps the member's own words.** So the replay's gap is not the routine's
gap, and an operator must not read this table as an accusation against the running code.

**The verdict, as a list rather than a caveat:** a by-hand replay can clear the id-keyed stores and the
id-named media files. It **cannot** clear `otps`, `verified_phones`, the phone-keyed half of the SQL
artifacts, or a referrer's snapshot of the member's name - and if it removes profile rows first, it
cannot even find the phone to try. Those four are exactly what a member means by "erased".

So the fallback below is a stopgap that must be ordered correctly, and the handover must name what it
could not reach. **The only complete answer is to restore from an artefact that replays the ledger**,
because that runs the routine that knows all three keys.

### The fallback, when a pre-ledger artefact is the only one you have

This is a stopgap, not an equivalence, and the handover must say so. It can only remove what the
ledger can identify, which is the **account id**: a structure keyed by phone or email rather than by
`tsap_id` may keep a trace, and that goes in the handover as a known gap.

```sh
pm2 stop "$BACK_APP" || true          # the store is only durable with the process stopped
cp -a "$R/restored/data/state/data_db.json" "$R/restored/data/state/data_db.json.before-erasure"
python3 - "$R/restored/data/state/data_db.json" "$R/restored/data/state/erasure/ledger.jsonl" <<'BYHAND'
import json, sys
store_path, ledger_path = sys.argv[1], sys.argv[2]
store = json.load(open(store_path))
ids = set()
for line in open(ledger_path):
    line = line.strip()
    if not line:
        continue
    row = json.loads(line)
    if row.get("aborted"):
        continue
    tid = str(row.get("tsap_id") or "").strip().upper()
    if tid:
        ids.add(tid)
print("erased ids in the ledger:", sorted(ids))

# The phone and the name are what reach the phone-keyed and name-keyed traces, and they exist
# nowhere but the profile row. Read them BEFORE anything is touched, or the replay destroys its
# own pointers and reports a clean store.
phones, names = {}, {}
erased_at_by_id = {}
for line in open(ledger_path):
    if line.strip():
        _row = json.loads(line)
        if not _row.get("aborted"):
            erased_at_by_id[str(_row.get("tsap_id") or "").strip().upper()] = str(_row.get("erased_at") or "")
for row in store.get("users", []):
    if isinstance(row, dict) and str(row.get("tsap_id") or "").strip().upper() in ids:
        tid = str(row["tsap_id"]).strip().upper()
        phones[tid] = str(row.get("phone") or "")
        names[tid] = str(row.get("full_name") or "")
print("phone/name captured for:", {k: (v, names[k]) for k, v in phones.items()})

removed = {}
# 1. the phone-keyed login state, while we still know the phone
otps = store.get("otps")
if isinstance(otps, dict):
    hit = [p for p in otps if p in set(phones.values())]
    for p in hit:
        del otps[p]
    if hit:
        removed["otps"] = len(hit)
vphones = store.get("verified_phones")
if isinstance(vphones, list):
    keep = [p for p in vphones if p not in set(phones.values())]
    if len(keep) != len(vphones):
        removed["verified_phones"] = len(vphones) - len(keep)
        store["verified_phones"] = keep

# 2. the profile row and every other id-keyed row, BLANKED and not deleted. That is what the routine
#    does: blank_profile keeps the identity and the lifecycle fields and removes the person. It also
#    keeps created_at, which matters here - a later boot replay refuses a row it cannot date, because
#    an undateable row may be a REISSUED id, so a hand-cleared row would be flagged as a conflict for
#    ever and a row relabelled with another member's id is worse than the leak it tried to fix.
KEEP = {"tsap_id", "created_at", "deleted_at", "deletion_reason", "status", "account_status",
        "is_active", "is_approved", "approved", "erasure_state", "erasure_requested_at",
        "erasure_due_at", "erased_at"}
def blank(row, tid):
    for k in [k for k in list(row) if k not in KEEP]:
        row.pop(k, None)
    row.update({"status": "deleted", "account_status": "erased", "is_active": False,
                "is_approved": False, "approved": False, "erasure_state": "erased",
                "erased_at": erased_at_by_id.get(tid) or "", "erased_by_hand": True})

for key, value in list(store.items()):
    if key in ("otps", "verified_phones") or not isinstance(value, list):
        continue
    n = 0
    for row in value:
        if isinstance(row, dict):
            tid = str(row.get("tsap_id") or "").strip().upper()
            if tid in ids:
                blank(row, tid)
                n += 1
    if n:
        removed[key] = n

json.dump(store, open(store_path, "w"), ensure_ascii=False, indent=1)
print("cleared by collection:", removed)
print("NOT reachable by id from the ledger, and to be named in the handover: referrer name")
print("snapshots in other members' referral records, and the phone-keyed half of the identity and")
print("enterprise SQL artifacts (OTP challenges, sessions, drafts, quarantine rows, outbox).")
BYHAND
for id in $(python3 -c "import json,sys;[print(json.loads(l)['tsap_id']) for l in open('$R/restored/data/state/erasure/ledger.jsonl') if l.strip() and not json.loads(l).get('aborted')]"); do
  printf '%s: %s occurrences left in the store\n' "$id" "$(grep -c "$id" "$R/restored/data/state/data_db.json")"
done
```

**Prove it by shape, not by counting.** Counting the erased id is not a test: the row keeps its id by
design, so the count is 1 before the replay and 1 after it - **a check that counts ids would also
pass on a rebuild where the replay did nothing at all.** That is not a hypothetical: the first run
on a replaying artefact was red on exactly this, and the check was wrong, not the rebuild. The test is the row's shape - present,
`account_status` `erased`, `erasure_state` `erased`, `status` `deleted`, `erased_at` set, and no
`full_name`, `phone`, `email` or `password_hash` - plus the two literals absent from the file as
bytes. Anything else is a rebuild that brought an erased member back, and the only honest answer at
that point is to say so and stop.

## Reading the store after a boot: stop the process first

Stop the process before you read the store, so you are reading a settled file rather than one a
running app is rewriting.

```sh
pm2 logs "$BACK_APP" --lines 400 --nostream | grep -a 'ERASURE-LEDGER' | tail -5
pm2 stop "$BACK_APP" && sleep 4
python3 - "$R/restored/data/state/data_db.json" <<'CHK'
import json, sys
raw = open(sys.argv[1], "rb").read()
d = json.loads(raw)
for u in d["users"]:
    print(u.get("tsap_id"), u.get("account_status"), u.get("erasure_state"),
          "person:", [k for k in ("full_name", "phone", "email", "password_hash") if k in u])
print("literals still present:", [l for l in (b"Replay Erased", b"9000000102") if l in raw])
CHK
pm2 start "$BACK_APP"
```

**Measured, run 51765750002 on 2026-12-25, artefact `f1a84cf7`:** after a clean `pm2 stop`, the store
file held both rows and the erased one read `account_status=erased status=deleted
erased_at=2026-12-25T09:51:25` with `full_name`, `phone`, `email` and `password_hash` gone, its keys
down to `tsap_id`, `created_at`, `status`, `account_status`, `is_active`, `is_approved`, `approved`,
`erasure_state`, `erased_at` and `referral_stats`; the living member kept its name and phone; neither
`Replay Erased` nor `9000000102` appeared anywhere in the file. The routine persists the blanked row
itself - `_persist_core_state()` runs before a single media file is unlinked - so the erasure is on
disk as soon as the replay runs, not at shutdown.

**Correction to an earlier version of this section.** It said the erasure lived in memory until a
shutdown flush, and explained a store that still held the member that way. The artefact measured then
was `dd05420d`, which has **no replay at all** (`ERASURE_LEDGER.replay` occurs 0 times): nothing was
ever in memory to flush. The cause was the artefact, not the flush, and the fix is the artefact rule
above, not a longer wait.

The `[ERASURE-LEDGER] ... (entries=N replayed=N absent=N conflicts=N failed=N)` line is the only
thing that says the replay ran, and it prints a zero rather than staying silent. A store read while
the app is running tells you what the store was before the replay, which is the opposite of what you
are checking.

## When a step refuses, at 03:00, and what state you are in

Every step above says what a failure does to the steps after it. This is the part a person actually
reads when something refuses: what to do, and how to know what is true right now. **A refusal is only
useful if the person meeting it knows the state they are now in.**

**First: stop. Do not skip the step, do not hand-edit around it, do not "just start the front to see
something".** Every refusal in this document is one of two shapes, and they are not the same state.

### A. A rebuild, where nothing is serving yet

The site is already down; you are not protecting a running service, you are stopping a half-built box
from being mistaken for a working one. That is the whole risk: **a front that answers while the
backend is dead looks like a recovery from every screen except the one nobody opens.**

Confirm what is actually true, in this order:

```sh
ss -ltnp | grep -E ":(3401|8401)"                 # what is listening, and as which user
pm2 jlist | python3 -c 'import json,sys;[print(a["name"],a["pm2_env"]["status"],"restarts",a["pm2_env"]["restart_time"]) for a in json.load(sys.stdin)]'
curl -s -o /dev/null -w 'front  %{http_code}\n' localhost:3401/healthz
curl -s -o /dev/null -w 'backend %{http_code}\n' localhost:8401/api/health
curl -sS -o /dev/null -w 'public %{http_code}\n' https://manavivaha.in/healthz || echo "public: no answer"
```

- **`/healthz` is answered by the front and says nothing about the backend.** It stayed green through
  the whole of a replay where the backend had exited on a production gate. A health signal that
  cannot see the thing it is supposed to check is not a weak signal, it is a false one.
- A front on 3401 and nothing on 8401 means the box is serving a site with no data behind it. Stop
  here. The next step is the one that refused, not the one after it.
- Nothing listening and no public answer is an honest down box: it is recoverable and it is not
  lying to you. That state is better than the one above.
- If the public name answers, something is serving: check which box you are on before touching
  anything, because you may be looking at the old one.

Then write down, before you fix anything: the step that refused, its exact message, and the four
answers above. That is the handover if you have to stop for the night, and it is what tells the next
person whether the box is half-built or untouched.

### B. A flip, where the old colour is still serving

This is the case the flip is designed around: it aborts **before** the point of no return, so a
refusal leaves the old colour serving and Caddy untouched. Confirm that rather than assume it:

```sh
systemctl show -p ActiveState -p MainPID pm2-manavivaha
pm2 pid | head -3                                  # MainPID must be among them
curl -s https://manavivaha.in/api/health | grep -o '"release":"[^"]*"'   # the OLD release id
grep -oE 'reverse_proxy localhost:[0-9]+' /etc/caddy/Caddyfile | sort -u  # the old pair
```

- The release id in that answer must be the **old** one. If it is the new one, the flip got further
  than the refusal claims and the question changes from "did it abort" to "what is live now".
- The Caddyfile must still name the old ports. A pre-stop abort restores it; an abort after the stop
  does not, and the difference matters more than the error message.
- If `MainPID` is not among the pm2 pids, systemd is not running the daemon that serves the site, and
  every `systemctl` answer about pm2 is theatre.

**In both cases the same rule holds: the state you report is the state you measured, not the state the
last successful step implies.** A rebuild that stopped at step 12 is not "mostly rebuilt"; it is a box
that serves nothing, and saying so is what gets it finished.

---

## Appendix A. The three checks that need their own block

### A.1 The front actually reaches the backend

The port in the commands below is `$FRONT_PORT` from step 12; substitute yours if you changed it.

`curl localhost:3401/castes/kapu-bride` and a 200 proves nothing. That page reads
`process.env.BACKEND_URL || "http://localhost:8000"` at request time, and `loadCommunitySnapshot`
renders the page even when the backend is dead: the count is simply absent and the page prints its
no-count fallback. With `BACKEND_URL` unset it returns 200 and about 130KB against a port nothing
listens on, which is exactly the failure the row was supposed to catch. This fails when the backend
is dead, when `BACKEND_URL` is unset, and when it names the wrong port:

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

### A.2 The member session path

You cannot log in as an existing member: passwords are PBKDF2 hashes and are not recoverable. Add a
fixture member to the restored store **before the backend starts** (if it is already running, stop
it first: it holds the store in memory and rewrites it on shutdown), then start it and log in as
that member.

```sh
python3 - "$R/restored/data/state/data_db.json" <<'FIXTURE'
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
FIXTURE
curl -s -c /tmp/mv-cookies -X POST localhost:8401/api/auth/login-password \
  -H 'content-type: application/json' \
  -d '{"phone":"9000000123","password":"ColdTest123!"}'
grep -c mv_member_session /tmp/mv-cookies                     # 1
curl -s -b /tmp/mv-cookies 'localhost:8401/api/search?limit=1' | head -c 300
```

`success:true`, the cookie, and a search result that is not an error: that is the store being read,
not just served. Delete the fixture member before you hand the box over.

### A.3 The end-to-end criterion, which is the only one that involves the domain

Every check above uses `localhost`, and a box that passes all of them can still be dark. This is the
one that proves the whole chain - DNS, the cloud firewall, ufw, Caddy, TLS, the front, the backend -
and it fails at whichever of them is wrong:

```sh
curl -sS -o /dev/null -w '%{http_code}\n' https://manavivaha.in/healthz          # 200
curl -sS https://manavivaha.in/api/health | grep -o '"service":"manavivaha-api"' # the marker
curl -sS -o /dev/null -w '%{http_code}\n' https://www.manavivaha.in/             # 200, same cert
echo | openssl s_client -connect manavivaha.in:443 -servername manavivaha.in 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates
```

A 502 is Caddy answering for a dead upstream; a certificate error or a timeout is DNS, a closed
port, or Caddy never getting a certificate. The first https attempt can fail for about thirty
seconds while the certificate is obtained, which is expected: watch
`journalctl -u caddy -n 50 --no-pager | grep -iE 'certificate|obtain|acme|challenge'` rather than
editing anything.

**`/api/health`'s `release` field is the environment's `RELEASE_ID`, not the tree that is running.**
A box rebuilt from an archive answers with the archive's release id while running the new tree. Use
it to prove the process is alive, never to decide which code is running: that comes from `BUILD_SHA`
and `BUILD_ID` in the tree you extracted, and from the release id in `MANIFEST.txt`.

---

## The three things that decide whether this run succeeded

1. The archive's age at step 4. That number is the data the owner lost, and it is said out loud
   before anything is rebuilt, not after. **And whether the artefact you restored from replays the
   erasure ledger** - a rebuild from one that does not is not a completed rebuild, whatever the site
   is doing.
2. `0 path(s) outside` at step 7. Everything after it assumes the env points at this box.
3. `MainPID` equal to `pm2 pid` at step 12. Everything systemd says about the site depends on it.
