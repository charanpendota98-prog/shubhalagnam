# Release tags

Three tag families exist on this repository, and each one means exactly one thing. Nothing here
is a convention to be inferred from a workflow file: the workflow that reacts to a tag is named
next to the family it consumes.

- **`build-<anything>`** starts a build of the commit it points at, in `release-artifact.yml`, and
  claims nothing else. The workflow takes the sha from `github.sha`, which on a tag push is the
  full commit the tag points at.
- **`release-<first 12 of the live app's healthz.release>`** means that sha is live. It is pushed
  only after a flip has passed its live checks, and its sha is read from the running app, never
  from the build output or the flip record: if `healthz.release` and the flip record disagree, the
  tag is refused and the disagreement is the report, because at that point the artefact and the
  record already disagree and a tag would encode the wrong one permanently.
- **`artifact-<sha12>`** is created by the build itself and holds the tarball for that sha. It
  claims a built artefact, not a release.

## Releases that never went live, before 2026-12-26

Until 2026-12-26 the build trigger was `release-*`, so a `release-` tag created before that date
started a build and does not mean its sha went live. Seven releases were built and never flipped:

| sha | tag(s) pointing at it | when |
| --- | --- | --- |
| `9355d2bc451a` | `artifact-9355d2bc451a` only | 20 Dec |
| `8b8d559feb52` | `release-v0.1.0-rc1` (annotated tag) | 21 Dec |
| `15c0b7c2702e` | `release-15c0b7c2` and `release-15c0b7c2702e...` | 22 Dec, refused on memory |
| `e5397d7774f1` | `release-e5397d7774f1...` | 23 Dec |
| `02437132e2e5` | `release-02437132e2e5...` | 23 Dec |
| `09574161d8bb` | `release-09574161d8bb` | 23 Dec, dry run only |
| `9d622e8854ea` | `artifact-9d622e8854ea` only | 24 Dec |

They are kept as evidence of what the process used to do and are not rewritten or deleted.
`release-v0.1.0-rc1` is the tag that once produced an eleven-day commit-to-live figure for a release
that never shipped; the real gap was 4.7 days to `6c4d1d35`, which did flip. Two of the seven carry
no `release-` tag at all, and one sha carries two release tags, so a count of `release-` tags is not
a count of releases.

Annotated tags are why this table has to be checked by peeled commit: `release-v0.1.0-rc1` resolves
through a tag object to `8b8d559feb52`, and a listing that compares tag-object shas will report that
sha as untagged.
