#!/usr/bin/env bash
# route-expectations.sh - write a release's route declaration file from the commits that make it.
#
# WHY THIS EXISTS, in one line: the flip's route gate refuses any visible-text change it was not
# told about, and until now the only way to tell it was a file somebody wrote by hand on the box
# afterwards. A hand-written file is missing exactly when a release has something to declare, and
# the box is the thing a rebuild loses.
#
# WHAT A DECLARATION IS. A declaration is a CLAIM BY A PERSON, authored in the same commit as the
# change it describes, in route-captures/declared/<slug>.txt:
#
#     /pricing<TAB>the support row now names the response time
#
# One route per line, tab separated, route then the reason. The reason is not decoration: a line
# with no reason is refused here AND treated as undeclared by the reader, because a declaration
# nobody had to justify is the hole the gate would otherwise leave.
#
# WHICH DECLARATIONS COUNT. Only the ones added between the previous release and this one, by
# `git diff <prev> <new> -- route-captures/declared`. So a declaration lands when its commit lands,
# and a release carries the declarations its own commits made - not a list somebody maintained
# separately, and not the build's own output compared against itself.
#
# THE NAME IS THE GUARD. The output is expectations-<full 40-char sha>.txt because that is what the
# flip asks for. A short name produces a file the reader never opens, which looks like a declaration
# and behaves like an empty file - so a short sha is refused here rather than written.
#
# USAGE
#   route-expectations.sh <new_sha40> <prev_sha40|none> <repo_dir> <out_file>
#
# prev_sha40 "none" means this is the first release with a baseline: every declaration in the tree
# counts, and the file says so.
set -u

die(){ printf 'route-expectations: STOP: %s\n' "$*" >&2; exit 1; }
say(){ printf 'route-expectations: %s\n' "$*"; }

NEW="${1:-}"; PREV="${2:-}"; REPO="${3:-}"; OUT="${4:-}"

case "$NEW" in
  *[!0-9a-f]*|'') die "new sha must be a full 40-character lowercase hex sha (got '$NEW'). A short name is a second silent no-op: the flip asks for expectations-<full 40>.txt" ;;
esac
[ "${#NEW}" -eq 40 ] || die "new sha must be 40 characters (got ${#NEW}: '$NEW'). The flip asks for expectations-<full 40>.txt, so anything shorter is a file nothing reads"
if [ "$PREV" != "none" ]; then
  case "$PREV" in
    *[!0-9a-f]*|'') die "prev sha must be a full 40-character lowercase hex sha, or the word none (got '$PREV')" ;;
  esac
  [ "${#PREV}" -eq 40 ] || die "prev sha must be 40 characters or the word none (got ${#PREV}: '$PREV')"
fi
[ -n "$REPO" ] && git -C "$REPO" rev-parse --git-dir >/dev/null 2>&1 || die "no git repository at '$REPO' (checked with git rev-parse, so a worktree counts too)"
[ -n "$OUT" ] || die "no output file given"
git -C "$REPO" cat-file -e "${NEW}^{commit}" 2>/dev/null || die "commit $NEW is not in $REPO"
if [ "$PREV" != "none" ]; then
  git -C "$REPO" cat-file -e "${PREV}^{commit}" 2>/dev/null || die "previous commit $PREV is not in $REPO, so the range cannot be read"
fi

if [ "$PREV" = "none" ]; then
  files=$(git -C "$REPO" ls-tree -r --name-only "$NEW" -- route-captures/declared 2>/dev/null)
  range_note="every declaration in the tree (no previous release given)"
else
  files=$(git -C "$REPO" diff --name-only "$PREV" "$NEW" -- route-captures/declared 2>/dev/null)
  range_note="declarations added between $PREV and $NEW"
fi

tmp=$(mktemp) || die "mktemp failed"
trap 'rm -f "$tmp"' EXIT
: > "$tmp"
nfiles=0; nroutes=0; ndup=0
for f in $files; do
  # a deleted declaration file contributes nothing; the route it named is simply not declared
  git -C "$REPO" cat-file -e "$NEW:$f" 2>/dev/null || { say "note: $f was deleted in this range, nothing to read from it"; continue; }
  nfiles=$((nfiles+1))
  lineno=0
  while IFS= read -r line || [ -n "$line" ]; do
    lineno=$((lineno+1))
    case "$line" in ''|'#'*) continue ;; esac
    case "$line" in
      *"$(printf '\t')"*) ;;
      *) die "$f:$lineno is not route<TAB>reason: $line" ;;
    esac
    route=${line%%"$(printf '\t')"*}
    reason=${line#*"$(printf '\t')"}
    # trim leading and trailing spaces from the reason without touching the route
    reason=$(printf '%s' "$reason" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')
    case "$route" in
      /*) ;;
      *) die "$f:$lineno route must start with / (got '$route')" ;;
    esac
    [ -n "$reason" ] || die "$f:$lineno declares $route with NO reason. A declaration nobody had to justify is the hole this gate exists to close"
    if grep -qF "$(printf '%s\t' "$route")" "$tmp"; then
      ndup=$((ndup+1))
      say "note: $route is declared more than once; keeping the first reason (from $(grep -F "$(printf '%s\t' "$route")" "$tmp" | head -1 | cut -f2-))"
      continue
    fi
    printf '%s\t%s\n' "$route" "$reason" >> "$tmp"
    nroutes=$((nroutes+1))
  done < <(git -C "$REPO" show "$NEW:$f")
done

mkdir -p "$(dirname "$OUT")" || die "could not create the directory for $OUT"
{
  printf '# expectations-%s.txt - route declarations for this release.\n' "$NEW"
  printf '#\n'
  printf '# WRITTEN AT BUILD TIME by deploy/host/route-expectations.sh, from %s.\n' "$range_note"
  printf '# NOT hand-edited on the box: a rebuild regenerates it from the same commit.\n'
  printf '#\n'
  printf '# The reader (mv-capture-routes.sh compare) treats a route listed here as EXPECTED when its\n'
  printf '# visible text changes, and FAILS when a route listed here did NOT change - a declaration\n'
  printf '# that did not happen is a stale list, not a safe one.\n'
  printf '#\n'
  printf '# new %s\n' "$NEW"
  if [ "$PREV" = "none" ]; then printf '# previous none\n'; else printf '# previous %s\n' "$PREV"; fi
  printf '# declarations: %s route(s) from %s file(s)\n' "$nroutes" "$nfiles"
  cat "$tmp"
} > "$OUT" || die "could not write $OUT"

say "$OUT: $nroutes declaration(s) from $nfiles file(s) ($range_note)"
if [ "$nroutes" -eq 0 ]; then
  say "no route is declared, so every visible-text change in this release is undeclared and the gate will refuse it - which is correct for a release that changes no copy"
fi
exit 0
