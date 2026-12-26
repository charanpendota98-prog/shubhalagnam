# Moving the running site to a new box

`REBUILD-ORDERED.md` starts from nothing and reconstructs a site. This starts from a site that
is serving and moves it to a different machine. The steps are similar and the risk is not: a
rebuild has nothing to lose, a move has live members, live writes and a domain in the middle.

The measured facts below are from 2026-12-24/25: DNS TTL 600 s on both names (Google Public DNS,
`dns.google/resolve`), the app's session mechanics from `backend/hardening.py` and
`backend/identity_repo.py`, and the box's memory readings from the deploy lane.

---

## 1. The sequence, and the point of no return

### Phase A — build the new box while the old one serves

Run `REBUILD-ORDERED.md` steps 1 to 13 on the new machine, with an archive taken at T0. Do not
touch DNS. The new box has its own IP and answers on it directly:

```sh
curl -sS -H 'Host: manavivaha.in' http://<new-ip>/healthz
curl -sS -H 'Host: manavivaha.in' http://<new-ip>/api/health
```

Both must answer before you go further. The old box is untouched and authoritative.

### Phase A2 — capture what lives only in the running process

Do this **before** the old box stops, because it is gone the moment the
process is. `PHOTO_QUALITY_V2` is the one on record — `off` / `shadow` / `enforce`, read from the
environment by `backend/main.py:9658` — and a shadow run will not survive the flip either way, so
capture it rather than let it vanish:

```sh
# on the old box, as the app user
sudo -iu manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 env <id> > /tmp/old-process.env
PID=$(pgrep -f 'uvicorn backend.main' | head -1)
sudo tr '\0' '\n' < /proc/$PID/environ | sort > /tmp/old-proc-kernel.env
# what is in the process and not in the env file the archive carries
grep -oE '^[A-Za-z_][A-Za-z0-9_]*=' /tmp/old-proc-kernel.env | tr -d = | sort > /tmp/proc.keys
cut -d= -f1 "$R/run-api.env" 2>/dev/null | sort > /tmp/file.keys || true
comm -23 /tmp/proc.keys /tmp/file.keys
```

Every key that `comm` prints is a value the archive does not have. Put each one into the new box's
`run-api.env` before its first boot, with the value read here, and write the list into the
handover. Do not carry the whole process environment: most of it is pm2 and shell plumbing.

### Phase B — the freeze decision (T1)

**The app has no read-only mode.** Nothing in `backend/main.py` honours a maintenance flag, so a
freeze would have to be an edge change: a Caddy rule on the old box refusing non-GET while still
proxying reads.

**Decision for this migration: no freeze. Take the delta copy instead, and accept the loss.**

The reasoning is the size rather than the principle. The store holds 21 members, 19 of them
pending review and 1 approved, and the write rate at any hour the owner is awake is close to nil.
Adding a refusal rule to the live proxy during a cutover is a change to the very thing the move is
trying to protect, and the chance of getting that rule wrong is larger than the chance of one lost
write on a site with one approved profile.

So: **no freeze.** Take the archive at T2, restore it, prove equality, move DNS. Any write that
lands on the old box after T2 is not on the new box, and this is the step that loses it. If one
matters, it will be a registration or a payment made in the ten-minute window, and the way to find
out is to compare the newest record on both sides immediately before and after the switch (section
2), not to hope.

**This stops being the right decision when the write rate does.** Once the site takes a steady
stream of registrations or payments, the freeze becomes the correct choice and the refusal rule is
worth its risk; the document says so here so the next person does not inherit a shortcut without
the condition attached.

### Phase C — the final delta (T2)

Take a fresh archive on the old box at T2 (there is no freeze; Phase B explains why), and restore it on the new box over the tree
from Phase A. Everything after this is proving that the new box is the old box.

### Phase D — prove equality (section 2). Nothing moves until every line passes.

### Phase E — the DNS move (T3)

Change the A records for `manavivaha.in` and `www.manavivaha.in` to the new address. Both records
or neither: the Caddyfile serves both names and a name with no record fails its own certificate.

