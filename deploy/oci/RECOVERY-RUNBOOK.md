# Manavivaha recovery runbook

For the person on call, at 3am, with the site down. Written 20 December 2026 from drills that were run, not from reading the code.

What was actually run, and where. Sections 2, 3, 4 and 8 were executed against a real archive, in a scratch directory, on a machine that was not the production box: the guarded script, the truncation refusals, the counts, the backend on a spare port and the HTTP checks. Section 5's copy into the live root, section 6's systemctl steps and the Drive download in section 1 were not run end to end, because only the box can run them: their unit names, paths, user, group and modes are read from the box's live configuration, not rehearsed here. Where a section was not rehearsed it says so at the top of that section. Numbers come from the archive and commit named in section 11.

---

## 0. First, decide what you are doing

- **The site is down but the machine is alive.** Restore onto it. Sections 1 to 8.
- **The machine is gone.** You need a host before any of this helps. That is section 10, and it needs Cherry.

**The script.** The guarded restore is installed at `/home/ubuntu/bin/mv-restore.sh`, `root:root` mode `0755`, and the reviewed copy is sha256 `cab6f3671a34f28d9a28d7cbd6df7886577c26655330e63ecff48a55d06d63d2`, from `ops/restore/mv-restore.sh` in the repo. Check it before you trust it:

    sha256sum /home/ubuntu/bin/mv-restore.sh

If the hash does not match, stop and take the script from the repo rather than running what is on the box.

Do not skip to section 5. Restoring straight into the live data directory is how a bad archive destroys a working one.

---

## 1. Get the two things you need

**The archive.** The newest one in Google Drive, in Cherry's account, named `data-<stamp>.tar.gz.enc`, with a `.sha256` sidecar beside it. Write the stamp down; every later step refers to it. The two values that genuinely vary run to run are the archive stamp and its Drive file id.

    tools google-drive download --file-id <id> --json
    tools google-drive download --file-id <sidecar id> --json

**The key.** Two cases, and they are different:

- **The box is alive:** the key is already at `/etc/manavivaha/backup-enc.key`. Root-only. Use it and do not fetch anything.
- **The box is gone:** fetch it from the Instinct vault, entry "Manavivaha backup encryption key (openssl AES-256, do not delete)", to a private file, and delete that file in the same session you finish.

Without the key nothing in Drive can be opened. That is the whole reason the vault copy exists.

Not rehearsed: the two download commands above are the shape of the call, not commands from a drill. Every restore in this document was run against archives already on disk.

---

## 2. Restore, through the guarded script

    sudo /home/ubuntu/bin/mv-restore.sh \
      --archive /srv/restore-src/data-<stamp>.tar.gz.enc \
      --key /etc/manavivaha/backup-enc.key \
      --dest /srv/restore

`/srv/restore` must not exist when that runs. The script refuses a destination that already exists, and that refusal is deliberate: its failure path deletes the destination, so it will not adopt a directory that is not its own. If an earlier attempt left one behind, move it aside rather than delete it. You are in a hurry, on a machine you may not know, and a move is recoverable where a delete is not:

    ls -la /srv/restore 2>/dev/null
    sudo mv /srv/restore /srv/restore.old.$(date -u +%Y%m%dT%H%M%SZ)

Delete the moved directory only after the restore has passed and you have no further use for it. This document has exactly one place where deleting is the point, and it is section 7: removing plaintext member data. Everywhere else, move.

Never point `--dest` at anything that holds data you want to keep. A failed restore deletes its destination, so a mistyped path costs you whatever was there.

It does five things in this order, and it stops at the first one that fails.

What it prints, so you can match what you see against this page:

- on success: `ok: sidecar verified before decrypt`, then one line per assertion (`  members: restored <n>, manifest <n>`, `  media_files: ...`, `  media_bytes: ...`, `  photos: <n>`, `  count.payments: ...`, `  store files: <n>`), then `RESTORE PASSED` and `restored to /srv/restore`.
- on a bad artefact: `REFUSING: sidecar mismatch for <file>; nothing was decrypted and nothing was extracted`, exit 66, and no destination directory is created.
- on an incomplete restore: `RESTORE FAILED`, then one `  - <assertion> <got> != manifest <want>` line per problem, exit 70, and the partial extraction is removed.
- on a destination that is the live root: `REFUSING: destination looks like the live data root: <dest>`, exit 65, nothing created.
- on a destination that already exists: `REFUSING: destination already exists: <dest>; a failed restore deletes it, so it must be a new directory`, exit 65, and nothing in that directory is touched.

