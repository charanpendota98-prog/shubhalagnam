# Establishing a signed-in member session locally

For the next agent who needs a member page **rendered**, not just compiled.
Written 2026-12-15 after four failed attempts that all looked the same from the
outside: login returns 200, the page still says signed out.

1. Cookie sessions are on in every environment since the default was flipped on
   2026-12-17 (`backend/hardening.py`). They used to be `PRODUCTION or
   _flag("MEMBER_COOKIE_SESSIONS")`, so a local backend running with `APP_ENV=test`
   issued a login token but **no Set-Cookie**, and the app's session probe, which
   looks for the cookie, correctly reported nobody signed in. Nothing needs to be set
   now. Do not switch to `APP_ENV=production` to get a cookie: it refuses to start
   without `ADMIN_KEY`, `TSAP_AUTH_SECRET`/`JWT_SECRET` and the rest of the
   production gates. The legacy header-only harness opts out with
   `MEMBER_COOKIE_SESSIONS=0`, which prints a warning at startup; production
   ignores the opt-out.
2. The login route sets `mv_member_session` (HttpOnly) and `mv_member_csrf`.
   Cookies ignore the port, so a cookie set on `127.0.0.1:8000` is sent to
   `127.0.0.1:3000`, and the Next rewrite forwards it to the backend.
3. `next dev` compiles a route on its first request, and the page can render as a
   blank shell for several seconds. For screenshots use a production build:
   `BACKEND_URL=http://127.0.0.1:8000 npx next build && npx next start -p 3000`.
   `/requests` polls, so `waitUntil: "networkidle"` never settles there; use
   `domcontentloaded` plus a fixed wait.
4. The requests page takes the member from the session once one exists: with a
   valid cookie, `GET /api/auth/verify` answers `valid: true` with the member's
   TSAP ID and the page loads their dashboard without anyone typing an ID. The
   typed field and "Load my dashboard" / "నా రిక్వెస్ట్‌లు చూడండి" remain only for a
   member who has no session yet. Before the cookie default was flipped this
   looked like a page defect, because the session probe could never authenticate
   in a local run and the page always fell back to the typed field.
5. A working harness is `backend/scripts/local_demo_harness.py`: a throwaway
   backend with two synthetic members, one pending interest, its store in /tmp,
   and the face/text checks stubbed so it runs without OpenCV. Drive it with a
   Playwright script that logs in against the API origin, then screenshots
   `/requests` and `/en/requests` at 390 and 1280.
