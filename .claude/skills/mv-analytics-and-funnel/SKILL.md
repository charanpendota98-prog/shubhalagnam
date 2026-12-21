---
name: mv-analytics-and-funnel
description: Read and report the registration and interest funnel without inventing a number: the five coarse events, the counters that exist, and the labels a claim needs. Use when asked how many members, how much drop-off, or how a change affected signups.
---

# mv-analytics-and-funnel

The site counts five things a day. Everything else someone reports as a funnel number is
arithmetic on top of those five, and the arithmetic has to be shown.

## 1. What is actually recorded

`backend/enterprise_ops.py`:

```
VALID_COARSE_EVENTS = home_search_submitted, registration_started,
                      registration_completed, interest_sent, interest_accepted
```

- One counter per event per UTC day. `consent_granted` must be true or nothing is
  recorded.
- Zero member ids, IPs, phones or session identifiers. The summary says so in a
  `privacy_definition` field, and that sentence is part of the contract.
- `get_funnel_summary()` returns totals over the last 30 days plus the daily map.

## 2. The dashboard

`GET /api/control/analytics` is role-gated (owner, or a finance role for the money
sections). It reports members by status, photo coverage, verification evidence, gender
split, 14-day signups, top castes/states/districts. Each is a count over the current
store, not a stored trend.

## 3. How to read it without inventing a number

- **A count is a measurement with a date and a command.** Quote the day and how you got
  it, or re-run it. A number carried in a todo is not a current fact (027 entry 8).
- **A rate needs both terms named.** "Registration drop-off" is started minus completed
  over the same window, and both counters must exist for that window. If `started` was
  added later than `completed`, the ratio is meaningless for the earlier days.
- **No per-member attribution exists.** You cannot say which member dropped off, only
  how many events were recorded. Do not imply otherwise.
- **`registration_completed` is not "approved".** Approval is a staff action with its
  own count.
- **A coverage figure carries its denominator.** Name what is being counted, in the same
  sentence.
- **A live counter that is real on staging and not in production is a defect**, not a
  demo detail.

## 4. Steps for a funnel question

1. State the question as a ratio of two named counters over a named window.
2. Read the counters from the source (`get_funnel_summary`, or the analytics endpoint),
   with the timestamp of the read.
3. Do the arithmetic in the report, showing both numbers.
4. Say what the number cannot tell you: no per-member path, no cause, no cohort.
5. If the answer needs a member-level fact, say that no instrument records it.

## 5. Proof that closes the work

- The counters, the window, the command or endpoint, and the arithmetic.
- The caveat sentence, in the same paragraph as the number.
- For a change claimed to affect the funnel: before and after over comparable windows,
  and a statement that the counters are daily totals, so a same-day change cannot be
  attributed.

## Mistakes this exists to prevent

- A percentage built from two numbers taken on different days.
- "Signups are up" from a 14-day sparkline that counts created records, not completed
  registrations.
- A dashboard number quoted as a fact after the store changed.
- Analytics that quietly start recording a member identifier.
