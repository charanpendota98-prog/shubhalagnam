#!/usr/bin/env bash
# Is the newest archive on the box also the newest one off the box?
#
# The box has an hourly backup timer and NO automated uploader: nothing on it can reach Drive, so
# archives leave only when a lane with a Drive connection runs. If that lane stops, nothing on the
# box notices: the timer keeps firing, the archives keep appearing, and the only thing missing is
# the copy that survives the box. This check exists to notice that from outside the box.
#
# Wording note, because a monitor that names the wrong cause sends the next reader to the wrong
# place: a lag here is NOT a failed upload. There is no upload step to fail. The correct reading of
# a STALE verdict is "no uploader exists and nobody has run one by hand since X".
#
# It compares two timestamps and nothing else, so it can be run by hand, by a lane, or against
# fixtures in a test. Exit 0 = fresh, 1 = stale, 2 = bad input.
set -uo pipefail

usage() {
  cat >&2 <<'USAGE'
usage: mv-offbox-freshness.sh --local <ISO8601Z> --offbox <ISO8601Z> [--threshold-hours N]
                              [--now <ISO8601Z>] [--courier-last <ISO8601Z>]
                              [--local-read-at <ISO8601Z>] [--reading-max-hours N] [--self-test]
  --local           stamp of the newest archive on the box        (e.g. 2026-12-21T12:18:20Z)
  --offbox          stamp of the newest archive off the box       (e.g. 2026-12-21T06:20:02Z)
  --threshold-hours how far the copy may lag the box (default 4)
  --now             override the clock, for tests
  --courier-last    when upload activity was last recorded (any lane), to tell "stopped" from "never existed"
  --local-read-at   when --local was actually read off the box (default: now). If that reading is
                    older than --reading-max-hours the verdict is UNKNOWN, not FRESH: an old reading
                    of the box cannot prove the copy is current, because the box may have moved on.
  --reading-max-hours how old the --local reading may be before the verdict is UNKNOWN (default 1)

Every verdict names the age of the local reading in its first line, next to the lag. A stale
verdict and a stale reading are different failures and must not read alike.
USAGE
}

LOCAL=""; OFFBOX=""; THRESH=4; NOW=""; COURIER_LAST=""; LOCAL_READ_AT=""; READING_MAX=1

to_epoch() {  # ISO8601 with Z or +00:00 -> epoch seconds; empty output on failure
  date -u -d "$1" +%s 2>/dev/null
}

