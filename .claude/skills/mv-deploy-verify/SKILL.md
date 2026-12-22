---
name: mv-deploy-verify
description: Flip a release to live with a guard around it, check for drift against the previous build, and verify the live site afterwards. Use when deploying, and whenever you have to say whether something is live.
---

# mv-deploy-verify

Merged, gated, deployed and live-verified are four different states. Name the one you
are in, and what proved it, every time.

## 1. Before the flip

- **The gate is green and you know what it covered.** Seven legs, none skipped:
  backend, frontend, browser-visual (8 shards), browser-axe, browser-qa aggregate,
  containers, supply-chain. `gate-completeness` fails unless every one passed.
- **The tree was gated**, not the sha: compare `git rev-parse <commit>^{tree}` with the
  gate run's tree (`scripts/gate-record.mjs`).
- **Backup taken and restore tested.** An encrypted off-host archive with a checksum,
  and a restore into a drill directory, served on an idle port and verified. A restore
  is proven by comparing records and media, not by an exit code.
- **The previous release stays resident.** It is the rollback point.

## 2. The drift check

Record the routes whose unintended change is a legal or trust problem, then compare
after the flip:

```bash
deploy/host/mv-capture-routes.sh capture https://manavivaha.in <old-build-id>
# ... flip ...
deploy/host/mv-capture-routes.sh compare https://manavivaha.in <new-build-id>
```

Status, size and sha256 are compared per route; any difference fails the flip and is
read, not waved through. If a release is meant to change `/pricing`, delete that route
from the capture file deliberately and say why.

## 3. The flip

`deploy/host/mv-flip.sh` runs blue/green. Nothing touches Caddy until the new colour
answers on its own ports:

1. Static preflight: readable ecosystems, free ports, unused app names, the current
   colour's pm2 record agreeing with the release it serves.
2. Start the new backend and front on idle ports.
3. Post-start preflight: the new backend on its own port, the front's `BACKEND_URL`
   port matching it, and the new backend's pm2 record.
4. A route that reads the backend, twice at 200. `/healthz` alone passed during both
   windows on 2026-12-20 while a real route was failing.
5. Back up and validate Caddy, reload onto the new colour, gate the public path, then
   stop the old colour.

**The public path is never evidence about the new colour.** Until the reload lands the
old colour answers it. A flip gated on a public API marker took the API down for 36
seconds because that marker came from the colour it was about to stop.

A failure before the Caddy reload changes nothing. A failure after it flips Caddy back
to the still-running old colour. That is what makes the flip safe.

## 4. What makes a deploy safe to roll back

- The old colour is still running until the new one has passed everything.
- `deploy/host/rollback-frontend.sh` can put a named release on an idle port, and
  refuses when it cannot verify the build id or a backend-reading route.
- A verified backup exists from before the change.
- The previous release is resident on the box, not only in git.

A deploy with any of these missing is not a deploy, it is a bet.

## 5. After the flip

- Feature flags flip as their own step, after both swaps. `pm2 save` so a reboot keeps
  the new version.
- Watch the error log about ten minutes.
- Sweep pin to pin at 390 and 1280, both languages, with screenshots. The owner's rule
  since 2026-12-07: "Anni pin to pin test bad deployee."
- Read the live page for the change, not the build log. On 2026-11-11 the live
  deployment did not match the repo.

## 6. Never

- Never deploy on a red gate, or without a tested rollback.
- Never stop-then-start. On 2026-12-10 19:16 that left port 3000 empty for about two
  seconds and the owner hit a 502.
- Never work around a refusal in `scripts/update-vm.sh`, `scripts/backup-volume.sh` or
  `scripts/restore-volume.sh`. The refusal names the condition; fix the condition.
- Never build on the production box: a build there on 2026-12-19 took load to 13 and
  `/api/plans` from 16ms to 14.8s.

## What the report carries

The rung, the commit and build id, the gate run and tree hash, the backup id and
checksum, the flip result, the drift comparison, the sweep result per width and
language, and what you did not test.
