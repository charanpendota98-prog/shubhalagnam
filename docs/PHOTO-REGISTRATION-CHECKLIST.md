# Registration + photo quality checklist (top-matrimony bar)

Last run against: **no build.** This revision was written on 2026-12-26 against main `2db2d3b3`
as mirrored in the registration lane. The live build was not exercised, so no row below is
marked PASS. Put the build id here the moment a run is made against it.

Status key, and the rule that decides it:

- **PASS** — a named test or a named reviewer decided it **against the build named above**. Nothing else earns a PASS.
- **NT** — not tested against this build. The evidence column says whether a test exists for it or only a code read.
- **MANUAL** — decided by a named person looking at a named thing. Runnable, and the reviewer is part of the row.
- **GAP** — nothing implements it.
- **BLOCKED** — waiting on something outside this repo.

A PASS set by reading code has no way to notice the code moved. If the only evidence is "the
module does X", the status is NT and the module is named in the evidence column.

An item is approved only when its test or its reviewer passes **and** a browser/Telugu run passes.
Otherwise reject, fix, retest.

## Photo

| # | Item | What is measured (Pass / Fail) | Status | Evidence |
|---|------|-------------------------------|--------|----------|
| P1 | Allowed formats JPEG/PNG/WEBP, size 4KB–5MB, min 350px, no animated | Pass: each named bad file (GIF, 3KB, 6MB, 340px, 2-frame WebP) is refused with its own reason and the clean fixture is accepted. Fail: any accepted, or the wrong reason returned | NT | `photo_validate.py`; tests exist: `tests/test_photo_quality_gaps.py`, `tests/test_photo_low_res_message.py` |
| P2 | EXIF/GPS stripped before storage | Pass: the stored bytes contain no EXIF/GPS segment for a fixture carrying both. Fail: any tag survives | NT | `sanitize_photo`; no test names this row |
| P3 | Too dark / too bright / flat / glare / photo-of-photo frame | Pass: each fixture trips its own reason and nothing else, and the clean fixture returns OK — TOO_DARK mean < 42, TOO_BRIGHT mean > 228, FLAT std < 11, GLARE hot pixels ≥ 12%, PHOTO_OF_PHOTO both band means < 28 with centre > 70. Fail: a threshold trips on the clean fixture, or a fixture built to trip one returns OK or the wrong reason | NT | constants at the top of `photo_validate.py`; `tests/test_photo_quality_gaps.py` |
| P4 | Whole-image blur reject | Pass: the soft fixture is refused as BLURRY and the sharp fixture accepted, at BLUR_VAR 250 on the 480px Laplacian. Fail: either reversed. **Note: this metric does not separate sharp from blurred portraits** — measured 26 Dec, sharp 11.1–3323.5 against blurred 0.8–662.2 | NT | `photo_validate._laplacian_var`; measurement in the photo lane's report of 26 Dec |
| P5 | Face-region blur reject (sharp background, blurred face) | Pass: a soft face on a sharp background is refused as FACE_BLURRY at FACE_SHARP_MIN 120, and a sharp face is accepted. Fail: either reversed | NT | `photo_quality.face_quality`, flag `PHOTO_QUALITY_V2` default OFF |
| P6 | Exactly one face | Pass: zero faces → NO_FACE, two faces → MULTIPLE_FACES, one face → eligible. Fail: any count misreported | NT | `photo_face.check_photo_face` (YuNet); `tests/test_photo_face_eligibility.py` |
| P7 | Minimum face size / face-to-frame ratio | Pass: a face under the minimum is refused as FACE_TOO_SMALL and a face at the minimum is accepted. Fail: either reversed | NT | `photo_quality.face_quality`, `FACE_MIN_FRAC 0.12`; a pixel-floor alternative exists on an unmerged branch |
| P8 | Frontal pose, eyes visible (no sunglasses, mask, heavy occlusion) | **Manual review item.** Nothing measures it. Reviewer: the staff member on `/admin/photos`. Looks for: face turned no more than about a third away from the camera, both eyes visible, mouth and nose unobstructed. Pass: the reviewer approves, recording photo_status approved. Fail: the reviewer rejects with the reason "Face not clearly visible" | MANUAL | reviewer: staff on `/admin/photos`; reject reason list in `admin/photos/photos-client.tsx` |
| P9 | Text/watermark/overlay reject | Pass: a fixture with a text overlay is refused as TEXT_WATERMARK and a clean portrait accepted. Fail: either reversed | NT | `photo_text`; `backend/test_photo_text*.py` |
| P10 | Same photo reused across accounts (perceptual hash) | Pass: the same file uploaded to a second account is flagged with the first account's id, and a different photo is not. Fail: a duplicate passes, or a different photo is flagged | NT | `tests/test_photo_dup.py`, `tests/test_photo_dup_wiring.py`; gate flag `PHOTO_DUP_GATE` off until calibrated |
| P11 | Screenshot / cartoon / filter / AI-image heuristics | Pass: `maybe_screenshot` and `maybe_illustration` appear in the admin queue payload under `checks.synthetic_signals` for a screenshot fixture and are absent for a clean portrait. Fail: a visibly synthetic photo reaches review with no entry. **Not measured: AI-generated images.** A reviewer decides, and the row says so | NT (hints) / MANUAL (AI) | `photo_quality.synthetic_signals`, `PHOTO_QUALITY_V2=shadow`; reviewer: staff on `/admin/photos` |
| P12 | Selfie-to-photo face match, low match → manual review | **Manual review item.** Reviewer compares the selfie and the profile photo and records same person or different person. Pass: recorded, and consistent with a second reviewer on a twenty-photo sample. Fail: a different-person pair approved. This row cannot become an automatic Pass until a same-person and different-person similarity distribution has been measured; until then any threshold would be a number someone invented | MANUAL | reviewer: staff on `/admin/photos`, comparing selfie and photo |
| P13 | Selfie liveness (camera capture only) | **Manual review item.** Reviewer confirms the selfie is a live capture, not a photo of a screen or a print, and records it. Pass: recorded for the selfie in review. Fail: a screen recapture approved | MANUAL | reviewer: staff on `/admin/photos` |
| P14 | Staff approval before photo is public | Pass: an unapproved photo is absent from search, card and profile for a second account, and present after approval. Fail: it is visible before approval | NT | `main.py` photo_status gate; `tests/test_approval_approves_the_photo.py` |
| P15 | Replace-photo path runs the same checks as registration | Pass: every reason the registration path can return is also returned by the replace path for the same fixture. Fail: any reason reachable in one path and not the other | NT | `photo_upload` in `main.py`; `frontend/tests/pending-photo-replacement.spec.ts` |
| P16 | Telugu + English rejection reason shown, form kept | Pass: after a 422 every field in the payload still holds what was sent, the photo preview is present, and the message appears in both languages. Fail: any field reset, or a message in one language only | NT | `frontend/tests/photo-quality-rejections.spec.ts`, `registration-profile-for.spec.ts` |

