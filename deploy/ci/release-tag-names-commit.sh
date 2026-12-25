#!/usr/bin/env bash
#
# A TAG PUSH MUST NAME THE COMMIT IT PUBLISHES.
#
# The workflow already refuses a sha with no completed green quality-gates run, so the commit
# itself is verified. What was not checked is that the TAG describes that commit: a typo'd tag,
# or one pointing somewhere else, would publish a commit under a name nobody would question.
#
# THE RULE IS WHAT THE REPOSITORY ACTUALLY DOES, NOT WHAT A SHA IS SUPPOSED TO LOOK LIKE. The
# tags in use are three lengths - release-7ae5462a is EIGHT characters and is the tag on the
# commit running in production, release-09574161d8bb is twelve, and the older ones are the full
# forty. A rule written as "twelve or forty" would refuse the live tree's own tag, which is a
# false refusal on the one path that works today and worse than the gap it closes.
#
# So: release- followed by 8 to 40 lowercase hex characters that are a PREFIX of the commit.
#
#   release-tag-names-commit.sh <ref name> <commit sha>   exit 0 when the tag names the commit
#   release-tag-names-commit.sh --self-test               prove the ten cases below still hold
set -euo pipefail

names_commit() {
  local ref="$1" sha="$2" name
  case "$ref" in
    release-*) ;;
    *) printf 'not a release tag: %s\n' "$ref" >&2; return 1 ;;
  esac
  name="${ref#release-}"
  if ! printf '%s' "$name" | grep -Eq '^[0-9a-f]{8,40}$'; then
    printf 'tag %s does not carry a sha prefix: %s\n' "$ref" "$name" >&2
    return 1
  fi
  case "$sha" in
    "$name"*) return 0 ;;
  esac
  printf 'tag %s does not name commit %s\n' "$ref" "$sha" >&2
  return 1
}

self_test() {
  local sha=7ae5462a42748896eabe3c6be35ba2df70df48a2 failed=0
  expect() { # <0|1> <ref> <why>
    if names_commit "$2" "$sha" 2>/dev/null; then got=0; else got=1; fi
    if [ "$got" != "$1" ]; then
      printf 'SELF-TEST FAILED: %s expected %s, got %s\n' "$2" "$1" "$got" >&2
      failed=1
    else
      printf 'ok  %s %s\n' "$([ "$1" = 0 ] && echo accept || echo refuse)" "$2"
    fi
  }
  # The three lengths in use, all of which must publish.
  expect 0 "release-$sha"                              # the full forty
  expect 0 "release-7ae5462a"                          # EIGHT - the live tree's tag
  expect 0 "release-7ae5462a4274"                      # twelve
  # And the shapes that must not.
  expect 1 "release-7ae5462"                           # six characters is not a sha prefix we use
  expect 1 "release-7ae5462b"                          # right length, wrong commit
  expect 1 "release-typo"                              # not hex
  expect 1 "release-v0.1.0-rc1"                        # a release candidate name, not a commit
  expect 1 "upload-probe-temp"                         # not a release tag at all
  expect 1 "release-7AE5462A"                          # uppercase hex is a different name on disk
  [ "$failed" = 0 ] || { printf 'self-test failed\n' >&2; return 1; }
  printf 'self-test passed: 9 cases\n'
}

case "${1:-}" in
  --self-test) self_test ;;
  "") printf 'usage: %s <ref name> <commit sha> | --self-test\n' "$0" >&2; exit 2 ;;
  *) [ "$#" -eq 2 ] || { printf 'usage: %s <ref name> <commit sha> | --self-test\n' "$0" >&2; exit 2; }
     names_commit "$1" "$2" ;;
esac
