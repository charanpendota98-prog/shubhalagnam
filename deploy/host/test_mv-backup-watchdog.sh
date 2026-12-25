#!/usr/bin/env bash
# Fixture tests for mv-backup-watchdog.sh.
#
# RED FIRST, THEN GREEN, AND AGAINST THE BYTES THAT ARE ACTUALLY INSTALLED: OLD is
# mv-backup-watchdog.installed-ce7b8ef5.sh, extracted from data-20261225T041514Z.tar.gz.enc (the box's
# own archive of its host/bin) and hashed ce7b8ef591015153a23d83934dacc24551ee7111cad7115dff63cf52bf08cf6b,
# 220 lines. It is not a candidate that was never installed; a rollback to one of those is not a
# rollback.
#
# Carry log format, and the one the carrier is asked to write:
#   # epoch <utc> <archive-name>     header, written once, never rewritten; the comparison starts here
#   <utc> <archive-name>             one line per carried archive, appended, never rewritten
set -u
KIT=$(cd "$(dirname "$0")" && pwd)
OLD="${OLD:-$KIT/mv-backup-watchdog.installed-ce7b8ef5.sh}"
NEW="${NEW:-$KIT/mv-backup-watchdog.sh}"
NOW=$(date -u +%s)
FAILS=0
CHECKS=0
T=$(mktemp -d /tmp/wd-test-XXXXXX)

iso() { date -u -d "@$1" +%Y-%m-%dT%H:%M:%SZ; }
name_of() { date -u -d "@$1" +%Y%m%dT%H%M%SZ; }

mk_archive() { # mk_archive <dir> <epoch> -> echoes the file name
  local d="$1" ep="$2" n="data-$(name_of "$2").tar.gz.enc"
  mkdir -p "$d"
  head -c 1200000 /dev/zero > "$d/$n"
  ( cd "$d" && sha256sum "$n" > "$n.sha256" )
  touch -d "@$ep" "$d/$n" "$d/$n.sha256"
  echo "$n"
}

stamp() { printf '{"archive":"%s","uploaded_utc":"%s","sha256":"x"}\n' "$2" "$(iso "$3")" > "$1/.last-offbox-upload.json"; }
logheader() { printf '# epoch %s %s\n' "$(iso "$2")" "$1"; }   # $1 = archive the epoch is measured from
logline() { printf '%s %s\n' "$(iso "$2")" "$1"; }

