#!/usr/bin/env bash
# mv-flip-refusals.sh - the refusal half of a blue/green flip, in one place.
#
# WHY THIS FILE EXISTS: a red gate used to stop the old backend and then exit without putting it
# back, so a safety check caused a public 502 until somebody started it by hand. The fix is
# restore_old_backend, and until this file existed the only way to prove it was to run a real flip
# and hope. Now mv-flip.sh calls these functions and a test can call the SAME functions with a fake
# pm2 and a fake curl on the PATH. One implementation, two callers - a test of a copy proves nothing.
#
# The caller (mv-flip.sh) provides: say(), result(), $PM2, $NF_APP, $NB_APP, $RB_ECO, $OB_PORT,
# $OUT, $STORE_PATH_USED. Nothing here touches Caddy, by construction: every refusal returns before
# the script's first write to /etc/caddy/Caddyfile.

restore_old_backend(){
  local nb_pid i code
  nb_pid=$($PM2 pid "$NB_APP" 2>/dev/null | tail -1)
  say "stopping the failing new colour FIRST, and waiting for its flush, before the old backend starts"
  $PM2 delete "$NF_APP" >/dev/null 2>&1
  $PM2 delete "$NB_APP" >/dev/null 2>&1
  for i in $(seq 1 15); do
    [ -z "${nb_pid:-}" ] && break
    sudo kill -0 "$nb_pid" 2>/dev/null || break
    sleep 1
  done
  say "starting the old backend from $RB_ECO"
  if ! $PM2 start "$RB_ECO" >/dev/null 2>&1; then
    say "WARN could not start the old backend from its eco - THE SITE IS DOWN AND CADDY WAS NEVER MOVED; manual: $PM2 start $RB_ECO"
    OLD_RESTORED="the old backend COULD NOT be started from its eco, so the site is down and Caddy was never moved"
    return 1
  fi
  for i in $(seq 1 30); do
    code=$(curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:${OB_PORT}/api/health" 2>/dev/null || echo 000)
    case "$code" in 200)
      say "the old backend answers on $OB_PORT again after ${i}s"
      # Persist it. An eco start registers the app under a NEW pm2 id, and this path never ran
      # pm2 save, so without this the recovered backend exists only in the running daemon: if pm2
      # itself restarts, the site goes down again with nothing left to start it.
      if $PM2 save >/dev/null 2>&1; then
        say "pm2 save: the recovered backend is in the dump"
      else
        say "WARN pm2 save FAILED - the recovered backend lives only in the running daemon and would be lost if pm2 restarts"
      fi
      OLD_RESTORED="old backend restarted from its eco and answering on $OB_PORT, and pm2 saved it"
      return 0 ;; esac
    sleep 1
  done
  say "WARN the old backend was started but did not answer on $OB_PORT within 30s - THE SITE IS DOWN AND CADDY WAS NEVER MOVED"
  OLD_RESTORED="the old backend was started but did not answer on $OB_PORT within 30s, so the site is down and Caddy was never moved"
  return 1
}

# ── the three refusals ────────────────────────────────────────────────────────────────────────
# Each one is the block that used to leave the old backend down. Same order every time: say what
# failed, record that a restore is being attempted, restore, then write the outcome into the detail
# string so a reader of the result file sees what happened without reading this file.

refuse_tree_integrity(){ # $1 = buildId seen
  local seen="${1:-}"
  say "tree integrity: the new front tree does not match its MANIFEST.sha256 -> NOT moving Caddy, putting the old backend back"
  OLD_RESTORED="not attempted"
  restore_old_backend
  result "did_not_flip" "the new front tree does not match the MANIFEST.sha256 its tarball carried; Caddy untouched; ${OLD_RESTORED}" "$seen"
  exit 1
}

refuse_page_gate_no_next(){ # $1 = buildId seen, $2 = the tree it could not read
  local seen="${1:-}" tree="${2:-unknown}"
  say "postflip page gate: no readable .next under ${tree} -> NOT moving Caddy, putting the old backend back"
  OLD_RESTORED="not attempted"
  restore_old_backend
  result "did_not_flip" "postflip page gate could not read the new build route table; Caddy untouched; ${OLD_RESTORED}" "$seen"
  exit 1
}