### Phase F — hold the old box up for the TTL, then decommission

Keep the old box serving reads for at least the TTL after T3 (section 3). Do not stop it, do not
detach its volume, do not let anything prune its backups until the window has passed and the new
box has taken at least one write.

### The point of no return

**The DNS change is reversible. The first write accepted by the new box is not.**

- Before that write: point DNS back, and the only cost is the minutes spent. The old box never
  stopped serving and still holds everything.
- After that write: the new box holds data the old box does not. Going back means copying that
  data back to the old box by hand, or losing it. From there the only safe direction is forward.

So the decision point is not the DNS edit. It is the moment the new box starts accepting writes,
which is the moment the new box goes live to members who have the new address. Treat that as the
commit.

---

## 2. What has to be true on the new box before DNS moves

"A page answers" proves a process. These prove the data.

**Same files, byte for byte.** A manifest of every file under the durable root, generated on the
old box and verified on the new one:

```sh
# on the old box, at T2 (after the last write you intend to carry)
cd /home/ubuntu/manavivaha-data && find . -type f ! -name 'pw_fails.json' -print0 \
  | sort -z | xargs -0 sha256sum > /tmp/data-manifest.sha256
# on the new box, against its restored root
cd "$R/restored/data" && sha256sum -c /tmp/data-manifest.sha256 | grep -v ': OK$' ; echo "rc=$?"
```

No output and `rc=0` means every file is the same file. `pw_fails.json` is excluded because the
backup excludes it on purpose (it carries member phone numbers beside client addresses).

**Same counts, from the store rather than from the pages.** On both boxes:

```sh
python3 -c "import json;d=json.load(open('data/state/data_db.json'));print({k:len(v) for k,v in d.items() if isinstance(v,list)})"
python3 -c "import sqlite3;c=sqlite3.connect('data/state/identity_phase2.sqlite3');print(c.execute('select count(*) from identity_members').fetchone()[0], c.execute('select count(*) from member_sessions where revoked_at is null').fetchone()[0])"
```

Every list length and both sqlite counts must match. `/api/stats` reports only approved profiles,
so it is a check on the public view, not on the data.

**Same newest record.** The last mutation is the one a copy is most likely to miss. Compare the
newest row on each side: the member with the highest `created_at`, the highest payment id, the
highest interest id. If they match, the delta is complete at that point in time; if the new box is
behind, the copy stopped early, or a write landed on the old box after T2 (Phase B accepts that
risk at this size).

**Same sessions.** A member's cookie is a stateless HMAC-SHA256 token
(`base64url(payload).base64url(sig)`, payload `tsap_id|exp|scope|tv|nonce`, `backend/hardening.py:158-181`)
with a seven-day TTL, and `token_from_request` validates it with `verify_token` alone
(`hardening.py:387-395`) — it does not consult a session table. So exactly **two** things decide
whether every member stays signed in across the move:

1. `TSAP_AUTH_SECRET` is identical, or every signature fails;
2. `state/token_versions.json` is identical, or the `tv` stamped in every token is stale and the
   token is rejected as revoked.

The identity sqlite's `member_sessions` rows are a registry for listing and revocation, not the
thing that validates a cookie; they travel in the archive anyway, but copying the database is not
what keeps members signed in. Check the two that matter explicitly:

```sh
grep -c '^TSAP_AUTH_SECRET=' "$R/run-api.env"        # 1, and the value came from the archive
sha256sum "$R/restored/data/state/token_versions.json"   # equal to the old box's
```

Then prove it end to end with a token issued by the old box against the new box, using a synthetic
fixture account rather than a real member: log in against the old box's API, take the
`mv_member_session` cookie, and present it to the new box's `/api/me`. A 200 means sessions
survive the move; a 401 means one of the two is wrong, and every member will be silently signed
out (visible, not destructive).

**Same erasure ledger.** The digest of `state/erasure/ledger.jsonl` on both sides, and it has to
be copied by hand because it is not in the archive (section 4).

**Nothing pointing at the old box.** `0 path(s) outside` from section 5's check, and no value
naming the old IP or the old release directory.

