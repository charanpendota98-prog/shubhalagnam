# What the "Frontend lint, static gates, and production build" job actually runs

`npm run lint` is one step of ten. Two gate cycles were spent tonight proving that the
hard way: the lint command was green on a tree whose CI job was red, because the failing
check - the per-test timeout budget - is not inside `npm run lint` and is not inside any
of the four commands it chains.

Job: `.github/workflows/ci.yml`, job id `frontend`, `runs-on: ubuntu-latest`,
`timeout-minutes: 15`, every `run:` step with `working-directory: frontend`.

| # | Step | Command | Covered by `npm run lint`? |
|---|------|---------|-----------------------------|
| 1 | checkout | `actions/checkout@v7`, `fetch-depth: 2` | n/a |
| 2 | node | `actions/setup-node@v7`, node 22, npm cache | n/a |
| 3 | install | `npm ci --no-audit --no-fund` | no |
| 4 | Static guards | `npm run test:static` | yes - `lint` chains it |
| 5 | Copy pins gate | `npm run check:copy-pins` | no |
| 6 | Copy truth pins | `npm run check:copy-truth` | no |
| 7 | lint | `npm run lint` = `eslint src && check:links && test:static && test:security` | this is it |
| 8 | types | `npx tsc --noEmit` | no |
| 9 | Per-test timeout budget | `node scripts/timeout-budget.mjs` | no |
| 10 | build | `npm run build` with `BACKEND_URL=http://127.0.0.1:8000` | no |

So `npm run lint` covers step 7 in full, repeats step 4, and covers nothing else. Steps
5, 6, 8, 9 and 10 are the five that a "lint is green" report silently skips.

## Running the job locally

All six `run:` steps that are not actions run in this sandbox. Reproduce the job with:

```
cd frontend
npm ci --no-audit --no-fund
npm run test:static
npm run check:copy-pins
npm run check:copy-truth
npm run lint
npx tsc --noEmit
node scripts/timeout-budget.mjs
BACKEND_URL=http://127.0.0.1:8000 npm run build
```

Two of them need care rather than a special environment:

- `check:copy-pins` diffs against `HEAD^` on a push to main, so it is measuring the last
  commit. Run it on a clean worktree or it compares the wrong pair.
- `npm run build` throws by design when `BACKEND_URL` is unset: a production build would
  otherwise bake `http://localhost:8000` into every API rewrite in the shipped artifact.

Nothing in the job needs a service that this environment lacks. The job that does - the
backend regression matrix - is a different job and needs a Python environment with
`backend/requirements-test.txt`.