1. Verifies the sidecar sha256 **before decrypting**. A truncated archive never reaches openssl, because AES-256-CBC has no authentication and would otherwise write most of the plaintext before noticing.
2. Decrypts, and treats any non-zero exit as fatal.
3. Extracts, and treats any non-zero exit as fatal, removing whatever was written.
4. Asserts the counts against the archive's own `MANIFEST.txt`: members from the database, media files and bytes, and the manifest's own counts for payments, orders, interests, views, vendors and registrations read out of the state file the backup counted.
5. Prints `RESTORE PASSED` and the counts, or `RESTORE FAILED` and which assertion failed.

**Never decrypt and untar by hand.** Measured on a real archive, cut at twelve points from 0.2 per cent to 90 per cent of its length: every cut produced a database that opened, passed `integrity_check`, and returned every member, while up to all 39 of the 39 photographs were gone. Nothing in the database says a photograph is missing, and nothing in it says the archive was short.

---

## 3. Read the counts before you believe the restore

The counts belong to the archive, not to this document. The only authority is the `MANIFEST.txt` inside the archive you restored, and the script has already compared the tree to it. If you want to check by hand, these four commands read the same three numbers out of the restored tree:

    cat /srv/restore/MANIFEST.txt
    python3 -c "import sqlite3;c=sqlite3.connect('file:/srv/restore/data/state/identity_phase2.sqlite3?mode=ro',uri=True);print(c.execute('pragma integrity_check').fetchone()[0]);print(c.execute('select count(*) from identity_members').fetchone()[0])"
    find /srv/restore/data/media -type f | wc -l
    find /srv/restore/data/media -type f -printf '%s\n' | awk '{s+=$1} END {print s+0}'
    ls /srv/restore/data/stores/*.json | wc -l

Compare them with `count.users`, `media_files` and `media_bytes` in that manifest. `integrity_check` must print `ok`. Do not compare with a number you remember from this page, and do not compare with a number from another archive.

Two real archives, to show how much they move. `20261216T051812Z` reads 20 users, 39 media files, 6,144,415 media bytes. `20261218T184314Z` reads 21 users, 41 media files, 6,453,112 media bytes, 21 of them photographs and 12 store files; that one was restored through the installed script on the box on 20 December and passed. A fixed number in a runbook stops a restore that was fine.

Counts that do not match mean stop. Do not copy anything into the live root.

**What the backup's own health check proves, and what it cannot.** The watchdog runs every 30 minutes and asserts five things: an encrypted archive exists, it is not under 1 MB, it is not older than six hours and forty-five minutes, it matches its sidecar, and nothing unencrypted is sitting beside it. It cannot tell you the archive is complete. An archive missing half the media passes all five and writes a health file that says `ok`. Completeness is answered by the counts on this page and by a restore drill, and by nothing else. If someone tells you the backup is healthy, that is a statement about a file, not about its contents.

Not rehearsed: the four commands above were run against a scratch restore on this machine, not against the box.

---

## 4. Prove it serves before you move it

### 4a. Build the environment file the archive did not carry

The archive holds the environment under `env/`, as JSON, with the production paths in it. Turn it into a file you can source, with every `/home/ubuntu/manavivaha-data` rewritten to `/srv/restore/data`:

    sudo python3 - /srv/restore > /srv/restore/backend.env <<'PY'
    import json, glob, os, sys
    root = sys.argv[1]
    blob = None
    for p in sorted(glob.glob(os.path.join(root, 'env', '*.json'))):
        d = json.load(open(p))
        if isinstance(d, dict) and 'apps' in d:
            items = [(a.get('name', ''), a.get('env') or {}) for a in d['apps']]
        elif isinstance(d, list):
            items = [(a.get('name', ''), (a.get('pm2_env') or a).get('env') or {}) for a in d]
        else:
            continue
        for name, env in items:
            if 'backend' in str(name):
                blob = env
    if not blob:
        sys.exit('no backend environment found in ' + root + '/env')
    for k, v in blob.items():
        print('%s=%s' % (k, str(v).replace('/home/ubuntu/manavivaha-data', root + '/data')))
    PY

It prints one `KEY=value` per line: 45 to 73 of them depending on the release, around 29 carrying a path. Two lines are worth a look before you go on: `MANA_VIVAHA_PERSISTENT_ROOT` and `MANA_VIVAHA_STATE_DIR` must now start with `/srv/restore/data`, not `/home/ubuntu/manavivaha-data`. If they still point at the live root, you are about to serve the live data and call it a restore.

### 4b. Start it on a spare port and ask it

    REL=$(sed -n 's|^pm2\..*=online:/home/ubuntu/releases/||p' /srv/restore/MANIFEST.txt | head -1)
    RELEASE=/home/ubuntu/releases/$REL          # the release the archive was taken from
    echo "release from the manifest: '$REL'"
    [ -n "$REL" ] && [ -d "$RELEASE" ] || { echo "STOP: the manifest did not name a release, or $RELEASE is not on this machine"; exit 1; }
    VENV=$(ls -1d /home/ubuntu/releases/manavivaha-venv-*/bin/python | tail -1)
    sudo bash -c "set -a; . /srv/restore/backend.env; set +a; cd $RELEASE && exec $VENV -m uvicorn backend.main:app --app-dir backend --host 127.0.0.1 --port 18080"

