---
name: mv-client-handoff
description: Assemble the handover pack: what is live, the runbook, and the exclusions list, stated as levels rather than as "ready". Use when preparing a client handover, an acceptance card, or any report that says how finished the site is.
---

# mv-client-handoff

A handover is a set of claims a stranger will rely on. The pack is only as good as the
exclusions list.

## 1. The four levels, never blurred

- **merged**: the commit is on main.
- **deployed**: the running server serves it.
- **live-verified**: you opened the real site, both widths, both languages, after the
  deploy.
- **accepted**: the client's own walkthrough passed.

Most overclaims happen by putting three of these in one sentence. Write the level you
reached, and the evidence for it, in its own line.

## 2. The pack

1. **What is live**: the release commit, the frontend build id, the deploy time, and the
   routes swept.
2. **The acceptance card**: PASS, HOLD or BLOCKED per area, with the check behind each.
   The client card was **HOLD** on 2026-11-23 for two named reasons: a signed-in
   walkthrough, and a monitored grievance mailbox.
3. **The exclusions list**, each with its reason and its state:
   - paid checkout off (no merchant approval; the gateway is the owner's own work)
   - real phone OTP untested (not configured)
   - real camera and liveness untested (no real device)
   - screen-reader speech untested
   - real email delivery untested
   - the parts of the site that are built but not live
4. **The runbook**: deploy, flip, rollback, backup, restore, and who owns each. Point at
   the scripts, not at prose: `deploy/host/`, `scripts/backup-volume.sh`,
   `scripts/restore-volume.sh`, `PRODUCTION-DEPLOY.md`.
5. **Access**: who holds what, and what is deliberately not shared.
6. **What the client must do**: the decisions and accounts only they can supply.

## 3. The rule about "ready"

`PRODUCTION-DEPLOY.md` opens at **NO-GO**, and only recorded operator evidence changes
it. Never write "production ready", "fully ready" or "complete". The honest sentence is
what level was reached, what is excluded, and what would move it up a level.

A free-core handover with a named exclusions list is a finished deliverable. A claim of
"fully ready" with the exclusions buried is a defect that surfaces the first week.

## 4. The runbook has to be runnable by someone else

- Every command in it was run by you, in that form, and produced the result you quote.
- No step depends on a path in your own workspace: a handoff travels as an attachment
  or a pushed file (LESSONS 18).
- Rollback is a step with a measured result, not an intention.
- Secrets are never in the pack. Access is described, credentials are not included.

## 5. Proof that closes the work

- The pack itself, with the release identity and the date of each claim.
- Each exclusion with the reason it is excluded and what would clear it.
- The runbook commands and their last observed output.
- The client-facing sentence, quoted, that states the level without overclaiming.

## Mistakes this exists to prevent

- "Merged, deployed and verified" in one line when only merged was true.
- Exclusions discovered by the client after handover.
- A runbook written from memory, with a step that was never executed.
- A PASS card signed on an inventory count rather than a functional check.
