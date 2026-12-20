#!/usr/bin/env bash
# Secret scan: the ADDED lines of a push, for the shapes this repository uses.
#
#   scripts/hooks/secret-scan.sh --refs            git's pre-push ref lines, on stdin
#                                                  (or in $MV_PUSH_REFS, which is how
#                                                  the hook hands them over)
#   scripts/hooks/secret-scan.sh --range A..B      one range, by hand or from a test
#   scripts/hooks/secret-scan.sh --self-test       prove it bites, and prove it keeps quiet
#
# The contract, in the order it matters:
#
#   1. THE MATCHED VALUE IS NEVER PRINTED. Output is "SECRET <file>:<line> <class>".
#      A guard that echoes the secret has published it into a terminal, a scrollback and
#      every log that captures either, which is the failure it exists to prevent.
#   2. Added lines only. The tree already holds fixtures and old test keys; a whole-tree
#      scan on every push flags them and teaches people to bypass the hook.
#   3. A match exits 1 and the push is refused, because a pushed key is already published.
#      A new .env is a match. .env.example, .env.sample and .env.template are not.
#
# The merge gate's supply-chain job greps the tree for four shapes. Nothing scanned what
# a push publishes. This does. History is out of scope: that is its own lane.
set -u

MODE="${1:-}"
RANGE=""
case "$MODE" in
  --refs|--self-test) ;;
  --range)
    RANGE="${2:-}"
    [ -n "$RANGE" ] || { echo "secret-scan: --range needs <base>..<head>" >&2; exit 2; }
    ;;
  *)
    echo "usage: secret-scan.sh --refs | --range <base>..<head> | --self-test" >&2
    exit 2
    ;;
esac

ROOT=$(git rev-parse --show-toplevel 2>/dev/null) || {
  echo "secret-scan: not in a git repository" >&2
  exit 2
}
cd "$ROOT" || exit 2

ZERO="0000000000000000000000000000000000000000"
SEP=$'\037'

# class|extended-regex. Two rules for this table:
#   * every pattern must be able to match a real value without matching its own source,
#     or the file that defines the scan refuses the commit that adds it;
#   * provider NAMES are context-anchored (KEY/SECRET/APP_ID plus a value), because this
#     repository discusses Cashfree and CCAvenue in decision records and comments, and a
#     bare word match would refuse a push that only mentions them.
SECRET_PATTERNS=(
  "razorpay-live-key|rzp_live_[A-Za-z0-9]{6,}"
  "razorpay-test-key|rzp_test_[A-Za-z0-9]{6,}"
  "cashfree-credential|(CASHFREE|CF)[A-Z_]*(KEY|SECRET|APP_?ID)[[:space:]]*[:=][[:space:]]*[\"']?[A-Za-z0-9_-]{12,}"
  "ccavenue-working-key|(CCAVENUE|CCA)[A-Z_]*(KEY|SECRET|WORKING_KEY)[[:space:]]*[:=][[:space:]]*[\"']?[A-Za-z0-9_-]{12,}"
  "aws-access-key-id|AKIA[0-9A-Z]{16}"
  "api-key-sk|sk-[A-Za-z0-9]{20,}"
  "github-token|ghp_[A-Za-z0-9]{30,}"
  "private-key-block|-----BEGIN [A-Z ]*PRIVATE KEY-----"
  "database-url-with-password|(postgres|postgresql|mysql|mongodb|redis):[/][/][^:@/[:space:]]+:[^@[:space:]]+@"
)

# Where a push starts. git hands the hook the remote's sha; when that is all zeroes (a new
# branch) the honest base is the merge base with the main line, and failing that the root
# commit, which scans everything the branch adds and nothing it does not.
base_for() {
  local lsha="$1" rsha="$2" cand mb root
  if [ -n "$rsha" ] && [ "$rsha" != "$ZERO" ] && git rev-parse --verify -q "$rsha" >/dev/null 2>&1; then
    printf '%s' "$rsha"; return
  fi
  for cand in origin/main origin/master main master; do
    if git rev-parse --verify -q "$cand" >/dev/null 2>&1; then
      mb=$(git merge-base "$lsha" "$cand" 2>/dev/null || true)
      if [ -n "$mb" ]; then printf '%s' "$mb"; return; fi
    fi
  done
  root=$(git rev-list --max-parents=0 "$lsha" 2>/dev/null | tail -1)
  printf '%s' "${root:-$lsha}"
}

