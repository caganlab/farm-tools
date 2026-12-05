#!/bin/bash
# run.sh BIN OUT [q|s|all] [jobs] [case ...]
# Runs the cases in cases.txt with BIN, each in its own empty directory OUT/<case>/. For each case
# it captures stdout, stderr, exit (the exit code) and every file the tool writes, plus
# OUT/<case>.time (seconds, peak RSS KB, user and sys seconds).
#
#   cases.txt lines:  tier|name|arguments      (# comments and blank lines are ignored)
#   tier: q = quick (every check), s = slow (checkpoints; run them with jobs=1 for clean timings)
#   $C in the arguments is the corpus dir: $CORPUS, else ../corpus next to this script.
#
# NAME (default "tool") is what the binary is called while it runs, so --help output and error
# messages that print argv[0] match between differently named builds (tool_ref vs tool_new).
set -u
BIN0=$(readlink -f "$1"); OUT=$2; SEL=${3:-q}; J=${4:-8}; shift 4 2>/dev/null; ONLY="$*"
G=$(dirname "$(readlink -f "$0")")
export C; C=$(readlink -f "${CORPUS:-$G/../corpus}")
export XDG_DATA_HOME=$G/.xdg-data XDG_CACHE_HOME=$G/.xdg-cache   # keep the tool off your real caches
mkdir -p "$OUT/.bin"; OUT=$(readlink -f "$OUT")
ln -sf "$BIN0" "$OUT/.bin/${NAME:-tool}"
export BIN=$OUT/.bin/${NAME:-tool} OUT
run_case() {   # name args...
  local n=$1; shift
  rm -rf "${OUT:?}/$n"; mkdir -p "$OUT/$n"; cd "$OUT/$n" || exit 1
  eval "/usr/bin/time -f '%e %M %U %S' -o '$OUT/$n.time' \"\$BIN\" $*" > stdout 2> stderr
  echo $? > exit
}
export -f run_case
grep -v '^#' "$G/cases.txt" | grep -v '^[[:space:]]*$' | while IFS='|' read -r sel name args; do
  if [ -n "$ONLY" ]; then [[ " $ONLY " == *" $name "* ]] || continue
  elif [ "$SEL" != all ] && [ "$sel" != "$SEL" ]; then continue; fi
  printf '%s\0%s\0' "$name" "$args"
done | xargs -0 -n 2 -P "$J" bash -c 'run_case "$0" $1'
