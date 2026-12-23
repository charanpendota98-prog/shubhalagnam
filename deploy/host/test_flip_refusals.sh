#!/usr/bin/env bash
# Proves the three refusal paths of mv-flip.sh put the old backend back.
#
# It sources the SAME mv-flip-refusals.sh that mv-flip.sh sources - one implementation, two
# callers. A fake pm2 and a fake curl sit first on the PATH, so nothing here can reach a daemon,
# a port, Caddy or the live site.
set -u
LIB="${LIB_UNDER_TEST:-$(dirname "$0")/mv-flip-refusals.sh}"
FAKEBIN="$(dirname "$0")/fakebin"
say(){ echo "[test] $*"; }
FAILS=0
check(){ # check <name> <condition-result> <detail>
  if [ "$2" -eq 0 ]; then echo "  PASS $1"; else echo "  FAIL $1 :: $3"; FAILS=$((FAILS+1)); fi
}

run_case(){ # run_case <label> <function> <extra-arg> <expect-detail-substring>
  local label="$1" fn="$2" arg="$3" expect="$4"
  local d; d=$(mktemp -d "${TMPDIR:-/tmp}/flip-refusal-$label.XXXXXX"); mkdir -p "$d/pm2"
  local OB_PORT="${OB_PORT_UNDER_TEST:-18029}"; export OB_PORT
  : > "$d/log"; : > "$d/viol"; : > "$d/saves"; echo 0 > "$d/hits"
  echo "=== $label ==="
  (
    export PATH="$FAKEBIN:$PATH"
    export PM2_HOME="$d/pm2" FAKE_LOG="$d/log" FAKE_VIOL="$d/viol" FAKE_SAVES="$d/saves" FAKE_HITS="$d/hits"
    PM2="$FAKEBIN/pm2"
    NF_APP="rehearsal-front"; NB_APP="rehearsal-back"; RB_ECO="$d/rb.eco"; OB_PORT="${OB_PORT_UNDER_TEST:-18029}"
    OUT="$d/result.json"; STORE_PATH_USED="reload"; OLD_RESTORED="not attempted"
    # the state a flip is in at the moment a gate refuses: the old backend has already been stopped
    echo "stopped" > "$d/old-backend.state"
    # shellcheck source=/dev/null
    result(){ printf '{"outcome":"%s","detail":"%s","buildId_seen":"%s","finished_utc":"%s","store_path":"%s"}\n' "$1" "$2" "$3" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$STORE_PATH_USED" > "$OUT"; }
    . "$LIB"
    "$fn" "d4b71a158959c9e1415bd152767461b06e39f56e" "$arg"
    echo "UNREACHABLE: the refusal returned instead of exiting" >&2
    exit 0
  ) >"$d/out" 2>&1
  local rc=$?
  check "$label exits non-zero" $([ "$rc" -ne 0 ] && echo 0 || echo 1) "exit=$rc"
  check "$label did not fall through" $(grep -q UNREACHABLE "$d/out" && echo 1 || echo 0) "fell through"
  check "$label: no pm2 call reached a real daemon" $([ -s "$d/viol" ] && echo 1 || echo 0) "$(cat "$d/viol")"
  check "$label: the failing new colour was deleted" $(grep -q "pm2 delete rehearsal-front" "$d/log" && echo 0 || echo 1) "no delete front"
  check "$label: the failing new backend was deleted" $(grep -q "pm2 delete rehearsal-back" "$d/log" && echo 0 || echo 1) "no delete back"
  check "$label: the old backend was started from its eco" $(grep -q "pm2 start $d/rb.eco" "$d/log" && echo 0 || echo 1) "no start"
  check "$label: the old backend was polled on its own port" $(grep -q "curl .*:${OB_PORT}/api/health" "$d/log" && echo 0 || echo 1) "no health poll"
  check "$label: the old backend answers again" $(grep -q "the old backend answers on ${OB_PORT} again" "$d/out" && echo 0 || echo 1) "not answering"
  check "$label: pm2 save ran inside the scratch daemon only" $([ -s "$d/saves" ] && echo 0 || echo 1) "no save"
  check "$label: the detail string carries the restore outcome" $(grep -q "old backend restarted from its eco and answering on $OB_PORT" "$d/result.json" 2>/dev/null && echo 0 || echo 1) "$(cat "$d/result.json" 2>/dev/null)"
  check "$label: the detail string names the refusal" $(grep -q "$expect" "$d/result.json" 2>/dev/null && echo 0 || echo 1) "$(cat "$d/result.json" 2>/dev/null)"
  check "$label: the result says Caddy was untouched" $(grep -q "Caddy untouched" "$d/result.json" 2>/dev/null && echo 0 || echo 1) "no Caddy untouched"
  echo "  detail: $(cat "$d/result.json" 2>/dev/null)"
}

run_case tree-integrity  refuse_tree_integrity      ""                       "does not match the MANIFEST.sha256"
run_case page-gate-red   refuse_page_gate_red       ""                       "empty-state bake"
run_case page-gate-none  refuse_page_gate_no_next   "/nonexistent-tree"      "could not read the new build route table"

echo
if [ "$FAILS" -eq 0 ]; then echo "ALL CHECKS PASSED"; exit 0; else echo "FAILURES: $FAILS"; exit 1; fi
