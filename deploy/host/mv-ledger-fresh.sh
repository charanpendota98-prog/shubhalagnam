#!/usr/bin/env bash
# THE CARRIED LEDGER MUST NOT BE OLDER THAN THE ARCHIVE IT IS RESTORED WITH.
#
# The erasure ledger is the one store deliberately kept OUT of the encrypted archive
# (deploy/host/ONLY-ON-THE-BOX.md, item 1): it must not be restorable, and a restore must not be
# able to delete it. Its off-box copy is a separate object on its own schedule. Two clocks,
# therefore, and that is the defect this file exists for:
#
#   archive stamped T .......... holds the state as of T
#   newest ledger object ....... stamped T-40m
#   an erasure at T-20m ........ is in the archive's state, and its line is NOT in the object
#
# A rebuild of that archive brings the member back live, and no existing check catches it: the
# boot replay reads the ledger it is given, and that ledger is not malformed, it is short. The
# boot guard asks a different question - "can this build replay a non-empty ledger" - so it is
# green as well. Every check green, one promise broken.
#
# So the question is asked here, once, before the first boot, and the answer is a pair:
#
#   WHICH ledger to boot with, and WHETHER that ledger is good enough to boot at all.
#
# TWO ARCHIVE SHAPES EXIST, and the rule differs between them.
#
#  (A) The archive carries state/erasure/ledger.jsonl itself (the interim state after the ledger
#      was put back into the archive). Then the archive's own ledger is the floor: it was taken in
#      the same pass as the data, so it cannot be older than the database beside it. A carried
#      object NEWER than the archive is a superset and should be installed. A carried object OLDER
#      than the archive must NOT be installed - it would REPLACE a newer ledger with an older one
#      and un-record every erasure in between. That is the harm the interim fix can do, and this
#      is the check that stops it. With no object at all the archive's ledger is used, and the
#      window from the archive's stamp to now is stated out loud, because erasures recorded in it
#      died with the box.
#
#  (B) The archive carries no ledger (every archive made while erasure/ was excluded). Then the
#      carried object is the only copy there is, it must exist, and it must be stamped at or after
#      the archive, or the pair is refused.
#
# Refusing rather than warning is the point in (B). A warning is scrolled past at 3am, and what
# gets scrolled past is a promise made to a member who asked to be erased. In (A) a refusal on a
# missing object would block every restore until the carrier is installed, which is why the answer
# there is a pass that names its window rather than a silence that hides it.
#
# THE OBJECT CONTRACT (ONLY-ON-THE-BOX.md item 1, the recommended option):
#   erasure-YYYYMMDDTHHMMSSZ.tar.gz.enc   the state/erasure/ directory, encrypted with the
#                                         backup key, with its .sha256 sidecar beside it
#   erasure-YYYYMMDDTHHMMSSZ.chain        the hash chain, beside it
# The stamp is the moment the object was taken, and it is the only thing compared here.
#
# THE ORDERING RULE FOR WHOEVER ADDS THE TRANSPORT. Write the chain line only AFTER the
# destination confirms the object is there - the archive carry's pattern is search-after-upload,
# then stamp, then log. If the chain line is written when the local object lands, the chain records
# a carry that never left, and the one file whose job is tamper evidence becomes the thing that
# lies. And a carrier that succeeds locally while the box believes it is covered is worse than no
# carrier at all: if the credential is missing, fail and name it. Never write to a local path and
# report success.
#
# ONE TRANSITIONAL NAME IS ALSO READ, AND ONLY AS A TRANSITION: ledger-<stamp>.jsonl, plaintext.
# That was specified before the hash-chain argument settled the design. The check reads it so a
# rebuild is not blocked while the carry is being written, and it PRINTS which name it matched so
# the transitional one cannot quietly become the contract. Nothing here writes either name.
#
# Usage, in a rebuild, after the restore and before the first boot:
#   deploy/host/mv-ledger-fresh.sh --archive "$R/data-<stamp>.tar.gz.enc" \
#                                  --objects /home/ubuntu/carried --key "$KEY"
# Exit 0 pass, 64 usage, 65 a named input is missing, 66 the ledger is stale, 70 unverifiable.

set -uo pipefail

