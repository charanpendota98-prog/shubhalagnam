#!/usr/bin/env bash
# front-tree-writable.sh - give the frontend release tree the directories Next writes at runtime,
# and refuse a tree in which the app user cannot write them.
#
# WHY THIS EXISTS
# build-release.sh gives the BACKEND tree to the app user and refuses a build when that user
# cannot read it (env-permission-guard.sh). It never did the same for the FRONT tree, which stays
# root:root 755. The hole was invisible until 2026-12-26, when the live frontend's error log held
# 3,616 EACCES lines against 1,808 failed cache writes in six hours:
#
#   Failed to update prerender cache for b996e6aa... Error: EACCES: permission denied,
#     mkdir '/home/ubuntu/manavivaha-front-0933261c/.next/cache'
#
# and, once that one directory existed, a second one behind it:
#
#   Failed to update prerender cache for /castes/p/9 Error: EACCES: permission denied,
#     mkdir '/home/ubuntu/manavivaha-front-0933261c/.next/server/route-cache'
#
# Next catches both and carries on, so the site served normally the whole time: no page failed,
# no process restarted. What was lost was the disk cache itself, on every render that wanted it,
# silently. That is why this is a build-time guard and not a log line to notice later.
#
# THE SET, enumerated from the Next version actually installed (16.4.6) rather than from the two
# paths that happened to fail first:
#   .next/cache               FileSystemCache's parent, and the image optimizer's parent
#   .next/cache/fetch-cache   FileSystemCache data cache: next/dist/server/lib/incremental-cache/
#                             file-system-cache.js joins serverDistDir,'..','cache','fetch-cache'
#   .next/cache/images        image optimizer DiskLRU: next/dist/server/image-optimizer.js:344
#                             joins distDir,'cache','images'
#   .next/server/route-cache  route cache: next/dist/server/lib/route-cache-key.js:36
#                             ROUTE_CACHE_DIRECTORY = 'route-cache'
# EVERY ONE IS CREATED LAZILY. Next never expects any of them to exist: it calls a recursive mkdir
# at the moment it first wants to write. That is why an absent directory and a root-owned parent
# are the same failure from outside, and why the fix is ownership of the paths rather than the
# existence of the files.
#
# NOT IN THE SET, deliberately: .next/server/app, where ISR output would be written beside the
# prerendered output. This build has no route with a revalidate window (every entry in
# prerender-manifest.json carries initialRevalidateSeconds=false) and the live log never names
# that path; giving the app user write access to the directory that holds its own server bundles
# is a cost to pay when something needs it, not before. If ISR is turned on, it goes in the list
# below and in the probe loop in one commit, and this comment is the record of why it was out.
#
# REQUIRES env-permission-guard.sh TO BE SOURCED FIRST: this file uses guard_can_act_as, guard_uid,
# guard_owner and guard_mode_bits from it rather than keeping a second copy of them.
# build-release.sh sources both, and test-front-tree-writable.sh sources both, so there is one
# implementation of each question.

# front_reason is set by every failure, the way guard_reason is in env-permission-guard.sh, so the
# caller can die with the reason it found rather than a generic one.
front_reason=""

front_set_reason(){ front_reason="$1"; }

# front_writable_dirs - the set, one path per line, relative to the frontend tree.
front_writable_dirs(){
  printf '%s\n' \
    ".next/cache" \
    ".next/cache/fetch-cache" \
    ".next/cache/images" \
    ".next/server/route-cache"
}

# front_can_write_as <dir> <user> -> 0 the user can create and remove an entry in <dir>
# Asked as that user, because root being able to write proves nothing about the app user. The
# probe is a real mkdir and rmdir rather than a mode test: a directory can carry the right mode
# and still refuse a write when its parent is not traversable, which is exactly the shape of the
# live fault.
front_can_write_as(){
  local dir="$1" user="$2" probe
  probe="$dir/.front-write-probe-$$"
  if [ "$(id -u)" = "$(guard_uid "$user")" ]; then
    mkdir "$probe" 2>/dev/null && rmdir "$probe" 2>/dev/null
  else
    sudo -n -u "$user" mkdir "$probe" 2>/dev/null && sudo -n -u "$user" rmdir "$probe" 2>/dev/null
  fi
}

