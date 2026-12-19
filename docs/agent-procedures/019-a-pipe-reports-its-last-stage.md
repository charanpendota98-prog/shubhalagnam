# A pipe reports its last stage

**Rule.** In a pipeline, the status belongs to the last command unless `pipefail` is set. A check that pipes a command into `tail`, `head` or `grep` and then tests `$?` is testing the last stage, not the command that mattered.

**Why.** 2026-12-18, during the gate and flip work. A pipeline inside an `if` took its status from `tail` rather than from the command that mattered, so a failing command reported success because the last stage of the pipe succeeded. The exact line is unverified here: it is recorded in the shape Main holds, not as a quotation, and this entry says so rather than printing a plausible reconstruction.

**Why the shape is worth an entry even without the line.** The defect is invisible in review, because the pipeline reads correctly, and it is invisible in the output, because the output is right. Only the status is wrong, and the status is the only thing the `if` reads.

**Check.** `set -o pipefail` in every script that pipes, and `$?` is never read after a pipeline without it. Where a script cannot use pipefail, it captures the command's output to a file and tests the command, not the pipe.

**Retires when.** Scripts run under a shell whose default is pipefail, or under a runner that reads statuses from a structured result rather than from `$?`.
