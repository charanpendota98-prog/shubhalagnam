# Trust and safety: fake profiles, duplicate photos, spam

Status: built, tested against synthetic data, **not deployed**. Every detector
runs locally with no paid service. Nothing here rejects, hides or bans a member
on its own: the output is evidence for a human reviewer.

## Why this shape

A matrimony site is only worth what its profiles are worth. Three failure modes
cost real users:

1. A stolen photo on a fake profile. The real person's face is now on a site they
   never joined, and the member who paid attention to it is being defrauded.
2. One person holding five accounts, farming interests or pushing a scam from
   throwaway contacts.
3. A bio or an interest note that asks for money, a WhatsApp number or a visa fee.

The opposite failure costs just as much: a genuine member turned away because a
detector guessed wrong. In this community the same photo studio, the same
backdrop and the same pose are normal, families register two children from one
phone, and an NRI's number stays Indian. Every rule below is written, and
tested, with that in mind. A signal is never an accusation; it is a reason for a
staff member to look.

## What was built

| Piece | Where | Flag (default) |
| --- | --- | --- |
| Duplicate / near-duplicate photo fingerprint | `backend/photo_dup.py` | recorded when `TRUST_SIGNALS` is set |
| Face box for alignment | `backend/photo_face.py` (additive field `face_box`) | always |
| Contact quality: disposable email, role account, provider typos, mailbox aliasing, phone patterns | `backend/trust_signals.py` | `TRUST_SIGNALS` |
| Same-person cluster: phone, mailbox, device hash, name+DOB, reused photo | `backend/trust_signals.py` | `TRUST_SIGNALS` |
| Scam / spam wording, English and Telugu, with evasion folding | `backend/trust_signals.py` | `TRUST_SIGNALS` |
| Repeat-message detection for interest notes | `backend/trust_signals.py` | `TRUST_SIGNALS` |
| Registration / profile-edit / interest hooks | `backend/main.py` | `TRUST_SIGNALS` |
| Staff review queue `GET /api/trust/queue` | `backend/main.py` | staff key required |
| Report / block controls on the request a member is looking at | `frontend/src/components/SafetyActions.tsx`, mounted in `requests/page-client.tsx` | always |

`TRUST_SIGNALS` is **unset by default**. Unset means off: no field is written,
no extra work is done, and behaviour is identical to before this change. Setting
it to `shadow` records signals for staff and changes nothing a member sees. There
is no `enforce` mode: the design deliberately has none.

## Detector by detector: how it is proven

All tests are in `backend/tests/`, run with the repository's normal pytest.
Fixtures are synthetic images and strings generated inside the test process. No
member record is read, written or exported.

### 1. Duplicate and near-duplicate photos

`photo_dup.fingerprint()` stores the file digest plus three gradient hashes and a
16x16 grey thumbnail of the **face region**, aligned to the box the existing YuNet
detector already finds, padded by 35%.

- True positive: the same photo re-encoded at quality 55, resized to 60%, cropped
  8%, brightened 12%, blurred, or rotated 2° is flagged.
- False-positive guard: different synthetic people are not flagged, including a
  set photographed against one studio backdrop in one pose (the worst case).
- Documented false negative: a left-right mirrored copy is not caught. The fix for
  that is a face-embedding model, not a looser threshold, which would start
  flagging different people.
- Robustness: undecodable bytes raise a clean `ValueError`, malformed stored
  fingerprints compare as `unknown` instead of crashing a request, and a square,
  a panorama and a 64x64 image do not raise.

Measured on the calibration corpus (`scripts/calibrate_photo_dup.py`, 40 people,
300 same-photo pairs, 1225 different-person pairs):

```
recall 0.907   false-positive rate 0.0057 (7 of 1225)   same-studio false positives 1
```

What that corpus can and cannot prove is written at the top of the script:
synthetic portraits are simpler than photographs, so the false-positive number is
a worst case by construction rather than a production estimate. The gate stays a
staff-review signal, never an automatic rejection, until it is measured on real
consented photos.

