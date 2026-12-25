# Installing the off-box carry (NOT INSTALLED - awaiting the destination grant)

Nothing here is on the box. Until it is, the last mile of the backup is a person:
`mv-backup.timer` makes the archive, `mv-backup-watchdog.timer` checks it was made
and carried, and an agent on a wake schedule does the carrying. If that agent
stops, the watchdog's alarm fires and there is nothing behind the alarm.

## What is being asked for, in one sentence

A service-account key that can create files in ONE Google Drive folder, used by
one root-owned wrapper on the box, on the hourly timer that already runs the
backup, carrying only `data-*.tar.gz.enc` and their `.sha256` sidecars, with no
delete, no read outside that folder, and no access to any other Drive content.

## What the grant would install (5 files, ~5 minutes)

    # 1. rclone, the single static binary the wrapper drives
    scp rclone            ubuntu@box:/tmp/rclone && ssh ubuntu@box 'sudo install -m 755 /tmp/rclone /home/ubuntu/bin/rclone && rm /tmp/rclone'

    # 2. the service-account key, root-only, never in a release tree or an archive
    scp offbox-sa.json    ubuntu@box:/tmp/sa.json && ssh ubuntu@box 'sudo install -m 600 -o root -g root /tmp/sa.json /etc/manavivaha/offbox-sa.json && rm /tmp/sa.json'

    # 3. the carrier and the wrapper (from this directory, at the merged sha)
    scp deploy/host/mv-offbox-carry.py deploy/host/mv-offbox-dest.sh ubuntu@box:/tmp/
    ssh ubuntu@box 'sudo install -m 755 /tmp/mv-offbox-carry.py /tmp/mv-offbox-dest.sh /home/ubuntu/bin/'

    # 4. the destination id, in its own environment file (not in the unit, so the
    #    id is not in `systemctl cat` output or a backup of the unit)
    ssh ubuntu@box 'sudo tee /etc/manavivaha/offbox-carry.env >/dev/null <<EOF
MV_OFFBOX_FOLDER_ID=<the folder id>
EOF
sudo chmod 600 /etc/manavivaha/offbox-carry.env'

    # 5. the units, then one manual run BEFORE enabling the timer
    scp deploy/oci/mv-offbox-carry.service deploy/oci/mv-offbox-carry.timer ubuntu@box:/tmp/
    ssh ubuntu@box 'sudo install -m 644 /tmp/mv-offbox-carry.service /tmp/mv-offbox-carry.timer /etc/systemd/system/ && sudo systemctl daemon-reload'
    ssh ubuntu@box 'sudo systemctl start mv-offbox-carry.service; sudo journalctl -u mv-offbox-carry.service -n 30 --no-pager'
    # only if that run carried an archive and stamped it:
    ssh ubuntu@box 'sudo systemctl enable --now mv-offbox-carry.timer'

## Proof it worked, and proof it refuses

- It worked when `/home/ubuntu/backups/.last-offbox-upload.json` names a new
  archive with `sidecar_verified: true` and both destination ids non-empty, AND
  `.offbox-carry.log` has one appended line per archive carried, AND the watchdog
  stops reporting a backlog.
- It refuses when the key is absent, the folder id is unset, a sidecar is missing
  or does not match, an upload exits non-zero, or the confirmation does not show
  the right size. Every one of those exits non-zero, writes no stamp, and appends
  no log line. That is proven, not asserted: `deploy/host/test_offbox_carry.sh`
  runs eight cases against a local stub destination and then builds two broken
  carriers and requires the matching case to catch each one.

## What the grant does NOT include

- No delete, no move, no share, no rename of anything already in the folder.
- No read of any other Drive content, and no ability to list the drive: the
  service account sees only the folder shared into it.
- No new credential on the web host, none in the release tree, none in the
  database, and none in any backup archive (the key lives at
  `/etc/manavivaha/offbox-sa.json`, root:root 600, outside every path the backup
  ships).
- No change to the backup's own schedule, retention, or contents.

## Rollback

    sudo systemctl disable --now mv-offbox-carry.timer
    sudo rm /etc/systemd/system/mv-offbox-carry.{service,timer} && sudo systemctl daemon-reload
    sudo rm /home/ubuntu/bin/mv-offbox-carry.py /home/ubuntu/bin/mv-offbox-dest.sh /home/ubuntu/bin/rclone
    sudo rm /etc/manavivaha/offbox-sa.json /etc/manavivaha/offbox-carry.env
    # and revoke the service account's access by unsharing the folder

Manual carrying resumes exactly as it does today; the archive chain is untouched.
