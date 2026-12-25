#!/usr/bin/env bash
# test-mv-eco.sh - exercise mv-eco.py in a temporary deploy root.
#
# WHY THIS EXISTS
# mv-eco.py writes the two pm2 ecosystem files a blue/green colour is started from, and it is
# the one script a rebuilt box cannot flip without: the flip starts the new colour from these
# files, and the port guard reads the port out of them. It lived only on the box. This test is
# what makes it safe to have in the repository: it proves the refusals refuse, proves the happy
# path writes what it claims, and proves the read-back check is real by breaking the script two
# ways and requiring the test to notice.
#
# NO BOX, NO PM2, NO NETWORK. It builds a throwaway deploy root with two previous ecos in it,
# points MV_DEPLOY_ROOT at that root, and reads what comes out.
#
# Usage: test-mv-eco.sh
set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
ECO="$HERE/mv-eco.py"
PASS=0
FAIL=0
FAILED_NAMES=()

pass() { PASS=$((PASS + 1)); printf '  ok   %s\n' "$1"; }
fail() { FAIL=$((FAIL + 1)); FAILED_NAMES+=("$1"); printf '  FAIL %s\n' "$1"; }

SHA=0123456789abcdef0123456789abcdef01234567
S8=01234567

# ---------------------------------------------------------------- fixtures ---
# A deploy root with a previous colour's two ecos, carrying a marker variable so the test can
# prove the env is INHERITED and the ports are DERIVED rather than copied.
make_root() {
  local root="$1"
  rm -rf "$root"; mkdir -p "$root/manavivaha-front-$S8" "$root/manavivaha-back-$S8"
  : > "$root/manavivaha-front-$S8/server.js"
  : > "$root/manavivaha-back-$S8/run-api.sh"
  cat > "$root/eco-front-old.json" <<'JSON'
{"apps":[{"name":"manavivaha-frontend-old","env":{"PORT":"3046","MARKER_FROM_OLD_ECO":"kept","NODE_ENV":"production"}}]}
JSON
  cat > "$root/eco-back-old.json" <<'JSON'
{"apps":[{"name":"manavivaha-backend-old","env":{"PORT":"8036","MARKER_FROM_OLD_ECO":"kept"}}]}
JSON
}

run_eco() { # run_eco <script> <root> [args...]
  local script="$1" root="$2"; shift 2
  MV_DEPLOY_ROOT="$root" MV_NODE="/opt/node22/bin/node" python3 "$script" "$@" 2>&1
}

# ------------------------------------------------------------------ cases ---
case_refuses_without_arguments() {
  local root; root="$(mktemp -d)"; make_root "$root"
  local out; out="$(run_eco "$1" "$root")"; local rc=$?
  [ "$rc" -ne 0 ] || { echo "exited 0 with no arguments"; rm -rf "$root"; return 1; }
  case "$out" in *usage:*) ;; *) echo "no usage line: $out"; rm -rf "$root"; return 1 ;; esac
  [ ! -f "$root/eco-front-$S8.json" ] || { echo "wrote an eco it should not have"; rm -rf "$root"; return 1; }
  rm -rf "$root"; return 0
}

case_refuses_a_short_or_uppercase_sha() {
  local root; root="$(mktemp -d)"; make_root "$root"
  local out rc
  out="$(run_eco "$1" "$root" 0123456 3048 8038)"; rc=$?
  [ "$rc" -ne 0 ] || { echo "accepted a 7-character sha"; rm -rf "$root"; return 1; }
  case "$out" in *"40 lowercase hex"*) ;; *) echo "did not name the sha rule: $out"; rm -rf "$root"; return 1 ;; esac
  out="$(run_eco "$1" "$root" 0123456789ABCDEF0123456789ABCDEF01234567 3048 8038)"; rc=$?
  [ "$rc" -ne 0 ] || { echo "accepted an uppercase sha"; rm -rf "$root"; return 1; }
  rm -rf "$root"; return 0
}