### 2. One person, several accounts

`trust_signals.registration_signals()` combines the contact signals with what the
account shares with existing ones: phone, canonical mailbox (Gmail dots and `+tags`
collapse), device hash, name+birthday, name similarity, and a reused photo.

- Fires: a second account on one phone, the same name and birthday, a reused
  photo (the strongest single signal, weight 50-55 and enough on its own to put
  the profile in front of a reviewer before it gets reach).
- Does not fire: two unrelated members score `clear`; two family members
  registering from one browser are recorded as `DEVICE_REUSED` and stay in
  `clear`/`watch`, because one device for a family is normal.

### 3. Disposable or mismatched phone and email

- Fires: `mailinator`, `yopmail`, `guerrillamail` and ~90 other throwaway domains;
  role mailboxes (`info@`, `support@`); misspelled providers (`gmal.com`);
  numbers with one or two distinct digits, six-digit runs up or down, invalid
  Indian mobile prefixes, wrong length.
- Does not fire: a normal Gmail with a dot in it, a company address, a valid
  Indian mobile, an NRI profile whose number stays Indian (the family manages it).
- Aliasing: `ravi.kumar+x@gmail.com` and `ravikumar@gmail.com` collapse to one key
  so the cluster check sees the same mailbox; `ravi.kumar@` and `ravi.kumari@` do
  not.

### 4. Scam and spam wording

`trust_signals.text_signals()` scores bios, profile text and interest notes for
money requests (including UPI handles and bank details), abroad-job/visa scams,
army-defence impersonation, off-platform contact, advertising, urgency and
harassment, in English and Telugu.

- Fires: an "army officer" bio asking for a visa fee by UPI; a Telugu money
  request; a loan advertisement with a link; a phone number in a bio; the same
  pitch sent to several members.
- Does not fire: a software engineer on an H1B, a nurse in Dubai quoting a salary,
  a bio that says "urgent", a normal Telugu family bio.
- Evasions handled: `w h a t s a p p`, `m0ney`, zero-width characters, word order.
  Contact details (URLs, UPI handles, phone-shaped digits) are read from a view
  that keeps `@`, dots and digits, because the leet-folded view destroys them.

### 5. Report and block, where the member actually is

The endpoints (`/api/report`, `/api/block`) and the `/safety` page already
existed. What was missing was a way to reach them from a profile: the requests
page told members to "use report/block controls" that were not there, and the
safety form asks you to type a profile ID.

`SafetyActions` puts a Report (category + optional detail) and Block (with an
explicit consequence line: both profiles hidden, outstanding contact link
cancelled) control on every received and sent request row, in Telugu and English.
It requires a session, uses the same endpoints and the same CSRF boundary as the
safety page, and reports failures instead of showing a false success.

Verified with `tsc --noEmit` over the frontend project. Not verified in a running
browser: that needs a signed-in session on a device, which this task could not do
without touching real accounts.

What a block does and does not do to the profile page, stated because members ask
and because a future change to this route has to know it was decided:

- **A block is symmetric in what it hides, not in whether it refuses.** `safety.is_blocked`
  asks both directions, so the blocker and the blocked member receive the same reduced
  profile from each other: 39 fields against an uninvolved member's 42, the difference
  being star, rasi and gothram, with the photo path withheld. Neither is refused. The
  pair disappears from every list (search, matches, similar, second-marriage, views),
  so a list is where a block removes a person and the profile page is where it removes
  only the birth facts. A member who blocks someone should not expect that person's
  profile to vanish from a direct link.