run() { # run <script> <fixture> [env...]
  local s="$1" f="$2"; shift 2
  env DEST="$f" HEALTH="$f/backup-health.json" CARRY_STAMP="$f/.last-offbox-upload.json" \
      CARRY_LOG="$f/.offbox-carry.log" STATE="$f/.backup-watchdog-state.json" ALERTS_DIR="$f/alerts" "$@" \
      bash "$s" > "$T/out" 2>&1
  echo $?
}
t() { CHECKS=$((CHECKS+1)); if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1 (expected $2, got $3)"; FAILS=$((FAILS+1)); fi; }
t_contains() {
  CHECKS=$((CHECKS+1))
  if grep -qF -- "$2" "$T/out"; then echo "PASS $1"; else echo "FAIL $1 (missing: $2)"; sed -n '1,4p' "$T/out"; FAILS=$((FAILS+1)); fi
}
jqok() {
  CHECKS=$((CHECKS+1))
  if jq -e "$2" "$1" >/dev/null 2>&1; then echo "PASS $3"; else echo "FAIL $3"; jq -c '.offbox,.carrier,.catchup_agreement' "$1" 2>/dev/null; FAILS=$((FAILS+1)); fi
}

echo "== A. the incident, replayed: the carrier carried 021538 while 031947 and 041514 were newer"
# Real numbers: stamp written 02:16 naming the 02:15 archive; at 04:30 the newest archive was 041514,
# 15 minutes old, two archives behind it, stamp 134 minutes old - inside the old 150-minute limit,
# which is exactly why the old check said nothing.
f="$T/a"; mkdir -p "$f"
a1=$(mk_archive "$f" $((NOW-15*60)))
a2=$(mk_archive "$f" $((NOW-71*60)))
a3=$(mk_archive "$f" $((NOW-140*60)))
stamp "$f" "$a3" $((NOW-134*60))
t "A the installed script stays silent on the incident" "0" "$(run "$OLD" "$f")"
t "A the new script fails the incident" "1" "$(run "$NEW" "$f")"
t_contains "A the alarm names the oldest archive left behind" "$a2 exists only on the box"
t_contains "A the alarm says how many are behind" "2 archive(s) behind"
jqok "$f/backup-health.json" '.status=="carry_late" and .offbox.backlog_count==2 and .offbox.backlog_oldest=="'"$a2"'" and .offbox.carried_set_epoch=="none"' "A health names status, count, the archive, and that there is no epoch under stamp_only"

echo "== B. the carry threshold boundary"
f="$T/b1"; mkdir -p "$f"; b=$(mk_archive "$f" $((NOW-10*60))); stamp "$f" "$b" $((NOW-89*60))
t "B 89 minutes since the last carry is inside the limit" "0" "$(run "$NEW" "$f")"
f="$T/b2"; mkdir -p "$f"; b=$(mk_archive "$f" $((NOW-10*60))); stamp "$f" "$b" $((NOW-90*60))
t "B exactly 90 minutes passes (the limit is exclusive)" "0" "$(run "$NEW" "$f")"
f="$T/b3"; mkdir -p "$f"; b=$(mk_archive "$f" $((NOW-100*60))); stamp "$f" "$b" $((NOW-91*60))
t "B 91 minutes fires" "1" "$(run "$NEW" "$f")"
t_contains "B the late alarm names the archive at risk" "the newest archive here is $b"

echo "== C. the case no age threshold can see: a fresh stamp and an old archive left behind"
f="$T/c"; mkdir -p "$f"
c_skip=$(mk_archive "$f" $((NOW-200*60)))
c_new=$(mk_archive "$f" $((NOW-10*60)))
c_old=$(mk_archive "$f" $((NOW-310*60)))
{ logheader "$c_old" $((NOW-300*60)); logline "$c_new" $((NOW-5*60)); } > "$f/.offbox-carry.log"
stamp "$f" "$c_new" $((NOW-5*60))
t "C the installed script is green with a fresh stamp" "0" "$(run "$OLD" "$f")"
t "C the new script catches the skipped archive" "1" "$(run "$NEW" "$f")"
jqok "$f/backup-health.json" '.status=="carry_backlog" and .offbox.carried_set_source=="log" and .offbox.backlog_count==1 and .offbox.carried_set_epoch_source=="log_header" and .offbox.below_epoch_not_compared==1 and .offbox.archives_compared==2' "C health names the reading, the epoch, what was compared and what fell before it"

echo "== D. the backlog limit boundary, with a fresh stamp"
for pair in "120 0" "121 1"; do
  set -- $pair; age=$1; want=$2
  f="$T/d$age"; mkdir -p "$f"
  d_skip=$(mk_archive "$f" $((NOW-age*60)))
  d_new=$(mk_archive "$f" $((NOW-5*60)))
  { logheader "$d_new" $((NOW-400*60)); logline "$d_new" $((NOW-5*60)); } > "$f/.offbox-carry.log"
  stamp "$f" "$d_new" $((NOW-5*60))
  t "D an archive $age minutes behind gives exit $want" "$want" "$(run "$NEW" "$f")"
done

echo "== E. catch-up is reported, not hidden, and only once"
f="$T/e"; mkdir -p "$f"
e1=$(mk_archive "$f" $((NOW-100*60))); e2=$(mk_archive "$f" $((NOW-130*60))); e3=$(mk_archive "$f" $((NOW-160*60)))
{ logheader "$e3" $((NOW-170*60)); logline "$e3" $((NOW-160*60)); } > "$f/.offbox-carry.log"
stamp "$f" "$e3" $((NOW-160*60))
t "E the backlog run fails first" "1" "$(run "$NEW" "$f")"
{ logline "$e2" "$NOW"; logline "$e1" "$NOW"; } >> "$f/.offbox-carry.log"
stamp "$f" "$e1" "$NOW"
t "E the catching-up run passes" "0" "$(run "$NEW" "$f")"
t_contains "E it says how many were carried in one pass" "caught up: 2 archive(s)"
t_contains "E it says how old the oldest was when flagged" "was 130 minutes old"
jqok "$f/backup-health.json" '.catchup_archives==2 and (.catchup|test("caught up"))' "E health carries the catch-up"
run "$NEW" "$f" >/dev/null
CHECKS=$((CHECKS+1))
if grep -qF "caught up" "$T/out"; then echo "FAIL E catch-up repeated on a quiet run"; FAILS=$((FAILS+1)); else echo "PASS E catch-up is said once"; fi

echo "== F. a stamp that names nothing usable, and no log"
f="$T/f"; mkdir -p "$f"; mk_archive "$f" $((NOW-10*60)) >/dev/null
t "F no stamp is still a failure" "1" "$(run "$NEW" "$f")"
t_contains "F and it says no upload has ever been recorded" "no carry stamp at"
jqok "$f/backup-health.json" '(.offbox.backlog_scope|test("^not_run")) and .offbox.backlog_count==0' "F with no stamp the backlog fields say not_run, not a clean zero"

echo "== G. the archive-age limit: was 405 minutes, now 150"
f="$T/g"; mkdir -p "$f"; g=$(mk_archive "$f" $((NOW-160*60))); stamp "$f" "$g" $((NOW-5*60))
t "G the installed script tolerates an archive 160 minutes old" "0" "$(run "$OLD" "$f")"
t "G the new script calls it stale" "1" "$(run "$NEW" "$f")"
t_contains "G and says the age and the limit" "limit 150"

echo "== H. it still writes a health file when it dies"
d="$T/crashcopy"; mkdir -p "$d"; cp "$NEW" "$d/wd.sh"
sed -i 's|^mkdir -p "$(dirname "$HEALTH")"$|false; mkdir -p "$(dirname "$HEALTH")"|' "$d/wd.sh"
f="$T/h"; mkdir -p "$f"; h=$(mk_archive "$f" $((NOW-10*60))); stamp "$f" "$h" $((NOW-5*60))
t "H the crashed copy exits non-zero" "1" "$(run "$d/wd.sh" "$f")"
jqok "$f/backup-health.json" '.status=="crashed" and (.reason|test("line [0-9]+"))' "H the crash is recorded with its line"

echo "== I. the pass line a reader sees carries the listing comparison too"
f="$T/i"; mkdir -p "$f"; i=$(mk_archive "$f" $((NOW-10*60))); stamp "$f" "$i" $((NOW-5*60))
run "$NEW" "$f" >/dev/null
t_contains "I the pass line states how many are behind, out of how many compared, and which reading it used" "0 archive(s) behind of 1 compared (carried_set_source=stamp_only)"
t_contains "I and it still reports the alert record the installed copy reported" "alerts 0 unread"

echo "== J. the two records of one repair: the check's catch-up against the carrier's own log"
mk_flagged() {
  local f="$T/$1"; mkdir -p "$f"
  local j1 j2 j3
  j1=$(mk_archive "$f" $((NOW-100*60)))
  j2=$(mk_archive "$f" $((NOW-130*60)))
  j3=$(mk_archive "$f" $((NOW-160*60)))
  { logheader "$j3" $((NOW-170*60)); logline "$j3" $((NOW-160*60)); } > "$f/.offbox-carry.log"
  stamp "$f" "$j3" $((NOW-160*60))
  run "$NEW" "$f" >/dev/null
  echo "$f $j1 $j2"
}

read -r f j1 j2 <<<"$(mk_flagged j)"
{ logline "$j2" "$NOW"; logline "$j1" "$NOW"; } >> "$f/.offbox-carry.log"
stamp "$f" "$j1" "$NOW"
t "J the catching-up run passes" "0" "$(run "$NEW" "$f")"
t_contains "J it says the two records agree" "CATCH-UP RECORDS: yes"
jqok "$f/backup-health.json" '.catchup_agreement|test("^yes")' "J health records the agreement"
jqok "$f/backup-health.json" '.offbox.carrier.last_pass_count==2 and .offbox.carrier.has_timestamps==true and .offbox.carrier.stamp_matches_log=="yes"' "J health names the pass, its count and that the stamp matches the log"

read -r f j1 j2 <<<"$(mk_flagged k)"
{ logline "$j2" "$NOW"; logline "$j1" "$NOW"; logline "data-20261201T000000Z.tar.gz.enc" "$NOW"; } >> "$f/.offbox-carry.log"
stamp "$f" "$j1" "$NOW"
t "K a disagreement still passes the backlog check" "0" "$(run "$NEW" "$f")"
t_contains "K a disagreement is stated as a disagreement" "CATCH-UP RECORDS: no:"
jqok "$f/backup-health.json" '.catchup_agreement|test("^no:")' "K health carries the disagreement"

echo "== L. a carry log with no header and no timestamps"
f="$T/l"; mkdir -p "$f"
l_skip=$(mk_archive "$f" $((NOW-200*60)))
l_new=$(mk_archive "$f" $((NOW-5*60)))
l_old=$(mk_archive "$f" $((NOW-400*60)))
printf '%s\n' "$l_old" > "$f/.offbox-carry.log"
touch -d "@$((NOW-380*60))" "$f/.offbox-carry.log"
stamp "$f" "$l_new" $((NOW-5*60))
t "L the skip is still caught with a bare-name log" "1" "$(run "$NEW" "$f")"
jqok "$f/backup-health.json" '.offbox.carried_set_epoch_source|test("log_mtime")' "L health says the epoch came from the log file"
printf '%s\n%s\n' "$l_skip" "$l_new" >> "$f/.offbox-carry.log"
stamp "$f" "$l_new" "$NOW"
t "L the catching-up run passes" "0" "$(run "$NEW" "$f")"
t_contains "L without timestamps the agreement is unknown, not invented" "CATCH-UP RECORDS: unknown: the carry log has no timestamps"

echo "== M. the stamp and the carrier's log name different archives"
f="$T/m"; mkdir -p "$f"; m=$(mk_archive "$f" $((NOW-10*60))); stamp "$f" "$m" $((NOW-5*60))
{ logheader "$m" $((NOW-5*60)); logline "data-20200101T000000Z.tar.gz.enc" $((NOW-5*60)); } > "$f/.offbox-carry.log"
run "$NEW" "$f" >/dev/null
jqok "$f/backup-health.json" '.offbox.carrier.stamp_matches_log|test("^no \\(")' "M a stamp the log does not corroborate is reported"

echo "== N. the epoch rule itself: an archive older than the header is UNKNOWN, not a finding"
f="$T/n"; mkdir -p "$f"
n_ancient=$(mk_archive "$f" $((NOW-3000*60)))   # 50 hours old, long carried, not in the log
n_first=$(mk_archive "$f" $((NOW-2950*60)))      # the archive the header is measured from
n_new=$(mk_archive "$f" $((NOW-10*60)))
{ logheader "$n_first" $((NOW-2900*60)); logline "$n_first" $((NOW-2950*60)); logline "$n_new" $((NOW-5*60)); } > "$f/.offbox-carry.log"
stamp "$f" "$n_new" $((NOW-5*60))
t "N an archive older than the epoch does not fire the alarm" "0" "$(run "$NEW" "$f")"
jqok "$f/backup-health.json" '.offbox.below_epoch_not_compared==2 and .offbox.backlog_count==0 and .offbox.carried_set_epoch!="none" and (.offbox.backlog_scope|test("^log:.*; 2 older archive"))' "N health states the epoch, what it did not compare, and the scope of the comparison"

rm -rf "$T"
echo
echo "$CHECKS checks"
if [ "$FAILS" -eq 0 ]; then echo "ALL PASSED"; exit 0; else echo "FAILED: $FAILS"; exit 1; fi
