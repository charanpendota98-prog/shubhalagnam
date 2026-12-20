---
name: release-check
description: Walk a change from "merged" to "live-verified" without skipping a rung. Use before any deploy, and when reporting whether something is live.
---

# release-check

## The rungs, and what each one needs

`merged` is not `deployed`, and `deployed` is not `live-verified`. Say which rung you are
reporting and what proved it (`docs/agent-procedures/005`, `006`).

## 1. The tree was gated

- `gate-completeness (no silent skips)` succeeded: seven legs, none skipped.
- `gate-record (tree identity)` emitted an artifact for this tree. A squash merge makes a
  new sha with the same tree, so the record is the only honest link between "this content"
  and "that run".

## 2. The artifact exists, built on a runner

```bash
bash deploy/build/build-release.sh <sha>          # on the box: downloads, verifies, unpacks
```

It checks the sha256 sidecar and every file against `MANIFEST.sha256`, then asserts
`BUILD_SHA` and `BUILD_ID`. Never build on the production box: a build there on 2026-12-19
took load to 13 and `/api/plans` from 16ms to 14.8s.

## 3. The routes that must not change, do not

```bash
deploy/host/mv-capture-routes.sh capture https://manavivaha.in <old-build-id>
# ... flip ...
deploy/host/mv-capture-routes.sh compare https://manavivaha.in <new-build-id>
```

Any difference in status, size or bytes is a stop, read it. If a release is meant to change
`/pricing`, delete that route from the capture file deliberately and say why in the release
notes.

## 4. The flip is blue/green

```bash
deploy/host/mv-preflight-flip.sh ...   # ports, pm2 names, BACKEND_URL, new backend answering
deploy/host/mv-flip.sh ...             # start new colour, Caddy reload, public gate, stop old
```

Do not quote a port from memory: `deploy/host/deploy-guarded.sh` and `deploy/host/README.md`
disagree about the current pair. Read `pm2 list` and the Caddyfile.

## 5. Report

```
Rung: <applied|gated|merged|deployed|live-verified>
Tree / BUILD_ID: <sha> / <id>
Routes captured: <n> compared, <n> changed
Not tested: <what, and why>
```