- **The blocked viewer still gets the profile, minus the birth facts.** This route
  deliberately does not refuse a blocked viewer with a 404. A refusal was tried
  (2026-12-19) and reverted: the block only refuses a *signed-in* viewer, so the
  same member signed out still gets the teaser and any other member still gets the
  profile, which makes a 404 a signed-in-only signal that a second fetch names.
  What a blocked viewer receives is what an uninvolved member receives minus star,
  rasi, gothram and the photo path, which is the same answer a member who never
  granted those fields gives, so the block cannot be read out of the payload.
  `backend/test_block_indistinguishable.py` pins that, by value, not by status.
- **The owner still sees the visit.** The profile page posts `/api/view` only after
  a successful load, and the blocked read succeeds, so a blocked member's visits
  keep appearing in the owner's "who viewed me". That is deliberate: the owner's
  own log is the one place an attempt should be visible, and refusing the read
  would have taken the only evidence that someone kept trying.

## Cost

No paid service, no API key, no model download.

- Photo fingerprint: ~2.5 ms for a 420x560 upload, ~95 ms for a 3000x4000 phone
  photo, pure Pillow, no extra process, ~550 bytes stored per profile.
- Comparison against every known photo: ~0.09 ms each, so a full scan of 1,000
  profiles is ~90 ms; at 5,000 it is ~450 ms and wants an index instead of a loop
  (see below).
- Text and contact scoring: microseconds, pure Python.
- Server load: registration does one extra fingerprint plus one comparison per
  stored photo. Nothing runs per page view.

## What still needs a human, not code

1. **Every duplicate-photo match.** Two photos side by side, a decision. This is
   the rule that turns away a real member if it is wrong.
2. **A reused photo on a second account.** Could be a scammer, could be someone
   who lost their login. Only a person can tell.
3. **Scam wording.** A reviewer reads the hit in context; the queue shows the
   matched phrases, not a verdict.
4. **Ban, hide, ban-appeal.** Unchanged: the existing moderation queue with the
   owner-only ban rule.
5. **Calibrating the photo rule on real photos.** Needs a consented, already
   public set of photos of different people. That touches member data, so it is a
   decision for the owner, not something this task may do.

## Open items, in the order they matter

1. **Face-embedding comparison (the real fix for photo reuse).** OpenCV already
   ships with the app; an SFace ONNX model (~37 MB) would measure "same face"
   instead of "similar picture", which is what mirrored, cropped and filtered
   copies need. It is local and free, but it is face recognition: it needs the
   owner's explicit yes, a written purpose, and a retention rule. This is the
   single highest-value upgrade.
2. **Index the photo comparison.** Today a registration compares against every
   stored fingerprint. Under ~1,000 profiles that is fine; beyond that, bucket by
   the first 16 bits of the dHash so only nearby candidates are compared.
3. **Backfill fingerprints for existing photos.** Only new uploads carry one
   today. Backfilling means reading member photos, so it needs the owner's yes
   (it is the same decision as the selfie face-match question already pending).
4. **Phone OTP.** The strongest anti-fake-account control is a verified number,
   and it is a paid step (DLT registration plus per-SMS cost) that is still
   waiting on the owner.
5. ~~Show signals inside the existing admin screens.~~ **Done.** Signals now ride
   on `GET /api/moderation/queue`, the response the AdminOps panel already loads,
   and the panel renders them under "Trust signals". `/api/trust/queue` still
   exists for scripts, but it is no longer the only way in: a queue no screen opens
   is decoration.
6. **Decide the holding rule.** Today a `high` band only means "a reviewer looks
   first". Whether a high band should also stop the profile from going public
   until it is cleared is a product decision for the owner, not a code decision.

## Rollout

1. Merge, deploy with `TRUST_SIGNALS` unset. Nothing changes.
2. Set `TRUST_SIGNALS=shadow`. Signals are recorded; members see no difference.
3. Watch the queue for a week. Judge the false-positive rate on real traffic.
4. Only then discuss any member-visible effect, which would need the owner's
   decision and its own design.

## Duplicate people are flagged, not refused

