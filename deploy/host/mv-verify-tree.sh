#!/usr/bin/env bash
# Verify a release tree against the MANIFEST.sha256 that travelled inside its tarball.
#
# WHY THIS EXISTS. build-release.sh verifies every file in the artefact at unpack time and then
# stops. The flip starts the unpacked DIRECTORY later - on 2026-12-22 the gap between the unpack
# check at 09:31:42Z and the flip at 10:01:28Z was thirty minutes - and mv-flip.sh asserted nothing
# about the tree's contents, only the buildId it serves. A file edited in place in that window
# flips clean, and nothing anywhere would say so.
#
# THREE QUESTIONS, THREE MODES, AND THEY ARE ASKED AT DIFFERENT MOMENTS:
#
#   mv-verify-tree.sh <tree>                     manifest check (sha256sum -c)
#     Asked AFTER the new colour is serving. Sees only the files the manifest lists, so it cannot
#     notice an added file - but it does catch an in-place edit to any listed file, which the
#     strict mode cannot do from where it runs.
#
#   mv-verify-tree.sh --strict <tree>            exact set equality
#     Asked BEFORE any new process starts, on a COLD tree. The running app writes its own route
#     cache into .next/server: measured on 2026-12-22, one driven pass over the 129 routes added
#     805 files and three and a half hours of live traffic added 891. So "is the tree on disk
#     exactly the tree the artefact carried" can only be asked while the tree is still cold, and
#     that ordering is part of the check rather than a comment about it.
#     THERE IS DELIBERATELY NO ALLOWLIST. The two numbers above are the argument against one: a
#     list derived from a measurement of runtime writes is wrong the moment traffic changes.
#
#   mv-verify-tree.sh --backend <front-tree> <back-tree>
#     Equality, not a floor: the artefact's manifest already lists ./backend/ (615 entries on the
#     2026-12-22 artefact), so the deployed back tree is checked against that subset with the
#     prefix rewritten. "At least N" would pass a tree that lost a backend file and gained
#     nothing, which is the case this check exists for.
#
# Exit codes, distinct on purpose:
#   0  the tree matches
#   1  it does not (and the report says whether something appeared or something vanished)
#   2  the check cannot see its subject (no tree, no manifest, or an empty one)
set -u

NEXT_SHOWN=20

show_set() { # $1 = label, $2 = file holding the set
  local label="$1" file="$2" n
  n=$(wc -l < "$file")
  echo "  $label: $n"
  [ "$n" -gt 0 ] && sed 's/^/    /' "$file" | head -"$NEXT_SHOWN"
  [ "$n" -gt "$NEXT_SHOWN" ] && echo "    (and $((n - NEXT_SHOWN)) more)"
  return 0
}

manifest_set() { # $1 = manifest path -> prints normalised sorted paths
  awk '{p=$2; sub(/^\.\//,"",p); print p}' "$1" | sort -u
}