PROG=$(basename "$0")
ARCHIVE=""; ARCHIVE_STAMP=""; OBJECTS=""; KEY=""; QUIET=0; RECORD_TO=""
FOUND_PATH=""; FOUND_STAMP=""; FOUND_KIND=""

say() { [ "$QUIET" -eq 1 ] || printf '%s\n' "$*"; }
refuse() { local rc="$1"; shift; printf 'REFUSING: %s\n' "$*" >&2; exit "$rc"; }

usage() {
  cat >&2 <<'USAGE'
usage: mv-ledger-fresh.sh --archive <data-<stamp>.tar.gz.enc> --objects <dir> [--key <file>] [--quiet]
       mv-ledger-fresh.sh --archive-stamp <YYYYMMDDTHHMMSSZ>  --objects <dir> [--key <file>] [--quiet]

  --archive        the archive being restored. Its stamp is read from its name.
  --archive-stamp  the same stamp, when the archive is not to hand.
  --objects        the directory holding the carried erasure objects.
  --key            the backup key, to prove the chosen object opens and to count its lines.
                   Without it the sidecar is still verified and the line count is reported as
                   unchecked, which is weaker and is said out loud rather than assumed.
  --record-to      append one ERASURE_LEDGER_SOURCE= line to this file on a PASS, and nothing on
                   a refusal. Point it at the rebuilt box's run-api.env: the value has to be written
                   by this check, not typed by whoever runs the rebuild, or it becomes a comment
                   saying what someone hoped. The boot prints that line with the rest of the env.
  --quiet          print only the final use= line on a pass.

On a pass, the last line is machine-readable:
  use=object:<path>   install that object; it is newer than the archive and a full superset
  use=archive         boot with the archive's own ledger; do NOT install the object beside it

Exit: 0 pass, 64 usage, 65 a named input is missing, 66 the ledger is stale, 70 unverifiable.
USAGE
  exit 64
}

while [ $# -gt 0 ]; do
  case "$1" in
    --archive)       ARCHIVE=${2:-}; shift 2 ;;
    --archive-stamp) ARCHIVE_STAMP=${2:-}; shift 2 ;;
    --objects)       OBJECTS=${2:-}; shift 2 ;;
    --key)           KEY=${2:-}; shift 2 ;;
    --record-to)     RECORD_TO=${2:-}; shift 2 ;;
    --quiet)         QUIET=1; shift ;;
    -h|--help)       usage ;;
    *) printf 'unknown argument: %s\n' "$1" >&2; usage ;;
  esac
done

[ -n "$OBJECTS" ] || usage
[ -n "$ARCHIVE" ] || [ -n "$ARCHIVE_STAMP" ] || usage

# GNU date is what the box has; say so rather than fail mysteriously on something else.
date -u -d '@0' +%s >/dev/null 2>&1 || refuse 64 "this check needs GNU date (date -u -d)"

valid_stamp() {
  case "${1:-}" in
    [0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]T[0-9][0-9][0-9][0-9][0-9][0-9]Z) return 0 ;;
  esac
  return 1
}

stamp_epoch() {
  local s="$1"
  date -u -d "${s:0:4}-${s:4:2}-${s:6:2} ${s:9:2}:${s:11:2}:${s:13:2}" +%s 2>/dev/null
}

# The archive's stamp, from its name. data-YYYYMMDDTHHMMSSZ.tar.gz.enc, nothing else.
if [ -n "$ARCHIVE" ]; then
  [ -f "$ARCHIVE" ] || refuse 65 "archive not found: $ARCHIVE"
  b=$(basename "$ARCHIVE")
  case "$b" in
    data-*.tar.gz.enc) ARCHIVE_STAMP=${b#data-}; ARCHIVE_STAMP=${ARCHIVE_STAMP%.tar.gz.enc} ;;
    *) refuse 64 "cannot read a stamp from the archive's name: $b (expected data-YYYYMMDDTHHMMSSZ.tar.gz.enc)" ;;
  esac
fi
# The archive has to be opened to know whether it carries its own ledger, and the key is needed for
# that. Guessing is the one thing this check must not do, so ask for it rather than assume.
if [ -n "$ARCHIVE" ]; then
  [ -n "$KEY" ] || refuse 64 "pass --key: without it this cannot tell whether the archive carries its own ledger, and the answer decides whether a missing object is a refusal or a pass"
  [ -f "$KEY" ] || refuse 65 "key not found: $KEY"
