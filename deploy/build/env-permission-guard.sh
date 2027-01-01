#!/usr/bin/env bash
# env-permission-guard.sh - refuse a release tree the app user cannot read.
#
# WHY THIS EXISTS
# build-release.sh used to end its launcher section with one line:
#
#   [ -n "${PM2_USER:-}" ] && chown -R "$PM2_USER:$PM2_USER" "$BACK_DIR.new" 2>/dev/null
#
# Three ways for that to be wrong and say nothing:
#   1. PM2_USER unset skips the chown entirely, so the tree stays owned by whoever ran the
#      build and the app user cannot read a mode-600 run-api.env.
#   2. The chown's failure is discarded by 2>/dev/null.
#   3. Nothing then asks whether the app user can read what was just written. chmod 600 is
#      unconditional, so a check that only asserts "600" passes on the broken tree.
#
# The live backend's error log carries fifteen "run-api.sh: line 7: run-api.env: Permission
# denied" lines against nine "Application startup complete". That is this hole in production:
# the generated launcher has no set -e, so a failed source prints, continues with whatever the
# parent environment held, and starts uvicorn with that PORT, those secrets and that state dir.
# A process that can start half-configured is worse than one that refuses to start, because
# nothing announces it happened.
#
# WHAT THIS ASSERTS, and it is deliberately about the OWNER rather than the mode:
#   the tree and both launcher files are owned by the app user,
#   run-api.env is not readable by group or other (it carries the store's secrets),
#   run-api.sh is executable,
#   every directory from the tree up to / can be traversed by that user,
#   and that user can actually read both files - asked AS that user, because root reading a
#   file proves nothing about the app user.
#
# One implementation: build-release.sh and test-env-permission-guard.sh call the same functions,
# the way mv-flip-refusals.sh is shared between the flip and its test.
#
# NO ESCAPE HATCH ON PURPOSE. An opt-out here would be used on exactly the night it should not
# be, which is how the discarded stderr got here.

# guard_reason is set by every failure so the caller can die with the reason it found rather
# than a generic one.
guard_reason=""

guard_set_reason(){ guard_reason="$1"; }

# uid of a user, or empty.
guard_uid(){ id -u "$1" 2>/dev/null; }

# guard_can_act_as <user>
#   0  we are that user, or sudo -n can act as it
#   1  we cannot become that user, so readability cannot be proved
guard_can_act_as(){
  local user="$1" me
  me=$(id -u)
  [ "$me" = "$(guard_uid "$user")" ] && return 0
  sudo -n -u "$user" true 2>/dev/null && return 0
  return 1
}

# guard_readable_as <path> <user> -> 0 readable, 1 not
guard_readable_as(){
  local path="$1" user="$2"
  if [ "$(id -u)" = "$(guard_uid "$user")" ]; then
    test -r "$path"
  else
    sudo -n -u "$user" test -r "$path"
  fi
}

# guard_executable_as <path> <user> -> 0 executable, 1 not
guard_executable_as(){
  local path="$1" user="$2"
  if [ "$(id -u)" = "$(guard_uid "$user")" ]; then
    test -x "$path"
  else
    sudo -n -u "$user" test -x "$path"
  fi
}

# guard_traversable_as <dir> <user> -> 0 traversable, 1 not
guard_traversable_as(){
  local dir="$1" user="$2"
  if [ "$(id -u)" = "$(guard_uid "$user")" ]; then
    test -x "$dir"
  else
    sudo -n -u "$user" test -x "$dir"
  fi
}

# guard_owner <path> -> the owning user's name, or empty.
guard_owner(){ stat -c '%U' "$1" 2>/dev/null; }

# guard_mode <path> -> the mode in octal, e.g. 600.
guard_mode(){ stat -c '%a' "$1" 2>/dev/null; }