if [ "${1:-}" = "--self-test" ]; then
  root=$(mktemp -d)
  trap 'rm -rf "$root"' EXIT
  pass=0; fail=0
  t(){ if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "  PASS $1"; else fail=$((fail+1)); echo "  FAIL $1 (got $2, wanted $3)"; fi; }

  mkdir -p "$root/good/sub" "$root/good/backend"
  printf 'alpha\n' > "$root/good/a.txt"
  printf 'beta\n' > "$root/good/sub/b.txt"
  printf 'main\n' > "$root/good/backend/main.py"
  ( cd "$root/good" && sha256sum a.txt sub/b.txt backend/main.py > MANIFEST.sha256 )

  # manifest mode
  "$0" "$root/good" >/dev/null 2>&1; t "manifest: a matching tree passes" "$?" "0"
  cp -a "$root/good" "$root/tampered"; printf 'gamma\n' > "$root/tampered/a.txt"
  "$0" "$root/tampered" >/dev/null 2>&1; t "manifest: a changed file is refused" "$?" "1"
  out=$("$0" "$root/tampered" 2>&1); case "$out" in *a.txt*) t "manifest: the refusal names the changed file" "yes" "yes";; *) t "manifest: the refusal names the changed file" "no" "yes";; esac
  # the manifest mode cannot see an added file - that is why --strict exists
  cp -a "$root/good" "$root/extra"; printf 'delta\n' > "$root/extra/c.txt"
  "$0" "$root/extra" >/dev/null 2>&1; t "manifest: an added file is NOT caught (that is why --strict exists)" "$?" "0"

  # strict mode
  "$0" --strict "$root/good" >/dev/null 2>&1; t "strict: an exact tree passes" "$?" "0"
  "$0" --strict "$root/extra" >/dev/null 2>&1; t "strict: an added file is refused" "$?" "1"
  out=$("$0" --strict "$root/extra" 2>&1)
  case "$out" in *"added"*"c.txt"*) t "strict: the added file is named" "yes" "yes";; *) t "strict: the added file is named" "no" "yes";; esac
  case "$out" in *"missing"*) t "strict: the report separates added from missing" "yes" "yes";; *) t "strict: the report separates added from missing" "no" "yes";; esac
  cp -a "$root/good" "$root/short"; rm -f "$root/short/sub/b.txt"
  "$0" --strict "$root/short" >/dev/null 2>&1; t "strict: a missing file is refused" "$?" "1"
  out=$("$0" --strict "$root/short" 2>&1)
  case "$out" in *"missing"*"b.txt"*) t "strict: the missing file is named" "yes" "yes";; *) t "strict: the missing file is named" "no" "yes";; esac
  cp -a "$root/good" "$root/nomanifest"; rm -f "$root/nomanifest/MANIFEST.sha256"
  "$0" --strict "$root/nomanifest" >/dev/null 2>&1; t "strict: no manifest is refused, not passed" "$?" "2"
  mkdir -p "$root/empty"; : > "$root/empty/MANIFEST.sha256"
  "$0" --strict "$root/empty" >/dev/null 2>&1; t "strict: an empty manifest is refused, not passed" "$?" "2"
  "$0" --strict "$root/not-there" >/dev/null 2>&1; t "strict: a missing tree is refused" "$?" "2"

  # backend mode: equality, not a floor
  mkdir -p "$root/back/backend"
  cp "$root/good/backend/main.py" "$root/back/backend/main.py"
  "$0" --backend "$root/good" "$root/back" >/dev/null 2>&1; t "backend: a complete backend tree passes" "$?" "0"
  rm -f "$root/back/backend/main.py"
  "$0" --backend "$root/good" "$root/back" >/dev/null 2>&1; t "backend: a SHORTFALL is refused, not passed as a floor" "$?" "1"
  cp "$root/good/backend/main.py" "$root/back/backend/main.py"
  printf 'planted\n' > "$root/back/backend/planted.py"
  "$0" --backend "$root/good" "$root/back" >/dev/null 2>&1; t "backend: an added backend file is refused" "$?" "1"
  rm -f "$root/back/backend/planted.py"
  "$0" --backend "$root/good" "$root/not-there" >/dev/null 2>&1; t "backend: a missing back tree is refused" "$?" "2"
  mkdir -p "$root/nobackmanifest"; : > "$root/nobackmanifest/MANIFEST.sha256"
  "$0" --backend "$root/nobackmanifest" "$root/back" >/dev/null 2>&1; t "backend: a manifest with no backend entries is refused" "$?" "2"

  echo "self-test: $pass passed, $fail failed"
  [ "$fail" -eq 0 ] || exit 1
  exit 0
fi

mode="manifest"
case "${1:-}" in
  --strict)  mode="strict"; shift ;;
  --backend) mode="backend"; shift ;;
esac

