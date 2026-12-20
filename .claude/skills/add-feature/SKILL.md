---
name: add-feature
description: Add a user-facing feature to Manavivaha end to end: route, API, copy, locale twin, tests, gate. Use for a new page, a new flow, or a new backend route.
---

# add-feature

## 1. Decide where it lives before writing code

- Backend route: `backend/main.py` (about 16,000 lines, 530 registrations) or
  `backend/routers/`. File-backed stores only: `backend/serve_production.py` says one
  backend process, and that is not a preference.
- Frontend page: `frontend/src/app/(telugu)/...` with its `/en` twin, routed through
  `frontend/src/proxy.ts` and `frontend/src/lib/locale-path.ts`.
- New route in the register: `python3 backend/gen_route_inventory.py --tree "$(git write-tree)"`
  then commit `docs/ROUTE_INVENTORY.md`. `backend/test_route_inventory.py` fails it stale.

## 2. Copy is a pair, always

`t("te","en")` or `{ te, en }`. One form per word from `docs/telugu-vocabulary.json`
(decided by Cherry 2026-12-15). A hardcoded English string is invisible to every i18n
guard and will be found by a member, not by a test.

## 3. Permissions before pixels

Every route that returns member data goes through the guard the other routes use, and a
new member-scoped route must be classified in `backend/scripts/member_endpoint_inventory.py`
or `backend/tests/test_member_endpoint_guards.py` fails it. Contact details are shared
only on mutual acceptance; a plan purchase reveals nothing.

## 4. Tests, in the place the gate looks

```bash
cd backend && python -m pytest tests/test_<area>.py -q     # backend behaviour
cd frontend && node --test scripts/<area>.test.mjs          # pure logic, wired in package.json
cd frontend && tests/<area>.spec.ts                         # browser, discovered automatically
```

A spec is wired by existing: `scripts/visual-specs.mjs` discovers `tests/**/*.spec.ts`. A
guard script is wired only when a `package.json` script a gate reaches names it, which
`npm run gate:parity` enforces.

## 5. Before you say done

```bash
cd frontend && npm run test:static && npx tsc --noEmit && npm run build   # BACKEND_URL set
bash scripts/hooks/pre-push
```

Report the route, its English twin, the metadata entry, and the exact commands you ran.
