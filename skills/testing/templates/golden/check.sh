#!/bin/bash
# check.sh NEWBIN [q|s|all] [case ...]: run the cases with NEWBIN into new_<tier>/ and compare
# them with the baseline base_<tier>/ (made once with run.sh from the frozen reference binary).
# Exit status 1 if anything differs. Slow cases run one at a time for clean timings.
set -u
G=$(dirname "$(readlink -f "$0")"); new=$1; sel=${2:-q}; shift 2 2>/dev/null
jobs=$([ "$sel" = s ] && echo 1 || echo "${JOBS:-8}")
"$G/run.sh" "$new" "$G/new_$sel" "$sel" "$jobs" "$@"
python3 "$G/compare.py" "$G/base_$sel" "$G/new_$sel" "$@" $([ "$sel" = s ] && echo --times)
