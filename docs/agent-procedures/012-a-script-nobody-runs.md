# A script nobody runs is not a test

**Rule.** A test file counts as coverage only when a gate runs it, and a script's verdict comes from its own summary line as well as its exit code. A script that prints its failures and exits 0 is worse than no script, because it will be counted.

**Why.** 2026-12-18, 01:44. Three backend scripts, `assault27_part2.py`, `assault28_live.py` and `e2e_referral_r12.py`, had no runner at all. Two of them printed their failures and exited 0. The first real run of `assault27_part2.py` executed 210 cases and failed 107 of them, and nobody had seen that number because nobody ran the file and it exited 0 when they did.

**What was built.** `backend/assault_runner.py`. A bare invocation prints usage and exits 2, so a misconfigured gate cannot report success for doing nothing. Three outcomes kept distinct: 0 everything that ran passed, 1 something failed, 2 something was skipped. Skipping is never a pass. The verdict comes from the exit code and the script's own summary line, and a script that prints no verdict counts as a failure. `--self-test` proves the wiring: a clean script passes, a script that prints a failure and exits 0 is reported as failed, a script with no verdict is reported as failed. Both offending scripts now exit 1 when they report failures.

**Why the first run mattered more than the runner.** The storm's 107 failures were mostly its own setup: a payout minimum the app no longer uses, a synthetic member with no status, an OTP record written in a shape the app stopped reading, and a payment config nobody had set. 810 cases now run where 210 stopped at the first block. The number of cases a suite can reach is a measure of how much of it its own setup was blocking.

**Check.** Every test file is reachable from one runner, the runner is in the gate, a bare run of the runner fails, and skipping is reported as a third outcome. When you add a script, run it once by hand before it counts.

**Retires when.** The gate enumerates the test files itself and refuses a file that no step reaches.