`/api/register` used to refuse a second signup on normalized name + exact DOB +
one more matching field (father name, district+caste, or caste alone). On this
site that collides with real people: Telugu names repeat heavily, castes are
shared by millions, and a date of birth is not a secret. A refused member is a
worse outcome than a duplicate a human can see, so that path now:

* lets the registration through,
* writes `person_staff_hints.possible_duplicate` on the new profile (matched
  profile id, which fields matched, when),
* appends `person_staff_hints.possible_duplicates` on the profile it resembles,
  so a reviewer sees the pair from either side,
* and counts the event (`duplicate_identity_flag`) without blocking anything.

Both fields are staff-only: they are excluded from every member-facing serializer
and pinned by `backend/tests/test_duplicate_person_flag.py`.

Two refusals stay hard, because the evidence is hard: the same phone number, and
an already-verified email bound to another account.

### Status: this is a hypothesis, not detection

The first production run against the real store (19 rows, 2026-12-16) found **0
collisions**. That is the expected outcome whether the rule works perfectly or is
useless: for two different people to collide they must match on normalized name
AND exact date of birth AND caste-or-father, so across 171 pairs the chance is
vanishing either way. The rule has **zero demonstrated true positives**; it has
fired only in synthetic tests. Do not describe it as detection until it has.

**Correction, 2026-12-16.** An earlier draft of this section read the 0 as a "no
input" zero, because most fields were empty on those rows. That was wrong. Quick
registration - the default mode - requires full name, date of birth, religion,
caste, state, district, phone, password and photo
(`frontend/src/app/(telugu)/register/page-client.tsx:1406-1424`), so every row had
all the inputs this rule needs. The fields that were empty (`father_name`,
`height`, `marital_status`, `native_place`, `family_type`, `expectations`,
`about_myself`) are the full-form fields quick mode never asks for, and the rule
handles a missing father name on both sides through its caste clause.

So the 0 is a real "nothing to find" on those 19 rows, not a rule running blind.
That is weaker evidence than it sounds - 171 pairs cannot measure a rate - but it
is not vacuous, and the review trigger below can fire on the default path.

**What this rule can catch, and what it cannot.** It catches someone who forgot
they already registered and typed the same name and date of birth again - a real,
benign, recurring support problem, not fraud. It does **not** catch a deliberate
duplicate: a person making a second profile varies exactly these fields, so recall
against deliberate duplicates is near zero by construction. The signal that
survives deliberate variation is phone, device and photo - not a name rule.

**How this gets measured.** The three buttons on a look-alike row produce a
labelled dataset. Firing rate with staff labels is the measurement:

* fires and staff press **same person** -> the rule earned its place;
* fires and staff press **different people** -> the rule is a nuisance and gets
  **retired, not tuned** (a tuned name rule is still a name rule);
* never fires -> no evidence, and no evidence means retirement, not patience.

**Where the signal has to appear.** Every registration lands as `is_approved:
false` with `review_state: draft`, so a human already approves every account
before it is listed. The pair hint therefore belongs on the approval screen the
reviewer is already looking at, not only in a queue someone has to remember to
open. The queue is the second place, not the first.

That is now built: `/api/control/profile-queue` rows carry `duplicate_of` and
`duplicate_matched`, and the control panel's profile queue renders the hint on the
row, in Telugu and English, above the ordinary Approve and Reject buttons. It is
one line of evidence, not a new decision surface: approving a profile is the
action that already existed, and the hint does not change what the buttons do.
Resolving a pair - either way - removes it from the queue, because a decision that
leaves the row in place is a row staff press again next week.

**Review trigger.** After the next 100 registrations, whoever reviews the queue
counts: how many pairs fired, and what staff pressed. If the count is zero, the
rule is retired or folded into a cluster view (phone + device + photo) rather
than kept on faith. This is the same standard as the photo duplicate gate:
evidence before trust.

No false-positive rate will be quoted from synthetic names. A number estimated
from a made-up name distribution measures the distribution, not the members.

