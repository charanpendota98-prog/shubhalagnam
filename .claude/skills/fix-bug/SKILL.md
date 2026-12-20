---
name: fix-bug
description: Fix a reported defect at its root cause, with a reproduction and a regression test. Use when something is broken and the cause is not yet known.
---

# fix-bug

## 1. Reproduce before you read the fix

A failing test, or a captured request and response. No reproduction, no fix.

```bash
# backend: one file, the way the gate runs it (its own process)
cd backend && python test_interest_antiban.py
cd backend && python -m pytest tests/test_member_endpoint_guards.py -q
# frontend: the static chain, then the one spec that covers the area
cd frontend && npm run test:static
cd frontend && node scripts/visual-specs.mjs --list | grep -i <area>
cd frontend && npm run test:visual -- --shard=1/8
```

## 2. Find the cause, not the call site

Follow the call graph one level down: a guard can live in a helper the route calls
(`docs/agent-procedures/027`, rule 2). Reading a route proves what the code contains, not
what it does: a claim about behaviour carries the request and the response (rule 3).

## 3. Fix one thing

One behaviour per commit. No allowlist entry to silence a guard, no widened range, no
`try/except` around an assertion, and never an edited test to agree with new behaviour
(rule 21).

## 4. Write the regression test

It must fail without the fix and pass with it. Say which you saw.

## 5. Run what the gate runs

```bash
cd frontend && npm run test:static && npx tsc --noEmit
cd backend && python -m py_compile main.py *.py
```

Then `bash scripts/hooks/pre-push` for the same checks a push would run.

## 6. Report

```
Defect / Reproduction / Root cause (file:line) / Fix (file:line) /
Regression test (fails before: yes, command + output) / Suite: command + result
```

Same mistake twice: stop. That is a missing diagnosis, not a missing patch.
