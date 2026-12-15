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
5. **Show signals inside the existing admin screens.** The queue endpoint exists;
   the control panel tab that renders it is a small follow-up, and the panel is
   where staff already work.
6. **Decide the holding rule.** Today a `high` band only means "a reviewer looks
   first". Whether a high band should also stop the profile from going public
   until it is cleared is a product decision for the owner, not a code decision.

## Rollout

1. Merge, deploy with `TRUST_SIGNALS` unset. Nothing changes.
2. Set `TRUST_SIGNALS=shadow`. Signals are recorded; members see no difference.
3. Watch the queue for a week. Judge the false-positive rate on real traffic.
4. Only then discuss any member-visible effect, which would need the owner's
   decision and its own design.