# ensure_front_tree_writable <front_tree> <user>
#   0  every directory in the set exists and belongs to the app user
#   1  one could not be created or given away, and front_reason names which
#
# The chown is attempted as this user and then through sudo -n, because a deploy build may run as
# a user that cannot chown but can sudo. Both failing is the refusal, not a warning.
ensure_front_tree_writable(){
  local tree="$1" user="${2:-}" rel dir
  front_reason=""

  if [ -z "$user" ]; then
    front_set_reason "PM2_USER is not set, so the front tree's runtime directories cannot be given to the app user and Next would fail every cache write with EACCES while the site served normally. Set PM2_USER (e.g. PM2_USER=manavivaha) and re-run. Nothing was moved into place."
    return 1
  fi
  if [ -z "$(guard_uid "$user")" ]; then
    front_set_reason "PM2_USER='$user' is not a user on this host, so the front tree's runtime directories cannot be given to it."
    return 1
  fi
  if [ ! -d "$tree/.next" ]; then
    front_set_reason "there is no .next directory in '$tree', so this is not a built frontend tree and the runtime directories cannot be placed in it."
    return 1
  fi

  while IFS= read -r rel; do
    dir="$tree/$rel"
    if ! mkdir -p "$dir" 2>/dev/null; then
      front_set_reason "could not create $dir. Its parent is owned by $(guard_owner "$(dirname "$dir")") with mode $(guard_mode_bits "$(dirname "$dir")"), so a build that cannot write there cannot prepare a tree the app user can use."
      return 1
    fi
    chown "$user:$user" "$dir" 2>/dev/null \
      || sudo -n chown "$user:$user" "$dir" 2>/dev/null \
      || { front_set_reason "could not give $dir to $user (chown refused directly and through sudo -n). Refusing to ship a tree whose frontend cannot write the directories Next writes at runtime. Nothing was moved into place."; return 1; }
    chmod 755 "$dir" 2>/dev/null \
      || { front_set_reason "could not set $dir to mode 755."; return 1; }
  done < <(front_writable_dirs)

  return 0
}

# assert_front_tree_writable <front_tree> <user>
#   0  the app user can write every directory in the set
#   1  it cannot, and front_reason names the directory, its owner and its mode
#
# WHY THIS IS SEPARATE FROM ensure_front_tree_writable. The ensure step says what the build tried
# to do; this says what the app user can actually do afterwards, which is the only claim worth
# reporting. They disagree exactly when a chown "succeeds" on a path whose parent is not
# traversable, and that is the case a single combined check would miss.
assert_front_tree_writable(){
  local tree="$1" user="${2:-}" rel dir
  front_reason=""

  if [ -z "$user" ]; then
    front_set_reason "PM2_USER is not set, so it cannot be proved that the app user can write the front tree's runtime directories."
    return 1
  fi
  if [ ! -d "$tree" ]; then
    front_set_reason "there is no front tree at '$tree'."
    return 1
  fi
  if ! guard_can_act_as "$user"; then
    front_set_reason "this build cannot become '$user' to prove it can write the front tree's runtime directories (no matching uid and sudo -n is unavailable); refusing to assume a permission nobody checked."
    return 1
  fi

  while IFS= read -r rel; do
    dir="$tree/$rel"
    if [ ! -d "$dir" ]; then
      front_set_reason "$rel does not exist in the front tree. Next creates it lazily on the first write and reports the failure only in the error log, so the build must place it."
      return 1
    fi
    if ! front_can_write_as "$dir" "$user"; then
      front_set_reason "'$user' cannot write $rel (owner $(guard_owner "$dir"), mode $(guard_mode_bits "$dir")). Next would fail every cache write into it with EACCES and carry on serving, which is how this reached production on 2026-12-26."
      return 1
    fi
  done < <(front_writable_dirs)

  return 0
}
