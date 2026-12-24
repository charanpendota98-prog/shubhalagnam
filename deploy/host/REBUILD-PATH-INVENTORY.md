# Every path a rebuilt box needs that the archive does not carry

Written 2026-12-24. Read this with `BOX-ONLY-SCRIPTS.md`: that file says which scripts the repo
lacks and the archive holds, this one says which **paths** the archive lacks and where each
replacement comes from.

The rule behind it: an archive is not a copy of the box. It is a copy of the box's data, its runtime
config, and the machinery under `/home/ubuntu/bin`, `/usr/local/bin` and `/etc/systemd/system`.
Everything else the running system reads lives somewhere the backup does not reach, and a restorer
at 3am needs to know which missing file stops the box and which one only degrades it.

Source of the inventory: `host/` and `env/` in `data-20261224T021818Z.tar.gz.enc` (created
2026-12-24T02:18:22Z), read against the units the box itself wrote, and against
`backend/run-api.sh` and `pm2-manavivaha.service` as they exist on that archive.

## The table

`STOP` means the site does not serve until it is fixed. `DEGRADED` means the site serves but
something it is supposed to do is missing. `SELF-HEALING` means the script or unit recreates it.

| path | who reads it | in the archive? | replacement comes from | without it |
| --- | --- | --- | --- | --- |
| `/etc/manavivaha/backup-enc.key` | `mv-backup.service` via `Environment=ENC_KEY_FILE=` | **no** | vault item `Manavivaha backup encryption key (openssl AES-256, do not delete)`, which was proved on 2026-12-23 to decrypt real archives | **DEGRADED**: the box serves, and every backup run fails at encryption. **Never regenerate it**: a new key cannot open the archives that already exist, so a regenerated key turns every off-box copy into noise. |
| `/home/ubuntu/venvs/mv-py311-20261221` | `run-api.sh`, the backend's `exec` | **no** | the release artifact for the pinned sha, or rebuild the venv with the same requirements | **STOP** for the backend: pm2 starts `run-api.sh`, the interpreter is missing, uvicorn never binds 8031, Caddy answers 502 on every `/api` matcher. |
| `/home/ubuntu/manavivaha-back-<sha>` | `run-api.sh`: its `ENV_FILE`, its `cd`, and uvicorn's `--app-dir` | **no** | the release tarball for that sha | **STOP** for the backend, same as the venv. |
| `/home/ubuntu/manavivaha-front-<sha>/server.js` | the pm2 dump's frontend entry | **no** | the release tarball for that sha | **STOP** for the site: Caddy's catch-all proxies to 3041, so every page that is not an API route fails. |
| `/opt/node22/bin/node` | the pm2 dump's frontend `exec_interpreter` | **no** | the node22 package or tarball the box was built with | **STOP** for the front. |
| `/home/manavivaha/.pm2/dump.pm2` | `pm2 resurrect`, which is the whole of `pm2-manavivaha.service` | **yes**, as `env/dump.pm2` | place it at that path, owned by `manavivaha` | **STOP** for both apps, and silently: `resurrect` exits 0 having started nothing, and the unit reports success. |
| `/etc/caddy/Caddyfile` | Caddy | **yes**, as `env/Caddyfile` | place it at that path and `caddy validate` | **STOP** for the domain: Caddy starts on a default config and serves nothing. |
| `/var/lib/caddy` | Caddy's certificate and key storage | **no** | Caddy re-issues on start, which needs DNS pointing at the box and 80/443 reachable | **DEGRADED**: no HTTPS until the re-issue completes, and a re-issue can be delayed by ACME rate limits. |
| `/usr/local/bin/mv-log-rotate.sh` | `mv-log-rotate.service` `ExecStart` | **yes**, as `host/localbin/mv-log-rotate.sh` | place it there, mode 755 | **DEGRADED**: weekly rotation fails, pm2 logs grow until they cost disk. |
| `/etc/systemd/system/mv-*.service`, `mv-*.timer`, `pm2-*.service`, and their `.d/` drop-ins | systemd | **yes**, as `host/systemd/` | install them, `systemctl daemon-reload`, then enable the four timers and the pm2 unit | **DEGRADED** at best: the box serves only if every process is started by hand, and nothing survives the next reboot. |
| `/home/ubuntu/manavivaha-data` | the backend's `MANA_VIVAHA_STATE_DIR`, and `mv-backup.sh`'s `DATA` | **yes**, as `data/` | restore the tree to that path | **STOP**: the apps would start against an empty store, which is not a restore. An empty member table that answers requests is worse than a site that is down. |
| `<state>/erasure/ledger.jsonl` | `erasure_ledger.py`, replayed at boot and at restore | **no, and deliberately not**: the backup globs only the top level of the state root, so this subdirectory is invisible to both the backup and the restore | the newest object from `deploy/host/mv-erasure-ledger-carry.sh`, decrypted and copied back **before the first boot** | **SILENTLY WRONG**: the box comes up, serves, and a restore of any snapshot taken before an erasure brings that member back, because the only record that would have stopped it was on the disk that died. There is no error and no log line; the member simply reappears. |
| `/var/lib/manavivaha/alerts`, `/var/lib/manavivaha/reports` | `mv-unit-alert.sh`, `mv-plaintext-sweep.sh` | the alert record is now carried as `ops/alerts/`; the sweep reports are not carried | `mkdir -p`, done by the scripts | **SELF-HEALING**. |
| `/home/ubuntu/backups` | `mv-backup.sh`'s `DEST` | **no**, and it is the archive's own destination | `mkdir -p`, done by the script | **SELF-HEALING**. |
| `/home/manavivaha/.pm2` (the directory, not the dump) | pm2 | **no** | created by pm2 on first start | **SELF-HEALING**, provided the dump above was placed. |
| Caddy's own unit in `/lib/systemd/system` | systemd | **no**, and it cannot be: the package ships it | `apt install caddy` at the pinned version | **STOP** for TLS termination until the package is installed. |