case_refuses_unusable_ports() {
  local root; root="$(mktemp -d)"; make_root "$root"
  local p rc ok=0
  for p in 0 80 70000 http; do
    out="$(run_eco "$1" "$root" "$SHA" "$p" 8038)"; rc=$?
    [ "$rc" -ne 0 ] || { echo "accepted front port $p"; ok=1; }
  done
  out="$(run_eco "$1" "$root" "$SHA" 3048 3048)"; rc=$?
  [ "$rc" -ne 0 ] || { echo "accepted the same port twice"; ok=1; }
  case "$out" in *"share a port"*) ;; *) echo "did not name the shared-port rule: $out"; ok=1 ;; esac
  rm -rf "$root"; return $ok
}

case_refuses_a_missing_previous_eco() {
  local root; root="$(mktemp -d)"; make_root "$root"
  local out rc
  out="$(run_eco "$1" "$root" "$SHA" 3048 8038 --from-front "$root/nope.json" --from-back "$root/eco-back-old.json")"; rc=$?
  [ "$rc" -ne 0 ] || { echo "accepted a missing previous eco"; rm -rf "$root"; return 1; }
  case "$out" in *"no previous eco"*) ;; *) echo "did not name the missing eco: $out"; rm -rf "$root"; return 1 ;; esac
  rm -rf "$root"; return 0
}

case_writes_both_ecos() {
  local root; root="$(mktemp -d)"; make_root "$root"
  local out rc
  out="$(run_eco "$1" "$root" "$SHA" 3048 8038 --from-front "$root/eco-front-old.json" --from-back "$root/eco-back-old.json")"; rc=$?
  if [ "$rc" -ne 0 ]; then echo "happy path exited $rc: $out"; rm -rf "$root"; return 1; fi
  python3 - "$root" "$SHA" "$S8" <<'PY' || { rm -rf "$root"; return 1; }
import json, os, sys
root, sha, s8 = sys.argv[1], sys.argv[2], sys.argv[3]
f = json.load(open(os.path.join(root, "eco-front-%s.json" % s8)))["apps"][0]
b = json.load(open(os.path.join(root, "eco-back-%s.json" % s8)))["apps"][0]
problems = []
def check(cond, msg):
    if not cond: problems.append(msg)
check(f["name"] == "manavivaha-frontend-" + s8, "front name %r" % f["name"])
check(b["name"] == "manavivaha-backend-" + s8, "back name %r" % b["name"])
check(f["interpreter"] == "/opt/node22/bin/node", "interpreter is %r, not the explicit node" % f.get("interpreter"))
check(f["env"]["PORT"] == "3048", "front PORT %r" % f["env"].get("PORT"))
check(b["env"]["PORT"] == "8038", "back PORT %r" % b["env"].get("PORT"))
check(f["env"]["BACKEND_URL"] == "http://127.0.0.1:8038", "BACKEND_URL %r" % f["env"].get("BACKEND_URL"))
check(f["env"]["RELEASE_ID"] == sha, "front RELEASE_ID %r" % f["env"].get("RELEASE_ID"))
check(b["env"]["RELEASE_ID"] == sha, "back RELEASE_ID %r" % b["env"].get("RELEASE_ID"))
check(f["env"].get("MARKER_FROM_OLD_ECO") == "kept", "the previous eco's env was not inherited")
check(f["cwd"] == os.path.join(root, "manavivaha-front-" + s8), "front cwd %r" % f.get("cwd"))
check(b["cwd"] == os.path.join(root, "manavivaha-back-" + s8), "back cwd %r" % b.get("cwd"))
check(f["script"].endswith("server.js"), "front script %r" % f.get("script"))
check(b["script"].endswith("run-api.sh"), "back script %r" % b.get("script"))
check(f.get("exec_mode") == "fork" and b.get("exec_mode") == "fork", "exec_mode is not fork")
for p in problems: print("    " + p)
sys.exit(1 if problems else 0)
PY
  local rc2=$?
  rm -rf "$root"; return $rc2
}

