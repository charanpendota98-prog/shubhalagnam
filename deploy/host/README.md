# Host scripts

The machinery that runs, flips, backs up and restores the Manavivaha box. Until 2026-12-20 these
existed only on the server: a rebuilt machine came up as a running site with none of the scripts
that deploy, back up or roll it back. `build-release.sh` was the only one in the tree.

## Rebuilding a dead box

If the box is gone, this file describes the layout but not the rebuild. The procedure,
timings, the artefact URL that needs no token, the steps that are easy to get wrong and
the ones nobody has run yet are in [`REBUILD-A-DEAD-BOX.md`](REBUILD-A-DEAD-BOX.md).

## The box these assume

```
/home/ubuntu/manavivaha-front-<sha8>/      a built front (server.js, .next, node_modules, public)
/home/ubuntu/manavivaha-back-<sha8>/       backend source, plus run-api.sh and run-api.env per release
/home/ubuntu/manavivaha-data/              the live store: state/, media/, backups/, retention-backups/
/home/ubuntu/backups/                      encrypted archives written by mv-backup.sh
/home/ubuntu/releases/manavivaha-venv-py311-*/   the shared virtualenv every backend runs from
/home/ubuntu/bin/                          where these scripts are installed
```

Ports: the front and the API each listen on loopback only. At the time of writing the live pair is
`127.0.0.1:3026` (front) and `127.0.0.1:8027` (API). Caddy is the only thing on a public interface.

## Scripts

| script | what it does | when |
| --- | --- | --- |
| `mv-capture-routes.sh` | records status, size and sha256 of the public routes whose unintended change is a legal or trust problem, and compares them after the flip; a difference fails the flip | every flip, before and after |
| `mv-preflight-flip.sh` | `static` and `post-start` checks for a flip: readable ecos, free ports, unused app names, the current colour's pm2 record agreeing with the release it serves, no non-current release on a non-loopback address, the new backend answering on its own port, the front's `BACKEND_URL` port matching it | before and during every flip |
| `mv-flip.sh` | blue/green flip: static preflight, start the new colour, post-start preflight, a caste hub twice at 200, Caddy backup + validate + reload, public gate, stop the old colour | every release |
| `rollback-frontend.sh` | roll the front back to a named release on an idle port, refusing if it cannot verify the build id or a backend-reading route | when a front has to come back |
| `deploy-guarded.sh` | deploy with a guard around it, logging to `/home/ubuntu/deploy-guarded-<sha>.log` | manual deploys |
| `mv-preflight.sh` | small pre-deploy checks (disk, listeners, store presence) | before a deploy |
| `mv-caddy-install.sh` | install/replace the Caddy site config with a live check either side | box setup |
| `mv-plaintext-sweep.sh` | find and remove plaintext copies of the store after a backup has been verified | after each backup |
| `mv-restore.sh` | restore a backup archive to a target directory, refusing a truncated archive | drills, disasters |
| `mv-restore-drill.sh` | restore into `/srv/drills`, serve it on an idle port, verify, tear down | scheduled drills |

## Rules the scripts encode

- **A flip never moves half a site.** Nothing touches Caddy until the new backend answers on its
  own port, the new front serves the expected build id, and the front's `BACKEND_URL` port is the
  backend's port. The public path is never evidence about the new colour: until the reload lands it
  is answered by the old one. On 2026-12-20 a flip gated on the public API marker took the API down
  for 36 seconds because that marker came from the colour it was about to stop.
- **A release's launch file is unique to the release.** Every backend shares one venv python, so
  pm2 can adopt an older app entry and keep its name and cwd; that is how the live API came to be
  registered as `c84b5475` while running `0d90ecc9`. Each release therefore starts from its own
  `run-api.sh`, which sources its own `run-api.env`.
- **Names are checked against reality, not against each other.** The four facts that must agree are
  the pm2 name, the cwd, the script, and the release the process actually serves.
- **Every check fails closed.** A fact that cannot be read is a refusal, not a pass.

## Box-specific values

Paths (`/home/ubuntu/...`), the public host (`manavivaha.in`) and the port numbers are deployment
facts and are written literally. Nothing here carries a secret: the backend environment lives in
`run-api.env` per release, mode 600, owned by the service user, and is never in this repository.

## What the box and the tree disagree about today (2026-12-23)

This section exists so the next person reads the drift report as a known state rather than as a fault.

- The box runs `/home/ubuntu/bin/mv-flip.sh`, sha256 `b1c1e8ceadeacbdaa29831c9c5bf9f04448dfc0d44522bb794311bdd8ebfd5b6`,
  902 lines, 59,306 bytes: the inline-refusal version with the migration gate call inserted after the
  cold-tree identity check. Its rollback copy is
  `/home/ubuntu/unit-snapshots/mv-flip-20261223T045326Z/mv-flip.sh`, sha256 `fc56b52c...`.
