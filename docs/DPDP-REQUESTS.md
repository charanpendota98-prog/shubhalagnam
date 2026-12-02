# DPDP requests (member data export and erasure)

Status: support-mediated for anything beyond the existing self-service
export. Decision: Cherry, 2026-12-02.

## Data export (self-service, already live)

A member can download their own data as JSON:
GET /api/me/{tsap_id}/data-export (member-auth; owner only).
No build needed. If a member asks for their data, point them to their
account / this export.

## Erasure and everything else (support-mediated)

No self-service erasure page. Requests go through support email:
manavivaha@gmail.com.

### How a member asks

Email from the registered email address (or mention the registered
phone number and TSAP ID), saying they want their personal data erased.

### What support does

1. Verify identity: request from the registered email, or the member
   confirms registered phone + TSAP ID.
2. An admin erases the member's personal data. Payment/order ledger
   records that must be retained are kept with personal identifiers
   removed where possible.
3. Reply to the member confirming what was done.

Note: /api/user/delete-account is the marriage-exit flow (profile
deactivation), NOT DPDP erasure. Do not point erasure requests at it.

### Timing

Aim to complete within 7 days of a verified request. If anything is
held back (data shared with another member, active dispute), tell the
member what and why.