That guard is not decoration. If the manifest has no `pm2.*` release line, `REL` is empty, `RELEASE` becomes `/home/ubuntu/releases/`, `cd` there succeeds, and uvicorn starts from the releases directory against code that is not the release in the archive: it serves something, on a spare port, that looks like a working restore. The check stops that, and the `cd ... && exec` inside the last line means an empty `REL` cannot start the process even if the check is skipped, because `cd` fails and nothing is executed. If you paste these lines into an interactive shell, `exit 1` closes that shell, which is the stop you want.
If more than one venv matches, use the path the archive records as `pm_exec_path` in `env/pm2-jlist.json`; that is the interpreter the release actually ran on. Pick any free port; 18080 is only a suggestion.

    curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:18080/api/health

200 with the JSON health body is the pass. A 500, a traceback, or `Production persistence cannot use the container root or ephemeral /tmp` means the data root or the environment is wrong; fix that before going further. Then check the pages, not only the health route: `/`, `/matches`, `/vendors`, `/api/stats` and `/second-marriage` should all return 200 on a good restore. On the archive this was drilled with, `/` came back 200 with a body in the hundreds of kilobytes. Treat that as the shape of a pass and not as a number to compare: the exact byte count changes with every deploy, so what you are looking for is a page of real size rather than an empty shell. A 200 on `/api/health` alone proves the process started, not that it can read member data.

Not rehearsed on the box: 4a and 4b were run against a scratch restore on this machine, with the same archive layout. The release and venv paths are the box's, read from its configuration.

---

## 5. The second deliberate step: move it into the live root

The guarded script refuses a destination ending in `manavivaha-data` on purpose. This section gets past that, and it is separate because it is the one that destroys the current state. Do these in order.

**1. Stop the site.**

    sudo systemctl stop pm2-manavivaha.service

**2. Copy what is there now.** Not optional: it is the only way back if the archive turns out to be older than what was live.

    sudo cp -a /home/ubuntu/manavivaha-data /home/ubuntu/manavivaha-data.pre-restore-$(date -u +%Y%m%dT%H%M%SZ)

**3. Put the restored tree in place.**

    sudo rsync -a --delete /srv/restore/data/ /home/ubuntu/manavivaha-data/

**4. Give it to the app user.** This is the line that fails quietly; the symptom is below.

    sudo chown -R manavivaha:manavivaha /home/ubuntu/manavivaha-data
    sudo chmod -R go-rwx /home/ubuntu/manavivaha-data

**5. If this box was rebuilt, put the backup baseline back.** Skip this and the first backup after the disaster has nothing to compare against, so the check that notices a shrinking data set stays blind until a second backup exists.

    sudo cp /srv/restore/manifest-history.txt /home/ubuntu/backups/manifest-history.txt

**6. Go to section 6 and start it.**

`pm2-manavivaha.service` is the enabled unit; `pm2-ubuntu.service` is disabled and is not the one serving the site. The data root is `/home/ubuntu/manavivaha-data`, owned `manavivaha:manavivaha`, mode 700.

**What a wrong ownership looks like**, because step 4 fails quietly. The units start, `pm2 list` shows the app online, and `/api/health` may still answer 200 because it does not touch member data. Then member pages return 500, and the backend log carries `PermissionError` or `Permission denied` against `/home/ubuntu/manavivaha-data/state/identity_phase2.sqlite3` or `data_db.json`. If you see a site that is up but empty or erroring on member pages, check the ownership before you suspect the archive. The same symptom appears if you restore as root and skip the chown entirely: everything on disk is root-owned and the app user can read none of it.

Not rehearsed end to end: these commands have not been run against the production box. The unit name, the data root, the owner and the mode are read from its live configuration; the rsync, the copy and the chown were exercised on a scratch tree. Run section 4 first, and read all six steps before you run step 1.

---

## 6. Start it, and verify from outside

    sudo systemctl start pm2-manavivaha.service
    curl -sS -o /dev/null -w '%{http_code} %{size_download}\n' https://manavivaha.in/
    curl -sS https://manavivaha.in/api/health
    curl -sS https://manavivaha.in/healthz

