# Establishing a signed-in member session locally

For the next agent who needs a member page **rendered**, not just compiled.
Written 2026-12-15 after four failed attempts that all looked the same from the
outside: login returns 200, the page still says signed out.

1. `MEMBER_COOKIE_SESSIONS = PRODUCTION or _flag("MEMBER_COOKIE_SESSIONS")`
   (`backend/hardening.py`). A local backend running with `APP_ENV=test` therefore
   issues a login token but **no Set-Cookie**, and the app's session probe, which
   looks for the cookie, correctly reports nobody signed in.
   Do not switch to `APP_ENV=production` for this: it refuses to start without
   `ADMIN_KEY` and `TSAP_AUTH_SECRET`/`JWT_SECRET`. Set
   `MEMBER_COOKIE_SESSIONS=true` instead and leave `APP_ENV=test`.
2. With that flag the login route sets `mv_member_session` (HttpOnly) and
   `mv_member_csrf`. Cookies ignore the port, so a cookie set on
   `127.0.0.1:8000` is sent to `127.0.0.1:3000`, and the Next rewrite forwards it
   to the backend.
3. `next dev` compiles a route on its first request, and the page can render as a
   blank shell for several seconds. For screenshots use a production build:
   `BACKEND_URL=http://127.0.0.1:8000 npx next build && npx next start -p 3000`.
   `/requests` polls, so `waitUntil: "networkidle"` never settles there; use
   `domcontentloaded` plus a fixed wait.
4. The requests page still asks for the profile ID even with a valid cookie
   session in this setup. Type the member's TSAP ID and click "Load my dashboard"
   / "నా రిక్వెస్ట్‌లు చూడండి". Only then does the inbox render.
5. A working harness is `backend/scripts/local_demo_harness.py`: a throwaway
   backend with two synthetic members, one pending interest, its store in /tmp,
   and the face/text checks stubbed so it runs without OpenCV. Drive it with a
   Playwright script that logs in against the API origin, then screenshots
   `/requests` and `/en/requests` at 390 and 1280.
