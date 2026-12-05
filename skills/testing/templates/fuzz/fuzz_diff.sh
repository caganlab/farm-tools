#!/bin/bash
# fuzz_diff.sh FIRST_SEED LAST_SEED: differential fuzzing of two builds on generated inputs.
# For each seed, GEN writes in.fa (or any input) and prints the arguments to use. Both binaries run
# in their own empty dir. stdout, stderr, the exit code and all output files must be identical.
# A timeout (exit 124) is reported as a hang.
#
#   OLD=snap/tool_ref NEW=snap/tool_new GEN=./gen_inputs.py ./fuzz_diff.sh 1 500
#   KEEP=1 ...   copies each failing case to ./fail_seed_<S>/ so it can be replayed and minimised
#
# GEN is called as: GEN OUTFILE SEED  -> writes OUTFILE, prints the tool arguments ({} = the input)
set -u
OLD=$(readlink -f "${OLD:?set OLD=old binary}"); NEW=$(readlink -f "${NEW:?set NEW=new binary}")
GEN=$(readlink -f "${GEN:?set GEN=input generator}"); T=${TIMEOUT:-60}
start=$PWD; w=$(mktemp -d); trap 'rm -rf "$w"' EXIT; cd "$w" || exit 1
n=0; fails=0
for s in $(seq "$1" "$2"); do
  args=$("$GEN" in.fa "$s") || { echo "GENFAIL seed=$s"; continue; }
  args=${args//\{\}/$w/in.fa}
  for v in old new; do
    bin=$OLD; [ $v = new ] && bin=$NEW
    rm -rf "o_$v"; mkdir "o_$v"
    (cd "o_$v" && timeout "$T" "$bin" $args > ../$v.out 2> ../$v.err; echo "exit $?" >> ../$v.out)
  done
  n=$((n + 1))
  if grep -q '^exit 124$' new.out; then echo "HANG seed=$s args=$args"; fi
  if ! cmp -s old.out new.out || ! cmp -s old.err new.err || ! diff -r o_old o_new > /dev/null; then
    fails=$((fails + 1)); echo "DIFF seed=$s args=$args"
    [ -n "${KEEP:-}" ] && { rm -rf "$start/fail_seed_$s"; cp -r "$w" "$start/fail_seed_$s"; }
  fi
done
echo "$n seeds, $fails differences"
[ "$fails" -eq 0 ]
