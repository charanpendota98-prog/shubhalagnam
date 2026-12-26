# The drop-ins on the live box's backup unit

These three files are `/etc/systemd/system/mv-backup.service.d/*.conf` on the live box, taken verbatim
from the box's own archive (`data-20261225T231905Z.tar.gz.enc`, `host/systemd/`). Do not tidy them: a
unit nobody has run is not a unit.

They are read because the directory is named after the unit and sits beside it, which is where systemd
looks for drop-ins. The archive keeps that directory name, so the file's presence here is the same fact
as systemd reading it - not a copy that happens to exist somewhere.

- `50-onfailure.conf` - wires the unit to `mv-unit-alert@%n.service`, so a failed backup is recorded
  where it survives journal rotation. The target unit and its script are now in this repo too
  (`../mv-unit-alert@.service`, `../../host/mv-unit-alert.sh`); without them the wiring points at
  nothing, which is the defect this folder exists to stop repeating.
- `60-yield-to-live.conf` - `Nice=19`, `IOSchedulingClass=idle`. Set 2026-12-21 after TTFB spikes
  correlated with box load: the live site shares two vCPUs with every job on the box.
- `70-retention-override.conf` - `KEEP_DAILY=96`.

## The retention override is a deliberate setting, and it is the one that needs a decision

`KEEP_DAILY=96` is not the published period (24 hours plus 4 weekly anchors) and the unit's own
`Environment=KEEP_DAILY=24` says so. It is set on the box because the pruner keeps the newest N by
mtime and **cannot see what is off-box**, so lowering it deletes archives that may never have left the
machine. The drop-in's own comment says it delays deletion rather than protecting any particular
archive, and every run records `published_matches_copy=no` in its MANIFEST while it is set.

It is committed here rather than dropped, because a rebuild from this repo that reverted to 24 would
start deleting archives sooner than the box does today, silently.

**What would make it safe to lower:** a check that can confirm an archive exists off-box before the
local copy is pruned. Two pieces exist and neither is installed:

- `deploy/host/mv-offbox-carry.py` (branch `feat/offbox-carry-carrier`) uploads and verifies, and its
  stamp is written only after the object exists at the destination.
- the watchdog's backlog comparison (branch `feat/watchdog-epoch-backlog`) lists the archives on the
  box against the carried set by name, so an archive that has not left is named rather than assumed.

Until one of those runs on the box, 96 is the setting that keeps the archives that have not been
carried, and lowering it is a decision for the owner, not a tidy-up.