**The eight refusals have all been satisfied.** The new backend booted once and answered
`/api/health` with `"service":"manavivaha-api"` before T2, so a refusal at T2 is a
regression rather than a discovery.

---

## 3. What the DNS move costs

**TTL is 600 seconds** on both records, measured 2026-12-25. That number is the whole cost.

- **Resolvers keep sending to the old box for up to ten minutes after T3.** The old box must stay
  up and serving reads for that long, and for a little longer: fifteen minutes covers the TTL plus
  the resolvers that cached just before the change.
- **A member with a cached session** stays signed in across the move as long as the secret and
the token-versions file match (section 2). Their cookie is valid on both boxes, so the switch is
invisible to them.
- **A member who writes during the window** may still be talking to the old box through a cached
  record. With no freeze in place (section 1) that write lands on the old box and is the one thing
  the new box will not have; the newest-record comparison in section 2 is how it is found.
- **New visitors during the window** go to whichever address their resolver gives them; both
  serve reads, so nobody sees an error page.
- **A member with a cached page** who submits a form is the same case as a write, above.

Nothing here costs money. The old box's tenancy stays as it is until the window has passed.

---

## 4. What only exists on the dying disk

From `ONLY-ON-THE-BOX.md`, with what a move does about each:

| item | can it be carried | how |
| --- | --- | --- |
| `state/erasure/ledger.jsonl` | **must be carried by hand** | it is excluded from the archive by design; copy it before the new box's first boot and compare its digest on both sides |
| the running process's extra env (`PHOTO_QUALITY_V2` and anything else) | must be read off the old box first | `pm2 env <id>` or `/proc/<pid>/environ`, then into `run-api.env`; it is gone the moment the old box stops |
| Caddy state (`/var/lib/caddy`) | yes | carry it and the certificates survive; otherwise they re-issue at first start |
| SSH host keys | yes | carry `/etc/ssh/ssh_host_*` to avoid a changed-host-key warning, or accept the warning and update whatever pins the old key |
| fail2ban, journald, sshd, ufw configs | yes | copy the files; nothing in the archive has them |
| `/home/ubuntu/deploy.env` | yes | the `GH_TOKEN` the release download uses; or take the token from the credential store |
| `/var/lib/manavivaha/reports` | yes, for the audit trail | the migration gate's past verdicts; the ledgers it reads are beside the store and travel in the archive |
| WhatsApp bridge sessions | **no** | a WhatsApp Web session cannot be copied; it is re-linked by scanning a QR with the phone |

---

## 5. The downtime number

**Writes are refused for about ten minutes — the DNS TTL — while reads keep working on both boxes;
there is no window in which the site is unreachable.**

---

## 6. The flip that follows the move

The new box serves after Phase F, but it cannot deploy until its own flip machinery matches the
release it is deploying. Four numbers, each of which bites whoever runs the first flip without
them.

**6a. Sync the two flip scripts before the first flip, and stop on a hash mismatch.** The release
`9d622e88` changes `deploy/host/mv-flip.sh` (+130/−36) and `deploy/host/mv-flip-refusals.sh` (+52)
relative to `5d9cb96f`, and the box runs `/home/ubuntu/bin/mv-flip.sh`, which is still the older
copy. A flip run without syncing executes the old order while the operator reads the new document.

```sh
install -m 0755 /home/ubuntu/shubhalagnam/deploy/host/mv-flip.sh          /home/ubuntu/bin/mv-flip.sh
install -m 0755 /home/ubuntu/shubhalagnam/deploy/host/mv-flip-refusals.sh /home/ubuntu/bin/mv-flip-refusals.sh
sha256sum /home/ubuntu/bin/mv-flip.sh /home/ubuntu/bin/mv-flip-refusals.sh
# must print, in this order:
#   b7c86bd1b06adac4aa21c665507e147737fbf6b954edd02b2f70c26a602311a3  /home/ubuntu/bin/mv-flip.sh
#   19361225754f6264cbf7695e5ded8678ab6e54d3731cd978425904938631fcd8  /home/ubuntu/bin/mv-flip-refusals.sh
```

