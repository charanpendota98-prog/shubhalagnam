---
name: mv-search-and-filters
description: Change or debug the matches list, its filters, the best-fit order and its "why this match" reasons, or saved searches. Use when a filter does not apply, a religion rule looks wrong, the order looks arbitrary, or a saved search loses its filters.
---

# mv-search-and-filters

One engine decides eligibility. One module explains it. Anything else is a second
truth waiting to disagree.

## 1. Who decides what

- `backend/match_fit.py` is the engine. `FIELDS` declares each preference once: profile
  field, kind, faiths, whether it is a gate, whether it can be must-have, whether it is
  the faith's community field. `NICE_KEYS`, `HINDU_ONLY_KEYS` and `MUST_HAVE_ALLOWED`
  are derived from it, so the engine and the save route cannot drift.
- `verdict(user, prefs, candidate)` is the one eligibility call the routes make.
- The flag is `MANA_VIVAHA_MATCH_FIT_ENABLED`. With it off the site behaves as before.
- `frontend/src/lib/match-reasons.mjs` explains a row. A reason may only restate a
  filter the member set and a value the profile actually carries.

## 2. Religion comes first

- Hindu-only keys (sub-caste, star, rasi, gothram, dosham) are never read for another
  faith. `sects` exists for Muslim members only. Community is one key with a per-faith
  meaning and label: caste / biradari / denomination.
- A community choice belonging to another faith's list is reported by
  `foreign_community_choices()` and left out of the gate. Honouring it would empty the
  page; dropping the member's whole preference would be worse.
- The live defect this exists for: `_evaluate_partner_preferences_match` had no religion
  check, so a Hindu member's list could carry a Muslim profile with a blank community,
  while the engine claimed "same religion only".

## 3. The order, and how it is explained

Best fit sorts by matched count, then percent, then completeness, then recency, then
profile id. The id tiebreak makes the order total: two profiles created in the same
second used to keep whatever order the store held them in.

Every check carries `chose` and `listed`, the two values the verdict was read from, so
the "why" sheet does not re-derive the comparison in JavaScript. "N matched of M
checked" names the values behind each check. A reason that cannot name both is not a
reason.

## 4. Filters

- Filters live in `match-filter-query.mjs`; the URL is the state. Read the query the
  page produces before blaming the backend.
- Crossed min/max ranges are clamped and told to the member in a status line, not
  silently accepted. A min above a max used to return nothing with no explanation.
- A preference the save route never stored is inert. `gothram_exclude` read a
  preference nothing wrote; `stars`, `rasis`, `dosham` were counted as choices and
  never stored. If a filter looks ignored, check that the value is written first.
- Desktop filter scrolling and small-phone filter layout are separate defects from
  filtering: test the filter's effect and its reachability.

## 5. Saved searches

- Identity is `/api/auth/verify`'s authenticated owner, including HttpOnly cookie
  sessions. A saved profile-id hint or a missing bearer token never decides login.
- Another member's request gets 401; no bearer token is restored to persistent storage.
- Startup restores saved searches before workers start. They used to be written to disk
  and never loaded.
- Save, apply, cancel and delete each need a check: cancel must keep the search,
  confirmed deletion plus reload must leave it absent.
- Alert preference is per search (`set_search_alert`). Turning it on is not delivery.

## 6. Proof that closes the work

- The query the page sends, the response rows, and the reason strings for three rows.
- A religion case: a Hindu member's list carries no other-faith profile, and a Muslim
  member is never scored on Hindu-only fields.
- A tie case: two same-second profiles come back in id order, twice in a row.
- Saved search: create, reload, apply, delete, reload, as the owner and as another
  member (401).

## Mistakes this exists to prevent

- Two deciders: the engine and an older filter both deciding eligibility, and
  disagreeing about a blank community.
- A guard asserting one filter while the rule covers twenty.
- An order that depends on store order.
- A reason invented from the score instead of the values compared.