fi

valid_stamp "$ARCHIVE_STAMP" || refuse 64 "not a YYYYMMDDTHHMMSSZ stamp: $ARCHIVE_STAMP"
ARC_EPOCH=$(stamp_epoch "$ARCHIVE_STAMP")
[ -n "$ARC_EPOCH" ] || refuse 64 "not a real date: $ARCHIVE_STAMP"

[ -d "$OBJECTS" ] || refuse 65 "the carried-objects directory does not exist: $OBJECTS"

# The carrier writes an EMPTY-LEDGER.jsonl marker when the erasure directory had no ledger file at
# all (mv-erasure-ledger-carry.sh, case I). That is a zero-line ledger, not a broken object: the
# chain then records that the ledger was looked for and was empty. Anything else missing its
# ledger.jsonl is a broken object.
object_marker_lines() {
  local obj="$1" hit
  hit=$( set -o pipefail
         openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$KEY" -in "$obj" 2>/dev/null \
           | tar -tzf - 2>/dev/null | grep -c 'EMPTY-LEDGER\.jsonl$' ) || return 1
  [ "${hit:-0}" -gt 0 ] || return 1
  printf '0'
}

# Does the archive itself carry the ledger? With the key we can answer it; without the key the
# answer is unknown, and unknown is treated as "no" so the conservative rule applies.
ARCHIVE_LEDGER=unknown
if [ -n "$KEY" ] && [ -f "$KEY" ]; then
  MEMBERS=$( set -o pipefail
             openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$KEY" -in "$ARCHIVE" 2>/dev/null \
               | tar -tzf - 2>/dev/null ); mrc=$?
  if [ "$mrc" -ne 0 ] || [ -z "$MEMBERS" ]; then
    ARCHIVE_LEDGER=unknown
  else
    case "$MEMBERS" in
      *state/erasure/ledger.jsonl*) ARCHIVE_LEDGER=yes ;;
      *) ARCHIVE_LEDGER=no ;;
    esac
  fi
fi
if [ "$ARCHIVE_LEDGER" = unknown ]; then
  if [ -z "$ARCHIVE" ]; then
    say "note: --archive-stamp without the archive, so whether it carries its own ledger is unknown; the conservative rule applies"
  else
    say "note: the archive did not open as an encrypted tar, so whether it carries its own ledger is unknown; the conservative rule applies. mv-restore.sh would have refused this archive before now."
  fi
fi

# Newest object wins. On an equal stamp the contract name beats the transitional one, so a
# rebuild never prefers the plaintext file just because it sorted first.
for f in "$OBJECTS"/erasure-*.tar.gz.enc "$OBJECTS"/ledger-*.jsonl; do
  [ -f "$f" ] || continue
  b=$(basename "$f")
  case "$b" in
    erasure-*.tar.gz.enc) s=${b#erasure-}; s=${s%.tar.gz.enc}; k=contract ;;
    ledger-*.jsonl)       s=${b#ledger-};  s=${s%.jsonl};     k=transitional ;;
    *) continue ;;
  esac
  if ! valid_stamp "$s"; then
    say "ignoring $b: its name carries no YYYYMMDDTHHMMSSZ stamp"
    continue
  fi
  e=$(stamp_epoch "$s")
  [ -n "$e" ] || { say "ignoring $b: not a real date"; continue; }
  if [ -z "$FOUND_PATH" ]; then
    FOUND_PATH=$f; FOUND_STAMP=$s; FOUND_KIND=$k; FOUND_EPOCH=$e
  elif [ "$e" -gt "$FOUND_EPOCH" ] || { [ "$e" -eq "$FOUND_EPOCH" ] && [ "$k" = contract ]; }; then
    FOUND_PATH=$f; FOUND_STAMP=$s; FOUND_KIND=$k; FOUND_EPOCH=$e
  fi
done

