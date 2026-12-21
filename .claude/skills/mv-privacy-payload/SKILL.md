---
name: mv-privacy-payload
description: Build or change any response that carries member data: the eleven public teaser fields, the per-viewer grants, and what may never enter a score, a log line or an explanation. Use when adding an endpoint, a row builder, a log, a match explanation, or a public surface.
---

# mv-privacy-payload

If the viewer cannot see a field, the field does not participate. Not in the response,
not in the score, not in the explanation, not in the log.

## 1. The eleven public fields

`_public_teaser()` in `backend/main.py` is the complete field set a signed-out client may
see for one profile:

```
profile_for, gender, age, marital_status, district, state,
has_photo, photo_url, boosted, placement_label, teaser
```

That is exactly eleven, pinned both ways by `backend/test_wave9_hardening.py`
(`TEASER_KEYS`) and `backend/test_anon_profile_surface.py` (`PUBLIC_KEYS`). Never widen
it. A new public endpoint builds its rows through this function, not through its own
dict.

- `photo_url` is empty for a signed-out visitor. `has_photo` is true only when the photo
  is approved **and** not private: whether an eligible photo exists is public, the photo
  is not.
- `boosted` and `placement_label` disclose paid placement. That is not member identity
  data.
- Name, community, education, occupation, salary, family and every contact field are
  member data. No recorded consent covers showing them to a visitor.

## 2. Per-viewer grants

`backend/profile_grants.py` covers the two most sensitive fields: `birth_details` and
`photo`. A member decides per viewer, not with one global switch.

- **Fail closed.** No viewer identity means no birth field and no photo. A member set to
  per-viewer withholds from everyone without an active grant, including callers that
  pass no viewer at all.
- **An unreadable store fails closed too.** A missing store means nobody has set
  anything; a corrupt one means we cannot know who set what, and that restricts rather
  than publishes.
- **The extra birth facts are never public under any mode:** `dob`, `birth_time`,
  `birth_place`, `dosham`. `public` only covers the star/rasi/gothram that approved
  members already see.
- **A grant is bounded:** it expires, it can be revoked, and it dies with the member's
  visibility. Expiry is re-checked on every call, not only when a cache is built.
- The check runs on the server for every read. `interest.safe_user` asks this module
  before a birth field leaves the process; the photo, card, preview and broadcast paths
  ask before they render one.

## 3. What may never enter a score, an explanation or a log

- A field the viewer cannot see does not participate in a match score, a rank, a reason
  string, or a "why this match" sheet. If it is hidden, it is not evidence.
- A log line holds ids, a field name, an event name and a timestamp. Never a value. A
  value copied into an audit trail outlives every revocation.
- A phone number is not anonymised by an unsalted hash: the space of Indian mobile
  numbers is small enough to enumerate, so a plain `sha256` is a pseudonym, not an
  anonymisation. Use the salted form the codebase already has, and fail closed when the
  secret is absent.

## 4. Proving an anonymous view

`/api/auth/verify` returning `valid: false` does not prove a request is anonymous: an
owner control cookie is HttpOnly and invisible to `document.cookie`. Only a request
carrying no cookies proves an anonymous view. Measure through the session you claim.

## 5. Proof that closes the work

- The response body for a signed-out request, with exactly the eleven keys, and a
  `set(row) == EXPECTED_KEYS` check rather than a subset check (a subset check passes
  when a key is missing).
- The same profile as owner, as an accepted member, and as a stranger: three bodies.
- The grant path: granted, expired, revoked, and the blocked owner.
- The log line you wrote, quoted, showing no value.

## Mistakes this exists to prevent

- A subset check that proves "no extra keys" and says nothing about lost ones.
- An endpoint that builds its own row and quietly adds a field.
- A hidden field used in a score, then mentioned in the explanation.
- A hash called anonymous.