## Registration

| # | Item | What is measured (Pass / Fail) | Status | Evidence |
|---|------|-------------------------------|--------|----------|
| R1 | Photo required + photo-permission consent | Pass: a submit with no photo returns PHOTO_REQUIRED, and with no consent returns PHOTO_CONSENT_REQUIRED, each with a message in both languages. Fail: either submit succeeds | NT | `main.py` register route; `frontend/tests/registration-profile-for.spec.ts` |
| R2 | Profile-submission consent required | Pass: a submit without the profile-consent checkbox is refused with its own message. Fail: it succeeds | NT | `main.py`; `#registration-consent` in the register page |
| R3 | Name rule with clear message | Pass: each of these is refused and the message names the rule in both languages — one character, digits only, punctuation only, 61 characters, and a name containing a digit. Fail: any accepted, or a message that does not say what to change. Rule: 2–60 characters, Latin or Telugu letters, space, period, apostrophe, hyphen | NT | `registration-validation.ts` `registrationNameError`; `frontend/tests/registration-profile-for.spec.ts` |
| R4 | Age gate (18 F / 21 M), DOB sanity | Pass: a DOB one day under each limit is refused and one day over is accepted, in both genders. Fail: either direction wrong | NT | `main.py` register route; age tests under `backend/tests/` |
| R5 | Phone OTP / email verification | Pass: an unverified phone cannot complete the flow, and a verified one can. Fail: an unverified phone completes it | BLOCKED | OTP provider not configured; email gate flag OFF |
| R6 | Duplicate-account detection | Pass: a second registration on the same phone is flagged `duplicate_phone` and a different phone is not. Fail: either reversed | NT | `main.py` composite rule; `backend/tests/` duplicate tests |
| R7 | Required fields, mobile layout, Telugu/English, no cut-off text | Pass, three parts: (a) each required field refuses an empty submit with its own message; (b) every text input and select shows its full placeholder **and** its longest real value inside its own content box at 320 and 390, in both languages, as text scrollWidth against clientWidth minus horizontal padding minus any leading icon; (c) no member-facing string is trusted to fit because it fit in English. Fail: any field accepted empty, or any text wider than its space — a Fail whether or not the page itself overflows | NT — **current Fail recorded** | the `/castes` English placeholder measures 322.8px in a 324px box at 390 (verifier live pass, 26 Dec) |
| R8 | Retry keeps typed form after server rejection | Pass: after a server rejection every field the member typed is still present, and a retry submits the same values. Fail: any field reset | NT | `frontend/tests/registration-profile-for.spec.ts` |
| R9 | Profile edit + photo replace after creation | Pass: an edit changes the field and the change survives a reload; a replaced photo goes back to pending review and the old photo is not served. Fail: either survives incorrectly | NT | `frontend/tests/pending-photo-replacement.spec.ts` |
| R10 | Rate limit / abuse on register and upload | Pass: the request after the limit in the window returns 429 carrying `retry_after` and the message in both languages — `POST /api/register` 40 per 3600s, `POST /api/photo/upload` 20 per 3600s. Fail: it is served. **Not measured: "abuse".** That is a staff review item — repeated registrations from one device in a day — not a threshold dressed up as a check | NT (limits) / MANUAL (abuse) | `hardening.RL_RULES`; reviewer: whoever owns the abuse queue |