## Read-only audit: would the old duplicate rule have refused anyone?

`backend/scripts/review_duplicate_people.py` answers one question about the rows
already in the store, and nothing else:

    python scripts/review_duplicate_people.py --db /path/to/data_db.json
    python scripts/review_duplicate_people.py --json

It prints per row only the five fields the rule used - normalized full name, date
of birth, whether a father name is present, district, caste - then any colliding
pairs and the fields that matched. No phone, no email, no photo, no address. It
opens the store read-only, writes nothing, imports nothing from the app, and
prints the store's sha256 so the output can be tied to an exact file. Exit codes:
0 no collision, 2 at least one collision, 1 could not read.

It also reports rows the rule cannot screen at all: the rule normalizes with
`[^a-z0-9]`, so a name written in Telugu script normalizes to an empty string and
never matches anything. Those rows are listed explicitly rather than counted as
"no duplicate".

## Names in any script

The rule compares names after Unicode NFC and case-fold, keeping every letter,
mark and digit in any script. It used to keep only `[a-z0-9]`, which turned a name
written in Telugu script into an empty string - so on a Telugu site nobody who
registered in Telugu was ever screened. Marks are kept on purpose: Telugu vowel
signs are combining marks (Mn/Mc), and `str.isalnum()` drops them, which would
compare two different names as equal. A test pins that రాజు and రాజ are different.

Cross-script matching (Telugu script against a Latin transliteration) is **out of
scope**. Transliteration is lossy in both directions and a wrong name match is
worse than a missed one, so nobody should assume it works.

## Resolving a look-alike pair

`POST /api/moderation/duplicate/resolve` (staff) takes `{a, b, action, note}`:

| action | what happens |
| --- | --- |
| `same_person` | bans the **newer** profile; the older is kept. No merge: combining two members' contact details and photos is its own consent problem. |
| `different_people` | dismisses the pair for good. Stored against the pair key (both ids, sorted, joined), never against either profile, so a later edit or a fresh flag cannot resurrect a pair a human already judged. |
| `not_sure` | nothing is written; the pair stays in the queue. |

Dismissals live in `data_pair_dismissals.json` next to the core store (atomic
write, fsync), keyed by pair, and the queue skips any dismissed pair - for both
the person signal and the photo signal. Dismissal changes no member record at all;
a test asserts both profiles are byte-identical afterwards.

The panel shows the three buttons on a look-alike row under Trust signals.

### Where the dismissal file lives

`duplicate_pairs.describe()` resolves it in this order, and the app prints one
`[PAIR-DISMISSALS]` line at startup with the answer:

1. `TSAP_PAIR_DISMISSALS_FILE`, if set.
2. `MANA_VIVAHA_STATE_DIR/data_pair_dismissals.json` - the directory
   `backup39.state_files()` copies wholesale and restore writes non-core files
   back into, so dismissals survive a deploy **and** a restore.
3. Beside the core store (`dirname(TSAP_DB_FILE)`) - durable across restarts, but
   outside the state directory, so the backup writer will not copy it.
4. The application directory, when nothing is configured - not durable across a
   deploy; `describe()` says so.

If the line says `backup=NOT COVERED`, either set `MANA_VIVAHA_STATE_DIR` or add
the file to the backup set explicitly.

## The photo duplicate signal, measured

`photo_quality.phash` is a 64-bit whole-frame dHash compared against every stored
photo at `DUP_MAX_DISTANCE = 6` bits, and `photo_dup.compare` adds a three-scale
dHash plus a 16x16 correlation for the staff-facing verdict. Both numbers were
inherited from a synthetic-face calibration, so they were measured on a public
labelled corpus.