case_says_which_ecos_it_inherits() {
  # Two facts, and neither endorses the second:
  #   - with no --from-* the script inherits from a HARDCODED release name, 1ea1d81f. That is the
  #     documented flip step (FLIP-SEQUENCE.md runs it with three arguments), so a new colour can
  #     silently carry an old colour's env. The test records the behaviour rather than blessing it.
  #   - whatever it inherits from, it now says so before writing, so the operator sees it.
  local root; root="$(mktemp -d)"; make_root "$root"
  cp "$root/eco-front-old.json" "$root/eco-front-1ea1d81f.json"
  cp "$root/eco-back-old.json"  "$root/eco-back-1ea1d81f.json"
  local out; out="$(run_eco "$1" "$root" "$SHA" 3048 8038)"
  local ok=0
  case "$out" in *"inheriting env from"*"1ea1d81f"*) ;; *) echo "did not say which ecos it inherited: $out"; ok=1 ;; esac
  [ -f "$root/eco-front-$S8.json" ] || { echo "it did not write the new eco"; ok=1; }
  rm -rf "$root"; return $ok
}

# ------------------------------------------------------------------- run ----
echo "== the script must be present"
if [ -f "$ECO" ]; then pass "mv-eco.py is in the tree at deploy/host/mv-eco.py"; else fail "mv-eco.py is MISSING from the tree"; echo; echo "mv-eco self-test: $PASS passed, $FAIL failed"; exit 1; fi

echo "== against the real script: $ECO"
for c in case_refuses_without_arguments case_refuses_a_short_or_uppercase_sha case_refuses_unusable_ports \
         case_refuses_a_missing_previous_eco case_writes_both_ecos case_says_which_ecos_it_inherits; do
  if reason="$($c "$ECO")"; then pass "$c"; else fail "$c${reason:+ - $reason}"; fi
done

# --------------------------------------------------------------- mutants ----
# Two breakages the happy path must catch. If a mutant survives, the assertion that should
# have caught it is decoration.
MUTANT_DIR="$(mktemp -d)"
make_mutant() { # make_mutant <name> <old>=><new>
  local name="$1" patch="$2"
  cp "$ECO" "$MUTANT_DIR/$name"; chmod +x "$MUTANT_DIR/$name"
  python3 - "$MUTANT_DIR/$name" "$patch" <<'PY'
import sys
path, patch = sys.argv[1], sys.argv[2]
old, new = patch.split("=>>")
src = open(path).read()
assert old in src, "mutant target not found: %r" % old
open(path, "w").write(src.replace(old, new, 1))
PY
}

echo "== mutant 1: stops writing the interpreter explicitly"
if make_mutant no-interpreter '        "interpreter": NODE,=>>        "interpreter": None,'; then
  if reason="$(case_writes_both_ecos "$MUTANT_DIR/no-interpreter")"; then
    fail "mutant 1 survived - the happy path does not test the interpreter"
  else
    pass "mutant 1 caught by case_writes_both_ecos${reason:+ ($reason)}"
  fi
else
  fail "could not build mutant 1"
fi

echo "== mutant 2: derives BACKEND_URL from the wrong port"
if make_mutant wrong-backend-url '"BACKEND_URL": "http://127.0.0.1:%s" % bport,=>>"BACKEND_URL": "http://127.0.0.1:%s" % fport,'; then
  if reason="$(case_writes_both_ecos "$MUTANT_DIR/wrong-backend-url")"; then
    fail "mutant 2 survived - the happy path does not test BACKEND_URL"
  else
    pass "mutant 2 caught by case_writes_both_ecos${reason:+ ($reason)}"
  fi
else
  fail "could not build mutant 2"
fi
rm -rf "$MUTANT_DIR"

echo
echo "mv-eco self-test: $PASS passed, $FAIL failed"
if [ "$FAIL" -gt 0 ]; then printf 'failed: %s\n' "${FAILED_NAMES[*]}"; exit 1; fi
exit 0