# guard_mode_bits <path> -> the last three mode digits, e.g. 600 for 0600.
guard_mode_bits(){
  local m
  m=$(guard_mode "$1")
  # stat prints a bare "0" for mode 000, so pad to three digits before taking the last three:
  # a bare "0" sliced the naive way reads as no mode at all and the refusal message loses the
  # number that explains it.
  while [ "${#m}" -lt 3 ]; do m="0$m"; done
  printf '%s' "${m: -3}"
}

# guard_digit <mode> <which> <what>
#   which: 0 owner, 1 group, 2 other. what: r or x.
#   Answers "does that class have this bit" from the mode alone, so a check that only needs mode
#   bits does not need privilege and cannot be misled by it.
guard_digit(){
  local mode="$1" which="$2" what="$3" d
  d="${mode:$which:1}"
  case "$what" in
    r) case "$d" in 4|5|6|7) return 0 ;; esac ;;
    x) case "$d" in 1|3|5|7) return 0 ;; esac ;;
  esac
  return 1
}

# guard_traversable_by_mode <dir> <user>
#   Traversable if the user owns it and the owner bit is set, or if other has the bit. The group
#   bit is deliberately not trusted: whether the user is in the directory's group cannot be
#   established from the mode alone, and guessing it is how a check passes for the wrong reason.
guard_traversable_by_mode(){
  local dir="$1" user="$2" mode
  mode=$(guard_mode_bits "$dir")
  if [ "$(guard_owner "$dir")" = "$user" ] && guard_digit "$mode" 0 x; then return 0; fi
  guard_digit "$mode" 2 x
}

# assert_app_user_can_read <tree> <user>
#   0  the app user can read the launcher and its environment
#   1  it cannot, and guard_reason names which check failed and why
#
# THE ORDER OF THE CHECKS IS PART OF THE GUARD. Ownership and mode are asked before anything that
# needs privilege, because they answer the question without it, and because a refusal that says
# "cannot become that user" when the real fault is a wrong owner sends the reader to the wrong
# place.
assert_app_user_can_read(){
  local tree="$1" user="${2:-}" f envf shf dir owner mode
  guard_reason=""

  # 1. a user was named at all
  if [ -z "$user" ]; then
    guard_set_reason "PM2_USER is not set, so the new tree cannot be given to the app user: the chown would be skipped, the tree would stay owned by $(id -un), and the app user could not read run-api.env. Set PM2_USER (e.g. PM2_USER=manavivaha) and re-run."
    return 1
  fi
  # 2. and it exists
  if [ -z "$(guard_uid "$user")" ]; then
    guard_set_reason "PM2_USER='$user' is not a user on this host, so no tree can be given to it."
    return 1
  fi
  if [ ! -d "$tree" ]; then
    guard_set_reason "there is no release tree at '$tree'."
    return 1
  fi

  # 3. EVERY DIRECTORY ON THE WAY MUST BE TRAVERSABLE. A readable file inside a directory the
  #    app user cannot traverse is unreadable in practice, and the error names the file rather
  #    than the directory, which is why this is asked separately and first.
  dir="$tree"
  while [ -n "$dir" ] && [ "$dir" != "/" ]; do
    if ! guard_traversable_by_mode "$dir" "$user"; then
      guard_set_reason "'$user' cannot traverse $dir (owner $(guard_owner "$dir"), mode $(guard_mode_bits "$dir")), so nothing inside it is reachable however the files themselves are permissioned."
      return 1
    fi
    dir=$(dirname "$dir")
  done

  envf="$tree/run-api.env"
  shf="$tree/run-api.sh"
  for f in "$envf" "$shf"; do
    [ -e "$f" ] || { guard_set_reason "the release tree has no $(basename "$f"), so there is nothing for the app user to read."; return 1; }
  done

  # 4. OWNER. A mode-600 file is readable by its owner and nobody else, so the owner is the
  #    question, not the mode.
  for f in "$envf" "$shf"; do
    owner=$(guard_owner "$f")
    if [ "$owner" != "$user" ]; then
      guard_set_reason "$(basename "$f") is owned by '${owner:-unknown}', not '$user'. run-api.env is mode $(guard_mode_bits "$envf"), which only its owner can read, so the app user could not source the environment and the launcher would start with whatever the caller held."
      return 1
    fi
  done

  # 5. THE ENVIRONMENT MUST NOT BE GROUP- OR WORLD-READABLE. It carries the store's secrets.
  #    Other first, because that is the wider exposure and the one worth naming first.
  mode=$(guard_mode_bits "$envf")
  if guard_digit "$mode" 2 r; then
    guard_set_reason "run-api.env is mode $mode: every account on the box can read the file that carries the store's secrets and API keys. It must be 600."
    return 1
  fi
  if guard_digit "$mode" 1 r; then
    guard_set_reason "run-api.env is mode $mode: its group can read the file that carries the store's secrets and API keys. It must be 600."
    return 1
  fi

  # 6. THE LAUNCHER MUST BE EXECUTABLE BY THAT USER, because pm2 execs it as them.
  mode=$(guard_mode_bits "$shf")
  if ! guard_digit "$mode" 0 x; then
    guard_set_reason "run-api.sh is mode $mode and is not executable by its owner '$user'; pm2 execs it as that user and the release would fail to start."
    return 1
  fi

  # 7. THEN, AND ONLY THEN, THE QUESTION THAT DECIDES IT: can that user read the files. Asked as
  #    that user, because root reading a file proves nothing about the app user.
  if ! guard_can_act_as "$user"; then
    guard_set_reason "ownership and modes look right, but this build cannot become '$user' to prove the read (no matching uid and sudo -n is unavailable); refusing to assume a permission nobody checked."
    return 1
  fi
  if ! guard_readable_as "$envf" "$user"; then
    guard_set_reason "'$user' cannot read $envf (owner $(guard_owner "$envf"), mode $(guard_mode_bits "$envf")). This is the failure behind the fifteen 'run-api.env: Permission denied' lines in the live log."
    return 1
  fi
  if ! guard_readable_as "$shf" "$user"; then
    guard_set_reason "'$user' cannot read $shf (owner $(guard_owner "$shf"), mode $(guard_mode_bits "$shf"))."
    return 1
  fi

  return 0
}

