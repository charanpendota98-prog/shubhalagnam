# OCI Always Free pilot runbook

> This provisions a Docker Compose host on an encrypted block volume. The live box is not
> that shape: it is pm2 with a shared venv under `/home/ubuntu`. For rebuilding the machine
> that actually runs, see [`../host/REBUILD-ORDERED.md`](../host/REBUILD-ORDERED.md).

## Which backup pair is real, and which one nothing runs

This folder holds two backups for two different deployment shapes, and until 2026-12-26 a reader could
not tell them apart. They are not variants of one thing; only one of them has ever run on this site.

| file | runs on the live box? | what it is |
| --- | --- | --- |
| `mv-backup.service`, `mv-backup.timer`, `mv-backup.service.d/*` | **YES** | the live backup: root, hourly at :15 UTC, `ExecStart=/home/ubuntu/bin/mv-backup.sh`, openssl-encrypted archive of the state dir, sqlite snapshots, media, host machinery and runtime env, retained 24 hourly + 4 weekly with the drop-in override in place |
| `mv-backup.sh` | **YES**, installed to `/home/ubuntu/bin/mv-backup.sh` | the script the unit runs - but the repo copy and the installed copy are NOT in sync; see the paragraph under this table |
| `mv-unit-alert@.service` (+ `../host/mv-unit-alert.sh`) | **YES**, as the OnFailure target | records a failed unit where it survives journal rotation |
| `mana-vivaha-backup.service`, `mana-vivaha-backup.timer`, `../../scripts/backup-volume.sh` | **NO** | the Docker Compose pilot's backup: a Docker volume named `appdata`, age encryption, OCI Object Storage, every 15 minutes. Nothing on the live box has docker, age, an OCI CLI or a volume to back up, and /opt/mana-vivaha does not exist there |

**The two `mv-backup.sh` copies are not in sync, and this table used to say they were.** The repo's copy and the installed `/home/ubuntu/bin/mv-backup.sh` have diverged for days; the parity row that compares them has read DIVERGED on three consecutive fires. The divergence is tracked on its own item, and until a sha256 comparison of the two files decides which direction the reconciliation runs, **nobody installs the repo copy onto the box**. That rule lives here, in the file a reader opens, rather than only in a todo: a rebuild or a repair that trusts this folder to be current would install a script the box has not run for days.

The live units were added here on 2026-12-26, verbatim from the box's own archive, because before that
the repo carried the backup SCRIPT and the units for the other shape: a rebuild would have installed a
unit pointing at `/opt/mana-vivaha/scripts/backup-volume.sh` and nothing would have run at all. See
`mv-backup.service.d/README.md` for the one setting in there that is a decision rather than a copy.

This folder is a reviewable deployment artifact, not an unattended provisioner. OCI quotas, shape availability, regional capacity, domain ownership, secrets, and provider accounts must be confirmed by the owner.

## Exact pilot shape

- Region: the tenancy's chosen low-latency region with available Ampere capacity; record the region in the release ticket.
- Compute: Oracle Linux 8/9 or Ubuntu 22.04 ARM64, Ampere A1 Flex, **4 OCPU / 24 GB RAM maximum** if available. Start at 2 OCPU / 12 GB if the pilot does not need the full shape.
- Boot volume: 50 GB, encrypted, balanced performance.
- Additional block volume: 100 GB encrypted, mounted at `/var/lib/mana-vivaha`; grow only after the 70% alarm fires.
- Public IP: reserved address for the ingress VM; no public IP for future private app nodes.
- VCN: `10.0.0.0/16`; pilot subnet `10.0.10.0/24`; future private app subnet `10.0.20.0/24`.
- Ingress: Caddy on the VM, TCP 80/443 only. Optional OCI Always Free Load Balancer is deferred until a second app node exists and the tenancy confirms the free 10 Mbps tier.
- Host ports: 80/443 from the internet; SSH only from the operator VPN/approved IP. Never expose 3000, 8000, 5432, 6379, or Docker.
- Runtime: backend `prod` target, one Uvicorn worker; frontend `runner` target; optional bot profile off by default.
- Resource caps: backend 1.75 CPU/4 GB, frontend 1 CPU/1.5 GB, bot 0.25 CPU/512 MB; leave at least 6 GB for OS/cache/upgrade headroom.
- Backups: encrypted archive of the complete app volume to OCI Object Storage, RPO 15 minutes target, RTO 1 hour target. Restore into a new volume only.

## Provisioning checklist

1. Confirm the tenancy quota, ARM availability, boot/block volume quota, outbound budget, and Object Storage bucket region.
2. Create the VCN/subnet/route table/NSG. Apply deny-by-default ingress and egress rules; allow only required DNS/NTP/HTTPS egress plus provider endpoints.
3. Create the ARM VM with a reserved IP and an operator SSH key. Disable password SSH; allow the approved admin source only.
4. Attach the encrypted block volume and record its OCID. Enable monitoring alarms for CPU, memory, disk usage, volume I/O, instance reachability, and bandwidth.
5. Run `cloud-init.yaml` only after review. It installs host dependencies and creates the deployment user/directories; it does not write application secrets.
6. Install/configure Caddy from an owner-controlled package source and verify DNS/TLS before opening promotion.
7. Clone the reviewed commit, create `.env.production` through the secret manager, and run `scripts/update-vm.sh preflight`.
8. Create/restore the named volume. Existing data must be checked and ownership migrated to UID/GID `10001:10001`; never use `chmod 777`.
9. Run Compose `config`, build both production targets, initialize only a verified new store, and start the stack.
10. Run TLS/browser/provider/backup-restore gates. Keep the site NO-GO until all external gates have evidence.

## Backup/restore

`../../scripts/backup-volume.sh` is deliberately guarded by `MANA_VIVAHA_BACKUP_APPROVED=YES`. It stops the sole JSON writer, archives the complete named volume, encrypts with an owner-controlled `AGE_RECIPIENT`, uploads with OCI instance-principal auth, and restarts the writer.

`../../scripts/restore-volume.sh` is deliberately guarded by `MANA_VIVAHA_RESTORE_APPROVED=YES`. It downloads and verifies an archive, decrypts it, and extracts into a **new** volume. It refuses the live volume and does not perform a cutover. Compare registration/payment/referral counts, media checksums, auth/session behavior, and privacy responses before an owner-approved maintenance cutover.

Use an OCI Object Storage bucket with:

- server-side encryption and versioning;
- lifecycle retention matching the privacy/retention policy;
- access only from the backup instance principal and a break-glass recovery group;
- object names that contain no member identifiers;
- an alarm/job for backup age and failed uploads.

## Monitoring and release evidence

Record these per release:

- commit SHA, image digests, Compose config output, and image user IDs;
- VM shape, volume usage, CPU/RSS headroom, and current backup age;
- `/api/health` and `/api/ready` results;
- frontend/backend/browser/device smoke results;
- provider sandbox delivery and webhook replay results;
- restore volume name, archive checksum, restore duration, and reviewer;
- rollback image and same-volume rollback result.

No document in this folder overrides `PRODUCTION-DEPLOY.md` or authorizes public launch by itself.
