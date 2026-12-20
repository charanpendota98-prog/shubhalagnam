---
name: red-team
description: Attack the deployed site and the member surface on purpose, read-only, and write findings where they can be acted on. Use before a launch, after an auth or payments change, or when the owner asks for a security pass.
---

# red-team

## First, the honest state of this

There is no red-team lane in this repository and no schedule that runs one. This skill is
what a pass means, what it may touch, and where it writes. It does not claim a lane exists.

What does exist, and is not a red-team pass: `backend/tests/test_member_endpoint_guards.py`
(101 member-scoped routes, each called as a stranger), `backend/tests/test_member_csrf_route_coverage.py`,
and the `supply-chain` job. Those are regression guards. A red-team pass is an attempt to
find what they do not cover.

## What a pass may touch

- The deployed site, read-only: GET requests, cache-busted, bytes counted.
- A synthetic account you created for the pass. Never a real member's record, never a real
  member's phone or email.
- The tree: routes, guards, upload paths, auth flows, the member-route inventory.

## What a pass may not do

- No writes to production, no state changes, no data deletion, even to prove a point.
- No load or stress testing without Cherry's explicit approval.
- No real member data in a report, a screenshot or a log.
- No credential values, ever. Name the class and the location.

## Where findings go

`docs/security/RED-TEAM-<YYYY-MM-DD>.md`, one file per pass, and a `SECURITY_AUDIT.md` line
that points at it. Every finding carries: the request and the response, the expected and
the actual, the severity (P0 data exposure or payment, P1 auth or core failure, P2
functional, P3 cosmetic), and what would close it. Findings go to `bug-fixer`; this skill
does not edit product code.

## The attack list this repository actually needs

1. Member-scoped routes: call each with another member's id. The inventory is in
   `backend/scripts/member_endpoint_inventory.py`; the allowlists carry written reasons.
2. Contact reveal: can a phone number be read without a mutual acceptance, or after a
   block, or after Hide Profile?
3. Session and CSRF: cookie session without the double-submit header, token version after
   a password reset, force-logout.
4. Uploads: path traversal, a non-image with an image name, a decompression bomb.
5. Payments: a forged webhook, a replayed payment id, an amount computed on the client.
6. Enumeration: does a 404 differ from a 403 in a way that names an existing member?
7. The bot: injection through a message, and whether a `pii_warning` path keeps the text.

## Report

```
Scope / Not touched / Ran: <command> -> <result> /
| finding | severity | request + response | why it matters | what closes it |
Not covered: <the gap>
```