# assert_prev_release_owned_by <prev_dir> <user>
#   0  the named user is the one the SERVING release belongs to
#   1  it is not, and guard_reason says which file and which owner disagree
#
# WHY THIS IS HERE AND NOT IN THE BUILD. assert_app_user_can_read proves the NAMED user can read
# the new tree. It cannot prove the named user is the RIGHT one: PM2_USER=ubuntu against a tree
# chowned to ubuntu passes every check above, and the backend still fails to start, because pm2
# runs it as manavivaha. The release that is serving is the only evidence on the box for who that
# is, and this build already carries that release's environment over, so it is already in hand.
assert_prev_release_owned_by(){
  local prev="$1" user="${2:-}" f owner
  guard_reason=""
  if [ -z "$user" ] || [ -z "$prev" ] || [ ! -d "$prev" ]; then
    guard_set_reason "cannot compare PM2_USER ('${user:-unset}') with the serving release ('${prev:-unset}'): one of them is missing, so the user the backend runs as is not established."
    return 1
  fi
  for f in "$prev/run-api.env" "$prev/run-api.sh"; do
    [ -e "$f" ] || { guard_set_reason "the serving release at '$prev' has no $(basename "$f"), so the user the backend runs as cannot be established from it."; return 1; }
    owner=$(guard_owner "$f")
    if [ "$owner" != "$user" ]; then
      guard_set_reason "PM2_USER is '$user' but the release that is serving owns $(basename "$f") as '$owner'. '$user' can read the new tree, so every permission check would pass, and the backend would still fail to start because it does not run as '$user'."
      return 1
    fi
  done
  return 0
}
