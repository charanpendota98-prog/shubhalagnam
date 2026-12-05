# Browser test plan: registration + photo (Telugu/English, 320/390/1280)

Runner: `cd frontend && npm ci && REQUIRE_VISUAL_TESTS=1 PLAYWRIGHT_CHROMIUM_PATH=<chrome> VISUAL_PORT=3111 npm run test:visual` (or `node scripts/run-playwright.mjs <spec>`). Calling `npx playwright test` directly skips the wrapper's missing-browser handling; REQUIRE_VISUAL_TESTS=1 makes a missing browser a hard failure instead of a skip.
The new photo-quality-rejections spec mocks `/api/**`: GETs return fixtures, the register POST is answered with the fixture error and counted (it must be exactly 4 per run), and any other write is aborted and counted (must be 0). Other specs differ; check each one before relying on it. Synthetic fixtures only, no real member data.

| Item | Spec | State |
|------|------|-------|
| R7 layout, required fields, no cut-off (320/1280) | register-submit-preview, registration-form-portability, registration-feedback | exists in repo |
| R8 form + photo kept after server rejection | photo-face-eligibility, **photo-quality-rejections (new)** | new spec: 6/6 pass locally (en/te x 320/390/1280), checked screenshot te-320 |
| P16 Telugu + English reason text | photo-quality-rejections (FACE_BLURRY, FACE_TOO_SMALL, PHOTO_REUSED, FACE_CHECK_UNAVAILABLE) | pass, fixtures from backend text |
| P15 replace-photo path | pending-photo-replacement | exists; add a quality-reason case when PR1 merges |
| R4 age gate (Groom 21, Bride 18, future/invalid DOB) | backend `_validated_profile_birth` (main.py), used by /api/register and edits: enforced in code, read-only review | add a mocked-400 browser case for message display; run the backend rule test in CI py3.11 |
| R10 rate limit on register/upload | backend only | TODO: needs local backend run (py3.11) with repeated POSTs; not browser |
| Real device run (iOS Safari, Android Chrome, camera capture) | manual | cannot be done in CI; needs a person or device farm |

Pass rule: a row is approved only when its spec passes on the merged code in CI and the screenshot shows the message readable, no overflow, form intact. Any failure: reject, fix, rerun.
