# A launch killed by its own probe

**Rule.** Under `set -Eeuo pipefail`, a probe whose non-zero status is not handled kills the script that depends on it. Every probe is wrapped, every branch is an `if` rather than a `&&` chain, and an ERR trap logs the line and rolls back, so an unexpected failure cleans up instead of stopping silently.

**Why.** 2026-12-18, the first launch of the deploy flip. The script exited silently at the first poll: a command substitution carrying the probe's non-zero status killed it before it reached the health check that the probe existed to feed. Nothing destructive had run, which was luck rather than design.

**Why silent is the dangerous part.** A script that dies loudly leaves a trace somebody reads. This one exited with a status and no output, at the moment when the operator's attention was on the site rather than on the script. The health check it never reached is the one that would have said whether the flip worked.

**What was changed.** `|| true` on every probe, `if` instead of `[ ] && break`, and an ERR trap that logs the failing line and rolls back.

**Check.** Before a launch script is used: run it once against a target that fails at each probe in turn, and confirm it reaches the health check and the rollback. A launch script that has never been run to failure is a script whose failure path is a guess.

**Retires when.** Launch scripts run under a supervisor that reports an exit status and a last line to the operator without the script having to do it.
