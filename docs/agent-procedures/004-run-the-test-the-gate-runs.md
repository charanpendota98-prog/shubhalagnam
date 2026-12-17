# Run the test the way the gate runs it

**Rule.** A new test is proven twice: alone, and in the exact command the gate or CI runs, on a clean tree. Report both numbers. Passing alone proves the test survives isolation, not that the suite passes.

**Why.** 2026-12-18, 01:01:17 IST. `agent-01MA2JB15C38M9755SFRPHYTQP`: "When run alone, it passes (5 passed). When run together with my other suites in the same pytest process, it fails. That's test isolation: my suite's module-level `isolate_test_stores(...)` and `os.environ.update(...)` at import time change the environment for the other modules in the same process." At 01:02:23 `agent-01M91ADY36JYPH9AS77AYPAT03` hit the same wall: "Passes alone but fails in the full file run."

**Same class.** At 01:06:03 the route-inventory suite moved from "11 pass / 0 skip" to "9 pass / 0 fail / 2 skip" because the working tree was dirty, so the count described the tree rather than the code.

**Check.** Two commands and two results in the report: the single test, and the gate's own command. `git status --porcelain` empty. Skips counted and named, not folded into "green".

**Retires when.** The gate runs every test file in its own process and runs a new test both alone and in suite automatically, so the two numbers appear in CI output without an agent producing them by hand.
