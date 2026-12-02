# DPDP requests (member data export and erasure)

Status: support-mediated for anything beyond the existing self-service
export. Decision: Cherry, 2026-12-02.

Support mailbox: the configured SUPPORT_EMAIL (backend/advanced11.py,
env `SUPPORT_EMAIL`). Use the configured value - see the env, not this
file.

## Data export (self-service, already live)

A member can download their own data as JSON:
GET /api/me/{tsap_id}/data-export (member-auth; owner only).
No build needed. If a member asks for their data, point them to their
account / this export.

## Erasure and everything else (support-mediated)

No self-service erasure page. Requests go to the support mailbox above.

### How a member asks

Email from the registered email address (or mention the registered
phone number and TSAP ID), saying they want their personal data erased.

### What support does

1. Verify identity: request from the registered email, or the member
   confirms registered phone + TSAP ID.
2. Erase the member's personal data (see the store list below).
3. Reply to the member confirming what was done and what was retained.

Note: /api/user/delete-account is the marriage-exit flow (profile
deactivation), NOT DPDP erasure. Do not point erasure requests at it.

### What erasure means today (no dedicated endpoint)

There is no admin erase/purge endpoint; an operator does this by hand
against the JSON stores and media directories. Personal data for one
member (their TSAP ID) lives in:

- backend DB_USERS (main user store): the member's record - profile
  fields, phone, email, preferences, tokens.
- smart12 stores: UNLOCKS and REVEAL_LOG rows where the member is
  viewer or target; their assisted-service ORDERS rows (see retention
  below).
- ecosystem3 stores: support tickets and the consent ledger entries
  for the member.
- referral stores: PAYOUTS and CLICKS rows tied to their referral
  code, and their referral code itself.
- media directories: their photos, generated cards, and voice intro
  files (VOICE_MEDIA_DIR etc.); remove the files, not just the URLs.
- vendor records if they registered as a vendor (vendors stores).
- saved_searches_state.json (backend/quality.py) and push
  subscriptions (push_state.json) keyed by their TSAP ID.

Cross-member stores - rewrite, don't delete (their rows belong to
other members' history):

- DB_INTERESTS (backend/interest.py): rows where the member is
  from_id or to_id - strip from_name/to_name, blank the free-text
  note field.
- ecosystem3 state: moderation appeals, photo-access grants, family
  invites/collaborators/suggestions, vendor quotes and reviews that
  name the member.
- ecosystem3 verification_records (backend/ecosystem3.py): clear
  detail_summary and rejection_reason, and also the reason text copied
  into each history[] entry. Keep a status-only marker (decision, at,
  reviewer) if an audit trail is needed.
- consent ledger rows naming the member: keep the row only with the
  note cleared and names removed (see retention).

Retained, with personal identifiers removed where possible:

- payment/order ledger entries needed for accounting (order id,
  amount, UTR). Strip name/phone/TSAP ID from the row copy.
- audit/consent entries the law or dispute handling requires - kept
  only with the note field cleared and any names removed (the consent
  note can carry names, quality.py).

Backup caveat: off-host backups may still contain the erased data
until they rotate out under the backup retention window. Tell the
member this in the confirmation reply.

### Timing

Aim to complete within 7 days of a verified request. If anything is
held back (data shared with another member, active dispute), tell the
member what and why.