- The tree carries `deploy/host/mv-flip.sh`, sha256 `ac53a88d...`, 854 lines: the same script with
  `restore_old_backend` and the three refusals moved into `deploy/host/mv-flip-refusals.sh`, which it
  sources on line 5. The difference between the two files is 95 lines of moved function. No function
  is missing from the tree, and the moved body is byte-identical.
- `install.sh --check` therefore reports DRIFT for `mv-flip.sh` and for `mv-flip-refusals.sh`
  (installed=absent), and `ok` for `mv-pm2.sh`, `mv-migration-gate.py` and `migrations.manifest.json`.
  That is the correct reading today. Do not resolve it by installing the extracted version: moving the
  box onto the extraction is a separate decision with its own proof, and `mv-flip-refusals.sh` is not
  on the box until that decision is made.
- A refusal at `migration gate:` happens before the new colour starts and before the old backend is
  stopped, so the old colour is still serving and Caddy was never touched. A refusal at a later line is
  a different refusal and should be read as one.

## Is the backend up? Probe an /api/ route, never /healthz

`/healthz` is rendered by the Next frontend. It answers 200 with the buildId while the backend
behind it is dead: on 2026-12-23 the backend crash-looped for about fifty seconds and
`https://manavivaha.in/healthz` was 200 for every one of them. Every "healthz 200" reported that
morning was true and said nothing about the API.

Use `mv-health-probe.py`. It asks a real API route through the edge and requires a parseable JSON
answer:

    ./mv-health-probe.py                                   # https://manavivaha.in
    ./mv-health-probe.py --base http://127.0.0.1:8031      # any instance
    ./mv-health-probe.py --quiet                           # only print on failure

Green: exit 0, `GREEN <base> /api/search?q=reddy ok  buildId ...`. Red: exit 1 with the failing
check named, e.g. `RED ... API /api/search?q=reddy -> HTTP no answer`, and if `/healthz` happened
to be 200 it says so, because that is the false green this exists to catch.

`test_health_probe.sh` proves the probe can fail, which is the only thing that makes a green
mean anything: a closed port, a killed server, and a 200 carrying an HTML page are all asserted
RED, and a JSON answer is asserted GREEN.

The flip's own gate already probes `/api/health` on the new backend port and its idle checks read
a backend-backed route on the front; this probe is for monitoring, where `/healthz` had been the
only check.

## The front does not start until the backend answers a real read

The same class of failure, one layer down: a backend that is listening is not a backend that
answers the read a prerender makes. On dd05420d the new front began serving five seconds after
the new backend answered `/api/health`; the first `/safety` prerender landed in that gap, its
read timed out at 800ms, and the page baked an empty option list into 104KB of HTML and stayed
wrong for 9h45m because ISR only re-renders on the first request after expiry.

`mv-flip.sh` therefore waits for `GET /api/safety/tips` - the read `/safety` actually makes - to
answer inside the page's own 800ms budget before it starts the front, logs the measured
milliseconds, and fails the flip (front never started, old colour untouched) if it never does.

## Before anyone switches `phone_otp` on

`AUTH_POLICY.capabilities(env)["phone_otp"]` is FALSE on the live host, deliberately. With it false, `POST /api/otp/send` refuses in production with:

    Phone OTP is unavailable. Use your phone number and password, or recover with a previously
    verified email.

That is the current login story: phone + password, with recovery through a verified email.

DO NOT FLIP THE FLAG WITHOUT READING THIS. It looks harmless and it is not. `otp_channels.send_otp` tries channels in the order `OTP_CHANNELS` gives, defaulting to `wa,telegram,sms`. Measured on the live host on 2026-12-23, every one of those three fails:

  wa        the publisher reports `whatsapp=off` in every startup line, no WhatsApp bridge process runs, and the WA state file the env names does not exist
  telegram  needs `BOT_TOKEN`; there is no `BOT_TOKEN` in the live environment, and telegram=dry-run
  sms       needs `MSG91_KEY` or `FAST2SMS_KEY`; neither is set
  email     works, but `OTP_CHANNELS` is unset so email is not in the order

Flipping `phone_otp` on today therefore returns `{"ok": false, "channel": "none", "detail": "no_channel_configured"}` and a member is left staring at a screen with no code. Before the flag goes on, one channel must be proven to deliver a real OTP to a real phone, and `OTP_CHANNELS` must name it.

Email is the one channel proven to work: `EMAIL_MODE=resend` with a verified sending domain, and a real send returned `{"ok": true, "channel": "email", "detail": "resend_sent"}` on 2026-12-23.
