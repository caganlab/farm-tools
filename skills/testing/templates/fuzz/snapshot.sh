#!/bin/bash
# snapshot.sh [NAME...]: freeze the current release (and debug, if built) binaries into snap/ and
# dsnap/ next to this script, so fuzz or benchmark jobs aren't disturbed by later rebuilds. LSF jobs
# read the binary when they START, so a rebuild while they are queued would test the wrong build.
# NAME defaults to the crate's binary names from `cargo metadata`. Records the git state alongside.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(git -C "$here" rev-parse --show-toplevel)
target=${CARGO_TARGET_DIR:-$root/target}
names=("$@")
if [ ${#names[@]} -eq 0 ]; then
  mapfile -t names < <(cargo metadata --no-deps --format-version 1 --manifest-path "$root/Cargo.toml" |
    python3 -c 'import json,sys; m=json.load(sys.stdin); print("\n".join(t["name"] for p in m["packages"] for t in p["targets"] if "bin" in t["kind"]))')
fi
for kind in release debug; do
  d=$here/snap; [ $kind = debug ] && d=$here/dsnap
  for n in "${names[@]}"; do
    b=$target/$kind/$n
    [ -x "$b" ] || continue
    mkdir -p "$d"; cp "$b" "$d/$n.new" && mv "$d/$n.new" "$d/$n"
    echo "$d/$n  <- $b ($(date -r "$b" '+%F %T'))"
  done
  [ -d "$d" ] && git -C "$root" describe --always --dirty > "$d/GIT_STATE"
done
