---
name: security-review
description: Review a change for access control, secrets, dependencies and data exposure against what this repository actually gates. Use before a release, or after a route, auth or upload change.
---

# security-review

## What the merge gate already checks (do not re-derive it)

- `Secret and dependency visibility checks`: `npm audit --audit-level=high` fails the job,
  and a `git grep` rejects `rzp_live_…`, `AKIA…`, `-----BEGIN … PRIVATE KEY-----`, `ghp_…`.
- `backend/tests/test_member_endpoint_guards.py`: every member-scoped route refuses a
  stranger, or is on an allowlist with a written reason.
- `backend/tests/test_member_csrf_route_coverage.py`: the double-submit header on member writes.
- `backend/tests/test_auth_policy_production_guard.py`, `test_boot_environment_gate.py`,
  `test_production_config_consistency.py`: a process that cannot say what kind of box it is
  refuses to start.

```bash
cd frontend && npm run test:security
cd backend && python -m pytest tests/test_member_endpoint_guards.py -q
cd backend && python -m pytest tests/test_member_csrf_route_coverage.py -q
```

## What nothing gates, and `SECURITY_AUDIT.md` says so

- XSS taint and sink analysis.
- A complete review of every file-processing boundary.
- Git history. The repository is public (GitHub API, 2026-12-21), the merge gate's `git grep`
  is the only automated scan, and nothing scans history. A key that was committed and
  removed is still public.

## The pre-push secret scan

`scripts/hooks/secret-scan.sh`, run by the pre-push hook, scans the added lines of a push
for the shapes this repository uses, and refuses a new `.env`. It prints file, line and
class, never the value. It is not a history scan.

## Review, in this order

1. Does the change add or change a route that returns member data? Then the inventory and
   the guard test move with it.
2. Does it log, cache or serialise anything that identifies a member?
3. Does it read a credential from the environment, or from the tree?
4. Does it widen a refusal, an allowlist or a permission to make a test pass?

## Report

```
Scope / Ran: <command> -> <result> /
| finding | severity | evidence (request + response, or file:line) | owner |
Not covered: <the gap, and what would close it>
```
