# A gate that stops at the first failure

**Rule.** A gate runs everything and reports once. Stopping at the first failure turns every later check into a check that has not run, and the count of green checks becomes a count of what happened to be reached.

**Why.** 2026-12-18, before 02:00. The gate stopped at the first failing script, so four pytest suites and most backend scripts had never executed at all. It was found when the gate was rebuilt to run everything and report once, and that rebuild is what surfaced every other defect of the day: the swallowed output, the orphaned scripts, the CSRF refusals inside a green suite, the unclassified file.

**What the rebuilt gate runs.** 142 backend scripts, 77 pytest suites, fixture mutation, the frontend static gates, eslint, tsc, the production build, the container build, the secret and dependency checks, axe, and eight viewport shards, in one run with one report.

**Why it is the class's multiplier.** Every other shape in this directory hides one defect. A gate that stops at the first failure hides all the defects after it, and it hides them behind a single honest red, which nobody investigates twice.

**Check.** The gate's report lists every step with a status, including the steps that were skipped, and the number of steps that ran is stated. A gate whose output does not say what it did not reach is not a gate.

**Retires when.** The gate enumerates its steps from the repository and fails if any step produced no status.