refuse_page_gate_red(){ # $1 = buildId seen
  local seen="${1:-}"
  say "postflip page gate: at least one prerendered route served an empty state -> NOT moving Caddy, putting the old backend back"
  OLD_RESTORED="not attempted"
  restore_old_backend
  result "did_not_flip" "postflip page gate found an empty-state bake on the new colour; Caddy untouched; ${OLD_RESTORED}" "$seen"
  exit 1
}

# ── THE PRE-STOP REFUSALS ───────────────────────────────────────────────────────────────────────
# THE OLD COLOUR WAS NEVER STOPPED, so there is nothing to restore. The three refusals above all
# call restore_old_backend, which is right AFTER the stop: it deletes the new colour and starts the
# old backend from its eco. Run that before the stop and it starts a second old backend against a
# port that already has one - a worse failure than the one the reorder prevents. Hence a separate
# path rather than a flag: one function that guesses which state it is in would be wrong in the one
# case that matters, and the log has to be able to say which happened.
#
# THE ASSERTION IS THE POINT. It is not enough to delete the new colour and claim the old colour is
# fine; a delete that took the wrong pm2 app down would be discovered by a visitor. So this reads the
# old backend's own port and prints what it found, and the store is untouched here because the old
# backend's flush has not happened yet - it has not even been asked to stop.
restore_not_needed(){
  local code
  $PM2 delete "$NF_APP" >/dev/null 2>&1
  $PM2 delete "$NB_APP" >/dev/null 2>&1
  code=$(curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:${OB_PORT}/api/health" 2>/dev/null || echo 000)
  if [ "$code" = "200" ]; then
    OLD_RESTORED="the old backend was never stopped and still answers 200 on $OB_PORT; the store was not written"
  else
    OLD_RESTORED="WARN the old backend was never stopped but answers $code on $OB_PORT; the store was not written"
  fi
  say "pre-stop abort: $OLD_RESTORED"
}

refuse_tree_integrity_prestop(){ # $1 = buildId seen
  local seen="${1:-}"
  say "tree integrity: the new front tree does not match its MANIFEST.sha256 -> ABORTING BEFORE the old backend is stopped, so the old colour is still fully serving"
  OLD_RESTORED="not attempted"
  restore_not_needed
  result "did_not_flip" "the new front tree does not match the MANIFEST.sha256 its tarball carried; aborted BEFORE the old backend was stopped, Caddy untouched; ${OLD_RESTORED}" "$seen"
  exit 1
}

refuse_page_gate_no_next_prestop(){ # $1 = buildId seen, $2 = the tree it could not read
  local seen="${1:-}" tree="${2:-unknown}"
  say "postflip page gate: no readable .next under ${tree} -> ABORTING BEFORE the old backend is stopped, so the old colour is still fully serving"
  OLD_RESTORED="not attempted"
  restore_not_needed
  result "did_not_flip" "postflip page gate could not read the new build route table; aborted BEFORE the old backend was stopped, Caddy untouched; ${OLD_RESTORED}" "$seen"
  exit 1
}

refuse_page_gate_red_prestop(){ # $1 = buildId seen
  local seen="${1:-}"
  say "postflip page gate: at least one prerendered route served an empty state -> ABORTING BEFORE the old backend is stopped, so the old colour is still fully serving"
  OLD_RESTORED="not attempted"
  restore_not_needed
  result "did_not_flip" "postflip page gate found an empty-state bake on the new colour; aborted BEFORE the old backend was stopped, Caddy untouched; ${OLD_RESTORED}" "$seen"
  exit 1
}

refuse_route_capture_prestop(){ # $1 = buildId seen
  local seen="${1:-}"
  say "route capture: the OLD colour's visible text could not be captured -> ABORTING BEFORE anything is stopped, so the old colour is still fully serving and Caddy is untouched"
  OLD_RESTORED="not attempted"
  restore_not_needed
  result "did_not_flip" "the route capture against the old colour failed, so a comparison would have had nothing to compare against; aborted BEFORE anything was stopped, Caddy untouched; ${OLD_RESTORED}" "$seen"
  exit 1
}

refuse_route_compare_prestop(){ # $1 = buildId seen
  local seen="${1:-}"
  say "route comparison: an undeclared visible-text change, or a price page that no longer renders prices -> ABORTING BEFORE the old backend is stopped, so the old colour is still fully serving"
  OLD_RESTORED="not attempted"
  restore_not_needed
  result "did_not_flip" "route comparison found an undeclared visible-text change or a price page without prices on the new colour; aborted BEFORE the old backend was stopped, Caddy untouched; ${OLD_RESTORED}" "$seen"
  exit 1
}