check() {
  local le oe ne lag
  le=$(to_epoch "$LOCAL"); oe=$(to_epoch "$OFFBOX")
  if [ -z "$le" ] || [ -z "$oe" ]; then
    echo "BAD INPUT: cannot parse --local '$LOCAL' or --offbox '$OFFBOX' as a timestamp" >&2
    return 2
  fi
  if [ -n "$NOW" ]; then ne=$(to_epoch "$NOW"); else ne=$(date -u +%s); fi
  if [ -z "$ne" ]; then echo "BAD INPUT: cannot parse --now '$NOW'" >&2; return 2; fi

  local re
  if [ -n "$LOCAL_READ_AT" ]; then re=$(to_epoch "$LOCAL_READ_AT"); else re="$ne"; fi
  if [ -z "$re" ]; then echo "BAD INPUT: cannot parse --local-read-at '$LOCAL_READ_AT' as a timestamp" >&2; return 2; fi
  if [ "$re" -gt "$ne" ]; then echo "BAD INPUT: --local-read-at '$LOCAL_READ_AT' is in the future" >&2; return 2; fi

  lag=$(( le - oe ))
  local lag_h age_h read_age_h reading
  lag_h=$(awk -v s="$lag" 'BEGIN{printf "%.2f", s/3600}')
  age_h=$(awk -v s="$(( ne - oe ))" 'BEGIN{printf "%.2f", s/3600}')
  read_age_h=$(awk -v s="$(( ne - re ))" 'BEGIN{printf "%.2f", s/3600}')
  reading=fresh
  if [ "$(( ne - re ))" -gt "$(( READING_MAX * 3600 ))" ]; then reading=stale; fi

  # Compare in whole seconds, not in the rounded hours printed above: at "%.2f" a lag of 4h00m01s
  # prints as 4.00 and a > comparison on the display value would pass it. The selftest's one-second
  # case caught exactly that.
  local verdict="FRESH"
  if [ "$lag" -gt "$(( THRESH * 3600 ))" ]; then verdict="STALE"; fi
  # A NEGATIVE lag means the newest off-box copy is NEWER than the newest archive we ever
  # read on the box. The copy then covers everything that reading knew about, so the age of
  # the reading cannot make it stale - and demoting it to UNKNOWN would understate what we
  # actually know. It is still not proof about archives written after that reading, and the
  # output says so rather than implying a closed gap.
  # ...but only while the copy is itself young enough. A negative lag is computed against a
  # FIXED old reading, so without this a copy could be three days old and still read FRESH
  # because it beat a reading from Monday. Past the threshold with no box read, the honest
  # answer is UNKNOWN: the copy is old and nobody can tell whether the box has newer archives.
  if [ "$lag" -le 0 ] && [ "$verdict" = "FRESH" ] && [ "$age_h" != "" ]; then
    if awk -v a="$age_h" -v t="$THRESH" 'BEGIN{exit !(a > t)}'; then verdict="UNKNOWN"; fi
  fi
  # A stale reading of the box cannot support a FRESH verdict: the box may hold archives newer than
  # the last one read, so "the copy is current" would be a claim about a machine nobody looked at.
  if [ "$verdict" = "FRESH" ] && [ "$reading" = stale ] && [ "$lag" -gt 0 ]; then verdict="UNKNOWN"; fi

  printf 'offbox_newest=%s local_newest=%s lag_hours=%s offbox_age_hours=%s threshold_hours=%s local_read_age_hours=%s local_reading=%s reading_max_hours=%s carry=manual verdict=%s\n' \
    "$OFFBOX" "$LOCAL" "$lag_h" "$age_h" "$THRESH" "$read_age_h" "$reading" "$READING_MAX" "$verdict"

  if [ "$verdict" = "UNKNOWN" ]; then
    echo "UNKNOWN (local reading ${read_age_h}h old, limit ${READING_MAX}h): the box was last read at $LOCAL, and the newest off-box copy is $age_h hours old (threshold ${THRESH}h), but nobody has looked at the box since, so freshness cannot be established either way. This is not a pass." >&2
    echo "  WHAT UNKNOWN MEANS: not stale and not fine - nobody has looked at the box since $LOCAL. The copy may be current or hours behind, and no reading in this output can tell you which. Treat it as an unmeasured risk, not as a pass and not as an incident with a number." >&2
    echo "  The lag shown below is the lag as of that reading, not as of now." >&2
    echo "  This is the only copy that survives losing the box. Treat it as an incident, not a metric." >&2
    return 1
  fi

  if [ "$verdict" = "FRESH" ] && [ "$lag" -eq 0 ]; then
    echo "FRESH (local reading ${read_age_h}h old): the newest off-box copy IS the newest archive read on the box ($OFFBOX). Archives written on the box after that reading would not be in it, and the copy itself is $age_h hours old." >&2
    return 0
  fi
  if [ "$verdict" = "FRESH" ] && [ "$lag" -lt 0 ]; then
    echo "FRESH (local reading ${read_age_h}h old): the newest off-box copy is NEWER than the newest archive read on the box, by $(awk -v l="$lag" 'BEGIN{printf "%.2f", -l/3600}') hours. That copy covers everything the last box reading knew about; archives written on the box after $LOCAL would not be in it, and the copy itself is $age_h hours old." >&2
    return 0
  fi

  # THE SENTENCE, on every verdict, because "the off-box copy is 1.2 hours old" reads like a
  # pipeline running slightly late and it is not one. Nothing on the box uploads: no unit, no timer,
  # no cron, no script. The copy reaches Drive only when something outside the box runs an upload.
  # A reader who takes one line away from this report should take this one.
  # A NOTE, labelled as one, and the label is the fix for a real defect: this block used to open
  # "NOT OFF-BOX, AND NOTHING ON THE BOX UPLOADS ARCHIVES", which reads as a verdict, and it printed
  # directly under verdict=FRESH with exit 0. A person reading the sentence escalated a healthy chain;
  # a person reading the exit code did not; the same check told two readers different things. The
  # verdict is the threshold and nothing else. The architecture is stated as a note, once, in words
  # that cannot be mistaken for the verdict.
  if [ "$lag" -gt 0 ]; then
    echo "  NOTE (not the verdict): nothing on this machine uploads archives - no unit, timer, cron or script - so the newest archive on the box ($LOCAL) is not off it and moves only when something outside the box runs a carry. The verdict above says one thing only: the gap is ${lag_h}h against a ${THRESH}h threshold." >&2
  else
    echo "  NOTE (not the verdict): nothing on this machine uploads archives - no unit, timer, cron or script. The newest archive IS off-box as of this reading, and it is there only because something outside the box carried it. That holds while the carry keeps running." >&2
  fi

  if [ "$verdict" = "STALE" ]; then
    echo "STALE (local reading ${read_age_h}h old, limit ${READING_MAX}h): the newest archive on the box is $lag_h hours ahead of the newest copy off it (threshold ${THRESH}h)." >&2
    if [ "$reading" = stale ]; then
      echo "  AND THE BOX READING IS ITSELF ${read_age_h}h OLD: the true lag is at least $lag_h hours and may be larger." >&2
    fi
    if [ -n "$COURIER_LAST" ]; then
      local ce since
      ce=$(to_epoch "$COURIER_LAST")
      if [ -n "$ce" ]; then
        since=$(awk -v s="$(( ne - ce ))" 'BEGIN{printf "%.2f", s/3600}')
        echo "  courier last ran ${since} hours ago ($COURIER_LAST)." >&2
        if awk -v s="$since" -v l="$lag_h" 'BEGIN{exit !(s > l)}'; then
          echo "  ATTRIBUTION: no upload activity recorded since $COURIER_LAST, which is longer than the copy has lagged - whatever was uploading has stopped." >&2
        else
          echo "  ATTRIBUTION: no automated uploader exists. The newest off-box copy predates the last recorded upload activity ($COURIER_LAST), so the gap grows by one archive per backup until an uploader exists. This is NOT a failed upload - there is no upload step to fail." >&2
        fi
      fi
    fi
    echo "  This is the only copy that survives losing the box. Treat it as an incident, not a metric." >&2
    return 1
  fi
  return 0
}