## The ecosystem file is in the archive; the code it names is not

An archive now carries the ecosystem files a flip needs - both naming rules, `eco-<role>-<sha8>.json`
and `ecosystem-<sha>.json` - and each is recorded in the MANIFEST as
`env.eco.<name>=role=... sha=... cwd=...`. What it does not carry is the tree that `cwd` names.

That is by design and it is not a gap the backup should close: release trees are tens of megabytes,
they are immutable, and they are already keyed by the same sha in the repo's release artifact. The
archive and the artifact are two halves of one restore, and the thing worth checking is that they
agree rather than that one duplicates the other.

`deploy/host/verify-archive-eco.sh` is that check. Given a MANIFEST it asserts, for every shipped
eco, that the file names a sha and a cwd, that the cwd is the release tree for that sha, and that a
`release-<sha>` or `artifact-<sha8>` tag still exists on the remote. It reads refs only; it never
clones or pushes. Run it on an archive before trusting that the archive plus the artifact make a
flippable box.

## The erasure ledger is the one thing a rebuild must carry by hand

Everything else in this table is either in the archive or fetchable. The erasure ledger is neither,
by design: it lives in a subdirectory of the state root so that a restore cannot revert an erasure
and cannot delete the ledger either. The cost of that design is that a dead box takes the ledger with
it, and the next restore of a pre-erasure snapshot brings that member back with nothing to stop it.

`deploy/host/mv-erasure-ledger-carry.sh` is the answer: its own encrypted object per run, its own
sidecar, never overwritten, and a chain file (`<stamp> <object_sha256> <chain_sha256> <object_name>`)
that makes append-only evidence rather than a convention. It writes nowhere near the archive, and the
restore path cannot see it. A rebuild copies the newest object back to `<state>/erasure/` by hand
before the first boot, and verifies the chain with `VERIFY_ONLY=1`.

It is **not installed** on the box: no timer runs it, and the courier does not yet carry its objects.
That is a separate decision.

## Three things this table exists to keep straight

**The encryption key is the one that must never be guessed or regenerated.** It is the only item here
whose loss is silent and total: the box would look healthy, run for days, and every archive it wrote
would be unopenable, while the archives that could still be opened age out of retention. The vault
item is the recovery path and it was verified by use, not by its label.

**A restored box still cannot notify anyone.** `mv-unit-alert.sh` records a failed unit to
`/var/lib/manavivaha/alerts` and only pushes if `ALERT_HOOK` is set, and `ALERT_HOOK` is declared in
no unit and no drop-in on this box. The archive now carries that directory and the watchdog's
`backup-health.json` as `ops/`, and the MANIFEST records `ops.alerts=present|empty|missing` so an
empty alert record and a missing one cannot be confused after a restore. That makes the courier the
delivery path. It does not make the box able to shout, and the runbook must not imply that it does.

**`pm2-ubuntu.service` comes back with a restore and must be left disabled.** It is the leftover
`Type=forking` unit whose `PIDFile=/home/ubuntu/.pm2/pm2.pid` pm2 v7 never writes, which is the same
defect that kept `pm2-manavivaha.service` from ever running. Enabled, it records a failed unit on
every boot and, if it ever did start, would run a second pm2 daemon that competes for 8031 and 3041.
