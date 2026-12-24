# pm2, systemd, and what actually happens on a reboot

Measured on the live box on 2026-12-22. This is written down because the answer is "probably,
and nobody has ever proved it", and because the difference between those two things is a reboot
at a moment nobody chose.

## What exists today

- `pm2-manavivaha.service` is **enabled**: `Type=forking`, `User=manavivaha`,
  `PM2_HOME=/home/manavivaha/.pm2`, `PIDFile=/home/manavivaha/.pm2/pm2.pid`,
  `ExecStart=/usr/lib/node_modules/pm2/bin/pm2 resurrect`, `ExecStop=pm2 kill`,
  `Restart=on-failure`, `RestartSec=5`, `WantedBy=multi-user.target`.
- `caddy.service` is **enabled** and running.
- `pm2-ubuntu.service` exists and is **disabled**. Nothing depends on it.
- No `@reboot` cron entries for root or the service user.

## What is also true today, and it is the part that matters

- `systemctl is-active pm2-manavivaha` returns **inactive (dead)**, MainPID 0.
- The PM2 daemon that serves the site (user `manavivaha`) started **2026-12-20 04:11:46**, and the
  unit file was written **2026-12-20 04:34:37**, twenty-three minutes later. The daemon was
  started by hand; systemd has never managed it.
- The box has been up since 2026-11-30, so the unit has never run at boot either.
- `dump.pm2` carries exactly the two live apps (see the note at the bottom about staging).

Consequences until adoption happens: `systemctl stop pm2-manavivaha` would not stop the site,
`Restart=on-failure` protects a process systemd did not start, and if the current daemon dies the
site stays down with no supervisor.

## Why the dump's contents matter more than the unit

`pm2 resurrect` starts **everything in the dump**. On 2026-12-22 the dump carried four apps: the
two live ones and two stopped staging ones. A reboot would have tried to bring up four processes
on a box with about 470MB available, and the failure mode is the site failing to come up under
memory pressure at the moment nobody is watching.

The dump was reduced to the two live apps and saved on 2026-12-22 09:36Z. Keep it that way: a
stopped app left in the dump is a process that comes back on the next boot.

## Adopting it, deliberately, outside a flip window

Do not do this in the same window as a flip. One change at a time.

1. **Verify the dump before touching anything.** All three must hold:
   ```sh
   sudo -u manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 jlist   # the two apps, online
   sudo python3 -c 'import json;print([a["name"] for a in json.load(open("/home/manavivaha/.pm2/dump.pm2"))])'
   sudo stat -c '%y' /home/manavivaha/.pm2/dump.pm2                  # newer than the app start times
   ```
2. **Save again immediately before the swap**, so the dump cannot be older than the running pair:
   ```sh
   sudo -u manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 save
   ```
3. **Stop the hand-started daemon and let systemd start its own:**
   ```sh
   sudo -u manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 kill
   sudo systemctl start pm2-manavivaha
   ```
   The site is down between those two commands. Expect seconds.

4. **Check all five, in this order:**
   ```sh
   systemctl is-active pm2-manavivaha          # active
   systemctl show -p MainPID --value pm2-manavivaha   # non-zero, and equal to the God Daemon pid
   sudo -u manavivaha env PM2_HOME=/home/manavivaha/.pm2 pm2 jlist   # two apps online
   curl -s -o /dev/null -w '%{http_code}\n' https://manavivaha.in/healthz      # 200
   curl -s https://manavivaha.in/api/health | grep -o '"service":"manavivaha-api"'   # the marker
   ```

## If resurrect brings nothing back

Written as commands, not as "restart it". As the service user:

```sh
export PM2_HOME=/home/manavivaha/.pm2
S8=<the live sha8>
sudo -u manavivaha env PM2_HOME=$PM2_HOME pm2 start /home/ubuntu/eco-back-$S8.json
sudo -u manavivaha env PM2_HOME=$PM2_HOME pm2 start /home/ubuntu/eco-front-$S8.json
sudo -u manavivaha env PM2_HOME=$PM2_HOME pm2 save
```

The ecos carry the app name, cwd, interpreter and env for that release. If the ecos are gone too,
the release's own launchers are the fallback: `run-api.sh` in the backend release directory and
`server.js` under `/opt/node22/bin/node` for the front, both with the release's `run-api.env`
sourced first.

## The honest limit

**Only a reboot proves the unit works.** Adoption makes the machinery correct: systemd owns the
daemon, the dump matches what should run, and a crash is supervised. It does not prove the boot
path, because the unit has never run at boot on this box. Until a reboot has happened and been
watched, the reboot behaviour is unproven, and the record should say that rather than saying the
problem is solved.
