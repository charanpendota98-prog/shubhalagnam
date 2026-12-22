# Public complaint intake: review notes (2026-12-23)

The candidate adds one public surface: a complaint form that needs no account, a
reference number shown in the same response, and the same complaint in the staff
queue staff already work. These notes are for whoever reviews or extends it.

## What the candidate changes

- `POST /api/complaints` takes subject, message, an optional contact and an
  optional profile reference from a signed-out visitor, stores a durable ticket
  with the published clocks (24 hours to acknowledge, 7 days to resolve), and
  returns the reference and the recorded copy in the response body with
  `Cache-Control: no-store`. There is no public lookup route for a reference.
- The receipt is the only place a person sees their complaint. Nothing is mailed
  to an unverified address, and the public create path sends no mail at all.
- Staff dispositions distinguish what actually happened: a recorded call, an
  explicit reviewed closure that claims no delivery, and the existing member
  reply path. A call log leaves the ticket open.
- `/help`, `/contact` and the legal footer point at the form. The footer line
  says what the route does (no sign-in, reference number on screen) and is
  asserted together with the route in
  `backend/tests/test_public_complaint.py::test_the_footer_line_and_the_route_it_points_at_agree`.
- Sanitizer telemetry records that an input carried markup (kind, field, input
  length) and keeps none of its text, so complaint prose cannot reach the admin
  abuse view through `clean()`.

## What it does not claim

The record stamps the clocks the site publishes; it does not prove a human read
the complaint inside them, that a reply was delivered, or that anything was
resolved. No staffed escalation exists. Payment and safety clocks are separate
questions and are not answered here.

## Checking the help chat launcher

`SupportBot` decides whether to show its launcher only after a client fetch to
`/api/support-bot/config`, and that fetch starts 1.5 seconds after the component
mounts. Until it answers, the launcher slot renders an invisible placeholder, so
the control is genuinely absent from the DOM.

Any DOM-based check, human or scripted, has to wait for
`button[aria-label*="chat" i]` (or at least several seconds after load) before
concluding anything about it. A quick read on a cold page reports the control as
missing in **both** locales. That is a timing artefact, not a locale gap: one
shared shell mounts the bot for Telugu and English, and `/en/help` renders the
same component as `/help`.

## How to check it locally

Backend: `APP_ENV=development MANA_VIVAHA_SUPPORT_BOT_ENABLED=1` with
`MANA_VIVAHA_STATE_DIR` pointed at a scratch directory, so test complaints never
touch a shared state file. Frontend: `BACKEND_URL=http://127.0.0.1:8000 next dev`.
Keep complaint content synthetic, and treat the form as signed out unless a test
says otherwise.
