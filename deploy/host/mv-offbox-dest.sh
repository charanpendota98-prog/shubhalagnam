#!/usr/bin/env bash
# mv-offbox-dest.sh - the ONLY thing on the box that holds an off-box credential.
#
# It implements the two-verb contract mv-offbox-carry.py calls, and nothing else:
#
#   mv-offbox-dest.sh put  <local-file> <remote-name>   upload one object, print its id
#   mv-offbox-dest.sh get  <remote-name> <expected-bytes>  confirm it is there, that size
#
# IT REFUSES RATHER THAN GUESSES. No credential file, no folder id, no rclone, an
# upload that did not land - each exits non-zero with the failing check named, and
# none of them retries. The carrier above it treats any non-zero as "this pass
# carried nothing" and writes no stamp, so a broken destination cannot look like a
# completed carry.
#
# WHAT IT CAN REACH: one Google Drive folder, by id, through a service-account key
# that has been shared into that folder and nothing else. It cannot list the rest
# of the drive, cannot read anything back out except the metadata of the two
# objects it just wrote, and cannot delete: there is no delete verb here and the
# wrapper is not given one.
#
# NOT INSTALLED. This file is a proposal until Cherry approves the destination and
# the standing upload; see deploy/oci/MV-OFFBOX-CARRY-INSTALL.md.
set -u

RCLONE="${MV_OFFBOX_RCLONE:-/home/ubuntu/bin/rclone}"
SA_FILE="${MV_OFFBOX_SA_FILE:-/etc/manavivaha/offbox-sa.json}"
FOLDER_ID="${MV_OFFBOX_FOLDER_ID:-}"
REMOTE="${MV_OFFBOX_REMOTE:-offbox}"

refuse() { printf 'REFUSED: %s\n' "$1" >&2; exit 2; }

[ -x "$RCLONE" ] || refuse "no rclone at $RCLONE"
[ -r "$SA_FILE" ] || refuse "no service-account key at $SA_FILE (this is the credential the grant would install)"
[ -n "$FOLDER_ID" ] || refuse "no destination folder id (MV_OFFBOX_FOLDER_ID is unset)"

verb="${1:-}"; shift || true
case "$verb" in
  put)
    local_file="${1:-}"; name="${2:-}"
    [ -f "$local_file" ] || refuse "no such file to upload: $local_file"
    [ -n "$name" ] || refuse "no remote name given"
    "$RCLONE" copyto \
      --drive-service-account-file "$SA_FILE" \
      --drive-root-folder-id "$FOLDER_ID" \
      -- "$local_file" "$REMOTE:$name" >/dev/null || { printf 'FAILED: upload of %s exited non-zero\n' "$name" >&2; exit 1; }
    # the id, so the stamp can name the object rather than just its filename
    "$RCLONE" lsjson --stat \
      --drive-service-account-file "$SA_FILE" \
      --drive-root-folder-id "$FOLDER_ID" \
      -- "$REMOTE:$name" 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin).get("ID",""))' || true
    ;;
  get)
    name="${1:-}"; want="${2:-}"
    [ -n "$name" ] || refuse "no remote name given"
    [ -n "$want" ] || refuse "no expected size given"
    have="$("$RCLONE" lsjson --stat \
      --drive-service-account-file "$SA_FILE" \
      --drive-root-folder-id "$FOLDER_ID" \
      -- "$REMOTE:$name" 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin).get("Size",""))' 2>/dev/null)"
    [ "$have" = "$want" ] || { printf 'FAILED: %s is %s bytes at the destination, expected %s\n' "$name" "${have:-absent}" "$want" >&2; exit 1; }
    ;;
  *)
    refuse "unknown verb '${verb}' - this wrapper does put and get, nothing else"
    ;;
esac
