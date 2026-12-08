# Golden harness (byte-identical regression)

A byte-identical regression harness. Copy it into the repo,
e.g. `dev/golden/`, so it outlives the session, and commit the scripts, `cases.txt` and the corpus
generator. Don't commit the run outputs.

```bash
cp -r ~/.claude/skills/testing/templates/golden dev/golden   # or from farm-tools/skills/testing/ && cd dev/golden
mv cases.example.txt cases.txt        # then write the real cases
# corpus: small inputs in ../corpus (or CORPUS=...); generate edge cases with a script

# 1. Freeze the reference (current release or main) and the new build
mkdir -p bin && cp /path/to/release/tool bin/tool_ref
cargo build --release && cp ../../target/release/tool bin/tool_new   # use ONE target dir

# 2. Baseline twice. It must compare equal to itself; if not, fix the nondeterminism first.
NAME=tool ./run.sh bin/tool_ref base_q q 16
NAME=tool ./run.sh bin/tool_ref base_q2 q 16 && python3 compare.py base_q base_q2
NAME=tool ./run.sh bin/tool_ref base_s s 1

# 3. After each change: rebuild bin/tool_new, then
NAME=tool ./check.sh bin/tool_new q          # every check
NAME=tool ./check.sh bin/tool_new s          # checkpoints: also prints the timing table
```

- Gate each commit on `N cases compared, 0 differences`.
- Run long sweeps on real data as an LSF array instead (see SKILL.md §1.6).
- If a difference is intended, show it to the user first, then update `base_*` in a commit of its own.
- Add a normalisation to `NORMALISE` in compare.py only with its reason.
- mm* tools write a provenance line (mmio) into output files, including run.sh's `stdout`.
  compare.py drops those lines (`PROVENANCE`; `--keep-provenance` compares them). Run cases with
  compressed or binary outputs (.gz, BAM, CRAM) with `MM_NO_PROVENANCE=1`, since the line inside
  them can't be dropped, and add a tool to `MM_TOOLS` when it adopts mmio.
