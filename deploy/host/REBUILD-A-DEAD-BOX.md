# Rebuilding the box after a total loss

**This document no longer contains the runbook. `REBUILD-ORDERED.md`, beside it, is the runbook:
fourteen steps in order, each with the command, the check, and what a failure does to the steps
after it. Work from that file.**

The reason is a specific one, not tidiness. This document used to carry the same steps in a
different order and with five defects that a replay found: a PATH that never reached `npm` or
`pm2`, a release directory name that did not match the tarball, nothing that started Caddy or
pointed the domain at the box, a "front reaches the backend" check that could not fail, and an
install that took the repo's subset of scripts instead of the archive's full set. A reader at 3am
opens the file whose name says what they want, reads a pointer at the top, and keeps scrolling - so
a pointer is not a fix. The steps are gone from here rather than corrected here, because two
documents that both look runnable is the defect.

Emptying a document is not just deleting it. Every reference into it has to be answered for, in
this file and in the three that pointed here - `PRODUCTION-DEPLOY.md`, `deploy/host/README.md` and
`deploy/oci/README.md` - because **a pointer to a section that no longer exists is the same defect
as a pointer to a section that never did the thing.** That is why the steps were moved into
`REBUILD-ORDERED.md` before they were removed from here, and why the three READMEs now name the
ordered file.

The reasoning behind each step is not lost: it is in the step that needs it, in
`REBUILD-ORDERED.md`, which is where a reader will be looking when the question comes up. What this
file used to say is in the git history of `deploy/host/REBUILD-A-DEAD-BOX.md`, which is the right
place for a document nobody should follow.

These files stand beside the runbook, and none of them is the runbook:

- `REBUILD-ORDERED.md` - the runbook.
- `MOVING-TO-A-NEW-BOX.md` - moving to a different box rather than replacing a dead one, including
  the four pre-flight numbers a flip needs.
- `ONLY-ON-THE-BOX.md` and `BOX-ONLY-SCRIPTS.md` - what exists on the box and nowhere in the repo,
  and why a repository-only rebuild is not a rebuild.
