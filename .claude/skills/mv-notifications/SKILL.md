---
name: mv-notifications
description: Say and do the right thing about email, push and channel messages: what a member actually receives after each event, and what a queued row or a preview state does not prove. Use when touching email, alerts, saved-search notifications, or any sentence that tells a member they were contacted.
---

# mv-notifications

A notification is delivered or it is not. Everything in between is a row in a table, and
a row is not a message in someone's hand.

## 1. Email

`backend/email_channel.py` is the only sender. Modes via `EMAIL_MODE`:

- `off` (default): fail closed. Delivery reports "not configured"; codes are never
  logged and never returned to a client.
- `mock`: local testing only. It prints the message to the server log and reports
  success. Never in production.
- `resend`: the Resend API, with a verified domain sender. Free tier is 100 emails a
  day and 3,000 a month; quota exhaustion is surfaced as a short failure detail.

Rules that do not bend:

- A code never appears in a client response, and a "sent" answer is generic.
- A provider error, a missing key or mode `off` returns `ok=False` with a short detail.
  It never returns success to make a flow look finished.
- One real message received, at phone width, with its text, is the evidence. A green
  send call is not.

## 2. Push

- `pywebpush` is installed and the alert path exists, but push stays in **preview** until
  the owner configures VAPID keys, sender and contact. The API says exactly that in both
  languages.
- So: a push alert you "sent" in preview reached nobody. Say preview.

## 3. Alerts and saved searches

- An alert is per saved search (`set_search_alert`) and per member preference.
- The alert preference screen has its own read and write paths, and both were fixed
  after a failed read looked like "off".
- `mark_alerted` records what was already sent. A retry that ignores it sends twice.

## 4. Channels

WhatsApp, Telegram and the site's own channels belong to the owner's accounts. A
channel post is not an in-app notification and does not reach members who are not in the
channel. WhatsApp Web has no Channels tab, so channel admin work happens on the phone;
automating a WhatsApp account risks a ban.

## 5. What a member receives, by event

| Event | What they get |
|---|---|
| Registration | the confirmation screen; email only if email mode is on and configured |
| Photo decision | nothing is sent. The reason is stored and shown on their photo status screen |
| Interest sent | the request sits in the other member's inbox; a queued notification is not delivery |
| Interest accepted | contact access; an optional WhatsApp notice is not a guarantee |
| Saved-search alert | only if alerts are on, and only once per new match |
| Support ticket | a ticket id; an escalation email carries the id only |

## 6. Proof that closes the work

- The send call's real result object (`ok`, `channel`, `detail`), not the click.
- A received message: screenshot at phone width plus its text, with the recipient and
  time.
- For a preview-only path, the sentence the member sees, quoted, saying preview.
- A negative: with mode `off`, the flow still completes and says nothing was sent.

## Mistakes this exists to prevent

- "The member has been informed" when only a queue row exists.
- A verification code in a server log or an API response.
- Mock mode reaching production because it made a test green.
- A notification counted as delivered because the request returned 200.