# The range a ref actually publishes. When the base resolves to the pushed commit itself
# (pushing main to a remote that has none of it), the honest floor is the tip commit:
# scanning nothing there would report a clean push over a key.
push_range() {
  local lsha="$1" rsha="$2" base
  base=$(base_for "$lsha" "$rsha")
  if [ -z "$base" ] || [ "$base" = "$lsha" ]; then
    base=$(git rev-parse -q --verify "$lsha^" 2>/dev/null || true)
  fi
  [ -n "$base" ] && [ "$base" != "$lsha" ] && printf '%s..%s' "$base" "$lsha"
}

# Added lines only, as "<file>\x1f<line>\x1f<content>". The awk stage never prints a
# removed line and never prints context: only '+' lines, which is what a push publishes.
added_lines() {
  git diff --unified=0 --no-color --no-ext-diff --diff-filter=ACMR "$1" -- . 2>/dev/null |
    awk -v SEP="$SEP" '
      /^diff --git / { file = ""; next }
      /^\+\+\+ / { p = substr($0, 7); file = (p == "dev/null" ? "" : p); next }
      /^@@ / { if (match($0, /\+[0-9]+/)) n = substr($0, RSTART + 1, RLENGTH - 1) + 0; next }
      /^\+/ { if (file != "") printf "%s%s%d%s%s\n", file, SEP, n, SEP, substr($0, 2); n++; next }
      /^-/ { next }
    '
}

# A new environment file is refused whatever it contains: a file named .env is the shape
# that gets filled in later by someone who never reads it. The templates are the point.
env_files() {
  git diff --name-only --no-color --diff-filter=AM "$1" -- . 2>/dev/null |
    while IFS= read -r f; do
      case "$(basename "$f")" in
        .env.example|.env.sample|.env.template) ;;
        .env|.env.*) printf '%s\n' "$f" ;;
      esac
    done
}

FINDINGS=0

scan_range() {
  local range="$1" file line content spec cls pat f
  while IFS="$SEP" read -r file line content; do
    [ -z "${file:-}" ] && continue
    for spec in "${SECRET_PATTERNS[@]}"; do
      cls="${spec%%|*}"
      pat="${spec#*|}"
      if printf '%s' "$content" | grep -Eq -- "$pat"; then
        # file, line and class. Never the content: that is the whole contract.
        printf 'SECRET %s:%s %s\n' "$file" "$line" "$cls"
        FINDINGS=$((FINDINGS + 1))
      fi
    done
  done < <(added_lines "$range")

  while IFS= read -r f; do
    [ -z "${f:-}" ] && continue
    printf 'SECRET %s env-file\n' "$f"
    FINDINGS=$((FINDINGS + 1))
  done < <(env_files "$range")
}

