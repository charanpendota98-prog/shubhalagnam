# A guard that matches a name

**Rule.** A coverage guard must match a use, not a name. An import is not a render, a file is not a component in the tree, and a string match over source cannot tell a live control from a dead one.

**Why.** 2026-12-18, before 02:00. `TopPicks.tsx` was imported at `frontend/src/app/(telugu)/matches/page-client.tsx:61` and rendered nowhere since at least October, while its API `/api/top-matches/` was live and wired. Two guards both reported fine: R1c matched the filename, and `component-coverage.test.mjs` treated the unused import as usage. It was found by accident, while chasing a different red gate, and the decision was to delete the component rather than render it in the middle of a hardening pass, with Top Picks returning as a designed feature with its own spec.

**Why the guard was wrong in a way that looked right.** Both checks were reasonable when written: a file that exists and is imported is usually a component that is used. The failure is that neither check reads the render tree, so a component that is imported and never rendered satisfies both forever.

**Cost.** A live API with no visible surface for two months, and a coverage number that counted it as covered.

**Check.** Coverage is proven by rendering: the component appears in the DOM at a stated route and width, or the guard fails. A source-level guard may exist, but it is labelled as a weaker check and it never counts as coverage on its own.

**Retires when.** The coverage guard reads the render tree and reports components that are imported and never mounted.