A mismatch is a hard stop, not a warning: it means the file you installed is not the file the
release's order was written against.

**6b. Pass the memory threshold explicitly.** `mv-flip.sh` defaults `MV_MIN_AVAILABLE_MB` to
**330** as of 2026-12-26, raised from 300 because 300 was one megabyte below the measured requirement
of 301MB (151MB for the second colour plus the 150MB floor enforced once it is up); the thirty above
the measurement is the abort path, which has never been executed. The headroom that produced the
29,790-page refusal on 2026-12-24 was 318 MB, which passed the old 300 default and failed the number
that actually mattered - that episode is why the default moved rather than why a bigger number is
exported here. Pass it anyway so the value in the log is the value you chose:

```sh
export MV_MIN_AVAILABLE_MB=330
```

**6c. There is no absolute SwapFree floor, so record the numbers yourself — and read the
assignment, not the comment.** `mv-flip.sh:183` at `9d622e88` assigns
`MV_MAX_SWAPOUT_PAGES="${MV_MAX_SWAPOUT_PAGES:-16384}"`, which is 16384 pages = 64 MiB. The comment
above it, at `:169`, says "2048 pages = 8MB", and a second comment at `:115` repeats "the 2048-page
swap bound". **The comments disagree with the default by a factor of eight**; a reader who trusts
them gets a bound eight times smaller than the one that runs. Take the number from the assignment
line, and if you change it, pass it explicitly the way you pass `MV_MIN_AVAILABLE_MB`.

The swap gate measures a `pswpout` delta bounded by `MV_MAX_SWAPOUT_PAGES`, an OOM-kill delta, a
`MemAvailable` floor after the flip (`MV_MIN_AVAILABLE_MB_AFTER`, 150 MB) and a rise in swap in
use, which uses the same bound. It does not test SwapFree against any absolute value; the 3.6 GB figure is an operator's
reading, not a gate. Read it and put both numbers in the log line before you run:

```sh
awk '/^MemAvailable|^SwapFree|^SwapTotal/ {print}' /proc/meminfo
```

**6d. The artefact, by digest rather than by tag.** For `9d622e88`: tag `artifact-9d622e8854ea`,
which is a **lightweight** tag resolving directly to the commit with no indirection; asset
56,363,064 bytes; sha256
`847bb77678226f6badb2d9287e05af4e56617cba258ed047316242d2df586e6c`. That digest was produced by
re-downloading the asset, not read off the tag. Verify it before the flip:

```sh
sha256sum -c "release-$SHA.tar.gz.sha256" && sha256sum "release-$SHA.tar.gz"
```

The numbers in this section are the values to *verify against*, not a history of what ran: if the
release you are flipping to is not `9d622e88`, take its own digest from the asset you downloaded and
record it in the same log line.

**6e. The release must carry `route-captures/expectations-<build>.txt`.** From the release that
carries #846 the flip runs the route comparison itself, and it reads a per-release expectations file
named for the build id it is flipping to. If the file is absent every route change counts as
undeclared, and `/pricing` always churns - 130,567 bytes at capture, 130,390 ten minutes later on the
same colour on 2026-12-21 - so the flip aborts there on a page nobody changed on purpose. Each line
is route, TAB, reason: a route with no reason is treated as undeclared and the exclusion is refused,
so a line holding only a path declares nothing. `REBUILD-ORDERED.md` step 14 carries the two lines
`/pricing` and `/en/pricing` need, and what the separate price check does and does not prove.

**6f. Confirm the dispatch and the tag by their run id, not by the screen.** A dispatch is confirmed
by finding a run whose created time is after the click; a run's state is read by its own id and its
sha and event checked before anything is reported about it; a tag is confirmed by reading it back and
comparing the sha, and a tag whose sha has no completed successful gate will produce no artefact. On
24 Dec a dispatch that never happened showed the previous run's "successfully requested" text and was
read as confirmation for hours. `REBUILD-ORDERED.md` step 14, "Confirming a dispatch, a run and a
tag", carries the commands and the three incidents behind the rule.
