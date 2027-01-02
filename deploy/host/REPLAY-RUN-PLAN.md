# The real-instance replay: the exact create, the asks, and the one number nobody has

This is the plan for the run that turns REBUILD-ORDERED.md from a reading into a proof. Nothing in
this file has been executed. It is written to be read before anything is typed into a console.

Three decisions are already made and are not open here: **free** (Always Free, no paid shape),
**the subdomain** (`replay.manavivaha.in`, never the apex, because the apex is a cutover rather than
a rebuild), and **the 1 GB shape is the point** rather than a limitation - it is the same as
production, and it is where step 6 is most likely to be OOM-killed.

## The console create, field by field

| Field | Value | Why this value |
|---|---|---|
| Region | the tenancy's **home region** | Always Free resources exist only in the home region |
| Shape | **VM.Standard.E2.1.Micro** (AMD, x86_64) | the only free x86 shape; `VM.Standard.A1.Flex` is `aarch64` and step 2's Node and Caddy URLs are `linux-x64`/`linux_amd64` |
| Image | Canonical Ubuntu **22.04**, x86_64 | step 1 checks `Ubuntu 22.04.x LTS`; 24.04 changes the python and caddy story |
| Availability domain | the **same AD as the running instance** | a Micro can only be created in one AD of the tenancy, and if it is the AD the live box uses, capacity there is already proven |
| Boot volume | **50 GB** (the default) | within the 200 GB Always Free total (the live box uses ~50), and leaves room for the restored tree |
| Public IPv4 | **assign** | step 9 cannot get a certificate without one |
| Security list / NSG | ingress 22 from the operator's address only; 80 and 443 from `0.0.0.0/0`; egress all | 80 is the ACME challenge, 443 the site; 22 restricted because this box may hold real data |
| SSH key | a **new** key pair generated for this run; private half into the vault, public key pasted at create | do not reuse the live box's key, and never type a key into chat |
| User data | `deploy/host/cloud-init-step1.yaml` | creates the app user and its directories, the 2 GB swapfile and the ufw rules; installs nothing of the stack |
| Name | anything; it is not the domain | the domain is step 10, a DNS record at GoDaddy |

After it boots, step 1 of the runbook is the check: `lsb_release -ds`, `uname -m` = `x86_64`,
`id -u` = 0, a public address, and `/var/log/mv-step1.log` written by the user-data.

**"Out of host capacity" is normal** on Always Free creates. It means retry another availability
domain or later; it is not an account problem, and it is the most likely reason a create fails.

## What each tap from Cherry unlocks

1. **The console password, re-saved through a vault link.** The saved console login currently fails
   ("Invalid username or password", unresolved since 2026-11-30). Without it nobody signs in, so no
   instance is created and the run stops before step 1.
2. **His 2FA at sign-in.** Unlocks the create itself; with (1) done, this is the only thing between
   a working login and a VM.
3. **One GoDaddy A record for `replay.manavivaha.in`.** Unlocks ACME: a real certificate on a real
   name, which is the only way to prove steps 9 and 10 and the end-to-end criterion. It has no
   effect on the live site. Without it the run ends at "a localhost site", which is the exact
   failure the original audit named.

## The fourth decision, which the three taps do not cover: WHICH ARCHIVE

The kernel half can be proved with the **synthetic** archive; the real recovery path needs the
**real** one, and the real one is production member data and media on a second box.

| Archive | Proves | Costs |
|---|---|---|
| **Synthetic** (the 110 KB one the runner already uses) | cloud-init, systemd as PID 1, the pm2 unit handover, Caddy and a real certificate, a reboot that comes back up, and the *shape* of every step | nothing against the data-protection rule; does **not** prove the real archive's contents, its `host/` tree, or restore time |
| **Real** (the newest `data-*.tar.gz.enc` and its key) | all of the above **plus** the actual recovery: the real `host/bin` set, the real store, real restore time | puts production member data and media on a second box; Cherry's standing rule is synthetic data only in testing, so this needs **his explicit yes** and a teardown |

Recommendation: **synthetic first in the same session, then the real one only on his yes.** The
synthetic pass is the one that can happen the moment the taps land, and it is the one that finds
the kernel-half defects. The real pass is the one that proves the archive is what the runbook says.

## Time: the formula, and the one term nobody has measured

`T = create (3-5 min) + cloud-init (2-3 min) + the document's own 20 min on a cold 1/8-OCPU box +
restore(archive) + DNS propagation + ACME (1-2 min)`.

The document's 20 minutes does not include a real restore, and **the archive's byte size is recorded
nowhere this lane can read** - not in memory, not in the observation database. Two ways to get it
without touching the box:

- the owner's Drive listing: the newest `data-*.tar.gz.enc` and its `.sha256`;
- the backup lane, which pulls these off-box on a schedule and can report the newest file's size.

Then bound it: decryption and untar on 1/8 of an OCPU run at roughly 20-60 MB/s, so an archive of
N MB costs about `N/40` seconds twice (decrypt, then unpack) plus the sha256 pass. A 500 MB archive
is a couple of minutes; a 5 GB archive is closer to ten.

**Disk fit is the same number.** The boot volume is 50 GB; the restored tree, the release, the venv
and the pm2 logs all have to fit beside the OS. The live box is 24 GB in total and once came within
72 MB of full, so the data volume is not small, and this is the check that decides whether 50 GB is
enough: `df -h` on the live box's durable root, which the backup lane can read.

## What a reading cannot produce, in one line each

- **cloud-init actually booting.** No user-data has ever run on a real first boot.
- **systemd as PID 1** and the pm2 unit handover: written by step 12, never enabled, and only a
  reboot proves it.
- **A certificate issued and renewed** by a real CA against a real name.
- **A reboot that comes back with the site up.**
- **The archive's real `host/` shape**: step 13's 37 scripts, the pm2 unit's `ExecStart`, and
  whether `host/bin` carries the box's own `build-release.sh` with the provenance guard in it.
- **The real restore's timing and disk footprint** on 1/8 of an OCPU.

## Teardown, which is part of the run rather than an afterthought

Destroy the instance **and its boot volume** at the end. A terminated instance that keeps a 50 GB
boot volume silently eats a quarter of the Always Free block storage, and a box holding real member
data must not be left running "for later". Record the destroy in the handover with its time, the
same way the create is recorded.
