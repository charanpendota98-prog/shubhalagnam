# Registration + photo quality checklist (top-matrimony bar)

Status key: PASS = in code and tested, GAP = missing (failing test written), NT = not yet tested at runtime.
Rule: an item is approved only when its test passes AND a browser/Telugu run passes. Otherwise reject, fix, retest.

## Photo
| # | Item | Status |
|---|------|--------|
| P1 | Allowed formats JPEG/PNG/WEBP, size 4KB-5MB, min 350px, no animated | PASS (photo_validate) |
| P2 | EXIF/GPS stripped before storage | PASS (sanitize_photo) |
| P3 | Too dark / too bright / flat / glare / photo-of-photo frame | PASS (heuristic) |
| P4 | Whole-image blur reject | PASS |
| P5 | Face-region blur reject (sharp background, blurred face) | PASS (photo_quality.face_quality, flag PHOTO_QUALITY_V2 default OFF; threshold uncalibrated) |
| P6 | Exactly one face | PASS (YuNet) |
| P7 | Minimum face size / face-to-frame ratio (no tiny far-away face) | PASS (photo_quality.face_quality, flag PHOTO_QUALITY_V2 default OFF; threshold uncalibrated) |
| P8 | Frontal pose, eyes visible (no sunglasses, mask, heavy occlusion) | GAP (YuNet landmarks) |
| P9 | Text/watermark/overlay reject | PASS (photo_text) |
| P10 | Same photo reused across accounts (perceptual hash) | PASS in tests (PR2, gate flag PHOTO_DUP_GATE off, must stay off until calibrated; backfill not run) |
| P11 | Screenshot/cartoon/filter/AI-image heuristics | Screenshot + illustration hints recorded in shadow mode only (PHOTO_QUALITY_V2=shadow), staff-visible; AI-image detection not possible reliably |
| P12 | Selfie-to-photo face match, local SFace, flag-gated, low match -> manual review | GAP (step 4 of plan) |
| P13 | Selfie liveness (camera capture only) | GAP |
| P14 | Staff approval before photo is public | PASS |
| P15 | Replace-photo path runs the same checks as registration | NT |
| P16 | Telugu + English rejection reason shown, form kept | PASS (cited), NT in browser |

## Registration
| # | Item | Status |
|---|------|--------|
| R1 | Photo required + photo-permission consent | PASS (main.py ~3580) |
| R2 | Profile-submission consent required | PASS |
| R3 | Name rule with clear message (PR160) | PASS |
| R4 | Age gate (18 F / 21 M), DOB sanity | NT |
| R5 | Phone OTP / email verification | BLOCKED (OTP provider), email gate flag OFF |
| R6 | Duplicate-account detection | PASS (composite) , NT |
| R7 | Required fields, mobile layout, Telugu/English, no cut-off text | NT |
| R8 | Retry keeps typed form after server rejection | NT |
| R9 | Profile edit + photo replace after creation | PASS (isolated), NT browser |
| R10 | Rate limit / abuse on register and upload | NT |