NOW_EPOCH=$(date -u +%s)
# The record is written only on a pass, and only from values this check computed.
record() { # source window_minutes object_stamp
  [ -n "$RECORD_TO" ] || return 0
  {
    printf 'ERASURE_LEDGER_SOURCE=%s,archive_stamp=%s,window_minutes=%s,object_stamp=%s,checked_at=%s\n' \
      "$1" "$ARCHIVE_STAMP" "$2" "${3:--}" "$(date -u +%Y%m%dT%H%M%SZ)"
  } >> "$RECORD_TO" || refuse 65 "could not append the ledger record to $RECORD_TO"
}
window_text() { # from_epoch to_epoch
  local m=$(( ($2 - $1) / 60 ))
  if [ "$m" -ge 60 ]; then printf '%dh %dm' $((m / 60)) $((m % 60)); else printf '%dm' "$m"; fi
}

# ---- shape A: the archive carries its own ledger -------------------------------------------
if [ "$ARCHIVE_LEDGER" = yes ]; then
  if [ -n "$FOUND_PATH" ] && [ "$FOUND_EPOCH" -gt "$ARC_EPOCH" ]; then
    LINES=""
    if [ "$FOUND_KIND" = contract ]; then
      SIDE="$FOUND_PATH.sha256"
      [ -f "$SIDE" ] || refuse 70 "$(basename "$FOUND_PATH") has no .sha256 beside it; a hash is the only truncation check this format has"
      ( cd "$(dirname "$FOUND_PATH")" && sha256sum -c "$(basename "$SIDE")" ) >/dev/null 2>&1 \
        || refuse 70 "the sidecar does not match $(basename "$FOUND_PATH"); the object is truncated, altered or not the file its sidecar names"
      if [ -n "$KEY" ]; then
        LINES=$( set -o pipefail
                 openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$KEY" -in "$FOUND_PATH" 2>/dev/null \
                   | tar -xzOf - --wildcards '*ledger.jsonl' 2>/dev/null \
                   | awk '/[^[:space:]]/{n++} END{print n+0}' ) \
          || LINES=$(object_marker_lines "$FOUND_PATH") \
          || refuse 70 "$(basename "$FOUND_PATH") does not open with that key, or holds no ledger.jsonl. Nothing was written."
      fi
    else
      LINES=$(awk '/[^[:space:]]/{n++} END{print n+0}' "$FOUND_PATH") || refuse 70 "cannot read $FOUND_PATH"
    fi
    say "PASS: the carried object is NEWER than the archive, so it is a superset of the archive's own ledger."
    say "  archive        : $ARCHIVE_STAMP (carries its own ledger)"
    say "  ledger object  : $FOUND_PATH ($FOUND_KIND)"
    say "  object stamp   : $FOUND_STAMP, $(( (FOUND_EPOCH - ARC_EPOCH) / 60 )) minutes newer"
    [ -n "$LINES" ] && say "  ledger lines   : $LINES" || say "  ledger lines   : unchecked (no --key given)"
    say "  INSTALL THIS OBJECT OVER the archive's ledger: it contains everything the archive's does, plus the erasures recorded after it."
    record object 0 "$FOUND_STAMP"
    printf 'use=object:%s\n' "$FOUND_PATH"
    exit 0
  fi
  LEDGER_WINDOW_MIN=$(( (NOW_EPOCH - ARC_EPOCH) / 60 ))
  say "PASS: boot with the ARCHIVE'S OWN ledger."
  say "  archive        : $ARCHIVE_STAMP (carries its own ledger)"
  if [ -n "$FOUND_PATH" ]; then
    say "  carried object : $FOUND_PATH ($FOUND_KIND) stamped $FOUND_STAMP, which is NOT newer than the archive"
    say "  DO NOT INSTALL IT. It is older or equal, so installing it would replace a newer ledger with an older one and un-record every erasure in between. That is the one way this pair can do harm."
  else
    say "  carried object : none in $OBJECTS"
  fi
  printf 'LEDGER-WINDOW: %s (%s minutes) from the archive stamp to now; every erasure recorded in it is in neither the archive nor an object taken before the archive, so those members come back live and the replay cannot notice. It closes only when the carrier runs and its objects reach this box.\n' "$(window_text "$ARC_EPOCH" "$NOW_EPOCH")" "$LEDGER_WINDOW_MIN"
  record archive "$LEDGER_WINDOW_MIN" "${FOUND_STAMP:--}"
  printf 'use=archive window_minutes=%s\n' "$LEDGER_WINDOW_MIN"
  exit 0
fi

# ---- shape B: the archive carries no ledger ------------------------------------------------
if [ -z "$FOUND_PATH" ]; then
  refuse 70 "no carried erasure ledger object in $OBJECTS, and the archive does not carry one either, so a restore of the archive stamped $ARCHIVE_STAMP cannot be shown to honour a single erasure.
  What that means: every erasure ever recorded would be absent from the ledger the rebuilt box boots with, so every erased member in the archive's state comes back live and nothing announces it.
  What remains: bring the carried objects here first (deploy/host/mv-erasure-ledger-carry.sh, then copy them across), or restore nothing until you can."
fi

LINES=""
if [ "$FOUND_KIND" = contract ]; then
  SIDE="$FOUND_PATH.sha256"
  [ -f "$SIDE" ] || refuse 70 "$(basename "$FOUND_PATH") has no .sha256 beside it; a hash is the only truncation check this format has"
  ( cd "$(dirname "$FOUND_PATH")" && sha256sum -c "$(basename "$SIDE")" ) >/dev/null 2>&1 \
    || refuse 70 "the sidecar does not match $(basename "$FOUND_PATH"); the object is truncated, altered or not the file its sidecar names"
  if [ -n "$KEY" ]; then
    LINES=$( set -o pipefail
             openssl enc -d -aes-256-cbc -pbkdf2 -pass file:"$KEY" -in "$FOUND_PATH" 2>/dev/null \
               | tar -xzOf - --wildcards '*ledger.jsonl' 2>/dev/null \
               | awk '/[^[:space:]]/{n++} END{print n+0}' ) \
      || LINES=$(object_marker_lines "$FOUND_PATH") \
      || refuse 70 "$(basename "$FOUND_PATH") does not open with that key, or holds no ledger.jsonl. Nothing was written."
  fi
else
  LINES=$(awk '/[^[:space:]]/{n++} END{print n+0}' "$FOUND_PATH") || refuse 70 "cannot read $FOUND_PATH"
fi

WINDOW_MIN=$(( (ARC_EPOCH - FOUND_EPOCH) / 60 ))
if [ "$WINDOW_MIN" -gt 0 ]; then
  LINES_TXT=${LINES:-unchecked}
  refuse 66 "the newest carried ledger object is OLDER than the archive being restored, and the archive carries no ledger of its own.
  archive        : $ARCHIVE_STAMP (no ledger inside it)
  ledger object  : $FOUND_PATH ($FOUND_KIND name)
  object stamp   : $FOUND_STAMP
  the window     : $(window_text "$FOUND_EPOCH" "$ARC_EPOCH") ($WINDOW_MIN minutes) between the object and the archive
  ledger lines in that object: $LINES_TXT

  WHAT THAT MEANS: an erasure recorded inside that window is in the archive's state and not in the ledger the rebuilt box would boot with. The member comes back live, and the boot replay cannot notice, because the ledger is not malformed - it is short. How many lines are missing cannot be known from here; that is what the window is.
  WHAT REMAINS: take a newer object from the carry, or restore an archive stamped at or before $FOUND_STAMP. Do not boot this pair."
fi

if [ "$FOUND_KIND" = transitional ]; then
  say "note: matched the TRANSITIONAL name ledger-<stamp>.jsonl, not the contract name erasure-<stamp>.tar.gz.enc. Acceptable only while the carry is being written; it carries no hash chain and no sidecar."
fi
say "PASS: the archive carries no ledger, and the carried object is at or after the archive."
say "  archive        : $ARCHIVE_STAMP"
say "  ledger object  : $FOUND_PATH ($FOUND_KIND)"
say "  object stamp   : $FOUND_STAMP"
if [ "$FOUND_EPOCH" -gt "$ARC_EPOCH" ]; then
  say "  the object is $(( (FOUND_EPOCH - ARC_EPOCH) / 60 )) minutes NEWER than the archive"
else
  say "  the object was taken at the same moment as the archive"
fi
if [ -n "$LINES" ]; then
  say "  ledger lines   : $LINES"
else
  say "  ledger lines   : unchecked (no --key given); the sidecar was verified, the contents were not"
fi
record object 0 "$FOUND_STAMP"
printf 'use=object:%s\n' "$FOUND_PATH"
exit 0
