# What a dead box takes with it

The encrypted archive covers the data, the env and secrets, the Caddyfile, the release launcher,
and the operating scripts and units under `/home/ubuntu/bin` and `/etc/systemd/system`
(`deploy/oci/mv-backup.sh:344-412`, `backend/backup39.py:state_files`). That is enough to bring a
serving site back. These four are not in it, and each is written here as an item: what it is,
where it lives, what is lost, what that costs, and what can be done before a disk dies.

---

## 1. The erasure ledger

**What.** `state/erasure/ledger.jsonl` under the durable root: one line per member erasure, holding
the opaque account id, the erasure time and whether it came from the sweep or a replay. It is the
only thing that stops a restore of an older snapshot from bringing an erased member back.

**Where.** `<MANA_VIVAHA_STATE_DIR>/erasure/ledger.jsonl`, a **subdirectory** of the state root.

**Why it is missing.** Two independent mechanisms exclude it, and the exclusion is deliberate:
`backend/backup39.py:state_files()` globs only top-level `*.json` / `*.jsonl` of the state root, and
`deploy/oci/mv-backup.sh:360` stages the state directory with `find -maxdepth 1 -type f`. The
module's own docstring gives the reason: the ledger "must not be restorable, and a restore must not
be able to delete it either". Nothing else in the repository copies it: the only other mention of
`erasure` under `deploy/` is a comment about the privacy page's retention wording.

**What is lost.** The whole ledger, on the disk that died.

**What it costs.** A rebuild restores a snapshot taken before some erasures, and every member
erased after that snapshot comes back as a live member. Nothing in the restore announces it,
because the thing that would have prevented it is exactly what was lost. This is the one item on
this list that is a promise to members rather than an operational inconvenience.

**What can be done before a disk dies.** The constraints are tight: off the box, effectively
append-only, and never inside the archive (or a restore could delete it). The options, in the
order I would rank them:

- **A separate off-box copy, uploaded by the existing backup timer.** A second small script copies
  `state/erasure/` into a timestamped, encrypted object (`erasure-YYYYMMDDTHHMMSSZ.tar.gz.enc` with
  its own `.sha256`) and uploads it to the same Drive account the archives already go to. New
  object every run, never overwritten, so history cannot be rewritten by a later upload; a restore
  never sees it because the restore only reads the archive. It reuses the backup key and the
  courier's existing access: no new account, no money, kilobytes per run. A rebuild copies it back
  before the first boot.
- **The same copy with a hash chain.** Each upload writes a line `stamp sha256(previous+this)` to a
  small chain file that also goes off-box, so a gap or a rewrite is detectable rather than merely
  unlikely. Cheap to add, and it turns "append-only by convention" into "append-only by evidence".
- **A second, append-only store that is not the Drive** (an object store with versioning, a
  write-once bucket). Strongest against a rewrite, but it needs a new account and possibly money,
  so it is a decision for the owner, not a default.
- **Do nothing and accept the gap.** Only defensible if someone writes down that a rebuild can
  resurrect erased members, which is the same as saying the promise is conditional on the disk
  surviving.

**Recommended:** the first option, with the chain from the second, on the timer that already runs.
It costs no money and no new access, and the residual risk is one upload interval, the same window
the data itself already has.

---

## 2. The production tenancy's console

**What.** The Oracle Cloud console for the tenancy that holds the production instance.

**Where.** Outside the box entirely. The console login we hold opens a *different* tenancy
(`charanpendota98`, which holds `studentup.in` and quiz polls); the production instance
(`144.24.144.218`) is in neither of the two instances that tenancy lists.

**What is lost.** The cheap recovery: attaching the dead instance's boot volume to a new instance,
reading its serial console, resizing it, or taking a console snapshot after a crash.

**What it costs.** Nothing for the site, and this is the sentence worth putting in front of the
owner: **the domain's DNS is ours, so the site can be rebuilt in any tenancy and the A records
repointed; what is lost without that console is the fast recovery of the dead box itself, not the
site.** The slow path — rebuild from the archive on a new instance, repoint DNS — is the runbook.

**What can be done.** Recover the console credential for the production tenancy (owner's action),
or accept the slow path and keep the archive current, which is the thing the slow path depends on.

---

## 3. Caddy's certificate state and the SSH host keys

**What.** `/var/lib/caddy` (issued certificates, the ACME account key, autosave state),
`/var/log/caddy`, and `/etc/ssh/ssh_host_*`.

**Where.** On the box; `/etc/caddy/Caddyfile` is archived, the state and the host keys are not.

**What is lost.** The certificates and the host keys.

**What it costs.** Almost nothing, and it should be described that way rather than as a risk.
Certificates are re-issued automatically at first start, which needs the name to resolve and 80/443
to be reachable, and consumes one Let's Encrypt issuance. The SSH host keys are regenerated, so
clients see a changed-host-key warning once, and any automation that pins the old key must be
updated: `deploy/host/mv-preflight-flip.sh` and the deploy lane verify the server host key, which
is the sibling todo `todo-01M9Y4XVZCY7WJXFN2SHV4AQ8G`. The access log is lost, so the 5xx history
before the death is gone.

**What can be done.** Nothing needed for the certificates. For the host keys, either copy
`/etc/ssh/ssh_host_*` off-box with the archive, or make the pinning tolerant, which is the sibling
todo's subject.

---

## 4. Units and configs that are not `mv-*` or `pm2-*`

**What.** `caddy.service`, fail2ban's jails and filters, journald's settings, sshd's config, ufw's
rule file, `/home/ubuntu/deploy.env` (the `GH_TOKEN` the release download uses), and
`/var/lib/manavivaha/reports`.

**Where.** `/etc/systemd/system`, `/etc/fail2ban`, `/etc/systemd/journald.conf`, `/etc/ssh`,
`/etc/ufw`, `/home/ubuntu`, `/var/lib/manavivaha`.

**Why.** `mv-backup.sh:398` copies only `mv-*.service`, `mv-*.timer`, `pm2-*.service` and their
`.d` directories. Everything else on the box's systemd and config surface is outside the globs.

**What is lost, and what it costs.** `caddy.service` is written by the runbook, so it is
reconstructed rather than lost. `deploy.env`'s token is in the owner's credential store. ufw's
rules are in the runbook. fail2ban's jails, journald's settings and sshd's tuning are lost as they
actually were: the rebuilt box is less hardened than the old one until someone re-creates them, and
nothing compares the two.

**On `/var/lib/manavivaha/reports`, which looked worse than it is.** The migration gate does not
read its ledger from there. `deploy/host/mv-migration-gate.py:186` reads the member-store ledger
from `member_store_migrations.json` **beside the store** (`state/`, which the archive carries) and
the identity ledger from the identity sqlite (which the archive snapshots properly). The reports
directory is only where the gate writes a *record of its own runs* (`--record-dir`). So an empty
reports directory loses the audit trail of past gate verdicts, not the knowledge of which
migrations are applied, and the gate does not re-apply anything: it refuses (exit 3), names the
migration, and never runs one. A rebuilt box does not silently re-apply a migration against live
data.

**What can be done.** Add the four config trees to the archive's `host/` the same way `mv-*` is
copied, or write them into the runbook as steps. The first is cheap and makes the rebuild a
recovery; the second is what exists today.
