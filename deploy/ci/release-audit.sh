#!/usr/bin/env bash
#
# EVERY release-* TAG MUST HAVE THE RELEASE THE BOX DOWNLOADS.
#
# A tag starts the release build, and the build's publish step creates a release tagged
# artifact-<first 12 of the commit>. That release is what build-release.sh fetches from
# releases/download/artifact-<sha12> when a release is staged or rebuilt. On 2026-12-25 the
# live tree 7ae5462a had a tag, a green build and NO release: the publish step was skipped,
# and a skipped step is not a red one. Ten tags had gone the same way before anyone noticed,
# because nothing ever compared the tags against the releases afterwards.
#
# THIS RUNS AFTER THE FACT, which is the half the in-run guard cannot cover: a release deleted
# later, or an asset removed from a release that still exists. It does not, and cannot, tell you
# whether a tag was ever built - only whether the thing the box downloads is there now.
#
# WHAT IT CANNOT SEE, said here so its name is not bigger than its reach:
#   - a release that exists with the right name and the right assets but whose tarball was
#     built from a different commit (the manifest inside is not opened here);
#   - a tag that was never pushed to this repository at all.
#
# THE BASELINE MAY ONLY SHRINK. deploy/ci/release-audit-baseline.txt holds the tags that were
# already missing a release before this check existed. A row whose tag no longer exists, whose
# tag now points somewhere else, or whose tag now HAS a release, fails - so the file cannot
# quietly become a permanent exemption. ADDING A ROW IS A FAILURE OF THE RELEASE PROCESS, not a
# fix to the check.
set -euo pipefail

REPO="${GITHUB_REPOSITORY:?GITHUB_REPOSITORY must be set}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASELINE="$HERE/release-audit-baseline.txt"

declare -A TAG_SHA=()
declare -A BASE_SHA=()
problems=()

fail() { problems+=("$1"); }

# ---- the baseline -------------------------------------------------------------------------
if [ -f "$BASELINE" ]; then
  while IFS= read -r line; do
    line="${line%%#*}"
    set -- $line
    [ "$#" -eq 0 ] && continue
    if [ "$#" -ne 2 ]; then
      fail "baseline row is not '<tag> <commit sha>': ${line}"
      continue
    fi
    BASE_SHA["$1"]="$2"
  done < "$BASELINE"
fi

# ---- every release-* tag, with the commit it points at ------------------------------------
while IFS=$'\t' read -r tag type sha; do
  if [ "$type" = "tag" ]; then
    sha="$(gh api "repos/$REPO/git/tags/$sha" --jq .object.sha)"
  fi
  TAG_SHA["$tag"]="$sha"
done < <(gh api "repos/$REPO/git/refs/tags" --paginate \
           --jq '.[] | select(.ref | startswith("refs/tags/release-")) | "\(.ref | sub("refs/tags/";""))\t\(.object.type)\t\(.object.sha)"')

[ "${#TAG_SHA[@]}" -gt 0 ] || fail "no release-* tags found at all - the query is wrong, not the repo"

# ---- each tag must have the release the box downloads --------------------------------------
for tag in "${!TAG_SHA[@]}"; do
  sha="${TAG_SHA[$tag]}"
  rel="artifact-${sha:0:12}"
  if ! assets="$(gh release view "$rel" --repo "$REPO" --json assets --jq '[.assets[].name] | join(" ") ' 2>/dev/null)"; then
    # No release. Either a baseline row excuses it, or it is the defect.
    if [ -n "${BASE_SHA[$tag]:-}" ]; then
      if [ "${BASE_SHA[$tag]}" != "$sha" ]; then
        fail "baseline row '$tag' records ${BASE_SHA[$tag]} but the tag now points at $sha - re-pointed tags do not stay excused; fix or remove the row"
      fi
    else
      fail "$tag ($sha) has no release $rel - the box has nothing to download for it"
    fi
    continue
  fi
  # A release that exists but cannot supply both files is the same defect with a nicer shape.
  case " $assets " in
    *" release-$sha.tar.gz "*) ;;
    *) fail "release $rel exists but has no release-$sha.tar.gz asset" ;;
  esac
  case " $assets " in
    *" release-$sha.tar.gz.sha256 "*) ;;
    *) fail "release $rel exists but has no release-$sha.tar.gz.sha256 asset" ;;
  esac
  if [ -n "${BASE_SHA[$tag]:-}" ]; then
    fail "baseline row '$tag' now has release $rel - remove the row; the list may only shrink"
  fi
done

# ---- every baseline row must still describe something that is still missing ----------------
for tag in "${!BASE_SHA[@]}"; do
  if [ -z "${TAG_SHA[$tag]:-}" ]; then
    fail "baseline row '$tag' names a tag that no longer exists - remove the row"
  fi
done

# ---- verdict ------------------------------------------------------------------------------
if [ "${#problems[@]}" -gt 0 ]; then
  echo "release audit: ${#problems[@]} problem(s)"
  for p in "${problems[@]}"; do echo "::error::$p"; done
  exit 1
fi
echo "release audit: ${#TAG_SHA[@]} release-* tag(s), ${#BASE_SHA[@]} baselined, every other tag has the release the box downloads"