if [ "$mode" = "backend" ]; then
  FRONT="${1:-}"; BACK="${2:-}"
  [ -n "$FRONT" ] && [ -n "$BACK" ] || { echo "usage: mv-verify-tree.sh --backend <front-tree> <back-tree>" >&2; exit 2; }
  [ -f "$FRONT/MANIFEST.sha256" ] || { echo "REFUSED: $FRONT carries no MANIFEST.sha256, so the backend set cannot be derived" >&2; exit 2; }
  [ -d "$BACK/backend" ] || { echo "REFUSED: $BACK/backend is not a directory, so the backend tree cannot be checked" >&2; exit 2; }
  tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
  awk '{p=$2; sub(/^\.\//,"",p); if (p ~ /^backend\//) { sub(/^backend\//,"",p); print p }}' "$FRONT/MANIFEST.sha256" | sort -u > "$tmp/want"
  ( cd "$BACK/backend" && find . -type f -printf '%P\n' ) | sort -u > "$tmp/have"
  want=$(wc -l < "$tmp/want")
  if [ "$want" -eq 0 ]; then
    echo "REFUSED: $FRONT/MANIFEST.sha256 names no backend/ files; a check over zero files is not a check" >&2
    exit 2
  fi
  comm -13 "$tmp/want" "$tmp/have" > "$tmp/added"
  comm -23 "$tmp/want" "$tmp/have" > "$tmp/missing"
  if [ -s "$tmp/added" ] || [ -s "$tmp/missing" ]; then
    echo "REFUSED: $BACK/backend is not exactly the backend the artefact carried ($want expected)" >&2
    show_set "added (in the tree, not in the manifest)" "$tmp/added" >&2
    show_set "missing (in the manifest, not in the tree)" "$tmp/missing" >&2
    exit 1
  fi
  echo "backend tree is exactly the artefact's backend: $want files, $BACK/backend"
  exit 0
fi

TREE="${1:-}"
if [ -z "$TREE" ]; then
  echo "usage: mv-verify-tree.sh [--strict|--backend] <release-tree> [<back-tree>]" >&2
  exit 2
fi
if [ ! -d "$TREE" ]; then
  echo "REFUSED: $TREE is not a directory, so the tree the flip would start cannot be checked" >&2
  exit 2
fi
if [ ! -f "$TREE/MANIFEST.sha256" ]; then
  echo "REFUSED: $TREE carries no MANIFEST.sha256, so it cannot say what it is" >&2
  exit 2
fi
entries=$(wc -l < "$TREE/MANIFEST.sha256")
if [ "${entries:-0}" -eq 0 ]; then
  echo "REFUSED: $TREE/MANIFEST.sha256 is empty; a check over zero files is not a check" >&2
  exit 2
fi

if [ "$mode" = "strict" ]; then
  tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
  manifest_set "$TREE/MANIFEST.sha256" > "$tmp/want"
  # MANIFEST.sha256 is excluded on both sides: the packer deliberately leaves it out of itself,
  # because a manifest that lists its own hash cannot exist.
  ( cd "$TREE" && find . -type f ! -name MANIFEST.sha256 -printf '%P\n' ) | sort -u > "$tmp/have"
  comm -13 "$tmp/want" "$tmp/have" > "$tmp/added"
  comm -23 "$tmp/want" "$tmp/have" > "$tmp/missing"
  if [ -s "$tmp/added" ] || [ -s "$tmp/missing" ]; then
    echo "REFUSED: $TREE is not exactly the tree its artefact carried ($(wc -l < "$tmp/want") files in the manifest)" >&2
    show_set "added (in the tree, not in the manifest)" "$tmp/added" >&2
    show_set "missing (in the manifest, not in the tree)" "$tmp/missing" >&2
    exit 1
  fi
  echo "tree is exactly its manifest: $(wc -l < "$tmp/want") files, $TREE"
  exit 0
fi

out=$( cd "$TREE" && sha256sum -c MANIFEST.sha256 --quiet 2>&1 )
rc=$?
if [ "$rc" -ne 0 ]; then
  failed=$(printf '%s\n' "$out" | grep -c 'FAILED')
  echo "REFUSED: $TREE does not match its own MANIFEST.sha256 ($failed of $entries files failed)" >&2
  printf '%s\n' "$out" | head -20 >&2
  exit 1
fi
echo "tree matches MANIFEST.sha256: $entries files, $TREE"
exit 0
