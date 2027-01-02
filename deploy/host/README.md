# Host scripts

The machinery that runs, flips, backs up and restores the Manavivaha box. Until 2026-12-20 these
existed only on the server: a rebuilt machine came up as a running site with none of the scripts
that deploy, back up or roll it back. `build-release.sh` was the only one in the tree.

## Rebuilding a dead box

If the box is gone, this file describes the layout but not the rebuild. The procedure,
timings, the artefact URL that needs no token, the steps that are easy to get wrong and
the ones nobody has run yet are in [`REBUILD-ORDERED.md`](REBUILD-ORDERED.md), which is the run
order: every step in sequence with its command and its check. `REBUILD-A-DEAD-BOX.md` is the
reasoning behind each step and the two are meant to be read together.

## The box these assume

```
/home/ubuntu/manavivaha-front-<sha8>/      a built front (server.js, .next, node_modules, public)
/home/ubuntu/manavivaha-back-<sha8>/       backend source, plus run-api.sh and run-api.env per release
/home/ubuntu/manavivaha-data/              the live store: state/, media/, backups/, retention-backups/
/home/ubuntu/backups/                      encrypted archives written by mv-backup.sh
/home/ubuntu/venvs/mv-py311-<date>/      the shared virtualenv every backend runs from
/home/ubuntu/bin/                          where these scripts are installed
```

Ports: the front and the API each listen on loopback only, and the pair changes per release, so no
number here is worth keeping: this file has carried 3026/8027, 3007/8010 and 3039/8029 on three
different days. Read the live pair from the box instead, `ss -ltnH | grep -E ':(3[0-9]{3}|8[0-9]{3}) '`,
or from the `reverse_proxy` targets in `/etc/caddy/Caddyfile`. Caddy is the only thing on a public
interface.

## Scripts

| script | what it does | when |
| --- | --- | --- |
| `mv-capture-routes.sh` | records status, size and sha256 of the public routes whose unintended change is a legal or trust problem, and compares them after the flip; a difference fails the flip | every flip, before and after |
| `mv-preflight-flip.sh` | `static` and `post-start` checks for a flip: readable ecos, free ports, unused app names, the current colour's pm2 record agreeing with the release it serves, no non-current release on a non-loopback address, the new backend answering on its own port, the front's `BACKEND_URL` port matching it | before and during every flip |
| `mv-flip.sh` | blue/green flip: static preflight, start the new colour, post-start preflight, a caste hub twice at 200, Caddy backup + validate + reload, public gate, stop the old colour | every release |
| `mv-flip-sameport.sh` | planned-window flip: stop the old colour, start the new one on the SAME ports, Caddy never touched, a whole-window public poller for the downtime, a pre-stop memory forecast, a post-stop store snapshot, two readiness reads at their pages' own budgets | every release on the 956MB box, which cannot hold two colours |
| `rollback-frontend.sh` | roll the front back to a named release on an idle port, refusing if it cannot verify the build id or a backend-reading route | when a front has to come back |
| `deploy-guarded.sh` | deploy with a guard around it, logging to `/home/ubuntu/deploy-guarded-<sha>.log` | manual deploys |
| `mv-preflight.sh` | small pre-deploy checks (disk, listeners, store presence) | before a deploy |
| `mv-caddy-install.sh` | install/replace the Caddy site config with a live check either side | box setup |
| `mv-plaintext-sweep.sh` | find and remove plaintext copies of the store after a backup has been verified | after each backup |
| `mv-restore.sh` | a POINTER to `ops/restore/mv-restore.sh`, which holds the only copy of the restore logic; it runs that script, and refuses loudly if it cannot find it | drills, disasters |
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