Check `/healthz` reports the release you intended. If `release` is null, the build had no `RELEASE_ID` and nobody can tell which code is running.

Not rehearsed: the two `systemctl` lines are the box's own units, named from its live configuration, and were not run during a drill.

---

## 7. Clean up, and prove you cleaned up

    sudo rm -rf /srv/restore /srv/restore-src
    sudo rm -f <the key file, if you fetched one>

Then prove the plaintext is gone rather than assuming it. This prints nothing when the machine is clean:

    sudo find /srv /tmp /var/tmp /home/ubuntu -xdev \
      \( -name 'identity_phase2.sqlite3' -o -name 'data_db.json' -o -name 'data.tar.gz' \) \
      -not -path '/home/ubuntu/manavivaha-data/*' -not -path '/home/ubuntu/releases/*' 2>/dev/null

Any line it prints is a plaintext copy of member data that you created and have not removed. The live data root and the release directories are excluded because they are meant to hold member data; `/srv/restore` is not, and the script deletes its own decrypted tarball so it should never appear.

If `mv-plaintext-sweep.sh` is installed on the box, it is the stronger check and its pass is `real=0`; it is not part of the restore script and this document does not depend on it being there.

---

## 8. When it fails, what it means

| What you see | What it means | What to do |
|---|---|---|
| `REFUSING: sidecar mismatch`, exit 66 | The archive is not the file that was written. Truncated, or a different copy. | Nothing was decrypted. Try the next-newest archive. Do not "fix" the sidecar. |
| `FAILED: openssl exited 1: bad decrypt`, exit 67 | The key is wrong, or the ciphertext is damaged in a way the hash missed. | Check you are using the right key for that archive. Then try the previous archive. |
| `FAILED: tar exited 2`, exit 68 | The plaintext is not a whole tarball. | Previous archive. |
| `RESTORE FAILED` with counts, exit 70 | It opened but it is incomplete. This is the failure that would otherwise be silent. | Previous archive. Never copy an incomplete tree into the live root. |
| `REFUSING: key file not found`, exit 65 | Under the current split the key is root-only, so a non-root run cannot see it. | Run with `sudo`, or fetch the key from the vault if the box is gone. |
| `REFUSING: destination looks like the live data root`, exit 65 | You pointed the restore at the live data directory. | Use `/srv/restore`. Section 5 is the only place the live root is touched. |
| `REFUSING: destination already exists`, exit 65 | A previous attempt left a directory there, or you reused a path. | Look at what is in it, move it aside with `mv`, run again. Nothing in it was deleted by the refusal. |
| `REFUSING: no sidecar at <path>`, exit 66 | The `.sha256` file was not downloaded with the archive. | Fetch the sidecar. Without it there is no truncation check at all. |
| The cleanup `find` prints a line | A plaintext copy is still on disk. | Find it, delete it, run the `find` again. Do not leave it for the next person. |

---

## 9. What this does not recover

- Anything written after the archive's timestamp. Read `created_utc` in the archive's own `MANIFEST.txt` for the real gap rather than trusting any figure here: on 20 December the newest off-box archive was already 33 hours old when it was checked.
- Member sessions: everyone signs in again.
- The machine's own configuration: `/etc`, the key file, the virtualenv, release directories, TLS certificates.
- DNS. The records live in Cherry's GoDaddy account and nothing in the archive records them.
- The Oracle instance, if it is gone.

---

## 10. Before any of this can work on a new machine

Two things are Cherry's, and neither is an agent's to do:

- **The Oracle tenancy console**, broken since 30 November 2026. Without it there is no replacement instance, and total machine loss has no upper bound.
- **The DNS records** for `manavivaha.in` in his GoDaddy account. A new machine has a new IP, and nothing in the archive records the old one.

An agent can do everything else in this document.

---

## 11. Measured, so you know what to expect

All of these were measured on archive `20261216T051812Z`, whose manifest names release `d27ce540`, and on no other archive. Another archive will differ by its size, not by its shape.

- The restore itself is fast: 20 ms to decrypt and 48 ms to extract.
- What takes the time is the first start of the backend: `/api/health` 200 in 2,974 ms, the frontend 200 in 971 ms, the first page in 10 ms. Archive in hand to a served page is under five seconds of machine time, and almost all of it is that cold start.
- A rebuild on a fresh machine from the archive and the source at `d27ce540`: 1 minute 38 seconds of machine time, plus a human for the key, the environment file and DNS.

The numbers on this page are a shape, not a promise. The only figures that matter at 3am are the ones the script prints against the manifest of the archive you actually restored.