self_test() {
  local pass=0 failn=0
  st() { if [ "$2" = 1 ]; then echo "  PASS $1"; pass=$((pass+1)); else echo "  FAIL $1"; failn=$((failn+1)); fi; }

  LOCAL=2026-12-21T12:18:20Z; OFFBOX=2026-12-21T11:00:00Z; NOW=2026-12-21T12:38:30Z; THRESH=4; COURIER_LAST=""
  out=$(check 2>&1); rc=$?
  st "a one-hour lag passes" $([ $rc -eq 0 ] && echo 1 || echo 0)
  st "and says FRESH" $(echo "$out" | grep -q 'verdict=FRESH' && echo 1 || echo 0)

  # today's real gap: 06:20:02 off-box against 12:18:20 on the box
  LOCAL=2026-12-21T12:18:20Z; OFFBOX=2026-12-21T06:20:02Z; NOW=2026-12-21T12:38:30Z
  out=$(check 2>&1); rc=$?
  st "today's real 5.97-hour lag fails" $([ $rc -eq 1 ] && echo 1 || echo 0)
  st "a lagging report says in words that nothing on the box uploads" $(echo "$out" | grep -q 'nothing on this machine uploads archives' && echo 1 || echo 0)
  st "and labels that sentence as a note rather than a verdict" $(echo "$out" | grep -q 'NOTE (not the verdict)' && echo 1 || echo 0)
  st "the machine line carries carry=manual so a reader of the line alone sees it" $(echo "$out" | grep -q 'carry=manual' && echo 1 || echo 0)
  st "and says STALE with the number" $(echo "$out" | grep -q 'verdict=STALE' && echo "$out" | grep -q 'lag_hours=5.97' && echo 1 || echo 0)

  # boundary: exactly the threshold is not "past" it
  LOCAL=2026-12-21T10:00:00Z; OFFBOX=2026-12-21T06:00:00Z; NOW=2026-12-21T12:00:00Z
  out=$(check 2>&1); rc=$?
  st "exactly the threshold passes" $([ $rc -eq 0 ] && echo 1 || echo 0)

  # one second past the threshold fails
  LOCAL=2026-12-21T10:00:01Z; OFFBOX=2026-12-21T06:00:00Z
  out=$(check 2>&1); rc=$?
  st "one second past the threshold fails" $([ $rc -eq 1 ] && echo 1 || echo 0)

  # attribution: a courier that stopped a day ago
  LOCAL=2026-12-21T12:18:20Z; OFFBOX=2026-12-21T06:20:02Z; NOW=2026-12-21T12:38:30Z; COURIER_LAST=2026-12-20T12:00:00Z
  out=$(check 2>&1)
  st "a lane quiet for a day is named as stopped" $(echo "$out" | grep -q 'whatever was uploading has stopped' && echo 1 || echo 0)

  # attribution: a courier that ran after the newest copy landed
  COURIER_LAST=2026-12-21T12:20:00Z
  out=$(check 2>&1)
  st "activity that is not an upload is not called a failed upload" $(echo "$out" | grep -q 'no automated uploader exists' && ! echo "$out" | grep -q 'did not land' && echo 1 || echo 0)

  # bad input
  LOCAL="not-a-time"; OFFBOX=2026-12-21T06:20:02Z; COURIER_LAST=""; LOCAL_READ_AT=""
  out=$(check 2>&1); rc=$?
  st "an unparsable timestamp is a usage error, not a pass" $([ $rc -eq 2 ] && echo 1 || echo 0)

  # THE READING'S OWN AGE, in the first line of the verdict
  LOCAL=2026-12-21T12:18:20Z; OFFBOX=2026-12-21T11:40:00Z; NOW=2026-12-21T12:38:30Z
  LOCAL_READ_AT=2026-12-21T12:20:00Z; COURIER_LAST=""; READING_MAX=1
  out=$(check 2>&1); rc=$?
  st "a fresh reading of the box names its age in the verdict line" $([ $rc -eq 0 ] && echo "$out" | grep -q 'local_read_age_hours=0.31' && echo 1 || echo 0)

  # the case that matters: the lag looks fine but nobody has looked at the box for hours
  LOCAL_READ_AT=2026-12-21T08:00:00Z
  out=$(check 2>&1); rc=$?
  st "a stale box reading turns a would-be FRESH into UNKNOWN" $([ $rc -eq 1 ] && echo "$out" | grep -q 'verdict=UNKNOWN' && echo 1 || echo 0)
  st "and the verdict line leads with the reading age, not the lag" $(echo "$out" | grep -q '^UNKNOWN (local reading 4.64h old' && echo 1 || echo 0)
  st "and it says plainly that this is not a pass" $(echo "$out" | grep -q 'This is not a pass' && echo 1 || echo 0)
  st "and defines UNKNOWN for the reader: not stale, not fine, nobody looked" $(echo "$out" | grep -q 'WHAT UNKNOWN MEANS: not stale and not fine' && echo 1 || echo 0)

  # a real stale lag stays STALE even when the reading is old, and says the lag is a floor
  LOCAL=2026-12-21T12:18:20Z; OFFBOX=2026-12-21T06:20:02Z
  out=$(check 2>&1); rc=$?
  st "a stale lag with an old reading is still STALE" $([ $rc -eq 1 ] && echo "$out" | grep -q 'verdict=STALE' && echo 1 || echo 0)
  st "and says the true lag may be larger than the one shown" $(echo "$out" | grep -q 'may be larger' && echo 1 || echo 0)

  # THE CASE THAT HAPPENED TONIGHT: an upload lands that is newer than the last box reading.
  # The copy cannot be behind anything we measured, so the stale reading must not demote it.
  LOCAL=2026-12-22T09:24:17Z; OFFBOX=2026-12-22T15:16:21Z; NOW=2026-12-22T17:23:00Z
  LOCAL_READ_AT=2026-12-22T09:51:52Z; COURIER_LAST=""; READING_MAX=1
  out=$(check 2>&1); rc=$?
  st "an off-box copy newer than the last box reading is FRESH, not UNKNOWN" $([ $rc -eq 0 ] && echo "$out" | grep -q 'verdict=FRESH' && echo 1 || echo 0)
  st "and says the copy is ahead of the reading, and by how much" $(echo "$out" | grep -q 'NEWER than the newest archive read on the box' && echo 1 || echo 0)
  st "and still names the copy's own age, which is the floor" $(echo "$out" | grep -q 'the copy itself is' && echo 1 || echo 0)

  # the exact match: the off-box copy IS the newest archive read on the box
  LOCAL=2026-12-22T20:17:18Z; OFFBOX=2026-12-22T20:17:18Z; NOW=2026-12-22T21:24:00Z
  LOCAL_READ_AT=2026-12-22T21:08:00Z
  out=$(check 2>&1); rc=$?
  st "an identical off-box copy is FRESH" $([ $rc -eq 0 ] && echo "$out" | grep -q 'verdict=FRESH' && echo 1 || echo 0)
  st "and says it IS the newest archive rather than being newer by minus zero hours" $(echo "$out" | grep -q 'IS the newest archive read on the box' && ! echo "$out" | grep -q 'NEWER than the newest archive read on the box, by -0.00' && echo 1 || echo 0)

  # the copy is newer than the reading BUT itself old: that must not read as FRESH
  LOCAL=2026-12-22T09:24:17Z; OFFBOX=2026-12-22T15:16:21Z; NOW=2026-12-23T04:00:00Z
  LOCAL_READ_AT=2026-12-22T09:51:52Z
  out=$(check 2>&1); rc=$?
  st "an off-box copy that is old is UNKNOWN even when it beats the reading" $([ $rc -eq 1 ] && echo "$out" | grep -q 'verdict=UNKNOWN' && echo 1 || echo 0)

  # but a SMALL positive lag with a stale reading is still UNKNOWN - the demotion still works
  LOCAL=2026-12-22T10:00:00Z; OFFBOX=2026-12-22T09:00:00Z
  out=$(check 2>&1); rc=$?
  st "a positive lag with a stale reading is still UNKNOWN" $([ $rc -eq 1 ] && echo "$out" | grep -q 'verdict=UNKNOWN' && echo 1 || echo 0)
  # and a large one is STALE, because a fact outranks an absence
  OFFBOX=2026-12-21T12:18:20Z
  out=$(check 2>&1); rc=$?
  st "a large positive lag with a stale reading is STALE, not UNKNOWN" $([ $rc -eq 1 ] && echo "$out" | grep -q 'verdict=STALE' && echo 1 || echo 0)
  LOCAL_READ_AT=""

  # bad reading timestamp
  LOCAL=2026-12-21T12:18:20Z; LOCAL_READ_AT="yesterday-ish"
  out=$(check 2>&1); rc=$?
  st "an unparsable reading time is a usage error" $([ $rc -eq 2 ] && echo 1 || echo 0)

  # a reading timestamp from the future is refused rather than trusted
  NOW=2026-12-22T00:00:00Z; LOCAL=2026-12-21T23:00:00Z; OFFBOX=2026-12-21T22:00:00Z
  LOCAL_READ_AT=2026-12-22T06:00:00Z
  out=$(check 2>&1); rc=$?
  st "a reading time in the future is refused" $([ $rc -eq 2 ] && echo 1 || echo 0)
  LOCAL_READ_AT=""

  echo "self-test: $pass passed, $failn failed"
  [ "$failn" -eq 0 ]
}

[ $# -eq 0 ] && { usage; exit 2; }
while [ $# -gt 0 ]; do
  case "$1" in
    --local) LOCAL="$2"; shift 2 ;;
    --offbox) OFFBOX="$2"; shift 2 ;;
    --threshold-hours) THRESH="$2"; shift 2 ;;
    --now) NOW="$2"; shift 2 ;;
    --courier-last) COURIER_LAST="$2"; shift 2 ;;
    --local-read-at) LOCAL_READ_AT="$2"; shift 2 ;;
    --reading-max-hours) READING_MAX="$2"; shift 2 ;;
    --self-test) self_test; exit $? ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown argument: $1" >&2; usage; exit 2 ;;
  esac
done
[ -n "$LOCAL" ] && [ -n "$OFFBOX" ] || { usage; exit 2; }
check
exit $?