**Corpus.** LFW, the official 10-fold pairs file: 6,000 pairs, 3,000 same-person
and 3,000 different-person, 7,701 unique images. Ground truth is the pairs file,
decided by someone other than us. Provenance: `vis-www.cs.umass.edu` does not
resolve from the build box, so the images and `pairs.txt` came from the
scikit-learn mirror of LFW, which carries the same official pairs file and the
same 13,233 images.

**Sweep** (false matches on 3,000 impostor pairs, misses on 3,000 genuine pairs):

| dHash bits | false matches | misses |
| --- | --- | --- |
| 6 (current) | 0 (0.000%) | 99.87% |
| 10 | 0 (0.000%) | 99.37% |
| 11 | 1 (0.033%) | 99.10% |
| 12 | 5 (0.167%) | 98.77% |
| 14 | 16 (0.533%) | 97.33% |
| 16 | 37 (1.233%) | 94.93% |

At 6 bits the gate catches 4 of 3,000 genuine same-person pairs: it is a
re-upload detector, not a person detector. The photo_dup rule behaves the same
way (0.000% false, 0.07% recall on genuine pairs).

**Decision: the gate does not reject a member at any threshold.** Zero observed
false matches in 3,000 pairs is not zero risk. The 95% upper bound on the
per-pair rate with 0 of 3,000 is 0.0998%, and the gate compares each new photo
against every stored photo, so the bound multiplies by the pool: 500 stored
photos allows up to 39% of registrations to hit a false match, 2,000 allows 86%,
10,000 allows effectively all. A gate that turns away real members at that rate
is worse than no gate. It stays record-only.

**What the row means.** The signal is "the same photo file is already on another
profile", not "these are the same person". A reviewer who reads it the second way
makes a wrong decision on a correct signal, so the row is labelled for what it
measures, shows both photos side by side, and carries the same three decisions as
a look-alike row (same person / different people / not sure), each of which
removes the row.

**Limitation.** The corpus is public faces, not member photos, so the numbers
describe the algorithm rather than our members; it is the best available without
a consented sample. The two faces used as the render fixture are LFW benchmark
photographs (Aaron Peirsol), not members and not anybody's profile.

**Not solved: the same person under two different photographs.** No hash
threshold reaches it (0.07-0.1% recall at zero measured false matches), and no
non-photo signal has to agree. Today only the non-photo overlap catches it:
`trust_signals.registration_signals` compares phone, email, device hash and name
plus date of birth against existing accounts, and a duplicate phone is rejected
inside the register lock. Closing it needs a face-embedding model scored against
stored photos and routed to the same staff queue: a new dependency (model file,
about 10-100 MB, CPU inference per upload) that has to be approved on cost
grounds, and one that would still be evidence for a reviewer rather than an
automatic rejection.

## The interest note is not a contact channel

`/requests` tells the member "No in-app chat. Contact details follow the profile
owner's acceptance." The 280-character note used to accept a phone number
anyway, because `hardening.clean` strips HTML and control characters but not
contact details, while the profile text fields refuse them at `main.py`.

The note now uses the same detector and the same decision as the profile fields:
`trust_signals.contact_details_in_text`, reject with a bilingual message and the
machine reason `contact_details_in_note`. Rejection rather than silent scrubbing,
because a member who typed their number should know it was not sent.

The detector covers the shapes that matter here: ten to thirteen digits with
spaces, hyphens or dots between them; `+91` and `0` prefixes; a run of ten or more
number words spelled out; email addresses, `name at gmail dot com`, and the
`at the rate` spelling. A run of ten number words is required, so "one of the
two families" stays prose, and a bio date such as 12.03.1990 has only eight
digits and stays clear. `tests/test_interest_note_contact.py` covers six
contact shapes refused and three ordinary notes still allowed.

## A member can see what happened to their own report

`GET /api/reports/mine` returns the member's own rows only: status, outcome,
category and dates. The staff note and every other reporter's row stay internal.
The `/safety` page lists them under "Your reports" with an In review or Closed
chip, so a report is distinguishable from a message that went nowhere.
