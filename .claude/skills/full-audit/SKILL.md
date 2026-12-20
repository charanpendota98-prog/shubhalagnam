---
name: full-audit
description: Run every check this repository has, in order, and report Pass, Fail, Blocked or Not tested per area. Use before a launch or when the owner asks "is it actually fine".
---

# full-audit

## Run these, in this order, and keep the output

```bash
cd frontend && npm run gate:parity          # a guard nothing runs
cd frontend && npm run test:static          # ~60 guards, 17s
cd frontend && npm run test:security
cd frontend && npx tsc --noEmit
cd frontend && npm run build                # BACKEND_URL set, or the build guard refuses
cd backend  && python -m py_compile main.py *.py
cd backend  && python -m pytest tests/test_member_endpoint_guards.py -q
bash scripts/hooks/pre-push                 # what a push would run
node scripts/scoreboard.mjs                 # the numbers, with UNKNOWN where nothing measures
```

The two expensive ones, which are CI's and not a laptop's: the eight browser shards
(`npm run test:visual -- --shard=N/8`, 198 specs, a production build each) and the backend
suites (154 `test_*.py` scripts plus 105 `tests/test_*.py` suites, each in its own process).

## The evidence rules, from 027

- A claim about what a page says needs a cache-busted raw read (unique query,
  `Cache-Control: no-cache`, redirects followed, bytes counted) or a rendered session with
  the release commit or build id.
- Reading a route is not proving it: a behaviour claim carries the request and the response.
- A green unit test is not a working feature.
- Statuses are Pass, Fail, Blocked, Not tested. Partial working is not Pass, and a
  documentation count is never a functional pass.

## Report

```
Scope / Executed vs documentation-only / Results by area (Pass|Fail|Blocked|Not tested) /
Evidence: command + first lines of output, per area /
Defects: severity, reproduction /
Not tested: what, and why it could not run /
Next decision for Cherry: <one line, or "none">
```

Do not write "all good". Write the four statuses, including the empty ones.
