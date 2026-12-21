# Matching engine v4 (server side, flag OFF)

Branch `matching/engine-v4`, base `10bf26f5`. Nothing deployed, nothing merged.
Everything below is behind `MANA_VIVAHA_MATCH_FIT_ENABLED`; with the flag off the
site behaves exactly as it does today.

## What was wrong

1. **Religion-first was not true on the live matches list.** `main._evaluate_partner_preferences_match`
   had no religion check, and the Best fit path re-sorted the rows that older filter
   had already let through. A Hindu member's list could carry a Muslim profile that
   left community blank. The engine said "same religion only"; the route never asked it.
2. **Two deciders.** The engine and the older filter each decided eligibility, and they
   reported a blank community differently (hidden-and-counted versus passed silently).
3. **Faith fields were not in the model.** Muslim sect and Christian denomination had no
   field of their own; `sub_castes` was scored for every faith; `stars`, `rasis`, `dosham`
   and `gothram_exclude` were counted as choices but no route ever stored them, so they
   were inert. `gothram_exclude` read a preference that nothing wrote instead of the
   member's own gothram.
4. **The order was not total.** Two profiles with the same created_at and the same score
   kept whatever order the store happened to hold them in.

## What changed

- `backend/match_fit.py`
  - `FIELDS`: one declaration per preference — profile field, kind, faiths, whether it is
    a gate, whether it can be must-have, whether it is the faith's community field.
    `NICE_KEYS`, `HINDU_ONLY_KEYS` and `MUST_HAVE_ALLOWED` are derived from it, so the
    engine and the save route cannot drift.
  - Faith scoping: Hindu-only keys (sub-caste, star, rasi, gothram, dosham) are never read
    for another faith; `sects` exists for Muslim members only. Community is one key with
    a per-faith meaning and label: caste / biradari / denomination.
  - `community_vocab()` reads the same list registration offers (`matchpro.RELIGION_CASTES`).
  - `foreign_community_choices()` reports a community choice that belongs to another
    faith's list and leaves it out of the gate: it can never match anyone of the member's
    faith, and honouring it would empty the page.
  - Every check now carries `chose` and `listed` — the two values the verdict was read
    from — so the "why" sheet does not have to re-derive the comparison in JavaScript.
  - `verdict(user, prefs, candidate)`: the one eligibility call the routes make.
  - `rank_key` ends on the profile id, so the order is total and independent of store order.
- `backend/main.py`
  - With the flag on, `_evaluate_partner_preferences_match` asks the engine first: one
    decider for every matches route. Flag off: untouched.
  - The Best fit pool is built from the audience rule plus the engine's hard gates
    (must-have left out, so `include_hidden` still works), instead of from the older
    filter's passing rows.
  - The save route stores `sects`, `stars`, `rasis`, `dosham`, `gothram_exclude`, and
    drops another faith's community values instead of letting them empty the page
    (never a 400: the member may be re-saving a form that predates a religion change).
  - Best fit responses carry `stale_community_choices`.

## What a member sees when the flag goes on

- Profiles of another religion stop appearing in their matches. This is the one visible
  change, and it is the spec's release blocker.
- Best fit order: matched count, then percent, then completeness, then recency, then id.
- Ties between profiles created in the same second are broken by id instead of store order.
- "N matched of M checked" now names the values behind each check.

## The member's own religion rule

The engine's default is the member's own faith. A member can open the list with
`show_other_religions: true` in their saved preferences; the save route stores it.
Absent means own faith only.

- A cross-faith pair is scored only on the fields both faiths share. One faith's
  fields are never scored against a member of another faith, even when the pair
  is shown.
- Another faith's profile never outranks one of the member's own, however well it
  scores: the section boundary is decided in `rank_key`, not in the client.
- Each cross-faith row carries `fit.other_religion: true`, so the screen can put
  it in its own labelled section.
- A profile that states no religion is never shown, opt-in or not.

Why this shape: the alternative, an operator flag that switches the whole site,
turns a member's own decision into a release event and empties lists for members
who would rather see everyone. The preference is the same rule the category
leads with, and it can ship with the UI milestone without a flag flip.

## Tests

- `backend/tests/test_match_engine_v4.py` — 26 behaviour tests: multi-select, must-have
  versus nice-to-have, faith scoping (Hindu/Muslim/Christian), stale community choices,
  determinism under shuffling, count-first ordering, tie-breaks, reason values,
  and the member's religion rule (default own faith, opt-in marks and never
  outranks, cross-faith pairs scored only on shared fields).
- `backend/tests/test_match_guard_coupling.py` — 15 tests pinning both eligibility paths
  on one matrix, flag off (today's verdicts) and flag on (engine decides). Verified by
  mutation: breaking either path fails it.
- Existing matching files stay green (121 before this branch, plus the 36 above).

## Not done

- **The before/after report has not been run on real production profiles.** This sandbox
  has no route to the member store (no SSH key, no dump, `/api/public/window` is off), so
  `qa/matching-v2/shadow_report.py` ran on a synthetic corpus. On the server:
  `MANA_VIVAHA_MATCH_FIT_ENABLED=1 python3 qa/matching-v2/shadow_report.py --store <TSAP_DB_FILE> --viewer <TSAP_ID>`
- No switch for `show_other_religions` in the UI yet, so no member can set it until
  the UI milestone. The engine's default is own faith only.
- No sect or denomination input in the UI yet, so those fields stay blank until the UI
  milestone; the engine treats a blank as unknown, never as a mismatch.
- Telugu copy for any new field labels.
- No deploy, no push: the patch is a file.