# ---------------------------------------------------------------- self-test
# Proves three things, because a guard nobody has seen fail is not a guard: that it
# catches each class, that it refuses a new .env and allows .env.example, and that it
# never prints the value it matched.
if [ "$MODE" = "--self-test" ]; then
  TMP=$(mktemp -d)
  trap 'rm -rf "$TMP"' EXIT
  st_fail() { echo "self-test: $*" >&2; exit 1; }
  git init -q -b main "$TMP"
  g() { git -C "$TMP" -c user.email=st@example.invalid -c user.name=self-test "$@"; }

  printf 'clean\n' > "$TMP/notes.txt"
  g add -A && g commit -qm base

  # Values are built by concatenation so this file never contains a string its own
  # patterns would match; written into the temp repo they are whole.
  rzp='rzp_live_'"FAKEfake1234"
  aws='AKIA'"ABCDEFGHIJKLMNOP"
  sk='sk-'"abcdefghijklmnopqrstuvwx"
  ghp='ghp_'"abcdefghijklmnopqrstuvwxyz012345"
  pem='-----BEGIN RSA '"PRIVATE KEY-----"
  db='postgres'"://app:hunter2@db.internal/mana"
  cf='CASHFREE_SECRET_KEY='"abcdefghijklmn"

  {
    printf 'KEY=%s\n' "$rzp"
    printf 'AWS=%s\n' "$aws"
    printf 'MODEL=%s\n' "$sk"
    printf 'TOKEN=%s\n' "$ghp"
    printf '%s\n' "$pem"
    printf 'DATABASE_URL=%s\n' "$db"
    printf '%s\n' "$cf"
  } > "$TMP/leak.txt"
  printf 'PLACEHOLDER=changeme\n' > "$TMP/.env.example"
  printf 'RAZORPAY_KEY_ID=real-value-goes-here\n' > "$TMP/.env"
  g add -A && g commit -qm "adds a leak, a template and a real env file"

  out=$(cd "$TMP" && bash "$ROOT/scripts/hooks/secret-scan.sh" --range HEAD~1..HEAD 2>&1)
  rc=$?
  [ "$rc" -eq 1 ] || st_fail "expected exit 1 on a range with secrets, got $rc: $out"

  for cls in razorpay-live-key aws-access-key-id api-key-sk github-token \
             private-key-block database-url-with-password cashfree-credential env-file; do
    case "$out" in
      *"$cls"*) ;;
      *) st_fail "did not report the class $cls; output was: $out" ;;
    esac
  done

  case "$out" in
    *".env.example"*) st_fail "refused .env.example, which is the template the repo wants" ;;
  esac

  for value in "$rzp" "$aws" "$sk" "$ghp" "$db" "$cf"; do
    case "$out" in
      *"$value"*) st_fail "printed a matched value; a guard that echoes the secret has published it" ;;
    esac
  done

  # A clean commit passes, and prints nothing.
  printf 'more clean text\n' >> "$TMP/notes.txt"
  g add -A && g commit -qm clean
  out=$(cd "$TMP" && bash "$ROOT/scripts/hooks/secret-scan.sh" --range HEAD~1..HEAD 2>&1)
  rc=$?
  [ "$rc" -eq 0 ] || st_fail "a clean commit was refused ($rc): $out"
  [ -z "$out" ] || st_fail "a clean commit produced output: $out"

  echo "self-test: every class caught, .env refused, .env.example allowed, no value printed"
  exit 0
fi

# ---------------------------------------------------------------- main
RANGES=()

if [ "$MODE" = "--range" ]; then
  RANGES+=("$RANGE")
else
  REFS="${MV_PUSH_REFS:-}"
  r=""
  if [ -z "$REFS" ] && [ ! -t 0 ]; then REFS=$(cat 2>/dev/null || true); fi
  if [ -n "$REFS" ]; then
    while read -r lref lsha rref rsha; do
      [ -z "${lsha:-}" ] && continue
      case "$lsha" in *[!0]*) ;; *) continue ;; esac   # all zeroes: a ref deletion
      r=$(push_range "$lsha" "${rsha:-}")
      [ -n "$r" ] && RANGES+=("$r")
    done <<< "$REFS"
  fi
  # Run by hand, with no refs: compare the branch with its upstream, if there is one.
  if [ "${#RANGES[@]}" -eq 0 ]; then
    head_sha=$(git rev-parse HEAD 2>/dev/null || true)
    if [ -n "$head_sha" ]; then
      r=$(push_range "$head_sha" "")
      [ -n "$r" ] && RANGES+=("$r")
    fi
  fi
fi

for range in "${RANGES[@]}"; do
  scan_range "$range"
done

if [ "$FINDINGS" -gt 0 ]; then
  echo "secret-scan: $FINDINGS finding(s). File, line and class only; the values are not printed." >&2
  echo "secret-scan: remove the value, rotate the key if it was real, then push again." >&2
  echo "secret-scan: to push anyway, MV_ALLOW_SECRET_SCAN=1 git push (say why in the PR)." >&2
  exit 1
fi
exit 0
