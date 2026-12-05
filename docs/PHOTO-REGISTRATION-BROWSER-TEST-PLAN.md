# Browser test plan: registration + photo (Telugu/English, 320/390/1280)

Runner: `cd frontend && npm ci && PLAYWRIGHT_CHROMIUM_PATH=<chrome> VISUAL_PORT=3111 npx playwright test <spec>`.
All specs mock `/api/**` and abort any write: no production touch, no real member data, synthetic fixtures only.

| Item | Spec | State |
|------|------|-------|
| R7 layout, required fields, no cut-off (320/1280) | register-submit-preview, registration-form-portability, registration-feedback | exists in repo |
| R8 form + photo kept after server rejection | photo-face-eligibility, **photo-quality-rejections (new)** | new spec: 6/6 pass locally (en/te x 320/390/1280), checked screenshot te-320 |
| P16 Telugu + English reason text | photo-quality-rejections (FACE_BLURRY, FACE_TOO_SMALL, PHOTO_REUSED, FACE_CHECK_UNAVAILABLE) | pass, fixtures from backend text |
| P15 replace-photo path | pending-photo-replacement | exists; add a quality-reason case when PR1 merges |
| R4 age gate (Groom 21, Bride 18, future/invalid DOB) | backend `_validated_profile_birth` (main.py ~4955), used by /api/register (~3708) and edits: enforced in code, read-only review | add a mocked-400 browser case for message display; run the backend rule test in CI py3.11 |
| R10 rate limit on register/upload | backend only | TODO: needs local backend run (py3.11) with repeated POSTs; not browser |
| Real device run (iOS Safari, Android Chrome, camera capture) | manual | cannot be done in CI; needs a person or device farm |

Pass rule: a row is approved only when its spec passes on the merged code in CI and the screenshot shows the message readable, no overflow, form intact. Any failure: reject, fix, rerun.
