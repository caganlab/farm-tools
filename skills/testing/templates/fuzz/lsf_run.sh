#!/bin/bash
# lsf_run.sh FUZZER BASE_SEED ITERS [args...]: run one fuzzer in an LSF job or array element, in
# node-local scratch that is removed on exit (keeps Lustre's file count and /tmp clean). The seed is
# BASE_SEED + $LSB_JOBINDEX, so every element differs and any failure reproduces from its seed.
#
#   ./snapshot.sh                                    # freeze the binaries first
#   bq -a 1-16 -m 2G -t 4h -J fuzz_parse -- "$PWD/lsf_run.sh" parse 1000 2000
#   bdone -J 'fuzz_parse*'                           # then: grep -h '^FAIL\|^DIFF' logs/fuzz_parse.*.out
#
# The fuzzer is ./fuzz_<FUZZER> (any executable). It must take --seed, --iters and --work, and
# should copy minimised failing cases into --repro DIR (on Lustre, so they survive the job).
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
fuzzer=$1 base=$2 iters=$3; shift 3
seed=$((base + ${LSB_JOBINDEX:-0}))
export TMPDIR=${FUZZ_TMP:-/tmp}              # node-local in a job; FUZZ_TMP=... to test elsewhere
export SNAP=${SNAP:-$here/snap}
work=$(mktemp -d "$TMPDIR/fuzz-$fuzzer-$seed.XXXXXX") || { echo "lsf_run.sh: can't make scratch in $TMPDIR" >&2; exit 1; }
trap 'rm -rf "$work"' EXIT
echo "# $(hostname) fuzzer=$fuzzer seed=$seed iters=$iters snap=$SNAP ($(cat "$SNAP/GIT_STATE" 2>/dev/null)) $(date)"
"$here/fuzz_$fuzzer" --seed "$seed" --iters "$iters" --work "$work" --repro "$here/repro/auto" "$@"
